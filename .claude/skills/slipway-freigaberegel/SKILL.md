---
name: slipway-freigaberegel
description: "Freigaberegel in Slipway ergänzen oder ändern – slipway check, neuer Beleg, Anforderungen je Umgebung, Ausnahme mit zweiter Person."
---

# Freigaberegel

Ein Beleg zählt nur für **genau diese Prüfsumme** und Umgebung.

1. Regel als Funktion `_<name>(env, evidence)` in `src/slipway/policy.py`, eingehängt in `check()`.
2. Drei Ergebnisse: erfüllt, nicht erfüllt, nicht verfügbar. Fehlende Daten sind „nicht verfügbar“ und sperren.
3. Bei mehreren Ergebnissen gilt das neueste.
4. Festlegen, ab welcher Umgebung die Regel gilt: dev braucht nichts, production am meisten.
5. Eine Ausnahme braucht Grund und zweite Person. Die verletzte Regel bleibt im Ergebnis sichtbar.
6. Je Regel eine Zeile in `test_every_missing_proof_blocks`.

Fertig, wenn ohne den neuen Beleg kein Deploy startet (`test_ak1_denied_release_is_never_started`). Neue Ereignisfelder zuerst in sdlc-contracts anlegen.
