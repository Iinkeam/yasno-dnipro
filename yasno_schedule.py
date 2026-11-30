import os
import sys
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
DAILY_REPORT_AT = time(6, 0)

WEEKDAYS = [
    "понеділок", "вівторок", "середа", "четвер",
    "пʼятниця", "субота", "неділя",
]
MONTHS = [
    "січня", "лютого", "березня", "квітня", "травня", "червня",
    "липня", "серпня", "вересня", "жовтня", "листопада", "грудня",
]

COLOR_OUTAGES = 0xE5484D    # red: there are planned outages
COLOR_NO_OUTAGES = 0x30A46C  # green: power all day
COLOR_EMERGENCY = 0xF76B15   # orange: emergency shutdowns
COLOR_WAITING = 0x8B8D98     # grey: schedule not published yet

OFF = "Definite"
ON = "NotPlanned"


# ---------------------------------------------------------------- data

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


def snapshot_day(info):
    return {
        "date": info.get("date"),
        "status": info.get("status"),
        "slots": info.get("slots") or [],
    }


def merged_slots(slots):
    """Sort slots and join neighbours of the same type."""
    result = []

    for slot in sorted(slots, key=lambda s: s["start"]):
        if result and result[-1]["type"] == slot["type"] \
                and result[-1]["end"] == slot["start"]:
            result[-1]["end"] = slot["end"]
        else:
            result.append(dict(slot))

    return result


def changed_days(old_schedule, new_schedule):
    """Return keys ("today"/"tomorrow") whose schedule really changed.

    Days are matched by date, so the midnight roll-over (yesterday's
    "tomorrow" becoming "today") is not reported as a change.
    """
    old_by_date = {}
    for day in (old_schedule or {}).values():
        if day.get("date"):
            old_by_date[day["date"][:10]] = day

    changed = []

    for key, day in new_schedule.items():
        date = (day.get("date") or "")[:10]
        old = old_by_date.get(date)

        if old is None:
            # A brand-new day is only news once it has real content.
            if day.get("slots") or day.get("status") == "EmergencyShutdowns":
                changed.append(key)
        elif (old.get("status"), merged_slots(old.get("slots") or [])) != \
                (day.get("status"), merged_slots(day.get("slots") or [])):
            changed.append(key)

    return changed


# ---------------------------------------------------------- formatting

def hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def duration(minutes):
    hours, mins = divmod(minutes, 60)
    if hours and mins:
        return f"{hours} год {mins} хв"
    if hours:
        return f"{hours} год"
    return f"{mins} хв"


def human_date(value):
    try:
        day = datetime.fromisoformat(value).date()
    except (TypeError, ValueError):
        return "дата невідома"

    return f"{WEEKDAYS[day.weekday()]}, {day.day} {MONTHS[day.month - 1]}"


def slot_line(slot):
    length = duration(slot["end"] - slot["start"])
    span = f"**{hhmm(slot['start'])} – {hhmm(slot['end'])}**"

    if slot["type"] == OFF:
        return f"🔴 {span} · без світла · {length}"
    if slot["type"] == ON:
        return f"🟢 {span} · світло є · {length}"
    return f"🟡 {span} · можливе відключення · {length}"


def timeline(slots):
    """Two rows of 12 squares, one per hour."""
    squares = []

    for hour in range(24):
        h_start, h_end = hour * 60, hour * 60 + 60
        off = sum(
            max(0, min(s["end"], h_end) - max(s["start"], h_start))
            for s in slots if s["type"] != ON
        )
        squares.append("🟥" if off >= 60 else "🟨" if off else "🟩")

    return (
        f"`00` {''.join(squares[:12])}\n"
        f"`12` {''.join(squares[12:])}"
    )


def now_line(today_slots, tomorrow, now):
    minute = now.hour * 60 + now.minute

    for slot in today_slots:
        if slot["start"] <= minute < slot["end"]:
            end = slot["end"]
            suffix = ""

            # Carry over into tomorrow if the same state continues.
            if end == 1440:
                nxt = merged_slots((tomorrow or {}).get("slots") or [])
                if nxt and nxt[0]["start"] == 0 and \
                        nxt[0]["type"] == slot["type"]:
                    end = nxt[0]["end"]
                    suffix = " завтра"
                else:
                    end = None

            if slot["type"] == ON:
                if end is None:
                    return "⚡ **Зараз світло є**"
                return (f"⚡ **Зараз світло є** — "
                        f"відключення о {hhmm(end)}{suffix}")

            if end is None:
                return "🕯️ **Зараз без світла**"
            return (f"🕯️ **Зараз без світла** — "
                    f"увімкнення о {hhmm(end)}{suffix}")

    return None


