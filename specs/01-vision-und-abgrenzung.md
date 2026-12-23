# Slipway 01: Vision und Abgrenzung

> Umsetzungsstand 22.12.2026: Diese Spec beschreibt das Zielbild. Version 0.1.0 setzt einen Teil davon als Kommandozeile um, siehe [README](../README.md#grenzen).

## Dokumentation

[README](../README.md) · [Einführung](../INTRODUCTION.md) · [Architekturbild](../docs/overview.svg)

Status: Entwurf · 12.12.2026 · Löst WS-22 ab (A-1 bis A-7); übernimmt aus WS-12 A-9 (Deploy-Teil), A-10 (Expand/Contract), A-11 (Rollback)

## Problem

1. **Kein echter Deploy.** `release.deployed` ist seit dem 13.11. simuliert. `deploy.yml` bricht ohne `deploy-command` ab und lief nie gegen einen Server. Damit fehlt der Anker für Nachweis (WS-06), DORA-Kennzahlen (Tidemark) und Schwachstellen-Überwachung (Aegis).
2. **Bauen beim Deploy.** `deploy.yml` baut das Image selbst. Getestetes und deploytes Artefakt sind nicht nachweislich dasselbe.
3. **Kein Ort für „was läuft wo“.** Welche Version in welcher Umgebung läuft, lässt sich nur auf dem Server nachsehen.
4. **Gates verstreut.** Gate 3 wird abgefragt, aber Tests, Sicherheit, Herkunft und Betriebszustand nicht. Es gibt keine Regel, die das zusammenführt.
5. **Rollback ungeprobt**, Feature-Flags nicht vorhanden, Datenbankmigrationen ohne Expand/Contract-Prüfung.

## Ziel

Jede Auslieferung ist ein nachvollziehbarer Wechsel des Soll-Zustands im Git. Sie wird gegen eine versionierte Deploy-Richtlinie geprüft, mit dem unveränderten Digest aus der Foundry ausgerollt, verifiziert und bei Fehlern automatisch zurückgerollt. Das Ergebnis ist ein echtes Ereignis aus dem Deploy-System.

## Nutzer und Rollen

| Rolle | Tut |
|---|---|
| Release Manager | öffnet und genehmigt Promotion-PRs für `production`, sieht Gate-Status |
| Betrieb / SRE | betreibt Deploy-Agent, löst manuelle Rollbacks aus, probt Rollback |
| DEV | `dev`/`staging` automatisch nach grünem `main`-Build |
| Auditor | liest Git-Historie der Umgebungen und Ereignisse |

## Abgrenzung

| Nachbar | Grenze |
|---|---|
| Foundry | liefert Digest, SBOM, Provenance. Slipway verifiziert die Provenance (`gh attestation verify` bzw. cosign) und baut nie selbst. |
| SpecLab | entscheidet Gate 3 fachlich (`GET /api/releases/{version}/gates/3`). Slipway fragt nur. |
| Crucible | liefert Stufenstatus je Digest und Smoke-Tests. Slipway führt Smoke aus, wertet aber keine Testinhalte aus. |
| Aegis | liefert Gate je Digest und Umgebung, führt DAST nach `staging` aus. |
| Sentinel | liefert Fehlerbudget; erhält Deploy-Markierungen. Health-Prüfung nach Deploy macht Slipway, dauerhafte Überwachung Sentinel. |
| company-mcp | baut den Nachweis aus `release.deployed` (Auto-Build, besteht). Slipway hält keinen Nachweis. |
| Portcullis | Deploy-Zugang (SSH-Schlüssel, später Workload Identity) und Geheimnisse der Dienste |

**Release-Begriff:** Slipway besitzt den **Release-Kandidaten** (Dienst, Version, Digest, enthaltene Commits/Specs/Tasks) und die **Deploy-Historie** (wo lief was wann). Nachweis = company-mcp, fachliche Abnahme = SpecLab.

## Recherche: Stand der Praxis

| Praxis / Werkzeug | Erkenntnis | Übernahme |
|---|---|---|
| GitOps (Argo CD, Flux) | Soll-Zustand im Git, Agent gleicht ab; Promotion = Commit | Prinzip sofort, Werkzeug Argo CD erst mit Kubernetes |
| Progressive Delivery (Argo Rollouts, Flagger) | einzige echten Controller; Flagger zu Flux, Rollouts zu Argo CD; Gewichte ohne Traffic-Router nur Näherung | Canary erst mit Kubernetes (M4-Option); bis dahin Blue/Green auf Compose |
| Build once, deploy many | Artefakt per Digest durch alle Umgebungen | Pflicht |
| OpenFeature + flagd (CNCF incubating) | anbieterneutrale API, flagd wertet Flags aus Dateien aus (OFREP/gRPC) | Ja: Flags als Datei, kein externer Dienst (WS-22 A-5) |
| Expand/Contract | Rollback = altes Image ohne DB-Rückbau | Prüfung im PR (Foundry-Stufe oder Slipway-Richtlinie) |
| Error-Budget-Policy (Google SRE) | Bei aufgebrauchtem Budget nur Fixes ausliefern | Gate „Fehlerbudget“ mit Ausnahme für Fix-Releases |

Quellen: [CNCF – Flagger vs Argo Rollouts](https://cncf.io/blog/2024/02/27/flagger-vs-argo-rollouts-vs-service-meshes-a-guide-to-progressive-delivery-in-kubernetes), [OneUptime – Flagger vs Argo Rollouts 2026](https://oneuptime.com/blog/post/2026-03-13-flagger-vs-argo-rollouts-comparison/markdown), [OpenFeature OFREP](https://openfeature.dev/docs/reference/other-technologies/ofrep/), [OpenFeature Mid-2026](https://openfeature.dev/blog/openfeature-mid-2026-update), [Google SRE Workbook](https://sre.google/workbook/alerting-on-slos/).

## Nicht-Ziele

- Keine Kubernetes-Einführung als Voraussetzung (Entscheidung als ADR in 04).
- Kein externer Feature-Flag-Dienst.
- Keine Release-Planungsoberfläche; Status sieht man im Umgebungs-Repo, in Grafana und im Nachweis.
