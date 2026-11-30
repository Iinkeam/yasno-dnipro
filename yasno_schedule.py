
import os
import json
import urllib.request
from pathlib import Path

URL = (
    "https://app.yasno.ua/api/blackout-service/public/"
    "shutdowns/regions/3/dsos/301/planned-outages"
)

QUEUE = "17.1"
STATE_FILE = Path("schedule_state.json")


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


def load_state():
    if not STATE_FILE.exists():
        return {}

    with STATE_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_state(state):
    with STATE_FILE.open("w", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)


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
            "User-Agent": (
                "DiscordBot "
                "(https://github.com/Iinkeam/yasno-dnipro, 1.0)"
            )
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        response.read()


def format_day(name, info):
    date = info.get("date") or "Дата невідома"
    status = info.get("status", "Unknown")
    slots = info.get("slots") or []

    result = [f"**{name} — {str(date)[:10]}**"]

    if status == "EmergencyShutdowns":
        result.append(
            "🚨 Аварійні відключення. "
            "Плановий графік недоступний."
        )

    elif slots:
        result.append("📅 Планові інтервали:")
        result.append("```json")
        result.append(
            json.dumps(slots, ensure_ascii=False, indent=2)
        )
        result.append("```")

    else:
        result.append(
            "ℹ️ Планові інтервали ще не опубліковані."
        )

    return "\n".join(result)


def main():
    schedule = get_schedule()
    state = load_state()

    current = {
        "today": {
            "date": schedule.get("today", {}).get("date"),
            "status": schedule.get("today", {}).get("status"),
            "slots": schedule.get("today", {}).get("slots", [])
        },
        "tomorrow": {
            "date": schedule.get("tomorrow", {}).get("date"),
            "status": schedule.get("tomorrow", {}).get("status"),
            "slots": schedule.get("tomorrow", {}).get("slots", [])
        }
    }

    message = (
        f"🔌 **YASNO | Черга {QUEUE}**\n\n"
        f"{format_day('Сьогодні', schedule.get('today', {}))}\n\n"
        f"{format_day('Завтра', schedule.get('tomorrow', {}))}\n\n"
        f"🕒 Останнє оновлення: "
        f"{schedule.get('updatedOn', 'невідомо')}"
    )

    if (
        state.get("schedule") != current
        or not state.get("initial_message_sent")
    ):
        send_discord(message)
        state["initial_message_sent"] = True
        print("Надіслано повідомлення в Discord.")
    else:
        print("Змін у графіку немає.")

    state["schedule"] = current
    state["updated_on"] = schedule.get("updatedOn")

    save_state(state)


if __name__ == "__main__":
    main()
