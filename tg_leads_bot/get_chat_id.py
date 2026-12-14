#!/usr/bin/env python3
"""Помощник: печатает chat_id пользователей, которые написали боту."""

import json
import time
import urllib.parse
import urllib.request

print("Узнаём owner_chat_id.")
print("1. Откройте своего бота в Telegram и отправьте ему любое сообщение.")
token = input("2. Вставьте токен бота от BotFather и нажмите Enter: ").strip()

if not token:
    raise SystemExit("Токен не введён.")

url = f"https://api.telegram.org/bot{token}/getUpdates"
print("Ожидаю сообщения боту...")

seen = set()
for _ in range(12):
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise SystemExit(f"Не удалось обратиться к Telegram: {exc}")

    if not payload.get("ok"):
        raise SystemExit(f"Telegram вернул ошибку: {payload}")

    for update in payload.get("result", []):
        message = update.get("message") or {}
        chat = message.get("chat") or {}
        user = message.get("from") or {}
        chat_id = chat.get("id")
        if chat.get("type") == "private" and chat_id and chat_id not in seen:
            seen.add(chat_id)
            name = " ".join(filter(None, [user.get("first_name"), user.get("last_name")])) or user.get("username", "")
            print(f"\nchat_id: {chat_id}  ({name})")

    if seen:
        print("\nСкопируйте chat_id владельца в config.json в поле owner_chat_id.")
        break
    time.sleep(2)
else:
    print("\nСообщений пока нет. Напишите боту в Telegram и запустите скрипт ещё раз.")
