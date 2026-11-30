
import os
import json
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

URL = (
    "https://app.yasno.ua/api/blackout-service/public/"
    "shutdowns/regions/3/dsos/301/planned-outages"
)

QUEUE = "17.1"


def get_schedule():
    request = urllib.request.Request(
        URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read())

    if QUEUE not in data:
        raise RuntimeError(f"Чергу {QUEUE} не знайдено")

    return data[QUEUE]


def send_discord(message):
    webhook = os.environ.get("DISCORD_WEBHOOK_URL")

    if not webhook:
        raise RuntimeError("Не знайдено DISCORD_WEBHOOK_URL")

    payload = json.dumps({
        "content": message
    }).encode("utf-8")

    request = urllib.request.Request(
        webhook,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": (
                "DiscordBot "
                "(https://github.com/Iinkeam/yasno-dnipro, 1.0)"
            )
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status not in (200, 204):
            raise RuntimeError(
                f"Discord повернув статус {response.status}"
            )


def format_day(info, title):
    date = info.get("date", "Невідома дата")
    status = info.get("status", "Unknown")
    slots = info.get("slots", [])

    result = [f"\n**{title} ({date[:10]})**"]

    if status == "EmergencyShutdowns":
        result.append(
            "⚠️ Аварійні відключення. "
            "Плановий графік наразі недоступний."
        )
    elif not slots:
        result.append(
            "ℹ️ Планові інтервали не опубліковані."
        )
    else:
        result.append(
            "Інтервали:\n" +
            json.dumps(slots, ensure_ascii=False, indent=2)
        )

    return "\n".join(result)


def main():
    schedule = get_schedule()

    messages = [
        "⚡ **Графік електропостачання — черга 17.1**"
    ]

    messages.append(
        format_day(schedule.get("today", {}), "Сьогодні")
    )

    messages.append(
        format_day(schedule.get("tomorrow", {}), "Завтра")
    )

    updated = schedule.get("updatedOn", "невідомо")
    messages.append(f"\nОновлено: {updated}")

    message = "\n".join(messages)

    print(message)

    send_discord(message)

    print("\n✅ Повідомлення відправлено в Discord")


if __name__ == "__main__":
    main()
