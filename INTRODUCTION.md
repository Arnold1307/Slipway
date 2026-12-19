# Einstieg in Slipway

Slipway soll geprüfte Artefakte anhand ihres Digests kontrolliert in Umgebungen
ausliefern. Die fachliche Freigabe und die einzelnen Gates bleiben bei ihren
jeweiligen Eigentümern.

![Geplanter Slipway-Fluss](docs/overview.svg)

## Stand und erster Schritt

Dieses Repository enthält **Entwürfe, keinen Slipway-Code**. Ein Deploy-Agent
oder eine `slipway`-CLI lässt sich hier noch nicht starten. Der bestehende
Plattform-Workflow und die lokale Staging-Umgebung ersetzen keinen Nachweis
einer echten Serverauslieferung.

1. [Vision und Abgrenzung](specs/01-vision-und-abgrenzung.md) für Verantwortlichkeiten lesen.
2. [Anforderungen](specs/02-anforderungen.md) durchgehen: gleicher Digest, Gate-Prüfung, Health/Smoke und Rollback.
3. [Schnittstellen](specs/03-schnittstellen-und-ereignisse.md) und [Plan](specs/04-architektur-und-plan.md) für Verträge, Abhängigkeiten und lokale beziehungsweise echte Zielumgebungen prüfen.

Die Fehlerbudget-Regel ist für einen späteren Meilenstein vorgesehen. Ereignisse
wie `release.deployed` im Diagramm beschreiben den geplanten Fluss, keinen
bereits nachgewiesenen Produktionsdeploy.

## Dokumentation

[README](README.md) · [Architekturbild](docs/overview.svg) ·
[Vision](specs/01-vision-und-abgrenzung.md) ·
[Anforderungen](specs/02-anforderungen.md) ·
[Schnittstellen](specs/03-schnittstellen-und-ereignisse.md) ·
[Plan](specs/04-architektur-und-plan.md)

## Lokale Testdaten

Dieses Spezifikations-Repository hat keine Runtime, Nutzerkonten oder Login-
Oberfläche. Release-Konfigurationen in den Specs sind keine ausgeführten
Deployments; siehe [docs/local-demo.md](docs/local-demo.md).

## Engineering-Leitfaden und Agenten

- [Engineering- und Spezifikationsleitfaden](docs/engineering-guide.md)
- [Agent-Anweisungen](AGENTS.md)
- [Skills](.agents/skills/) und [Agents](.agents/agents/)
