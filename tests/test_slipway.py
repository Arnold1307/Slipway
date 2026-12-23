import json
import subprocess
from datetime import date, timedelta

import pytest

from slipway import deploy, environment, events, flags, migrations, notes, policy
from slipway.cli import main

TODAY = date(2026, 12, 22)
NEW, OLD = "sha256:" + "a" * 64, "sha256:" + "b" * 64
YAML = """service: shop
version: {version}   # Kommentar bleibt
image: ghcr.io/x/shop
artifact_digest: {digest}
"""


@pytest.fixture
def env(tmp_path):
    def make(name="production", version="3.3.0", digest=NEW, extra=""):
        path = tmp_path / "environments" / name / "shop.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(YAML.format(version=version, digest=digest) + extra, encoding="utf-8")
        return environment.load(path)
    return make


def event(event_type, at="2026-12-20T10:00:00Z", **payload):
    return events.build(event_type, payload, key=f"{at}{payload}", occurred_at=at)


def deployed(name, version, digest, commit="1" * 40, at="2026-12-19T10:00:00Z"):
    return event("release.deployed", at, release_id=f"shop@{version}", environment=name, image_digest=digest,
                 commit_range={"from": commit, "to": commit}, merged_tasks=[])


def green(digest=NEW, failed=0):
    return [event("test.completed", stage=s, artifact_digest=digest, counts={"failed": failed})
            for s in ("unit", "service", "contract", "e2e")]


def security(result="pass", name="production"):
    return event("security.gate_evaluated", artifact_digest=NEW, environment=name, result=result,
                 policy_version="1.0.0", exception_ids=[])


PROVENANCE = [{"verificationResult": {"statement": {"subject": [{"digest": {"sha256": "a" * 64}}]}}}]
GATE3 = {"version": "3.3.0", "approved": True, "approved_by": "rita"}
BUDGET = {"service": "shop", "status": "ok"}


def evidence(**changes):
    values = {"events": [*green(), security(), deployed("staging", "3.3.0", NEW)], "provenance": PROVENANCE,
              "gate3": GATE3, "budget": BUDGET}
    return policy.Evidence(**{**values, **changes})


def results(environment_, given):
    return {r.id: r.result for r in policy.check(environment_, given, environment_.path.parent, TODAY)}


def test_complete_evidence_allows_production(env):
    target = env()
    rules = policy.check(target, evidence(), target.path.parent, TODAY)
    assert {r.result for r in rules} == {"pass"}
    assert policy.decide(target, rules)["decision"] == "allow"


@pytest.mark.parametrize("changes, rule, result", [
    ({"gate3": {**GATE3, "approved": False}}, "gate3", "fail"),
    ({"gate3": {**GATE3, "version": "3.2.0"}}, "gate3", "fail"),
    ({"gate3": {**GATE3, "approved_by": ""}}, "gate3", "fail"),
    ({"gate3": None}, "gate3", "unavailable"),
    ({"provenance": None}, "provenance", "unavailable"),
    ({"provenance": []}, "provenance", "fail"),
    ({"budget": {"service": "shop", "status": "exhausted"}}, "error_budget", "fail"),
    ({"budget": {"service": "andere", "status": "ok"}}, "error_budget", "unavailable"),
    ({"events": [*green(failed=1), security(), deployed("staging", "3.3.0", NEW)]}, "tests", "fail"),
    ({"events": [*green(OLD), security(), deployed("staging", "3.3.0", NEW)]}, "tests", "unavailable"),
    ({"events": [*green(), security("fail"), deployed("staging", "3.3.0", NEW)]}, "security", "fail"),
    ({"events": [*green(), security(name="staging"), deployed("staging", "3.3.0", NEW)]}, "security", "unavailable"),
    ({"events": [*green(), security()]}, "promoted", "fail")])
