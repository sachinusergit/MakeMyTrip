import json
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / 'logs' / 'last_dates.json'


def next_trip_dates(min_offset=1, max_offset=80, min_nights=4, max_nights=10):
    today = date.today()
    last = None
    try:
        data = json.loads(STATE.read_text(encoding='utf-8'))
        last = (date.fromisoformat(data['departure']), date.fromisoformat(data['return']))
    except Exception:
        pass
    dep = ret = None
    for _ in range(25):
        dep = today + timedelta(days=random.randint(min_offset, max_offset))
        ret = dep + timedelta(days=random.randint(min_nights, max_nights))
        if last != (dep, ret):
            break
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({'departure': dep.isoformat(), 'return': ret.isoformat()}), encoding='utf-8')
    return dep, ret
