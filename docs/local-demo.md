# Slipway: Demo und lokale Daten

```bash
pip install -e ".[test]"
python demo/run_demo.py
pytest
```

Die Demo nutzt nur erfundene Daten (`example.org`) und schreibt nach `out/demo`. Der Ordner wird bei jedem Lauf neu
angelegt und nicht eingecheckt. Weicht ein Schritt vom erwarteten Exit-Code ab, bricht sie ab; die CI führt sie deshalb mit aus.

Es gibt keine Anwendung mit Login und daher keine Testkonten.

Regeln für Änderungen: [Engineering-Leitfaden](engineering-guide.md) · [README](../README.md)
