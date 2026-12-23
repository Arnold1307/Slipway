"""Feature-Flags im flagd-Format. Jede Flag hat Besitzer und Ablaufdatum."""

import json
from datetime import date, timedelta
from pathlib import Path

GRACE = timedelta(days=30)


def check(path: Path, today: date) -> list[tuple[str, str]]:
    found = []
    for name, flag in json.loads(path.read_text(encoding="utf-8")).get("flags", {}).items():
        meta = flag.get("metadata") or {}
        if not meta.get("owner") or not meta.get("expires_on"):
            found.append(("error", f"Flag {name}: owner oder expires_on fehlt"))
            continue
        expires = date.fromisoformat(meta["expires_on"])
        if expires + GRACE < today:
            found.append(("error", f"Flag {name}: seit {expires} abgelaufen, Besitzer {meta['owner']}"))
        elif expires < today:
            found.append(("warning", f"Flag {name}: abgelaufen am {expires}"))
    return found


def active(path: Path) -> list[str]:
    flags = json.loads(path.read_text(encoding="utf-8")).get("flags", {})
    return sorted(n for n, f in flags.items() if f.get("state") == "ENABLED" and f.get("defaultVariant") != "off")
