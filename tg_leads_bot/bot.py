#!/usr/bin/env python3
"""Telegram-бот для приёма заявок малого бизнеса без внешних зависимостей."""

import csv
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
DATA_DIR = BASE_DIR / "data"
CSV_PATH = DATA_DIR / "leads.csv"
OFFSET_PATH = DATA_DIR / "offset.txt"

API_TIMEOUT = 40
PHONE_RE = re.compile(r"^[\d\s()+-]{10,20}$")

FIELDNAMES = ["created_at", "telegram_user_id", "telegram_username", "name", "phone", "request"]


def load_config():
    if not CONFIG_PATH.exists():
        example = BASE_DIR / "config.example.json"
        raise SystemExit(
            f"Не найден файл config.json.\n"
            f"Скопируйте {example.name} в config.json и заполните bot_token и owner_chat_id."
        )

    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Ошибка в config.json: {exc}")

    token = str(config.get("bot_token", "")).strip()
    owner_chat_id = str(config.get("owner_chat_id", "")).strip()

    if not token or token == "ВСТАВЬТЕ_ТОКЕН_ОТ_BOTFATHER":
        raise SystemExit("Заполните bot_token в config.json.")
    if not owner_chat_id or owner_chat_id == "ВСТАВЬТЕ_CHAT_ID_ВЛАДЕЛЬЦА":
        raise SystemExit("Заполните owner_chat_id в config.json (см. README.md).")

    return token, owner_chat_id


class TelegramAPI:
    def __init__(self, token):
        self.base_url = f"https://api.telegram.org/bot{token}"

    def call(self, method, **params):
        data = urllib.parse.urlencode(params).encode("utf-8")
        request = urllib.request.Request(f"{self.base_url}/{method}", data=data)
        try:
            with urllib.request.urlopen(request, timeout=API_TIMEOUT) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Telegram API {method}: HTTP {exc.code}: {body}")
        if not payload.get("ok"):
            raise RuntimeError(f"Telegram API {method}: {payload}")
        return payload.get("result")

    def get_updates(self, offset):
        return self.call("getUpdates", offset=offset, timeout=30, allowed_updates=json.dumps(["message"]))

    def send_message(self, chat_id, text):
        return self.call("sendMessage", chat_id=chat_id, text=text, disable_web_page_preview="true")


def ensure_data_files():
    DATA_DIR.mkdir(exist_ok=True)
    if not CSV_PATH.exists():
        with CSV_PATH.open("w", newline="", encoding="utf-8-sig") as file:
            csv.DictWriter(file, fieldnames=FIELDNAMES).writeheader()


def read_offset():
    try:
        return int(OFFSET_PATH.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 0


def save_offset(offset):
    OFFSET_PATH.write_text(str(offset), encoding="utf-8")


def save_lead(lead):
    with CSV_PATH.open("a", newline="", encoding="utf-8-sig") as file:
        csv.DictWriter(file, fieldnames=FIELDNAMES).writerow(lead)


def valid_name(text):
    return 2 <= len(text) <= 80


def valid_phone(text):
    return bool(PHONE_RE.match(text.strip())) and sum(ch.isdigit() for ch in text) >= 10


def valid_request(text):
    return 5 <= len(text) <= 1000


def user_title(user):
    username = user.get("username")
    if username:
        return f"@{username}"
    parts = [user.get("first_name", ""), user.get("last_name", "")]
    return " ".join(part for part in parts if part).strip() or "без имени"


def owner_notification(lead):
    return (
        "Новая заявка!\n\n"
        f"Имя: {lead['name']}\n"
        f"Телефон: {lead['phone']}\n"
        f"Что нужно: {lead['request']}\n\n"
        f"Telegram: {lead['telegram_username']}\n"
        f"ID пользователя: {lead['telegram_user_id']}\n"
        f"Время: {lead['created_at']}"
    )


def handle_message(api, owner_chat_id, sessions, message):
    chat = message.get("chat") or {}
    user = message.get("from") or {}
    chat_id = chat.get("id")
    user_id = user.get("id")

    if chat.get("type") != "private" or not chat_id or not user_id:
        return

    text = (message.get("text") or "").strip()
    contact = message.get("contact") or {}
    key = (chat_id, user_id)
    if key not in sessions:
        sessions[key] = {"step": "name", "data": {}}
    state = sessions[key]

    if text.lower() in ("/start", "start", "/restart"):
        sessions[key] = {"step": "name", "data": {}}
        api.send_message(
            chat_id,
            "Здравствуйте! Оформим заявку за 3 шага.\n\n1/3. Как вас зовут?",
        )
        return

    if text.lower() in ("/cancel", "отмена"):
        sessions.pop(key, None)
        api.send_message(chat_id, "Заявка отменена. Чтобы начать заново, отправьте /start.")
        return

    step = state["step"]

    if step == "name":
        if not text or not valid_name(text):
            api.send_message(chat_id, "Введите имя текстом (от 2 до 80 символов).")
            return
        state["data"]["name"] = text
        state["step"] = "phone"
        api.send_message(chat_id, "2/3. Введите номер телефона для связи.")
        return

    if step == "phone":
        phone = text
        if contact.get("phone_number") and contact.get("user_id") == user_id:
            phone = contact["phone_number"]
        if not phone or not valid_phone(phone):
            api.send_message(chat_id, "Введите телефон цифрами, например: +7 900 123-45-67.")
            return
        state["data"]["phone"] = phone.strip()
        state["step"] = "request"
        api.send_message(chat_id, "3/3. Опишите, что вам нужно.")
        return

    if step == "request":
        if not text or not valid_request(text):
            api.send_message(chat_id, "Опишите заявку текстом: минимум 5 символов.")
            return

        lead = {
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "telegram_user_id": str(user_id),
            "telegram_username": user_title(user),
            "name": state["data"]["name"],
            "phone": state["data"]["phone"],
            "request": text,
        }
        save_lead(lead)

        try:
            api.send_message(owner_chat_id, owner_notification(lead))
            client_text = "Спасибо! Заявка отправлена владельцу. Мы скоро свяжемся с вами."
        except Exception:
            client_text = "Заявка сохранена, но уведомление владельцу не отправилось. Проверьте owner_chat_id."

        sessions.pop(key, None)
        api.send_message(chat_id, client_text + "\n\nНовая заявка: /start")
        return

    sessions[key] = {"step": "name", "data": {}}
    api.send_message(chat_id, "Начнём заново. 1/3. Как вас зовут?")


def main():
    token, owner_chat_id = load_config()
    ensure_data_files()
    api = TelegramAPI(token)
    offset = read_offset()
    sessions = {}

    print("Бот запущен. Нажмите Ctrl+C для остановки.")
    print(f"Заявки сохраняются в: {CSV_PATH}")

    while True:
        try:
            updates = api.get_updates(offset)
            for update in updates:
                offset = max(offset, int(update["update_id"]) + 1)
                message = update.get("message")
                if message:
                    try:
                        handle_message(api, owner_chat_id, sessions, message)
                    except Exception as exc:
                        print(f"Ошибка обработки сообщения: {exc}")
                save_offset(offset)
        except KeyboardInterrupt:
            print("\nБот остановлен.")
            break
        except Exception as exc:
            print(f"Ошибка связи с Telegram: {exc}")
            time.sleep(5)


if __name__ == "__main__":
    main()
