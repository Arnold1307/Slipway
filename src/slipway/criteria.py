"""Akzeptanzkriterien der Spec gegen die Belege aus test.completed halten."""

import re
from dataclasses import dataclass
from pathlib import Path

HEADING = re.compile(r"^#{2,6}\s+.*?\b(AK-\d+)\b")
CRITICAL = re.compile(r"\bKritisch\b[\s*:]*(?:ja|true)\b", re.IGNORECASE)
REF = re.compile(r"^ref:[ \t]*(.*?)[ \t]*$", re.MULTILINE)
# Der Teil vor `#` ist die Kennung der Spec, so wie in `SPEC-21#AK-1`.
MENTION = re.compile(r"(?:([A-Za-z0-9][A-Za-z0-9._-]*)#)?(?<![A-Za-z0-9])AK[-_ ]?(\d+)(?!\d)", re.IGNORECASE)


@dataclass(frozen=True)
class Spec:
    ref: str | None
    required: list[str]  # kritische Kriterien; nennt die Spec keines, dann alle


def read(path: Path) -> Spec:
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    found: dict[str, bool] = {}
    last = None
    for line in lines:
        if match := HEADING.match(line):
            last = match[1]
            found.setdefault(last, False)
        elif last and CRITICAL.search(line):
            found[last] = True
    if not found:
        raise ValueError(f"{path} enthält keine Überschrift mit AK-<Nummer>")
    return Spec(_ref(lines), [name for name, critical in found.items() if critical] or list(found))


def _ref(lines: list[str]) -> str | None:
    """`ref` aus dem Frontmatter von factory-spec/v1."""
    if lines[0] != "---" or "---" not in lines[1:]:
        return None
    match = REF.search("\n".join(lines[1:lines.index("---", 1)]))
    value = match[1] if match else ""
    if len(value) > 1 and value[0] == value[-1] == "'":
        value = value[1:-1].replace("''", "'")
    return value or None


def _belongs(item: dict, ref: str | None) -> bool:
    """Ein Test zu SPEC-9#AK-1 belegt nichts für das AK-1 einer anderen Spec."""
    specs = [spec for spec, number in MENTION.findall(item.get("test", ""))
             if f"AK-{int(number)}" == item["criterion_id"]]
    return not ref or not specs or "" in specs or ref in specs


def evaluate(spec: Spec, payloads: list[dict]) -> tuple[list[str], list[str]]:
    """Widerlegte und unbelegte Kriterien über alle Stufen. Nur `passed` belegt etwas."""
    states: dict[str, set[str]] = {}
    for payload in payloads:
        for item in payload.get("criteria_evidence") or []:
            if _belongs(item, spec.ref):
                states.setdefault(item["criterion_id"], set()).add(item["status"])
    red = [name for name in spec.required if "failed" in states.get(name, ())]
    missing = [name for name in spec.required if name not in red and "passed" not in states.get(name, ())]
    return red, missing
