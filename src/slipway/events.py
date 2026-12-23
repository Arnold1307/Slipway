"""Ereignisse im Umschlag sdlc-event/v1. Werkzeuge schreiben JSON-Zeilen; gesendet wird getrennt."""

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

NAMESPACE = uuid.UUID("6f1d0c1e-5c0b-5e0a-9d57-3a1f0a2b7c11")
TRACEPARENT = re.compile(r"00-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def build(event_type: str, payload: dict, key: str, occurred_at: str | None = None) -> dict:
    """Gleicher Schluessel ergibt gleiche event_id, damit Empfaenger Wiederholungen erkennen."""
    trace = TRACEPARENT.fullmatch(os.environ.get("TRACEPARENT", ""))
    return {
        "event_id": str(uuid.uuid5(NAMESPACE, f"{event_type}|{key}")),
        "event_type": event_type,
        "occurred_at": occurred_at or now(),
        "trace_id": trace.group(1) if trace else hashlib.sha256(key.encode()).hexdigest()[:32],
        "source": {"system": "slipway", "instance": os.environ.get("SDLC_INSTANCE", "local")},
        "payload": payload,
    }


def append(path: Path | None, *items: dict) -> None:
    """Haengt an und laesst Ereignisse aus, die schon in der Datei stehen."""
    if path is None:
        return
    known = {item["event_id"] for item in read(path)} if path.is_file() else set()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        for item in items:
            if item["event_id"] not in known:
                stream.write(json.dumps(item, ensure_ascii=False) + "\n")


def read(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]
