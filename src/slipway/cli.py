"""Deploy nur mit Belegen. Exit-Codes: 0 in Ordnung, 1 blockiert oder Befund, 2 Fehler."""

import argparse
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from slipway import deploy, environment, events, flags, migrations, notes, policy


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="slipway", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    gate = argparse.ArgumentParser(add_help=False)
    gate.add_argument("file", type=Path, help="environments/<umgebung>/<dienst>.yaml")
    gate.add_argument("--root", default=".", type=Path, help="Bezug für den Pfad der Flags-Datei")
    gate.add_argument("--events", required=True, type=Path, help="Ereignisse (JSON-Zeilen) als Belege")
    gate.add_argument("--provenance", type=Path, help="Ausgabe von gh attestation verify --format json")
    gate.add_argument("--attestation-repo", help="Herkunft live prüfen: owner/repo")
    gate.add_argument("--signer-workflow", help="owner/repo/.github/workflows/build.yml")
    gate.add_argument("--gate3-api", default=os.environ.get("SPECLAB_RELEASE_API"),
                      help="SpecLab-API-Basis-URL; nutzt SPECLAB_TOKEN aus der Umgebung")
    gate.add_argument("--budget", type=Path, help="JSON aus sentinel budget")
    gate.add_argument("--incident", help="Fix für diesen Incident, erlaubt Deploy bei erschöpftem Budget")
    gate.add_argument("--override", metavar="GRUND")
    gate.add_argument("--override-by")
    gate.add_argument("--author")
    gate.add_argument("--json", type=Path, dest="output")
    commands.add_parser("check", parents=[gate], help="Darf dieses Artefakt in diese Umgebung?")

    rollout = commands.add_parser("deploy", parents=[gate], help="prüfen, ausrollen, bei Fehlern zurück")
    rollout.add_argument("--repo", type=Path, help="Quell-Repo für Aufgaben und Anforderungen im Ereignis")
    rollout.add_argument("--deliver-events-to", help="Ereignisse nach dem lokalen Schreiben an diese company-mcp-URL senden")
    rollout.add_argument("--event-delivery-state", type=Path, default=Path("out/events-sent.txt"),
                         help="Zustellungsstatus für sdlc-events (Standard: out/events-sent.txt)")

    step = commands.add_parser("promote", help="Artefakt in die nächste Umgebung übernehmen")
    step.add_argument("source", type=Path)
    step.add_argument("target", type=Path)

    sql = commands.add_parser("migrations", help="Migrationen finden, die einen Rollback brechen")
    sql.add_argument("folder", type=Path)
    sql.add_argument("--since", help="nur seit diesem Git-Stand geänderte Dateien")

    text = commands.add_parser("notes", help="Release-Notiz aus Commits")
    text.add_argument("--repo", default=".", type=Path)
    text.add_argument("--from", dest="start", required=True)
    text.add_argument("--to", default="HEAD")
    text.add_argument("--title", default="Release")
    return parser


