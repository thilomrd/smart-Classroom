# Regeln für die KI in diesem Projekt

- Sprache: Deutsch. Vor jedem Upload `uv run pytest` ausführen.
- **KI-Log führen:** Jeder Prompt bekommt sofort einen Eintrag in `ki-log/<GitHub-Name>/<JJJJ-MM-TT>.md` nach `ki-log/_vorlage.md`, auch wenn sich kein Code ändert. Danach committen und pushen.
- Den GitHub-Namen der Person, die gerade arbeitet, verwenden. Ist er unklar, nachfragen. Nie in den Ordner der anderen Person schreiben.
- Prompts wörtlich übernehmen. Die Zeile „Eigene Bewertung“ leer lassen, die füllt die Person selbst aus.
- Keine Passwörter, Schlüssel oder privaten Links ins Log, das Repo ist öffentlich.
- Datenbank und MQTT behalten immer die Rohwerte, umgerechnet wird nur für die Anzeige.
