# Slipway 04: Architektur und Umsetzungsplan

> Umsetzungsstand 22.12.2026: Diese Spec beschreibt das Zielbild. Version 0.1.0 setzt einen Teil davon als Kommandozeile um, siehe [README](../README.md#grenzen).

## Dokumentation

[README](../README.md) · [Einführung](../INTRODUCTION.md) · [Architekturbild](../docs/overview.svg)

Status: Entwurf · 12.12.2026

## Entscheidung Zielplattform (Vorschlag für ADR-Slipway-1)

| Option | Für | Gegen | Bewertung |
|---|---|---|---|
| **Compose auf Linux-VM über SSH** | vorhanden (`deploy.yml`, Server-Wartung, Compose-Dateien aller Dienste), wenig Betrieb | kein Canary, Abgleich selbst gebaut | **Stufe 1 (jetzt)** |
| Kubernetes + Argo CD (+ Argo Rollouts) | GitOps-Standard, Canary, Self-Healing | hoher Betriebsaufwand, keine Erfahrung im Workspace | Stufe 2, wenn mehr als ~10 Dienste oder Mandantentrennung nötig |
| PaaS (Fly.io, Azure Container Apps) | wenig Betrieb | Anbieterbindung, Datenstandort | nur mit Entscheidung zu Datenstandort |

Der Deploy-Agent kapselt die Plattform hinter `target.kind`. Ein Wechsel auf Argo CD ersetzt den Agenten; Umgebungsdateien, Richtlinie und Ereignisse bleiben.

## Bauen oder einbinden

| Baustein | Entscheidung |
|---|---|
| Soll-Zustand, Promotion | Git + PR (kein Werkzeug) |
| Richtlinie | `slipway check` (Python) mit Regeln als Plug-ins; Rego wäre möglich, aber die Regeln sind API-Abfragen |
| Deploy-Agent Compose | Eigenbau schlank (SSH, `docker compose`, Health-Polling, Blue/Green über Traefik-Labels) |
| Argo CD / Rollouts | einbinden in Stufe 2 |
| Feature-Flags | flagd + OpenFeature-SDKs (Java, TS, Python) |
| Provenance-Prüfung | `gh attestation verify` bzw. `cosign verify-attestation` |
| Migrationsprüfung | Eigenbau (Flyway-/Alembic-Dateien parsen); Atlas/Squawk als Option für PostgreSQL-Lints |

## Aufbau

```
slipway/
  src/slipway/
    cli.py              # check | promote | deploy | rollback | migrations | notes | probe
    policy/             # provenance.py, tests.py, security.py, gate3.py, error_budget.py
    agent/compose_ssh.py
    flags.py
    events.py
  environments/         # dev/, staging/, production/ (oder eigenes Repo slipway-environments)
  flags/
  .github/workflows/    # check.yml (PR), deploy.yml (nach Merge), probe.yml (vierteljährlich)
  docs/rollback-probe.md
```

Das Umgebungs-Repo bekommt Branch-Schutz: Merge nach `main` nur mit grünem `check`, für `environments/production/**` zusätzlich Gruppe `release`.

## Meilensteine

| M | Inhalt | Fertig, wenn |
|---|---|---|
| M0 | Specs frei, ADR-Slipway-1 entschieden, Übernahme von `deploy.yml` und `deploy/environments` | Dateien in sdlc-plattform entfernt, Verweise angepasst |
| M1 | Umgebungsdateien, `slipway check` (Regeln 1–4), Compose-Agent, Health, Rollback, `release.*` gegen **lokale** `staging` | AK-1, AK-2, AK-3, AK-4, AK-7 grün im Golden Path |
| M2 | Echter `staging`-Server, Bot-PRs, Blue/Green, Migrationsprüfung, Rollback-Probe | Erster echter `release.deployed` aus einer Server-Umgebung |
| M3 | Regel 5 (Fehlerbudget), Flags, Release-Notizen, `production` mit Gruppe `release` | AK-5, AK-6 grün; erstes `production`-Release mit Nachweis ohne Lücken |
| M4 (Option) | Argo CD + Rollouts (Canary mit Analyse aus Sentinel-Metriken) | nach ADR |

## Abhängigkeiten

- Foundry M2 (Provenance in CI). Bis dahin gilt Regel 1 nur für `production` und blockiert dort.
- Crucible M2, Aegis M2 (Gate-APIs), Sentinel M2 (Fehlerbudget-API).
- Zielserver und GitHub-Environments (offener Betriebspunkt seit 26.11.).
- sdlc-contracts: `release.blocked`, Schemaerweiterungen, Lückencodes.

## Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Lokale `staging` wird als Produktionsnachweis missverstanden | Umgebung `staging-local` im Ereignis ausweisen; Nachweis zeigt „kein Produktionsnachweis“ |
| Fail closed blockiert dringend nötige Fixes | Übersteuerung mit zweiter Person, Begründung und `release.blocked.override` im Nachweis |
| Eigener Agent wird komplex | Funktionsumfang fest: Abgleich, Health, Blue/Green, Rollback. Alles darüber → Argo CD (Stufe 2) |
| `apt upgrade` im Deploy (aus `deploy.yml`) verändert den Server unkontrolliert | Server-Wartung als eigener, geplanter Job, nicht im Deploy-Pfad |
