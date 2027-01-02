"""Deploy-Regeln. Was nicht belegt ist, gilt als nicht erfüllt."""

import json
import shutil
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from slipway import criteria, flags
from slipway.environment import Environment


@dataclass(frozen=True)
class Rule:
    id: str
    result: str  # pass | fail | unavailable
    detail: str


@dataclass(frozen=True)
class Evidence:
    """Alles, was die Regeln lesen. Fehlende Belege sind None, nicht leer."""

    events: list[dict]
    provenance: list | None = None
    gate3: dict | None = None
    budget: dict | None = None
    incident: str | None = None


def verify_attestation(environment: Environment, repository: str, workflow: str) -> list | None:
    """Prüft Herkunft und Signatur mit der GitHub-CLI. None heißt: konnte nicht geprüft werden."""
    if not shutil.which("gh"):
        return None
    result = subprocess.run(
        ["gh", "attestation", "verify", f"oci://{environment.reference}", "--repo", repository,
         "--signer-workflow", workflow, "--format", "json"], capture_output=True, text=True, timeout=120)
    return json.loads(result.stdout) if result.returncode == 0 and result.stdout.strip() else None


def _latest(evidence: Evidence, event_type: str, **wanted) -> dict | None:
    hits = [e for e in evidence.events if e["event_type"] == event_type
            and all(e["payload"].get(key) == value for key, value in wanted.items())]
    return max(hits, key=lambda e: e["occurred_at"], default=None)


def _provenance(env: Environment, evidence: Evidence) -> Rule:
    if evidence.provenance is None:
        return Rule("provenance", "unavailable", "keine geprüfte Herkunft (gh attestation verify)")
    wanted = env.digest.removeprefix("sha256:")
    for item in evidence.provenance:
        statement = (item.get("verificationResult") or {}).get("statement") or {}
        if any((s.get("digest") or {}).get("sha256") == wanted for s in statement.get("subject") or []):
            return Rule("provenance", "pass", "Herkunft für genau dieses Artefakt bestätigt")
    return Rule("provenance", "fail", "die Herkunft gehört zu einem anderen Artefakt")


def _tests(env: Environment, evidence: Evidence) -> Rule:
    missing, red = [], []
    for stage in env.tests:
        event = _latest(evidence, "test.completed", stage=stage, artifact_digest=env.digest)
        if event is None:
            missing.append(stage)
        elif event["payload"]["counts"]["failed"]:
            red.append(stage)
    if red:
        return Rule("tests", "fail", f"rot: {', '.join(red)}")
    if missing:
        return Rule("tests", "unavailable", f"kein Ergebnis für diese Prüfsumme: {', '.join(missing)}")
    return Rule("tests", "pass", f"{', '.join(env.tests)} grün")


def _criteria(env: Environment, evidence: Evidence, root: Path) -> Rule:
    """Grüne Stufen reichen nicht: Jedes verlangte Kriterium braucht einen grünen Test für dieses Artefakt."""
    spec = criteria.read(root / env.spec)
    events = [_latest(evidence, "test.completed", stage=stage, artifact_digest=env.digest) for stage in env.tests]
    red, missing = criteria.evaluate(spec, [event["payload"] for event in events if event])
    if red:
        return Rule("criteria", "fail", f"widerlegt: {', '.join(red)}")
    if missing:
        return Rule("criteria", "unavailable", f"ohne Beleg: {', '.join(missing)}")
    return Rule("criteria", "pass", f"belegt: {', '.join(spec.required)}")


def _security(env: Environment, evidence: Evidence) -> Rule:
    event = _latest(evidence, "security.gate_evaluated", artifact_digest=env.digest, environment=env.name)
    if event is None:
        return Rule("security", "unavailable", f"kein Sicherheits-Gate für {env.name}")
    payload = event["payload"]
    names = ", ".join([f"Richtlinie {payload['policy_version']}", *payload.get("exception_ids", [])])
    return Rule("security", "pass" if payload["result"] == "pass" else "fail", names)


def _promoted(env: Environment, evidence: Evidence) -> Rule:
    event = _latest(evidence, "release.deployed", environment="staging", image_digest=env.digest)
    return (Rule("promoted", "pass", f"lief in staging seit {event['occurred_at']}") if event
            else Rule("promoted", "fail", "dieses Artefakt lief nie in staging"))


def _gate3(env: Environment, evidence: Evidence) -> Rule:
    if evidence.gate3 is None:
        return Rule("gate3", "unavailable", "keine Antwort aus SpecLab zur Release-Freigabe")
    expected = env.gate3_ref or env.version
    if evidence.gate3.get("version") != expected:
        return Rule("gate3", "fail", f"Freigabe gilt für {evidence.gate3.get('version')}, nicht {expected}")
    if "status" in evidence.gate3:
        valid_gate = evidence.gate3.get("gate") == 3
        approved = valid_gate and evidence.gate3.get("status") == "approved"
        return Rule("gate3", "pass" if approved else "fail",
                    "Gate 3 in SpecLab freigegeben" if approved else "Gate 3 in SpecLab nicht freigegeben")
    approved = evidence.gate3.get("approved") is True and bool(evidence.gate3.get("approved_by"))
    return Rule("gate3", "pass" if approved else "fail",
                f"freigegeben von {evidence.gate3['approved_by']}" if approved else "nicht freigegeben")


def _budget(env: Environment, evidence: Evidence) -> Rule:
    if evidence.budget is None or evidence.budget.get("service") != env.service:
        return Rule("error_budget", "unavailable", f"kein Fehlerbudget für {env.service}")
    status = evidence.budget.get("status")
    if status == "exhausted" and evidence.incident:
        return Rule("error_budget", "pass", f"erschöpft, aber Fix für {evidence.incident}")
    result = "pass" if status in ("ok", "warn") else "fail" if status == "exhausted" else "unavailable"
    return Rule("error_budget", result, f"Status {status}")


def _flags(env: Environment, root: Path, today: date) -> Rule:
    found = flags.check(root / env.flags, today)
    errors = [text for level, text in found if level == "error"]
    return Rule("flags", "fail" if errors else "pass", "; ".join(errors or [t for _, t in found] or ["in Ordnung"]))


def check(env: Environment, evidence: Evidence, root: Path, today: date) -> list[Rule]:
    if env.name == "dev":
        rules = []
    else:
        rules = [_provenance(env, evidence), _tests(env, evidence), _security(env, evidence)]
        if env.spec:
            rules.insert(2, _criteria(env, evidence, root))
    if env.name == "production":
        rules += [_promoted(env, evidence), _gate3(env, evidence), _budget(env, evidence)]
    if env.flags:
        rules.append(_flags(env, root, today))
    return rules


def decide(env: Environment, rules: list[Rule], override: dict | None = None) -> dict:
    """Übersteuern geht nur mit Begründung und zweiter Person, und es bleibt sichtbar."""
    failed = [rule.id for rule in rules if rule.result != "pass"]
    if failed and override:
        if not override.get("reason", "").strip():
            raise ValueError("Übersteuern braucht eine Begründung")
        if not override.get("by") or not override.get("author") or override["by"].lower() == override["author"].lower():
            raise ValueError("Übersteuern braucht eine zweite Person")
    return {
        "release_id": env.release_id, "environment": env.name, "digest": env.digest,
        "rules": [vars(rule) for rule in rules], "failed_rules": failed,
        "decision": "allow" if not failed or override else "deny", "override": override if failed else None,
    }
