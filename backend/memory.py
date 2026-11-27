"""Long-term memory: plain JSON files in memory/, one per kind of thing."""
import json
from datetime import date
from pathlib import Path
from uuid import uuid4

DIR = Path("memory")


def read(name, default):
    path = DIR / f"{name}.json"
    if not path.exists():
        return default
    return json.loads(path.read_text())


def write(name, data):
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / f"{name}.json").write_text(json.dumps(data, indent=2))


def append(name, item):
    item.setdefault("id", uuid4().hex[:8])
    item.setdefault("date", date.today().isoformat())
    write(name, read(name, []) + [item])
    return item


def update(name, id, fields):
    items = read(name, [])
    for item in items:
        if item["id"] == id:
            item.update(fields)
    write(name, items)


def delete(name, id):
    write(name, [item for item in read(name, []) if item["id"] != id])


def everything():
    return {
        "profile": read("profile", {}),
        "attempts": read("attempts", []),
        "notes": read("notes", []),
    }
