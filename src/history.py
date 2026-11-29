"""Upload history (committed back to the repo by the workflow) -> 48h spacing + no repeated topics."""
import json
from datetime import datetime, timezone

from config import DATA_DIR, MIN_HOURS_BETWEEN_UPLOADS

HISTORY_FILE = DATA_DIR / "history.json"


def load():
    if HISTORY_FILE.exists():
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    return []


def save(items):
    HISTORY_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def hours_since_last_upload():
    items = load()
    if not items:
        return None
    last = datetime.fromisoformat(items[-1]["uploaded_at"])
    return (datetime.now(timezone.utc) - last).total_seconds() / 3600


def is_due():
    h = hours_since_last_upload()
    return h is None or h >= MIN_HOURS_BETWEEN_UPLOADS


def add(entry):
    items = load()
    entry["uploaded_at"] = datetime.now(timezone.utc).isoformat()
    items.append(entry)
    save(items)


def used_titles():
    return [i.get("title", "") for i in load()]
