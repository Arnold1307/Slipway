import json
import subprocess
from datetime import date, timedelta

import pytest

from slipway import deploy, environment, events, flags, migrations, notes, policy
from slipway.cli import _NoRedirect, _gate3_from_api, main

TODAY = date(2026, 12, 22)
NEW, OLD = "sha256:" + "a" * 64, "sha256:" + "b" * 64
YAML = """service: shop
version: {version}   # Kommentar bleibt
image: ghcr.io/x/shop
artifact_digest: {digest}
"""


@pytest.fixture
def env(tmp_path):
    def make(name="production", version="3.3.0", digest=NEW, extra="", gate3_ref=None):
        path = tmp_path / "environments" / name / "shop.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        contents = YAML.format(version=version, digest=digest)
        if gate3_ref:
            contents += f"gate3_ref: {gate3_ref}\n"
        path.write_text(contents + extra, encoding="utf-8")
        return environment.load(path)
    return make


def event(event_type, at="2026-12-20T10:00:00Z", **payload):
    return events.build(event_type, payload, key=f"{at}{payload}", occurred_at=at)


class FixedOpener:
    def __init__(self, response):
        self.response = response

    def open(self, _request, timeout):
        assert timeout == 10
        return self.response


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


SPEC = """---
format: factory-spec/v1
ref: 'SPEC-7'
---
### AK-1
- **Kritisch** ja
### AK-2
### AK-3
- **Kritisch** ja
"""


def proof(*items, stage="unit", at="2026-12-20T10:00:00Z", digest=NEW):
    return event("test.completed", at, stage=stage, artifact_digest=digest, counts={"failed": 0},
                 criteria_evidence=[{"criterion_id": c, "test": t, "status": s} for c, t, s in items])


AK1, AK3 = ("AK-1", "SPEC-7#AK-1 a", "passed"), ("AK-3", "[AK-3] b", "passed")


@pytest.mark.parametrize("items, result, detail", [
    ([proof(AK1), proof(AK3, stage="e2e")], "pass", "belegt: AK-1, AK-3"),
    ([proof(AK1)], "unavailable", "ohne Beleg: AK-3"),
    ([], "unavailable", "ohne Beleg: AK-1, AK-3"),
    ([proof(AK1, AK3, digest=OLD)], "unavailable", "ohne Beleg: AK-1, AK-3"),
    ([proof(AK1, ("AK-3", "x", "flaky"))], "unavailable", "ohne Beleg: AK-3"),
    ([proof(AK1, ("AK-3", "x", "skipped"))], "unavailable", "ohne Beleg: AK-3"),
    ([proof(AK1, ("AK-3", "SPEC-9#AK-3", "passed"))], "unavailable", "ohne Beleg: AK-3"),
    ([proof(AK1, AK3), proof(("AK-3", "x", "failed"), stage="e2e")], "fail", "widerlegt: AK-3"),
    ([proof(AK1, AK3), proof(AK1, at="2026-12-21T10:00:00Z")], "unavailable", "ohne Beleg: AK-3")])
def test_every_critical_criterion_needs_a_green_test(env, items, result, detail):
    target = env(extra="spec: spec.md\n")
    (target.path.parent / "spec.md").write_text(SPEC, encoding="utf-8")
    # Die übrigen Stufen sind grün, sagen aber nichts über Kriterien.
    given = evidence(events=[event("test.completed", "2026-12-01T10:00:00Z", stage=s, artifact_digest=NEW,
                                   counts={"failed": 0}) for s in ("unit", "service", "contract", "e2e")]
                     + [security(), deployed("staging", "3.3.0", NEW), *items])
    rules = policy.check(target, given, target.path.parent, TODAY)
    assert [(r.result, r.detail) for r in rules if r.id == "criteria"] == [(result, detail)]
    assert policy.decide(target, rules)["decision"] == ("allow" if result == "pass" else "deny")


def test_a_spec_without_critical_criteria_requires_all(env):
    target = env("staging", extra="spec: spec.md\n")
    (target.path.parent / "spec.md").write_text("### AK-1\n### AK-2\n", encoding="utf-8")
    rules = policy.check(target, evidence(events=[proof(AK1)]), target.path.parent, TODAY)
    assert [r.detail for r in rules if r.id == "criteria"] == ["ohne Beleg: AK-2"]


def test_a_missing_or_empty_spec_is_an_error(env):
    target = env(extra="spec: fehlt.md\n")
    with pytest.raises(OSError):
        policy.check(target, evidence(), target.path.parent, TODAY)
    (target.path.parent / "fehlt.md").write_text("nichts", encoding="utf-8")
    with pytest.raises(ValueError, match="AK-"):
        policy.check(target, evidence(), target.path.parent, TODAY)
    with pytest.raises(ValueError, match="spec muss"):
        env(extra="spec: ''\n")


def test_gate3_matches_the_spec_lab_reference_not_the_semver(env):
    target = env(gate3_ref="SHOP-123")
    given = evidence(gate3={"version": "SHOP-123", "gate": 3, "status": "approved"})
    assert results(target, given)["gate3"] == "pass"
    given = evidence(gate3={"version": "SHOP-123", "gate": 2, "status": "approved"})
    assert results(target, given)["gate3"] == "fail"


