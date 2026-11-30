import os
import json
import urllib.request
from pathlib import Path
from datetime import datetime, time
from zoneinfo import ZoneInfo

URL = (
    "https://app.yasno.ua/api/blackout-service/public/"
    "shutdowns/regions/3/dsos/301/planned-outages"
)

QUEUE = "17.1"
STATE_FILE = Path(__file__).resolve().parent / "schedule_state.json"
KYIV = ZoneInfo("Europe/Kyiv")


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


def format_update_time(value):
    if not value:
        return "невідомо"

    try:
        updated = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
        updated = updated.astimezone(KYIV)

        return updated.strftime("%d.%m.%Y о %H:%M:%S")

    except (ValueError, TypeError):
        return str(value)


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

    now = datetime.now(KYIV)
    today = now.date().isoformat()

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

    schedule_changed = state.get("schedule") != current
    first_message = not state.get("initial_message_sent")

    daily_report_due = (
        now.time() >= time(6, 0)
        and state.get("daily_report_date") != today
    )

    if schedule_changed or first_message or daily_report_due:

        if daily_report_due:
            heading = "☀️ **Щоденне зведення YASNO**"
        else:
            heading = "🔔 **Оновлення графіка YASNO**"

        message = (
            f"{heading}\n"
            f"🔌 **Черга {QUEUE}**\n\n"
            f"{format_day('Сьогодні', schedule.get('today', {}))}\n\n"
            f"{format_day('Завтра', schedule.get('tomorrow', {}))}\n\n"
            f"🕒 Останнє оновлення графіка: "
            f"{format_update_time(schedule.get('updatedOn'))}"
        )

        send_discord(message)

        state["initial_message_sent"] = True

        if daily_report_due:
            state["daily_report_date"] = today

        print("Повідомлення надіслано в Discord.")

    else:
        print("Змін немає. Щоденне зведення вже надіслано.")

    state["schedule"] = current
    state["updated_on"] = schedule.get("updatedOn")

    save_state(state)


if __name__ == "__main__":
    main()
