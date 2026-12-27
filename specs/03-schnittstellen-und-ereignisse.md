# Slipway 03: Umgebungs-Repo, Richtlinie und Ereignisse

> Umsetzungsstand 22.12.2026: Diese Spec beschreibt das Zielbild. Version 0.1.0 setzt einen Teil davon als Kommandozeile um, siehe [README](../README.md#grenzen).

## Dokumentation

[README](../README.md) · [Einführung](../INTRODUCTION.md) · [Architekturbild](../docs/overview.svg)

Status: Entwurf · 12.12.2026

## Umgebungsdatei (Beispiel)

```yaml
# environments/production/shop-backend.yaml
service: shop-backend
version: 3.3.0
gate3_ref: SHOP-123                 # SpecLab WorkItem-Key, UUID oder Merge-Commit-SHA
image: ghcr.io/arnold1307/shop-backend
artifact_digest: sha256:ab12…
config:
  SPRING_PROFILES_ACTIVE: production
  COMPANY_MCP_EVENTS_URL: https://mcp.intern/api/v1/events
secrets:                      # Verweise, Werte liefert Portcullis/Secret-Speicher
  - DB_PASSWORD
  - COMPANY_MCP_SERVICE_TOKEN
flags: flags/shop-backend.flagd.json
health: { path: /actuator/health/readiness, window_minutes: 10 }
target: { kind: compose-ssh, host_var: DEPLOY_HOST }
```

## Richtlinien-Ergebnis (im PR und im Ereignis)

```json
{ "release_id": "shop-backend@3.3.0", "environment": "production", "digest": "sha256:ab12…",
  "rules": [
    { "id": "provenance", "result": "pass", "detail": "signer Foundry/build-attest.yml@<sha>" },
    { "id": "tests",      "result": "pass", "detail": "unit,service,contract,e2e passed" },
    { "id": "security",   "result": "pass", "detail": "policy v1.3.0, EXC-shop-4" },
    { "id": "gate3",      "result": "pass", "detail": "approved by …" },
    { "id": "error_budget","result": "pass", "detail": "62% verbleibend" } ],
  "decision": "allow", "override": null }
```

## Abgefragte Schnittstellen (Gate-Abfrage, synchron)

| Regel | Eigentümer | Aufruf |
|---|---|---|
| provenance | Foundry / Sigstore | `gh attestation verify <image>@<digest> --signer-workflow <owner>/Foundry/.github/workflows/build-attest.yml` |
| tests | Crucible | `GET /api/v1/gates?digest=` |
| security | Aegis | `GET /api/v1/gates/{digest}?environment=` |
| gate3 | SpecLab | `GET /api/releases/{gate3_ref}/gates/3` (WorkItem-Key, UUID oder Merge-Commit-SHA; separat von der SemVer `version`) |
| error_budget | Sentinel | `GET /api/v1/error-budget/{service}` |

## Ereignisse

| Typ | Richtung | Payload |
|---|---|---|
| `release.deployed` | produziert (Absender wechselt von sdlc-plattform zu Slipway) | vorhandenes Schema (Pflicht: `release_id`, `environment` ∈ `dev`/`staging`/`production`, `commit_range {from,to}`, `image_digest`, `merged_tasks`; geschlossen). Additiv in sdlc-contracts 2.2.0: `deployment_id`, `policy` (Ergebnis oben), `flags_active[]`, `spec_refs[]`. Aufgaben stehen weiter in `merged_tasks`, kein zweites Feld. company-mcp baut den Nachweis bereits aus diesem Ereignis (`EvidenceAutoBuildListener`) und zählt DORA daraus. |
| `release.rolled_back` | produziert | vorhandenes Schema (Pflicht: `release_id`, `environment`, `from_version`, `to_version`, `reason`). Additiv: `trigger` (`health`, `smoke`, `manual`, `probe`), `from_digest`, `to_digest`, `deployment_id`. `reason` bleibt Freitext für Menschen. |
| `release.blocked` | produziert (neu) | `release_id`, `environment`, `failed_rules[]`, `override_requested` |
| `build.completed` | konsumiert (Feed) | Bot-PR für `dev`/`staging` |
| `slo.budget_exhausted` | konsumiert (Feed) | Hinweis im offenen Promotion-PR |
| `vulnerability.detected` | konsumiert (Feed) | Hinweis an betroffenen Umgebungen; kein automatischer Rollback |

Slipway persistiert erzeugte Ereignisse zuerst lokal. Beim expliziten Aufruf `deploy --deliver-events-to <URL>` startet es anschließend `sdlc-events send` aus `sdlc-contracts`; Zugangsdaten kommen aus `SDLC_EVENTS_TOKEN` und `SDLC_TENANT_ID`. Fehlschlag oder fehlendes Sender-Programm lassen den lokalen Beleg bestehen, melden den Zustellfehler und lösen keinen Rollback eines gesunden Deploys aus. Ohne Option erfolgt keine Netz-Zustellung.

## Änderungen bei Nachbarn

- **Sentinel:** Deploy-Markierung aus `release.deployed` (Feed); Fehlerbudget-API.
- **Crucible:** `crucible smoke` je Dienst; Gate-API.
- **Aegis:** Gate-API, DAST nach `staging` (Slipway ruft `aegis dast`).
- **company-mcp:** keine Änderung am Empfang; Nachweis-Lücken `DEPLOYED_WITHOUT_GATE3`, `PROVENANCE_MISSING` neu.
- **Portcullis:** Deploy-Zugang je Umgebung (SSH-Schlüssel im Environment-Secret, später OIDC-Föderation), Geheimnisse der Dienste.
- **Dienste:** OpenFeature-SDK statt eigener Schalter, Readiness-Endpunkt (WS-12 A-12).
