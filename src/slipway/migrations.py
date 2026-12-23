"""Findet Migrationen, nach denen ein Rollback auf die vorige Version bricht."""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

RULES = (
    ("DROP_TABLE", re.compile(r"\bDROP\s+TABLE\b", re.I), "löscht eine Tabelle"),
    ("DROP_COLUMN", re.compile(r"\bDROP\s+COLUMN\b", re.I), "löscht eine Spalte"),
    ("RENAME", re.compile(r"\bALTER\s+TABLE\b[^;]*\bRENAME\s+(?:COLUMN\s+)?(?!CONSTRAINT)\w+|\bRENAME\s+TO\b", re.I),
     "benennt um"),
    ("ADD_NOT_NULL", re.compile(r"\bADD\s+COLUMN\b(?:(?!\bDEFAULT\b|\bGENERATED\b)[^,;])*\bNOT\s+NULL\b"
                                r"(?!(?:(?!,)[^;])*\b(?:DEFAULT|GENERATED)\b)", re.I),
     "neue Pflichtspalte ohne DEFAULT, alte Version kann nicht mehr schreiben"),
    ("CHANGE_TYPE", re.compile(r"\bALTER\s+COLUMN\s+\S+\s+(?:SET\s+DATA\s+)?TYPE\b", re.I), "ändert einen Datentyp"),
)
CONTRACT = re.compile(r"--\s*contract:\s*(\S+)", re.I)
NOISE = re.compile(r"--[^\n]*|/\*.*?\*/|'(?:[^']|'')*'", re.S)


@dataclass(frozen=True)
class Finding:
    path: Path
    line: int
    rule: str
    message: str


def _blank(match: re.Match) -> str:
    return re.sub(r"[^\n]", " ", match[0])


def scan(text: str) -> list[tuple[int, str, str]]:
    """`-- contract: <version>` in der Datei erklärt den Bruch als geplant und gibt sie frei."""
    if CONTRACT.search(text):
        return []
    clean = NOISE.sub(_blank, text)
    created = {m[1].lower() for m in re.finditer(r"\bCREATE\s+(?:TEMP\w*\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w.\"]+)",
                                                clean, re.I)}
    found = []
    for statement in re.finditer(r"[^;]+", clean):
        target = re.search(r"\bTABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?([\w.\"]+)", statement[0], re.I)
        if target and target[1].lower() in created:
            continue  # in derselben Datei angelegt, die alte Version kennt sie nicht
        for rule, pattern, message in RULES:
            if hit := pattern.search(statement[0]):
                line = clean.count("\n", 0, statement.start() + hit.start()) + 1
                found.append((line, rule, message))
    return sorted(found)


def files(folder: Path, since: str | None) -> list[Path]:
    if since is None:
        return sorted(folder.rglob("*.sql"))
    result = subprocess.run(["git", "-C", str(folder), "diff", "--name-only", "--relative", "--diff-filter=AM",
                             since, "--", "."], capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise ValueError(f"git diff {since}: {result.stderr.strip()}")
    return [folder / name for name in result.stdout.splitlines() if name.endswith(".sql")]


def check(folder: Path, since: str | None = None) -> tuple[list[Finding], int]:
    if not folder.is_dir():
        raise ValueError(f"{folder} ist kein Ordner")
    paths = files(folder, since)
    return [Finding(path, *item) for path in paths
            for item in scan(path.read_text(encoding="utf-8-sig"))], len(paths)
