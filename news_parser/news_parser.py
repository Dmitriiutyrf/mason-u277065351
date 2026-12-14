"""Простой парсер новостей из RSS-лент. Только стандартная библиотека Python."""
import argparse
import csv
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_SOURCES = HERE / "sources.txt"
USER_AGENT = "Mozilla/5.0 (news-parser)"
ATOM = "{http://www.w3.org/2005/Atom}"


def load_sources(path):
    sources = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, url = line.partition("|")
        if not url:
            name, url = line, line
        sources.append((name.strip(), url.strip()))
    return sources


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_date(value):
    if not value:
        return None
    value = value.strip()
    try:
        return parsedate_to_datetime(value)
    except (TypeError, ValueError):
        pass
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def fetch(name, url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        root = ET.fromstring(resp.read())

    items = []
    for it in root.iter("item"):
        items.append({
            "source": name,
            "title": clean(it.findtext("title")),
            "link": (it.findtext("link") or "").strip(),
            "date": parse_date(it.findtext("pubDate")),
            "summary": clean(it.findtext("description"))[:300],
        })
    for it in root.iter(f"{ATOM}entry"):
        link = it.find(f"{ATOM}link")
        items.append({
            "source": name,
            "title": clean(it.findtext(f"{ATOM}title")),
            "link": link.get("href", "") if link is not None else "",
            "date": parse_date(it.findtext(f"{ATOM}updated") or it.findtext(f"{ATOM}published")),
            "summary": clean(it.findtext(f"{ATOM}summary") or it.findtext(f"{ATOM}content"))[:300],
        })
    return items


def collect(sources):
    news, errors = [], []

    def job(src):
        try:
            return fetch(*src), None
        except Exception as e:
            return [], f"{src[0]}: {e}"

    with ThreadPoolExecutor(max_workers=8) as pool:
        for items, err in pool.map(job, sources):
            news.extend(items)
            if err:
                errors.append(err)
    return news, errors


def sort_key(item):
    d = item["date"]
    return d.timestamp() if d else 0


def fmt_date(d):
    return d.astimezone().strftime("%d.%m.%Y %H:%M") if d else ""


def save_csv(news, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Дата", "Источник", "Заголовок", "Ссылка", "Описание"])
        for n in news:
            w.writerow([fmt_date(n["date"]), n["source"], n["title"], n["link"], n["summary"]])


def save_json(news, path):
    data = [{**n, "date": n["date"].isoformat() if n["date"] else None} for n in news]
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def save_html(news, path):
    e = html.escape
    rows = "\n".join(
        f'<article><div class="meta">{e(fmt_date(n["date"]))} · {e(n["source"])}</div>'
        f'<a href="{e(n["link"])}" target="_blank">{e(n["title"])}</a>'
        f'<p>{e(n["summary"])}</p></article>'
        for n in news
    )
    page = f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Новости</title>
<style>
body{{font-family:"Segoe UI",Arial,sans-serif;background:#fafafa;color:#1a1a1a;margin:0}}
.wrap{{max-width:860px;margin:0 auto;padding:24px}}
h1{{margin:0 0 4px}} .sub{{color:#6b7280;margin-bottom:16px}}
input{{width:100%;padding:10px 12px;font-size:16px;border:1px solid #e5e7eb;border-radius:8px;box-sizing:border-box;margin-bottom:16px}}
article{{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:14px 16px;margin-bottom:10px}}
article a{{font-size:17px;font-weight:600;color:#15803d;text-decoration:none}}
article a:hover{{text-decoration:underline}}
.meta{{font-size:13px;color:#6b7280;margin-bottom:4px}} p{{margin:6px 0 0;color:#374151}}
</style></head><body><div class="wrap">
<h1>Новости</h1>
<div class="sub">Собрано {len(news)} новостей · {datetime.now().strftime("%d.%m.%Y %H:%M")}</div>
<input id="q" placeholder="Поиск по новостям…" oninput="f()">
<div id="list">{rows}</div>
</div>
<script>
function f(){{const q=document.getElementById('q').value.toLowerCase();
document.querySelectorAll('article').forEach(a=>a.style.display=a.textContent.toLowerCase().includes(q)?'':'none');}}
</script></body></html>"""
    Path(path).write_text(page, encoding="utf-8")


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except AttributeError:
            pass

    p = argparse.ArgumentParser(description="Простой парсер новостей из RSS")
    p.add_argument("-s", "--sources", default=DEFAULT_SOURCES, help="файл со списком RSS-лент")
    p.add_argument("-k", "--keyword", action="append", default=[], help="фильтр по слову (можно несколько)")
    p.add_argument("-n", "--limit", type=int, default=50, help="сколько новостей показать (по умолчанию 50)")
    p.add_argument("-o", "--output", default="news.html", help="файл результата: .html, .csv или .json")
    p.add_argument("--open", action="store_true", help="открыть результат после сохранения")
    args = p.parse_args()

    news, errors = collect(load_sources(args.sources))
    for err in errors:
        print(f"[!] Не удалось загрузить {err}", file=sys.stderr)

    if args.keyword:
        kws = [k.lower() for k in args.keyword]
        news = [n for n in news if any(k in (n["title"] + " " + n["summary"]).lower() for k in kws)]

    seen, unique = set(), []
    for n in sorted(news, key=sort_key, reverse=True):
        key = n["link"] or n["title"]
        if key not in seen:
            seen.add(key)
            unique.append(n)
    news = unique[: args.limit]

    for n in news:
        print(f"{fmt_date(n['date']):16} [{n['source']}] {n['title']}\n    {n['link']}")

    out = Path(args.output)
    {".csv": save_csv, ".json": save_json}.get(out.suffix.lower(), save_html)(news, out)
    print(f"\nНайдено новостей: {len(news)}. Сохранено в {out.resolve()}")

    if args.open:
        import webbrowser
        webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    main()
