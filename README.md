# Slipway – Auslieferung, Umgebungen und Release

![Geplanter Release- und Gate-Fluss](docs/overview.svg)

> **Lokale Testkonten:** Nicht anwendbar. Dieses Repository enthaelt derzeit
> Spezifikationen, keine laufende App oder Login-Seite; Release-Beispiele sind
> Konfiguration und keine Benutzerkonten.
> [Lokaler Testdaten- und Funktionsumfang](docs/local-demo.md).

**Einstieg:** [Einführung](INTRODUCTION.md) · [Architekturbild](docs/overview.svg) · [Anforderungen](specs/02-anforderungen.md) · [Umsetzungsplan](specs/04-architektur-und-plan.md)

> **Name:** Helling: von hier läuft das Schiff vom Stapel, kontrolliert und umkehrbar. (Arbeitstitel bis 12.12.2026: Rampe)

> Status: **Entwurf** (Specs zur Freigabe, kein Code) · Phase 8 der SDLC-Kette · Angelegt 12.12.2026 · Herkunft: WS-22, WS-12 A-9 bis A-11 · Entscheidung: `sdlc-plattform/adr/ADR-005-phasenprojekte.md`

## In einfachen Worten

Slipway bringt ein fertiges, geprüftes Artefakt in eine Umgebung und beweist, dass es dort läuft. Welche Version wo laufen soll, steht als Datei im Git (GitOps). Eine Auslieferung ist ein Pull Request, der den Digest in `environments/staging/shop-backend.yaml` ändert. Bevor Slipway deployt, fragt sie die Eigentümer der Gates: Ist die Herkunft verifiziert (Foundry)? Sind die Tests grün (Crucible)? Ist das Sicherheits-Gate offen (Aegis)? Hat SpecLab Gate 3 erteilt? Ist das Fehlerbudget nicht aufgebraucht (Sentinel)? Danach deployt sie, prüft die Gesundheit und rollt bei Fehlern automatisch zurück. Erst dann entsteht ein echtes `release.deployed`.

**Beispiel:** Der Release-Manager öffnet den PR „shop-backend 3.3.0 → production“. Die Slipway-Prüfung zeigt alle fünf Gates grün. Nach der Genehmigung wird der PR gemergt, und der Deploy-Agent zieht genau `sha256:ab12…`. Crucible-Smoke und Health sind grün. Slipway meldet `release.deployed` mit `deployment_id`, und Sentinel setzt eine Markierung im Dashboard. Zwei Stunden später reißt die Fehlerquote. Slipway rollt auf 3.2.0 zurück und meldet `release.rolled_back`.

## Was Slipway macht und was nicht

| Macht | Macht nicht |
|---|---|
| Umgebungen als Code (`dev`, `staging`, `production`): Soll-Zustand je Dienst mit Digest und Konfiguration | Images bauen (Foundry) |
| Promotion per PR, gleicher Digest durch alle Umgebungen | Fachliche Freigabe (SpecLab Gate 3) |
| Deploy-Richtlinie: Gates abfragen, Ergebnis mitschreiben | Tests und Scans ausführen (ruft Crucible-Smoke und Aegis-DAST nur auf) |
| Deploy-Agent (Compose über SSH jetzt, Argo CD später), Health, Rollback | Nachweis bauen (company-mcp) |
| Feature-Flags (OpenFeature + flagd, Flags als Datei mit Besitzer und Ablauf) | Alarmierung (Sentinel) |
| Expand/Contract-Prüfung von Datenbankmigrationen, Rollback-Probe | |
| `release.deployed`, `release.rolled_back`, `release.blocked` | |

## Stellung in der Kette

```
Foundry build.completed ─┐
Crucible /gates ──────────┤
Aegis /gates ────────────┼─► Slipway (Deploy-Richtlinie) ──release.deployed──► Sentinel, Aegis, company-mcp
SpecLab Gate 3 ───────────┤                               ──release.rolled_back / release.blocked──►
Sentinel Fehlerbudget ───┘
```

## Specs

| Datei | Inhalt |
|---|---|
| [specs/01-vision-und-abgrenzung.md](specs/01-vision-und-abgrenzung.md) | Problem, Ziel, Abgrenzung, Recherche |
| [specs/02-anforderungen.md](specs/02-anforderungen.md) | Anforderungen und Akzeptanzkriterien |
| [specs/03-schnittstellen-und-ereignisse.md](specs/03-schnittstellen-und-ereignisse.md) | Umgebungs-Repo, Richtlinie, Ereignisse |
| [specs/04-architektur-und-plan.md](specs/04-architektur-und-plan.md) | Aufbau, Zielplattform-Entscheidung, Meilensteine, Risiken |

## Geplanter Stack

Python 3.12 (CLI `slipway`: Richtlinie, Promotion, Deploy-Agent), wiederverwendbare Workflows, Docker Compose über SSH als erste Zielplattform, flagd für Feature-Flags. Argo CD + Argo Rollouts als Ausbaustufe, wenn Kubernetes kommt.

## Stand

Nur Specs. Übernimmt in M1 `sdlc-plattform/.github/workflows/deploy.yml`, `sdlc-plattform/deploy/environments/` und `sdlc-plattform/docs/rollback-probe.md`. Blocker seit 13.11.: kein echter Zielserver, `release.deployed` nur simuliert.

## Engineering-Leitfaden und Agenten

- [Engineering- und Spezifikationsleitfaden](docs/engineering-guide.md)
- [Agent-Anweisungen](AGENTS.md)
- [Skills](.agents/skills/) und [Agents](.agents/agents/)
