---
name: slipway-deploy
description: "Deploy, Rollback oder Umgebungsdatei in Slipway ändern – deploy.py, environment.py, promote, Gesundheitsprüfung, Compose."
---

# Deploy und Umgebung

- Reihenfolge: prüfen, ausrollen, Gesundheit prüfen, bei Fehler zur vorigen Version zurück. Schlägt auch das fehl oder fehlt eine vorige Version, meldet Slipway es laut mit Exit-Code ungleich 0.
- Je erfolgreichem Deploy genau ein Ereignis mit dem Commit-Bereich.
- Umgebungsdateien kennen nur die Schlüssel in `KNOWN` (`src/slipway/environment.py`). Geheimnisse stehen als Name unter `secrets`, nie unter `config`.
- `promote` übernimmt dieselbe Prüfsumme und geht nur dev → staging → production. Kommentare in der Datei bleiben erhalten.
- Tests nutzen eingesetzte Funktionen für Compose und Gesundheitsprüfung. Einen echten Deploy startet ein Mensch.

Fertig, wenn ungesunder Start, fehlgeschlagener Rollback und fehlende Vorversion getestet sind.
