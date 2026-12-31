---
name: slipway-migration-check
description: "SQL-Migrationen auf Rollback-Tauglichkeit prüfen oder die Regeln dafür ändern – slipway migrations, DROP, RENAME, NOT NULL, Expand/Contract."
---

# Migrationen und Rollback

Nach einem Rollback läuft die **alte** Version mit dem **neuen** Schema. Daran misst sich jede Migration.

## Eine Migration umbauen
1. Erweitern: neue Spalte oder Tabelle, optional oder mit Standardwert.
2. Code schreibt in beide, Daten nachziehen.
3. Aufräumen erst in einem späteren Release, mit `-- contract: <version>` für die Version, die das Alte nicht mehr braucht.

## Eine Regel ändern
- Muster stehen in `RULES` in `src/slipway/migrations.py`. Kommentare und Textwerte werden vorher entfernt; die Zeilennummern bleiben richtig.
- Pro Regel ein gefährliches und ein harmloses SQL in `test_migrations_that_break_a_rollback`.

Fertig, wenn `slipway migrations <ordner>` nur Funde zeigt, die einen gültigen Vermerk haben.
