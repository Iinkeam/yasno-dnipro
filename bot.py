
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

KEYWORDS = [
    "світло",
    "електроенергі",
    "електропостач",
    "відключ",
    "відновлен",
    "графік",
    "черга",
    "аварійн",
    "енерг",
    "знеструм",
    "обмежен"
]


def is_relevant(message):
    text = message.get("text") or message.get("caption") or ""
    text = text.lower()

    return any(keyword in text for keyword in KEYWORDS)


def send_to_discord(message):
    text = message.get("text") or message.get("caption") or ""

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

    with urllib.request.urlopen(request, timeout=30):
        print("Повідомлення надіслано в Discord")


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

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError(result)

    updates = result.get("result", [])

    for update in updates:
        post = update.get("channel_post")

        if not post:
            continue

        if is_relevant(post):
            send_to_discord(post)
        else:
            print("Повідомлення пропущено: не стосується світла")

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
