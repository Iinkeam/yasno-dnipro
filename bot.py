
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

STATE_FILE = Path("state.json")
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
WEBHOOK = os.environ["DISCORD_WEBHOOK_URL"]


def send_to_discord(message):
    text = message.get("text") or message.get("caption") or ""

    if not text.strip():
        text = "[Повідомлення без тексту]"

    content = "⚡ **Сповіщення про електропостачання**\n" + text
    content = content[:2000]

    data = json.dumps({"content": content}).encode("utf-8")

    request = urllib.request.Request(
        WEBHOOK,
        data=data,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "DiscordBot (https://github.com/Iinkeam/yasno-dnipro, 1.0)"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=30):
            print("Повідомлення успішно надіслано в Discord")
    except urllib.error.HTTPError as error:
        print(f"Discord HTTP error: {error.code}")
        print(error.read().decode("utf-8", errors="replace"))
        raise


def main():
    state = (
        json.loads(STATE_FILE.read_text())
        if STATE_FILE.exists()
        else {}
    )

    offset = state.get("update_offset")

    params = {
        "timeout": 0,
        "allowed_updates": json.dumps(["channel_post"])
    }

    if offset is not None:
        params["offset"] = offset

    url = (
        f"https://api.telegram.org/bot{TOKEN}/getUpdates?"
        + urllib.parse.urlencode(params)
    )

    request = urllib.request.Request(url)

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read())
    except urllib.error.HTTPError as error:
        print(f"Telegram HTTP error: {error.code}")
        print(error.read().decode("utf-8", errors="replace"))
        raise

    if not result.get("ok"):
        raise RuntimeError(result)

    updates = result.get("result", [])

    for update in updates:
        post = update.get("channel_post")
        if post:
            send_to_discord(post)

    if updates:
        state["update_offset"] = max(
            item["update_id"] for item in updates
        ) + 1

        STATE_FILE.write_text(
            json.dumps(state, indent=2) + "\n"
        )

    print(f"Оброблено повідомлень: {len(updates)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Помилка: {error}", file=sys.stderr)
        sys.exit(1)
