# Bilder für die Fensterszene

Raum und Landschaften im Dashboard sind selbst modelliert und mit Blender (Python-Paket `bpy`, Python 3.11) gerendert.
Für den Betrieb wird dieser Ordner nicht gebraucht, die fertigen Bilder liegen in `src/smart_classroom/static/scene/`.

    python land.py 800 600 24 summer_sun     # spring, summer, autumn, winter, snow, jeweils _sun oder _grey
    python room.py 960 540 40                # alle Fensterstellungen b00 bis b09 und r01 bis r05

Danach die PNG-Dateien aus `out/` als WebP mit Transparenz speichern.
