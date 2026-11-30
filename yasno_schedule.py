import os
import json
import urllib.request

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
    webhook = os.environ["DISCORD_WEBHOOK_URL"]

    payload = json.dumps({
        "content": message
    }).encode("utf-8")

    request = urllib.request.Request(
        webhook,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "DiscordBot (https://github.com/Iinkeam/yasno-dnipro, 1.0)"
        }
    )

    urllib.request.urlopen(request, timeout=30)

def main():
    schedule = get_schedule()

    for day in ("today", "tomorrow"):
        info = schedule.get(day, {})
        slots = info.get("slots", [])
        status = info.get("status", "Unknown")

        print(f"\n--- {day.upper()} ---")
        print("Дата:", info.get("date"))
        print("Статус:", status)

        if not slots:
            print("⚠️ Планові інтервали відсутні або недоступні")
        else:
            print("Інтервали:")
            print(json.dumps(
                slots,
                ensure_ascii=False,
                indent=2
            ))

    print("\nОновлено:", schedule.get("updatedOn"))


if __name__ == "__main__":
    main()
