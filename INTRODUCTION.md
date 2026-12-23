# Einstieg in Slipway

Was nicht belegt ist, wird nicht ausgeliefert. Geht ein Rollout schief, läuft wieder die vorige Prüfsumme.

1. Die Demo starten: `python demo/run_demo.py`. Sie zeigt den guten und den schlechten Fall.
2. Das Werkzeug auf ein eigenes Repo loslassen: `slipway migrations backend/src/main/resources/db/migration`.
3. Bei Interesse in die CI nehmen, siehe [README](README.md#in-github-actions).

Was Slipway nicht kann, steht im [README unter Grenzen](README.md#grenzen).

## Aufbau

Code in `src/slipway/`, Tests in `tests/`:

- `cli.py`: Deploy nur mit Belegen. Exit-Codes: 0 in Ordnung, 1 blockiert oder Befund, 2 Fehler.
- `deploy.py`: Ausrollen mit Docker Compose, Gesundheit prüfen, bei Fehlern zurück auf die vorige Version.
- `environment.py`: Umgebungsdateien: der gewollte Zustand je Dienst und Umgebung.
- `events.py`: Ereignisse im Umschlag sdlc-event/v1. Werkzeuge schreiben JSON-Zeilen; gesendet wird getrennt.
- `flags.py`: Feature-Flags im flagd-Format. Jede Flag hat Besitzer und Ablaufdatum.
- `migrations.py`: Findet Migrationen, nach denen ein Rollback auf die vorige Version bricht.
- `notes.py`: Release-Notiz aus Commits und ihren Trailern Spec-Ref und Task-Ref.
- `policy.py`: Deploy-Regeln. Was nicht belegt ist, gilt als nicht erfüllt.

Die [Specs](specs/) beschreiben das Zielbild und sind weiter gefasst als der Code. Regeln für Änderungen stehen im
[Engineering-Leitfaden](docs/engineering-guide.md).
