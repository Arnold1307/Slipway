# Slipway: Engineering- und Spezifikationsleitfaden

## Zweck und aktueller Stand

Slipway ist ein Kommandozeilen-Werkzeug in Python (`src/slipway/`) mit Tests und Demo. Die Specs beschreiben ein weiter gefasstes Zielbild. Was davon fehlt oder bewusst anders gelöst ist, steht im [README unter Grenzen](../README.md#grenzen).

## Regeln für den Code

- Python 3.12, so wenig Abhängigkeiten wie möglich. Fertige Werkzeuge aufrufen, nicht nachbauen.
- Neues Verhalten zuerst als Test. `pytest` und `python demo/run_demo.py` müssen grün sein.
- Fehlt ein Beleg, ist das Ergebnis „nicht belegt“, nie „in Ordnung“.
- Fremde Eingaben nie durch eine Shell geben, Geheimnisse und Personendaten nie ausgeben.
- Neue oder geänderte Ereignisse brauchen Schema und Fixture in `sdlc-contracts`.

## Verbindliche Dokumente

Lies die vier Dokumente in [`specs/`](../specs/) im Zusammenhang:

1. [Vision und Abgrenzung](../specs/01-vision-und-abgrenzung.md) definiert Ziele und Grenzen.
2. [Anforderungen](../specs/02-anforderungen.md) beschreibt gewünschte Delivery-Funktionen.
3. [Schnittstellen und Ereignisse](../specs/03-schnittstellen-und-ereignisse.md) erfasst Integrationsverträge.
4. [Architektur und Plan](../specs/04-architektur-und-plan.md) hält Zielarchitektur und offene Arbeit fest.

Die [Übersichtsgrafik](overview.svg) ist informativ und muss mit den Specs konsistent bleiben.

## Änderungsablauf

1. Alle vier Specs lesen und betroffene Release-, Umgebungs- und Rollback-Anforderungen bestimmen.
2. Änderungen an Anforderungen, Schnittstellen/Ereignissen und Architektur gemeinsam nachvollziehen.
3. Herkunft und Version von Artefakten sowie Übergänge/Freigaben nur dort konkretisieren, wo die Quellen eine Entscheidung treffen.
4. Geplante Deployments nicht als laufende Pipelines ausgeben; Geheimnisse, reale Umgebungen und Release-Freigaben nicht erfinden.
5. Links prüfen, `pytest`, `python demo/run_demo.py` und `git diff --check` ausführen.

## Abgrenzung

Die [Demo](local-demo.md) zeigt, was lokal läuft. Build-/Artefakt-Erzeugung gehört in Foundry; Slipway beschreibt nachgelagerte Auslieferung und Release-Umgebungen.

## Git-Historie und Pull Requests

Für freigegebene Historienbereinigungen gilt die lokale
[Checkliste](../.agents/skills/git-historienbereinigung/SKILL.md): Zugangsdaten zuerst
sperren oder rotieren, Referenzen und Sicherungen prüfen und GitHub-PR-Refs gesondert behandeln.
