# Slipway 02: Anforderungen und Akzeptanzkriterien

> Umsetzungsstand 22.12.2026: Diese Spec beschreibt das Zielbild. Version 0.1.0 setzt einen Teil davon als Kommandozeile um, siehe [README](../README.md#grenzen).

## Dokumentation

[README](../README.md) · [Einführung](../INTRODUCTION.md) · [Architekturbild](../docs/overview.svg)

Status: Entwurf · 12.12.2026

## Anforderungen

- **A-1 Umgebungen als Code.** Ein Umgebungs-Repo (bzw. Ordner `environments/` in diesem Repo) mit `environments/<umgebung>/<dienst>.yaml`: Image-Name, `artifact_digest`, Version, bei `production` zusätzlich `gate3_ref` (SpecLab WorkItem-Key, UUID oder Merge-Commit-SHA; getrennt von der SemVer), Konfiguration (ohne Geheimnisse), Flags-Datei, Ressourcen. Geheimnisse referenziert, nicht enthalten (Portcullis). Umgebungen: `dev`, `staging`, `production` (Namen wie in `sdlc-plattform/deploy/environments`).
- **A-2 Promotion.** `dev` und `staging` werden nach grünem `build.completed` auf `main` automatisch per Bot-PR aktualisiert. `production` nur per PR mit Genehmigung durch die Gruppe `release` (CODEOWNERS) und GitHub-Environment-Schutz. Eine Promotion übernimmt den Digest aus der vorigen Umgebung; ein Digest, der nicht in `staging` lief, darf nicht nach `production`.
- **A-3 Deploy-Richtlinie.** Vor jedem Deploy prüft `slipway check` und schreibt das Ergebnis in den PR und ins Ereignis:
  1. Provenance des Digests verifiziert, Signer = Foundry-Bau-Workflow (für `staging`/`production`; `dev` erlaubt lokale Builds).
  2. Crucible: alle Stufen für den Digest `passed` (für `production` inkl. `e2e`).
  3. Aegis: Gate `pass` für die Zielumgebung.
  4. SpecLab: Gate 3 `approved` (nur `production`).
  5. Sentinel: Fehlerbudget des Dienstes nicht erschöpft (nur `production`; Ausnahme: Release mit Label `fix` und Verweis auf `incident_id`).
  Jede Regel liefert `pass`/`fail`/`unavailable`. `unavailable` gilt als `fail` (fail closed); Notfall-Übersteuerung nur mit Begründung, zweiter Person und Ereignis.
- **A-4 Deploy-Agent.** Nach Merge zieht der Agent für die Zielumgebung den Soll-Zustand und gleicht ab. Erste Zielplattform: Docker Compose auf Linux-VM über SSH (vorhandene Server-Wartung aus `deploy.yml` übernehmen). Der Agent startet die neue Version, wartet auf Health und ruft `crucible smoke`.
- **A-5 Automatischer Rollback.** Schlägt Health oder Smoke innerhalb des Prüffensters (Standard 10 Minuten) fehl, stellt der Agent die vorige Version wieder her, schreibt einen Revert-Commit im Umgebungs-Repo und meldet `release.rolled_back` (nicht `release.deployed`). Ein Rollback nur wegen eines fehlgeschlagenen Ereignisversands findet nicht statt (Lehre aus sdlc-plattform #6).
- **A-6 Ereignisse.** Nach grüner Verifikation genau ein `release.deployed` mit `release_id`, `deployment_id`, Umgebung, Digest, Commit-Bereich (vorige → neue Version), enthaltenen `task_ref`s und `spec_ref`s (aus Commit-Trailern), Richtlinienergebnis und aktiven Flags. Bei Richtlinienverstoß `release.blocked`.
- **A-7 Feature-Flags.** Flags je Dienst in `flags/<dienst>.flagd.json` (flagd-Format) mit Zusatzfeldern `owner`, `expires_on`, `spec_ref`. flagd läuft als Sidecar; Dienste nutzen das OpenFeature-SDK. `slipway check` meldet abgelaufene Flags als Warnung, nach 30 Tagen Überziehung als Fehler. Aktive Flags erscheinen in `release.deployed`.
- **A-8 Expand/Contract.** Für Dienste mit Flyway/Alembic prüft `slipway migrations` im Release-Kandidaten: Keine Migration entfernt oder benennt Spalten/Tabellen um, die die vorige Version noch nutzt (Heuristik: `DROP`/`RENAME` nur mit Markierung `-- contract: <version>` und mindestens eine Version Abstand). Verstöße blockieren `production`.
- **A-9 Rollback-Probe.** Vor dem ersten `production`-Release eines Dienstes und dann vierteljährlich: Rollback in `staging` auslösen, Protokoll nach `docs/rollback-probe.md`, Ereignis `release.rolled_back` mit `probe: true`.
- **A-10 Blue/Green auf Compose.** Neue Version startet parallel (zweites Compose-Projekt), Umschalten über den Reverse Proxy (Traefik/Caddy), alte Version bleibt bis Ende des Prüffensters. Ausfallfreier Wechsel ohne Kubernetes.
- **A-11 Release-Notiz.** Aus Commit-Bereich, Tasks, Specs und Flags erzeugt `slipway notes` eine Release-Notiz als Markdown (Anhang im PR und im GitHub-Release).

## Akzeptanzkriterien

### AK-1
- **Gegeben** ein Digest ohne Gate-3-Freigabe in SpecLab
- **Wenn** der Promotion-PR nach `production` geprüft wird
- **Dann** ist `slipway check` rot, nennt Regel 4, und nach einem trotzdem erzwungenen Merge deployt der Agent nicht und meldet `release.blocked`
- **Kritisch** ja

### AK-2
- **Gegeben** ein Digest, der lokal gebaut wurde (keine Provenance)
- **Wenn** er nach `staging` promotet werden soll
- **Dann** blockiert Regel 1
- **Kritisch** ja

### AK-3
- **Gegeben** ein erfolgreicher Deploy nach `staging`
- **Wenn** Health und Smoke grün sind
- **Dann** liegt in company-mcp genau ein `release.deployed` mit Digest und `deployment_id`, und company-mcp baut den Nachweis automatisch

### AK-4
- **Gegeben** ein Deploy, dessen Smoke-Test fehlschlägt
- **Wenn** das Prüffenster läuft
- **Dann** läuft wieder die vorige Version, im Umgebungs-Repo steht ein Revert-Commit, und es entsteht `release.rolled_back` statt `release.deployed`
- **Kritisch** ja

### AK-5
- **Gegeben** Aegis ist nicht erreichbar
- **Wenn** ein Deploy nach `production` geprüft wird
- **Dann** gilt Regel 3 als `unavailable` und blockiert

### AK-6
- **Gegeben** das Fehlerbudget von `shop-backend` ist erschöpft
- **Wenn** ein Feature-Release nach `production` geprüft wird
- **Dann** blockiert Regel 5; ein Release mit Label `fix` und gültiger `incident_id` passiert

### AK-7
- **Gegeben** der Golden Path läuft gegen die lokale `staging`-Umgebung
- **Wenn** der Schritt `release` ausgeführt wird
- **Dann** meldet das Protokoll `release.deployed: accepted` ohne den Zusatz `simulated` (WS-22 AK-4)