def test_every_missing_proof_blocks(env, changes, rule, result):
    target = env()
    rules = policy.check(target, evidence(**changes), target.path.parent, TODAY)
    assert [(r.id, r.result) for r in rules if r.result != "pass"] == [(rule, result)]
    assert policy.decide(target, rules)["decision"] == "deny"


def test_ak6_fix_for_an_incident_passes_an_exhausted_budget(env):
    given = evidence(budget={"service": "shop", "status": "exhausted"}, incident="INC-2026-1")
    assert results(env(), given)["error_budget"] == "pass"


def test_the_newest_result_counts(env):
    late = event("security.gate_evaluated", "2026-12-21T10:00:00Z", artifact_digest=NEW, environment="production",
                 result="fail", policy_version="1.0.0")
    assert results(env(), evidence(events=[late, *evidence().events]))["security"] == "fail"


def test_dev_needs_no_proof_and_staging_needs_less_than_production(env):
    empty = policy.Evidence([])
    assert results(env("dev"), empty) == {}
    assert set(results(env("staging"), empty)) == {"provenance", "tests", "security"}


@pytest.mark.parametrize("override", [
    {"reason": " ", "by": "b", "author": "a"}, {"reason": "x", "by": "A", "author": "a"},
    {"reason": "x", "by": None, "author": "a"}, {"reason": "x", "by": "b", "author": None}])
def test_override_needs_reason_and_second_person(env, override):
    rules = [policy.Rule("gate3", "fail", "")]
    with pytest.raises(ValueError):
        policy.decide(env(), rules, override)
    allowed = policy.decide(env(), rules, {"reason": "Notfall", "by": "b", "author": "a"})
    assert allowed["decision"] == "allow" and allowed["override"]["by"] == "b"


@pytest.mark.parametrize("extra, message", [
    ("config: {DB_PASSWORD: geheim}\n", "Geheimnis"), ("farbe: rot\n", "farbe")])
def test_environment_files_are_strict(env, extra, message):
    with pytest.raises(ValueError, match=message):
        env(extra=extra)
    env(extra="config: {DB_PASSWORD_FILE: /run/secrets/db}\n")


def test_promote_copies_the_digest_and_keeps_comments(env):
    source, target = env("staging"), env("production", "3.2.0", OLD)
    result = environment.promote(source.path, target.path)
    assert (result.version, result.digest) == ("3.3.0", NEW)
    assert "3.3.0   # Kommentar bleibt" in target.path.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="nur aus staging"):
        environment.promote(env("dev").path, target.path)


BUILD = event("build.completed", artifact_digest=NEW, commit="2" * 40)
ALLOW = {"decision": "allow", "failed_rules": [], "override": None}


def test_ak1_denied_release_is_never_started(env):
    decision = {"decision": "deny", "failed_rules": ["gate3"], "override": None}
    success, emitted, _ = deploy.run(env(), [BUILD], decision, lambda *_: pytest.fail("ausgerollt"), lambda: True)
    assert not success
    assert emitted[0]["event_type"] == "release.blocked"
    assert emitted[0]["payload"]["failed_rules"] == ["gate3"]


def test_ak3_success_emits_exactly_one_event_with_the_commit_range(env):
    log = [deployed("production", "3.2.0", OLD), BUILD]
    success, emitted, _ = deploy.run(env(), log, ALLOW, lambda *_: True, lambda: True, tasks=["T-1"])
    assert success and [e["event_type"] for e in emitted] == ["release.deployed"]
    assert emitted[0]["payload"]["commit_range"] == {"from": "1" * 40, "to": "2" * 40}


def test_ak4_unhealthy_release_goes_back_to_the_previous_version(env):
    target, started, health = env(), [], iter([False, True])
    log = [deployed("production", "3.2.0", OLD), BUILD]
    success, emitted, _ = deploy.run(target, log, ALLOW, lambda _, ref: started.append(ref) or True,
                                     lambda: next(health))
    assert not success
    assert started == [f"ghcr.io/x/shop@{NEW}", f"ghcr.io/x/shop@{OLD}"]
    assert [e["event_type"] for e in emitted] == ["release.rolled_back"]
    assert environment.load(target.path).digest == OLD


