
import json
import urllib.request

URL = (
    "https://app.yasno.ua/api/blackout-service/public/"
    "shutdowns/regions/3/dsos/301/planned-outages"
)

request = urllib.request.Request(
    URL,
    headers={"User-Agent": "Mozilla/5.0"}
)

with urllib.request.urlopen(request, timeout=30) as response:
    data = json.loads(response.read())

queue = data.get("17.1")

if not queue:
    raise RuntimeError("Чергу 17.1 не знайдено")

for day in ("today", "tomorrow"):
    info = queue.get(day, {})

    print(f"\n--- {day.upper()} ---")
    print("Дата:", info.get("date"))
    print("Статус:", info.get("status"))
    print("Інтервали:", json.dumps(
        info.get("slots", []),
        ensure_ascii=False,
        indent=2
    ))

print("\nОстаннє оновлення:", queue.get("updatedOn"))
