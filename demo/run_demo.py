"""Vorführung: ohne Belege blockiert, mit Belegen erlaubt, riskante Migration gefunden."""

import json
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from slipway import events  # noqa: E402
from slipway.cli import main  # noqa: E402

DEMO, DIGEST = ROOT / "out/demo", "sha256:" + "ab" * 32
TEMPLATE = """service: shop-backend
version: {version}
image: ghcr.io/example/shop-backend
artifact_digest: {digest}
"""


def run(expected: int, *args) -> None:
    print("\n$ slipway", *args, flush=True)
    code = main([str(arg) for arg in args])
    if code != expected:
        sys.exit(f"Erwartet war Exit-Code {expected}, erhalten {code}")


def write(path: str, content) -> Path:
    target = DEMO / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    return target


shutil.rmtree(DEMO, ignore_errors=True)
staging = write("environments/staging/shop-backend.yaml", TEMPLATE.format(version="3.3.0", digest=DIGEST))
production = write("environments/production/shop-backend.yaml",
                   TEMPLATE.format(version="3.2.0", digest="sha256:" + "cd" * 32))
log = DEMO / "events.jsonl"

run(0, "promote", staging, production)
run(1, "check", production, "--events", log)

for stage in ("unit", "service", "contract", "e2e"):
    events.append(log, events.build("test.completed", {
        "stage": stage, "artifact_digest": DIGEST, "counts": {"passed": 9, "failed": 0, "skipped": 0}}, key=stage))
events.append(
    log,
    events.build("security.gate_evaluated", {"artifact_digest": DIGEST, "environment": "production",
                                             "result": "pass", "policy_version": "1.0.0"}, key="gate"),
    events.build("release.deployed", {"release_id": "shop-backend@3.3.0", "environment": "staging",
                                      "image_digest": DIGEST}, key="staging"))
provenance = write("provenance.json", [{"verificationResult": {"statement": {
    "subject": [{"digest": {"sha256": "ab" * 32}}]}}}])
production.write_text(production.read_text(encoding="utf-8") + "gate3_ref: SHOP-DEMO-123\n", encoding="utf-8")
budget = write("budget.json", {"service": "shop-backend", "status": "ok"})
print("\nDemo: SpecLab antwortet mit einer lokalen Gate-3-Freigabe (API gemockt).")
with patch("slipway.cli._gate3_from_api", return_value={
    "version": "SHOP-DEMO-123", "gate": 3, "status": "approved"
}):
    run(0, "check", production, "--events", log, "--provenance", provenance,
        "--gate3-api", "https://speclab.example/api", "--budget", budget)

write("db/V7__storno.sql", "ALTER TABLE orders ADD COLUMN cancelled_at timestamptz;\n"
                           "ALTER TABLE orders DROP COLUMN state;\n")
run(1, "migrations", DEMO / "db")
print("\nDemo in Ordnung")