def test_failed_rollback_and_missing_previous_version_are_loud(env):
    log = [deployed("production", "3.2.0", OLD), BUILD]
    assert "NICHT gesund" in deploy.run(env(), log, ALLOW, lambda *_: True, lambda: False)[2]
    success, emitted, message = deploy.run(env(), [BUILD], ALLOW, lambda *_: False, lambda: True)
    assert not success and emitted == [] and "keine vorige Version" in message


@pytest.mark.parametrize("days, level", [(1, []), (-1, ["warning"]), (-31, ["error"])])
def test_flags_expire(tmp_path, days, level):
    path = tmp_path / "f.json"
    flag = {"state": "ENABLED", "defaultVariant": "on",
            "metadata": {"owner": "po", "expires_on": str(TODAY + timedelta(days=days))}}
    path.write_text(json.dumps({"flags": {"storno": flag}}), encoding="utf-8")
    assert [kind for kind, _ in flags.check(path, TODAY)] == level
    assert flags.active(path) == ["storno"]


@pytest.mark.parametrize("sql, rules", [
    ("ALTER TABLE a DROP COLUMN b;", ["DROP_COLUMN"]),
    ("-- DROP TABLE a\nSELECT 'DROP TABLE a';", []),
    ("-- contract: 3.4.0\nDROP TABLE a;", []),
    ("CREATE TABLE a (id int);\nALTER TABLE a DROP COLUMN b;", []),
    ("ALTER TABLE a ADD COLUMN b int NOT NULL;", ["ADD_NOT_NULL"]),
    ("ALTER TABLE a ADD COLUMN b int NOT NULL DEFAULT 0;", []),
    ("ALTER TABLE a ADD COLUMN b int DEFAULT 0 NOT NULL;", []),
    ("ALTER TABLE a RENAME COLUMN b TO c;", ["RENAME"]),
    ("ALTER TABLE a RENAME TO b;", ["RENAME"]),
    ("ALTER TABLE a RENAME CONSTRAINT b TO c;", []),
    ("ALTER TABLE a ALTER COLUMN b TYPE text;", ["CHANGE_TYPE"])])
def test_migrations_that_break_a_rollback(sql, rules):
    assert [rule for _, rule, _ in migrations.scan(sql)] == rules


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=T", "-c", "user.email=t@example.org", *args], check=True)


def test_migrations_since_and_notes_from_trailers(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / "db").mkdir()
    (tmp_path / "db/V1.sql").write_text("DROP TABLE alt;", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "eins")
    git(tmp_path, "tag", "v1")
    (tmp_path / "db/V2.sql").write_text("\nDROP TABLE neu;", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "Storno\n\nSpec-Ref: shop/storno@3\nTask-Ref: PROJ-7")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "Aufräumen")
    found, count = migrations.check(tmp_path / "db", "v1")
    assert (count, [(f.path.name, f.line) for f in found]) == (1, [("V2.sql", 2)])
    items = notes.commits(tmp_path, "v1", "HEAD")
    text = notes.markdown("3.3.0", items)
    assert "## shop/storno@3" in text and "Storno (PROJ-7)" in text and "## Ohne Anforderung" in text
    assert notes.collect(items, "tasks") == ["PROJ-7"]


def test_cli_blocks_without_evidence(env, tmp_path, capsys):
    target = env("staging")
    assert main(["check", str(target.path), "--events", str(tmp_path / "leer.jsonl")]) == 1
    assert "BLOCKIERT" in capsys.readouterr().out
    assert main(["check", str(env("dev").path), "--events", str(tmp_path / "leer.jsonl")]) == 0
    assert main(["check", str(tmp_path / "fehlt.yaml"), "--events", "x"]) == 2