def test_gate3_api_uses_https_encoded_reference_and_bearer_secret(monkeypatch, env):
    target = env(gate3_ref="SHOP/123")
    seen = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self):
            return b'{"version":"SHOP/123","gate":3,"status":"approved"}'

    class Opener:
        def open(self, request, timeout):
            seen["url"] = request.full_url
            seen["authorization"] = request.get_header("Authorization")
            seen["timeout"] = timeout
            return Response()

    def fake_build_opener(handler):
        assert isinstance(handler, _NoRedirect)
        assert handler.redirect_request(None, None, 302, "Found", {}, "https://elsewhere.example/") is None
        return Opener()

    monkeypatch.setenv("SPECLAB_TOKEN", "test-token")
    monkeypatch.setattr("slipway.cli.build_opener", fake_build_opener)
    assert _gate3_from_api(target, "https://speclab.example/api")["status"] == "approved"
    assert seen == {
        "url": "https://speclab.example/api/releases/SHOP%2F123/gates/3",
        "authorization": "Bearer test-token",
        "timeout": 10,
    }


@pytest.mark.parametrize("base_url, token, reference", [
    ("http://speclab.example/api", "secret", "SHOP-123"),
    ("https://user:pass@speclab.example/api", "secret", "SHOP-123"),
    ("https://speclab.example/api", "", "SHOP-123"),
    ("https://speclab.example/api", "secret", None),
])
def test_gate3_api_fails_closed_without_secure_complete_configuration(monkeypatch, env, base_url, token, reference):
    target = env(gate3_ref=reference)
    monkeypatch.setenv("SPECLAB_TOKEN", token)
    with pytest.raises(ValueError):
        _gate3_from_api(target, base_url)


def test_gate3_api_rejects_a_response_for_another_reference(monkeypatch, env):
    target = env(gate3_ref="SHOP-123")

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self):
            return b'{"version":"SHOP-OTHER","gate":3,"status":"approved"}'

    monkeypatch.setenv("SPECLAB_TOKEN", "test-token")
    monkeypatch.setattr("slipway.cli.build_opener", lambda *_args, **_kwargs: FixedOpener(Response()))
    with pytest.raises(ValueError, match="keinen passenden Gate-3-Status"):
        _gate3_from_api(target, "https://speclab.example/api")


def test_cli_uses_live_gate3_but_still_blocks_without_other_proofs(monkeypatch, env, tmp_path, capsys):
    target = env(gate3_ref="SHOP-123")

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self):
            return b'{"version":"SHOP-123","gate":3,"status":"approved"}'

    monkeypatch.setenv("SPECLAB_TOKEN", "test-token")
    monkeypatch.setattr("slipway.cli.build_opener", lambda *_args, **_kwargs: FixedOpener(Response()))
    result = main([
        "check", str(target.path), "--events", str(tmp_path / "events.jsonl"),
        "--gate3-api", "https://speclab.example/api",
    ])
    assert result == 1
    assert "pass        gate3" in capsys.readouterr().out


def test_production_cli_requires_a_gate3_api(monkeypatch, env, tmp_path, capsys):
    monkeypatch.delenv("SPECLAB_RELEASE_API", raising=False)
    target = env(gate3_ref="SHOP-123")
    result = main(["check", str(target.path), "--events", str(tmp_path / "events.jsonl")])
    assert result == 1
    output = capsys.readouterr().out
    assert "unavailable gate3" in output
    assert "BLOCKIERT" in output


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
    target = env()
    log = [deployed("production", "3.2.0", OLD), BUILD]
    success, emitted, message = deploy.run(target, log, ALLOW, lambda *_: True, lambda: False)
    assert not success and emitted == [] and "NICHT gesund" in message
    assert environment.load(target.path).digest == NEW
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


@pytest.mark.parametrize("send_status, expected", [(0, 0), (1, 2)])
def test_deploy_sends_after_persisting_events_without_rolling_back_on_send_failure(
        monkeypatch, env, tmp_path, capsys, send_status, expected):
    target = env("dev", extra="health: {url: http://health.example}\ntarget: {compose_file: compose.yml}\n")
    event_path, state_path = tmp_path / "events.jsonl", tmp_path / "sent.txt"
    events.append(event_path, BUILD)
    monkeypatch.setattr("slipway.cli.deploy.compose_up", lambda *_args: True)
    monkeypatch.setattr("slipway.cli.deploy.healthy", lambda *_args: True)
    calls = []

    def send(command, check):
        calls.append((command, check))
        return subprocess.CompletedProcess(command, send_status)

    monkeypatch.setattr("slipway.cli.subprocess.run", send)
    result = main([
        "deploy", str(target.path), "--events", str(event_path), "--deliver-events-to", "https://mcp.example",
        "--event-delivery-state", str(state_path),
    ])
    assert result == expected
    assert calls == [([
        "sdlc-events", "send", str(event_path), "--url", "https://mcp.example", "--state", str(state_path),
    ], False)]
    log = events.read(event_path)
    assert any(item["event_type"] == "release.deployed" for item in log)
    if send_status:
        assert "wird nicht zurückgerollt" in capsys.readouterr().err
