"""Führt die KI-Logs aller Personen nach Zeit sortiert in ki-log/GESAMT.md zusammen.

Aufruf im Projektordner:  python3 scripts/ki_log_zusammenfuehren.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HEADING = re.compile(r"^## (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) \| ([^|]+?) \| (.+)$", re.M)


def read_entries(folder: Path) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Liefert (Zeit, Person, Text) je Eintrag und eine Liste fehlerhafter Überschriften."""
    entries, problems = [], []
    for path in sorted(folder.glob("*/*.md")):
        text = path.read_text(encoding="utf-8")
        hits = list(HEADING.finditer(text))
        for hit, following in zip(hits, [*hits[1:], None]):
            body = text[hit.start() : following.start() if following else len(text)].strip()
            entries.append((hit[1], hit[2].strip(), body))
        problems += [
            f"{path}: {line}" for line in text.splitlines() if line.startswith("## ") and not HEADING.match(line)
        ]
    return sorted(entries, key=lambda e: e[0]), problems


def merge(folder: Path) -> tuple[int, list[str]]:
    entries, problems = read_entries(folder)
    people = ", ".join(sorted({person for _, person, _ in entries}))
    head = f"# KI-Log gesamt\n\nAutomatisch erzeugt, nicht von Hand bearbeiten.\n\n**Beteiligt:** {people}\n**Einträge:** {len(entries)}\n"
    (folder / "GESAMT.md").write_text(head + "".join(f"\n{body}\n" for _, _, body in entries), encoding="utf-8")
    return len(entries), problems


if __name__ == "__main__":
    count, problems = merge(Path(__file__).resolve().parent.parent / "ki-log")
    print(f"{count} Einträge in ki-log/GESAMT.md geschrieben")
    if problems:
        print("Überschrift nicht erkannt, bitte nach ki-log/_vorlage.md korrigieren:", *problems, sep="\n  ")
        sys.exit(1)
