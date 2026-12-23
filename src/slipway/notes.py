"""Release-Notiz aus Commits und ihren Trailern Spec-Ref und Task-Ref."""

import subprocess
from pathlib import Path


def commits(repo: Path, start: str, end: str) -> list[dict]:
    form = "%H%x1f%s%x1f%(trailers:key=Spec-Ref,valueonly,separator=%x2C)%x1f%(trailers:key=Task-Ref,valueonly,separator=%x2C)%x1e"
    result = subprocess.run(["git", "-C", str(repo), "log", "--no-merges", f"--format={form}", f"{start}..{end}"],
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise ValueError(f"git log {start}..{end}: {result.stderr.strip()}")
    found = []
    for block in filter(str.strip, result.stdout.split("\x1e")):
        sha, subject, specs, tasks = block.strip("\n").split("\x1f")
        found.append({"sha": sha, "subject": subject, "specs": [s.strip() for s in specs.split(",") if s.strip()],
                      "tasks": [t.strip() for t in tasks.split(",") if t.strip()]})
    return found


def collect(items: list[dict], key: str) -> list[str]:
    return sorted({value for item in items for value in item[key]})


def markdown(title: str, items: list[dict]) -> str:
    lines = [f"# {title}", ""]
    groups: dict[str, list[dict]] = {}
    for item in items:
        groups.setdefault(", ".join(item["specs"]) or "Ohne Anforderung", []).append(item)
    for name in sorted(groups, key=lambda n: (n == "Ohne Anforderung", n)):
        lines += [f"## {name}", ""]
        for item in groups[name]:
            tasks = f" ({', '.join(item['tasks'])})" if item["tasks"] else ""
            lines.append(f"- {item['subject']}{tasks} `{item['sha'][:8]}`")
        lines.append("")
    return "\n".join(lines) if items else f"# {title}\n\nKeine Änderungen.\n"