def day_embed(label, info, other=None, now=None, changed=False):
    status = info.get("status")
    slots = merged_slots(info.get("slots") or [])
    title = f"{label} · {human_date(info.get('date'))}"
    if changed:
        title += " · ✏️ змінено"

    lines = []

    if status == "EmergencyShutdowns":
        color = COLOR_EMERGENCY
        lines.append("🚨 **Аварійні відключення.** Плановий графік не діє.")

    elif status == "WaitingForSchedule" or not slots:
        color = COLOR_WAITING
        lines.append("⏳ Графік ще не опубліковано.")

    else:
        off_total = sum(s["end"] - s["start"] for s in slots if s["type"] != ON)
        color = COLOR_OUTAGES if off_total else COLOR_NO_OUTAGES

        if now is not None:
            current = now_line(slots, other, now)
            if current:
                lines += [current, ""]

        if off_total:
            lines += [slot_line(s) for s in slots]
            lines += ["", timeline(slots), ""]
            lines.append(
                f"⏱️ Без світла **{duration(off_total)}** · "
                f"зі світлом **{duration(1440 - off_total)}**"
            )
        else:
            lines.append("🎉 Відключень не заплановано.")

    return {"title": title, "description": "\n".join(lines), "color": color}


def build_message(schedule, heading, now, changed=()):
    today = schedule.get("today", {})
    tomorrow = schedule.get("tomorrow", {})

    embeds = [
        day_embed("Сьогодні", today, other=tomorrow, now=now,
                  changed="today" in changed),
        day_embed("Завтра", tomorrow, changed="tomorrow" in changed),
    ]

    embeds[-1]["footer"] = {"text": f"YASNO · Черга {QUEUE} · Дані оновлено"}
    updated = schedule.get("updatedOn")
    if updated:
        embeds[-1]["timestamp"] = updated

    return {
        "username": f"Світло · Черга {QUEUE}",
        "content": heading,
        "embeds": embeds,
        "allowed_mentions": {"parse": []},
    }


# ------------------------------------------------------------- discord

def send_discord(payload):
    webhook = os.environ["DISCORD_WEBHOOK_URL"]

    request = urllib.request.Request(
        webhook,
        data=json.dumps(payload).encode("utf-8"),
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


# ---------------------------------------------------------------- main

def main():
    # --preview  print the message instead of sending it
    # --force    send the current schedule now
    preview = "--preview" in sys.argv
    force = "--force" in sys.argv or preview

    schedule = get_schedule()
    state = load_state()

    now = datetime.now(KYIV)
    today = now.date().isoformat()

    current = {
        "today": snapshot_day(schedule.get("today", {})),
        "tomorrow": snapshot_day(schedule.get("tomorrow", {})),
    }

    changed = changed_days(state.get("schedule"), current)
    first_message = not state.get("initial_message_sent")
    daily_report_due = (
        now.time() >= DAILY_REPORT_AT
        and state.get("daily_report_date") != today
    )

    if not (changed or first_message or daily_report_due or force):
        print("Змін немає.")
        state["schedule"] = current
        save_state(state)
        return

    if daily_report_due:
        heading = "☀️ **Доброго ранку! Графік світла на сьогодні**"
    elif changed == ["tomorrow"]:
        heading = "🔔 **Оновлено графік на завтра**"
    elif changed == ["today"]:
        heading = "🔔 **Змінився графік на сьогодні**"
    elif changed:
        heading = "🔔 **Оновлено графік світла**"
    else:
        heading = "📋 **Поточний графік світла**"

    payload = build_message(schedule, heading, now, changed)

    if preview:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    send_discord(payload)
    print(f"Надіслано в Discord: {heading}")

    state["initial_message_sent"] = True
    if daily_report_due:
        state["daily_report_date"] = today
    state["schedule"] = current
    state["updated_on"] = schedule.get("updatedOn")
    save_state(state)


if __name__ == "__main__":
    main()