def _json(path: Path | None):
    return json.loads(path.read_text(encoding="utf-8")) if path else None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _gate3_from_api(env, base_url: str) -> dict:
    if not env.gate3_ref:
        raise ValueError(f"{env.path}: gate3_ref fehlt; SpecLab kann die SemVer nicht auflösen")
    token = os.environ.get("SPECLAB_TOKEN")
    if not token:
        raise ValueError("SPECLAB_TOKEN fehlt; Gate 3 kann nicht abgefragt werden")
    parsed = urlparse(base_url)
    if (parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password
            or parsed.query or parsed.fragment):
        raise ValueError("SPECLAB_RELEASE_API muss eine HTTPS-Basis-URL sein")
    endpoint = f"{base_url.rstrip('/')}/releases/{quote(env.gate3_ref, safe='')}/gates/3"
    request = Request(endpoint, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
    with build_opener(_NoRedirect()).open(request, timeout=10) as response:
        result = json.loads(response.read().decode("utf-8"))
    if not isinstance(result, dict) or result.get("version") != env.gate3_ref or result.get("gate") != 3:
        raise ValueError("SpecLab lieferte keinen passenden Gate-3-Status")
    if result.get("status") not in ("approved", "pending"):
        raise ValueError("SpecLab lieferte einen unbekannten Gate-3-Status")
    return result


def _decide(args, env, log) -> dict:
    provenance = _json(args.provenance)
    if args.attestation_repo:
        if not args.signer_workflow:
            raise ValueError("--attestation-repo braucht --signer-workflow")
        provenance = policy.verify_attestation(env, args.attestation_repo, args.signer_workflow)
    gate3 = None
    if args.gate3_api and env.name == "production":
        gate3 = _gate3_from_api(env, args.gate3_api)
    evidence = policy.Evidence(log, provenance, gate3, _json(args.budget), args.incident)
    override = {"reason": args.override, "by": args.override_by, "author": args.author} if args.override else None
    decision = policy.decide(env, policy.check(env, evidence, args.root, date.today()), override)
    print(f"{env.release_id} -> {env.name}")
    for rule in decision["rules"]:
        print(f"  {rule['result']:12}{rule['id']:14}{rule['detail']}")
    word = "erlaubt" if decision["decision"] == "allow" else "BLOCKIERT"
    note = f" (übersteuert von {args.override_by}: {args.override})" if decision["override"] else ""
    print(f"Entscheidung: {word}{note}")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(decision, indent=2, ensure_ascii=False), encoding="utf-8")
    return decision


def _deploy(args, env, log, decision) -> int:
    if decision["decision"] == "allow" and (not env.target.get("compose_file") or not env.health.get("url")):
        raise ValueError(f"{env.path}: target.compose_file und health.url fehlen")
    items = []
    before = deploy.previous(log, env)
    build = next((e for e in reversed(log) if e["event_type"] == "build.completed"
                  and e["payload"]["artifact_digest"] == env.digest), None)
    if args.repo and before and build:
        items = notes.commits(args.repo, before["payload"]["commit_range"]["to"], build["payload"]["commit"])
    window = float(env.health.get("window_minutes", 10)) * 60
    success, emitted, message = deploy.run(
        env, log, decision, deploy.compose_up, lambda: deploy.healthy(env.health["url"], window),
        notes.collect(items, "tasks"), notes.collect(items, "specs"),
        flags.active(args.root / env.flags) if env.flags else [])
    events.append(args.events, *emitted)
    print(message)
    delivered = _deliver_events(args)
    if not delivered:
        return 2
    return 0 if success else 1


def _deliver_events(args) -> bool:
    if not args.deliver_events_to:
        return True
    command = ["sdlc-events", "send", str(args.events), "--url", args.deliver_events_to,
               "--state", str(args.event_delivery_state)]
    try:
        result = subprocess.run(command, check=False)
    except OSError as error:
        print(f"Ereignisse bleiben lokal in {args.events}; Zustellung konnte nicht gestartet werden: {error}",
              file=sys.stderr)
        return False
    if result.returncode:
        print(f"Ereignisse bleiben lokal in {args.events}; sdlc-events endete mit {result.returncode}. "
              "Der Deploy wird nicht zurückgerollt.", file=sys.stderr)
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command in ("check", "deploy"):
            env, log = environment.load(args.file), events.read(args.events) if args.events.is_file() else []
            decision = _decide(args, env, log)
            if args.command == "deploy":
                return _deploy(args, env, log, decision)
            return 0 if decision["decision"] == "allow" else 1
        if args.command == "promote":
            result = environment.promote(args.source, args.target)
            print(f"{args.target}: {result.version} ({result.digest[:19]}…)")
            return 0
        if args.command == "migrations":
            found, count = migrations.check(args.folder, args.since)
            for item in found:
                print(f"{item.path}:{item.line}: {item.rule} {item.message}")
            print(f"{len(found)} Befunde in {count} Migrationen")
            return 1 if found else 0
        print(notes.markdown(args.title, notes.commits(args.repo, args.start, args.to)))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
