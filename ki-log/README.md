# KI-Log

Hier stehen unsere KI-Unterhaltungen (Pflicht laut Aufgabe).

- Jede Person hat einen eigenen Ordner mit einer Datei pro Tag, z. B. `thilomrd/2026-12-28.md`. So gibt es beim gleichzeitigen Hochladen keine Konflikte.
- Jeder Prompt ist ein Eintrag nach `_vorlage.md`. Die Überschrift muss genau so aussehen: `## 2026-12-28 14:02 | thilomrd | Thema`
- Prompts stehen wörtlich da, Antworten zusammengefasst. Anhänge und private Links werden in eckigen Klammern beschrieben.
- Die Zeile **Eigene Bewertung** füllt jede Person selbst aus.
- Nicht hineinschreiben: Passwörter, Schlüssel, private Daten. Das Repo ist öffentlich.

## Zusammenführen

    python3 scripts/ki_log_zusammenfuehren.py

Das Skript sortiert alle Einträge beider Personen nach Zeit und schreibt sie in `ki-log/GESAMT.md`.
Die Datei wird jedes Mal neu erzeugt, also nie von Hand bearbeiten.
