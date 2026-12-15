# -*- coding: utf-8 -*-
"""Парсер заголовков новостей с habr.com -> habr_news.csv

Запуск: python habr_parser.py
Зависимости: pip install requests beautifulsoup4
"""
import csv
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import requests
from bs4 import BeautifulSoup

URL = "https://habr.com/ru/news/"
OUT_FILE = "habr_news.csv"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9",
}


def fetch(url):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.exceptions.ConnectionError:
        print("Ошибка сети: не удалось подключиться к habr.com (проверьте интернет).")
        return None
    except requests.exceptions.Timeout:
        print("Ошибка: сервер habr.com не отвечает (таймаут).")
        return None
    except requests.exceptions.HTTPError as e:
        print(f"Ошибка HTTP: {e}")
        return None
    if not resp.text.strip():
        print("Ошибка: сервер вернул пустой ответ.")
        return None
    return resp.text


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for article in soup.select("article"):
        header = article.select_one("h2, h3")
        if not header:
            continue
        link_tag = header.find("a")
        title = header.get_text(strip=True)
        if not title:
            continue
        href = ""
        if link_tag and link_tag.get("href"):
            href = link_tag["href"]
            if href.startswith("/"):
                href = "https://habr.com" + href
        date = ""
        time_tag = article.find("time")
        if time_tag:
            date = time_tag.get("title") or time_tag.get_text(strip=True)
        rows.append({"title": title, "link": href, "date": date})
    return rows


def save_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["Заголовок", "Ссылка", "Дата"])
        for r in rows:
            writer.writerow([r["title"], r["link"], r["date"]])


def main():
    print(f"Загружаю {URL} ...")
    html = fetch(URL)
    if html is None:
        sys.exit(1)
    rows = parse(html)
    if not rows:
        print("Ничего не найдено: возможно, изменилась разметка страницы.")
        sys.exit(1)
    save_csv(rows, OUT_FILE)
    print(f"Готово: {len(rows)} заголовков сохранено в {OUT_FILE}")


if __name__ == "__main__":
    main()
