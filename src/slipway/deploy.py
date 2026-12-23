"""Ausrollen mit Docker Compose, Gesundheit prüfen, bei Fehlern zurück auf die vorige Version."""

import os
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable

from slipway import environment, events
from slipway.environment import Environment

Up = Callable[[Environment, str], bool]


def compose_up(env: Environment, reference: str) -> bool:
    """Das Compose-File nutzt ${SLIPWAY_IMAGE}. Ein entfernter Server geht über docker_host (ssh://…)."""
    settings = {**os.environ, "SLIPWAY_IMAGE": reference}
    if host := env.target.get("docker_host"):
        settings["DOCKER_HOST"] = host
    file = env.path.parent / env.target["compose_file"]
    command = ["docker", "compose", "-p", f"{env.service}-{env.name}", "-f", str(file), "up", "-d", "--wait"]
    return subprocess.run(command, env=settings).returncode == 0


def healthy(url: str, window: float, interval: float = 2, sleep: Callable[[float], None] = time.sleep) -> bool:
    deadline = time.monotonic() + window
    while True:
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, OSError):
            pass
        if time.monotonic() >= deadline:
            return False
        sleep(interval)


def previous(log: list[dict], env: Environment) -> dict | None:
    """Letzter Stand, der in dieser Umgebung wirklich lief."""
    hits = [e for e in log if e["event_type"] == "release.deployed" and e["payload"]["environment"] == env.name
            and e["payload"]["release_id"].startswith(f"{env.service}@")]
    return max(hits, key=lambda e: e["occurred_at"], default=None)


def _commit(log: list[dict], digest: str) -> str | None:
    return next((e["payload"]["commit"] for e in reversed(log) if e["event_type"] == "build.completed"
                 and e["payload"]["artifact_digest"] == digest), None)


def run(env: Environment, log: list[dict], decision: dict, up: Up, probe: Callable[[], bool],
        tasks: list[str] = (), specs: list[str] = (), flags: list[str] = ()) -> tuple[bool, list[dict], str]:
    """Gibt Erfolg, Ereignisse und eine Meldung zurück."""
    if decision["decision"] != "allow":
        return False, [events.build("release.blocked", {
            "release_id": env.release_id, "environment": env.name, "failed_rules": decision["failed_rules"],
            "override_requested": False}, key=str(uuid.uuid4()))], "blockiert, nichts ausgerollt"
    commit = _commit(log, env.digest)
    if commit is None:
        raise ValueError(f"Kein build.completed für {env.digest[:19]}…, der Commit ist unbekannt")
    before, deployment = previous(log, env), str(uuid.uuid4())

    if up(env, env.reference) and probe():
        payload = {
            "release_id": env.release_id, "service": env.service, "environment": env.name,
            "commit_range": {"from": before["payload"]["commit_range"]["to"] if before else commit, "to": commit},
            "image_digest": env.digest, "merged_tasks": list(tasks), "deployment_id": deployment,
            "policy": "override" if decision["override"] else "allow",
        }
        payload |= {key: list(value) for key, value in (("spec_refs", specs), ("flags_active", flags)) if value}
        return True, [events.build("release.deployed", payload, key=deployment)], f"{env.release_id} läuft"

    if before is None or before["payload"]["image_digest"] == env.digest:
        return False, [], "ROLLOUT FEHLGESCHLAGEN, es gibt keine vorige Version"
    version, digest = before["payload"]["release_id"].split("@")[1], before["payload"]["image_digest"]
    restored = up(env, f"{env.image}@{digest}") and probe()
    environment.update(env.path, version, digest)
    event = events.build("release.rolled_back", {
        "release_id": env.release_id, "service": env.service, "environment": env.name,
        "from_version": f"v{env.version}", "to_version": f"v{version}", "trigger": "health",
        "reason": "Dienst wurde im Prüffenster nicht gesund", "from_digest": env.digest, "to_digest": digest,
        "deployment_id": deployment}, key=deployment)
    if not restored:
        return False, [event], f"ROLLBACK auf {version} ausgeführt, der Dienst ist trotzdem NICHT gesund"
    return False, [event], f"zurück auf {version}, Umgebungsdatei angepasst (bitte committen)"
