# Slipway: Engineering- und Spezifikationsleitfaden

## Zweck und aktueller Stand

Slipway beschreibt Auslieferung, Umgebungen und Releases in der SDLC-Plattform. Das Repository ist laut [README](../README.md) ein Entwurf mit Spezifikationen, keine laufende Deployment-Plattform. Release- und Umgebungsabläufe beschreiben daher einen Sollzustand.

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
5. Lokale Links prüfen und `git diff --check` ausführen. In diesem Spezifikations-Repository gibt es keine Deployment- oder Integrationstests.

## Abgrenzung

Der [lokale Testumfang](local-demo.md) dokumentiert, was tatsächlich ausführbar ist. Build-/Artefakt-Erzeugung gehört in Foundry; Slipway beschreibt nachgelagerte Auslieferung und Release-Umgebungen.

