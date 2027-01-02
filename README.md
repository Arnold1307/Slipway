# Slipway – Auslieferung und Release

> **Was nicht belegt ist, wird nicht ausgeliefert. Geht ein Rollout schief, läuft wieder die vorige Prüfsumme.**

Slipway fragt vor jedem Deploy: Herkunft bestätigt, Tests grün, Sicherheits-Gate offen, in Staging gelaufen, fachlich freigegeben, Fehlerbudget da? Fehlt eine Antwort, ist die Antwort Nein. Übersteuern geht nur mit Grund und zweiter Person.

Status: **erste Version (0.1.0)**, Kommandozeile und GitHub Action, noch ohne Einsatz in einem fremden Team · Phase 8 der SDLC-Kette · MIT

## So sieht es aus

![Slipway-Demo: Deploy ohne Belege blockiert, mit Belegen erlaubt](docs/screenshots/demo.png)

**Was du siehst:** Dasselbe Artefakt, zwei Entscheidungen. Ohne Belege ist der Deploy blockiert, mit allen sechs Belegen erlaubt. Unten findet Slipway eine Migration, die einen Rollback brechen würde. Alle Daten sind erfunden.

## In zwei Minuten ausprobieren

Braucht Python 3.12 oder neuer. Kein Server, kein Konto.

```bash
git clone https://github.com/Arnold1307/Slipway.git && cd Slipway
pip install -e ".[test]"
python demo/run_demo.py     # erfundene Daten, Ergebnis in out/demo
```

Im eigenen Repo:

```bash
slipway migrations backend/src/main/resources/db/migration
```

## Befehle

| Befehl | Zweck |
|---|---|
| `slipway check <umgebung.yaml> --events …` | Darf dieses Artefakt in diese Umgebung? |
| `slipway deploy …` | prüfen, mit Docker Compose ausrollen, Gesundheit prüfen, sonst zurück |
| `slipway promote <staging> <production>` | dieselbe Prüfsumme in die nächste Umgebung übernehmen |
| `slipway migrations <ordner>` | SQL finden, das einen Rollback bricht |
| `slipway notes --from …` | Release-Notiz aus Commits |

**Belege je Kriterium:** Steht in der Umgebungsdatei `spec: pfad/zur/spec.md` (relativ zu `--root`), verlangt Slipway ab Staging für jedes kritische Kriterium einen grünen Test zu genau dieser Prüfsumme. Nennt die Spec kein kritisches Kriterium, gilt das für alle. Die Belege kommen aus `criteria_evidence` in `test.completed`, zum Beispiel von `crucible run --spec … --digest … --events …`.

Exit-Codes: `0` in Ordnung, `1` Befund, `2` Fehler im Aufruf oder in einer Datei.

Slipway schreibt Ereignisse nach `sdlc-event/v1` zuerst lokal in eine Datei (`--events`). `deploy --deliver-events-to https://…` ruft danach den gemeinsamen `sdlc-events`-Sender aus [sdlc-contracts](https://github.com/Arnold1307/sdlc-contracts) auf; dafür müssen `SDLC_EVENTS_TOKEN` und `SDLC_TENANT_ID` gesetzt und die CLI installiert sein. Fehlt die Zustellung, bleiben Ereignisse lokal und Slipway meldet den Fehler, ohne einen gesunden Deploy zurückzurollen.

**Nachgewiesen:** Lokal mit echtem Docker Compose geprüft: v1.0.0 lief, die defekte v1.1.0 wurde zurückgerollt, der Dienst antwortete wieder.

## In GitHub Actions

```yaml
permissions: { contents: read }
steps:
  - uses: actions/checkout@v7
  - uses: Arnold1307/Slipway@main     # für den Betrieb auf einen Commit festlegen
    with:
      args: migrations db/migration
```

## Grenzen

- Ziel ist Docker Compose, lokal oder über `docker_host: ssh://…`. Kubernetes übernimmt besser Argo CD.
- Gate 3 wird für `production` ausschließlich live über HTTPS aus SpecLab abgefragt (`gate3_ref` ist ein WorkItem-Key, eine UUID oder Merge-Commit-SHA, nicht die SemVer). Die API-Basis kommt aus `SPECLAB_RELEASE_API`, das separate SpecLab-Bearer-Token aus `SPECLAB_TOKEN`; fehlende oder nicht passende Antworten blockieren. Es gibt keinen dateibasierten CLI-Ersatz für die Produktionsfreigabe. Fehlerbudget und übrige Nachweise kommen weiterhin als Datei bzw. Ereignis.
- Ohne `spec` in der Umgebungsdatei prüft Slipway nur, ob Tests rot sind. Ein Kriterium ganz ohne Test fällt dann nicht auf. Je Umgebungsdatei geht eine Spec.
- Datenbankänderungen macht ein Rollback nicht rückgängig. Deshalb gibt es `migrations`.
- Kein Einsatz auf einem echten Server belegt, nur lokal.

## Mitwirken und Sicherheit

- **`main` ist geschützt.** Nur der Inhaber `Arnold1307` kann dort pushen oder Pull Requests mergen. Force-Push und Löschen von `main` sind für alle gesperrt.
- **Änderungen von anderen** laufen über einen eigenen Branch oder Fork und einen Pull Request. Zuständig für das Review ist laut [CODEOWNERS](.github/CODEOWNERS) der Inhaber.
- **Keine Geheimnisse ins Repo.** `.env`-Dateien und private Schlüssel sind per `.gitignore` ausgeschlossen; Secret Scanning mit Push Protection ist eingeschaltet.
- **Sicherheitslücken** bitte vertraulich melden: [SECURITY.md](SECURITY.md).

## Mehr

- [Einführung](INTRODUCTION.md) und [Demo im Detail](docs/local-demo.md)
- [Engineering-Leitfaden](docs/engineering-guide.md) und [Agent-Anweisungen](AGENTS.md)
- [Zielbild als Grafik](docs/overview.svg). Es zeigt mehr, als heute umgesetzt ist.
- Specs: [01](specs/01-vision-und-abgrenzung.md), [02](specs/02-anforderungen.md), [03](specs/03-schnittstellen-und-ereignisse.md), [04](specs/04-architektur-und-plan.md). Sie beschreiben das Ziel; bei Abweichungen gilt der Code und der Abschnitt „Grenzen“.
- Alle Werkzeuge zusammen: `python chain-demo/run.py` in [sdlc-plattform](https://github.com/Arnold1307/sdlc-plattform)
