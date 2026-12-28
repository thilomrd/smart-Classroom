# Smart Classroom – Raumüberwachung mit Raspberry Pi

Ein Raspberry Pi misst **Temperatur, Luftfeuchte und Luftdruck** mit zwei Sensoren (DHT22 und BME280),
speichert die Werte langfristig, zeigt sie in einem Dashboard (Smartphone und PC), wertet sie aus,
gibt über eine **LED-Ampel** eine Lüftungsempfehlung, zeigt das Wetter von Open-Meteo an und
publiziert die rohen Messwerte per MQTT.

Der Pi läuft **headless** (ohne Bildschirm). Gesteuert wird er per SSH und über den Browser.

> **Neu hier?** Die ausführliche Schritt-für-Schritt-Anleitung (Material, SD-Karte, Verkabelung, Tests) steht in [`docs/SCHRITT_FUER_SCHRITT.md`](docs/SCHRITT_FUER_SCHRITT.md).

---

## Inhalt

1. [Funktionen im Überblick](#funktionen-im-überblick)
2. [Hardware und Verkabelung](#hardware-und-verkabelung)
3. [Schnellstart auf einem frischen Raspberry Pi](#schnellstart-auf-einem-frischen-raspberry-pi)
4. [Konfiguration (.env)](#konfiguration-env)
5. [Betrieb: starten, stoppen, Logs, Updates per SSH](#betrieb-starten-stoppen-logs-updates-per-ssh)
6. [Ohne Hardware testen (Simulation am Laptop)](#ohne-hardware-testen-simulation-am-laptop)
7. [MQTT-Publikation](#mqtt-publikation)
8. [Lüftungsempfehlung](#lüftungsempfehlung)
9. [Speicherung und Recherche](#speicherung-und-recherche)
10. [Projektstruktur](#projektstruktur)
11. [Fehlersuche](#fehlersuche)
12. [Offene Punkte](#offene-punkte)

---

## Funktionen im Überblick

| Anforderung aus der Aufgabe | Umsetzung |
|---|---|
| Temperatur und Luftfeuchte mit zwei Sensoren | DHT22 und BME280 werden parallel gelesen (`sensors.py`) |
| Headless-Betrieb | systemd-Dienst startet automatisch nach dem Booten, kein Display nötig |
| Weboberfläche für Smartphone/PC | Responsives Dashboard unter `http://<pi-ip>:8000` (`static/index.html`) |
| Langfristige Speicherung und Diagramme | SQLite-Datenbank, Diagramm mit Rohdaten (bis 48 h) oder Stundenmittel (bis 1 Jahr) |
| Analyse der Messreihen | Mittelwert, Median, Min/Max, Standardabweichung, Trend pro Stunde, Anteil über Grenzwert (`analysis.py`) |
| Lüftungsempfehlung per LED-Ampel + Dashboard | Grün/Gelb/Rot aus einstellbaren Grenzwerten, die man im Dashboard ändern kann |
| Wetterdaten über API | Open-Meteo (`weather.py`), ohne API-Schlüssel |
| Rohe Messwerte an MQTT senden | Topic-Schema `ETV2628/<ID>/<sensor>/<messwert>` (`mqtt_publisher.py`) |
| Wartung und Start/Stopp über SSH | `systemctl`, `journalctl`, `scripts/update.sh` |
| Code auf GitHub, README mit Anleitung, uv | Dieses Repo; Installation komplett mit `uv` |

---

## Hardware und Verkabelung

**Benötigt:** Raspberry Pi 4, USB-C-Netzteil (5 V / 3 A), microSD-Karte (ab 16 GB), DHT22, BME280-Modul,
3 LEDs (grün, gelb, rot) mit je ca. 220 Ω Vorwiderstand, Jumperkabel, Steckbrett.

Pinnummern sind die **physischen Pins** (Stecker-Nummerierung), nicht die GPIO-Nummern.

| Bauteil | Anschluss | Physischer Pin am Pi | GPIO (BCM) |
|---|---|---|---|
| DHT22 | VCC (+) | Pin 1 (3,3 V) | – |
| DHT22 | DATA | Pin 7 | GPIO 4 |
| DHT22 | GND (–) | Pin 9 | – |
| BME280 | VCC | Pin 17 (3,3 V) | – |
| BME280 | SDA | Pin 3 | GPIO 2 (SDA) |
| BME280 | SCL | Pin 5 | GPIO 3 (SCL) |
| BME280 | GND | Pin 6 | – |
| LED grün | über 220 Ω an | Pin 15 | GPIO 22 |
| LED gelb | über 220 Ω an | Pin 13 | GPIO 27 |
| LED rot | über 220 Ω an | Pin 11 | GPIO 17 |
| LEDs (Minus) | gemeinsamer GND | Pin 14 | – |

Hinweise:
- **3,3 V verwenden, nicht 5 V**, für DHT22 und BME280.
- Viele DHT22-Module haben einen Pull-up-Widerstand bereits eingebaut. Falls nicht: 4,7–10 kΩ zwischen DATA und VCC.
- Die BME280-Adresse ist `0x76` oder `0x77` (je nach Modul). Mit `i2cdetect` prüfen (siehe Fehlersuche).
- Die LEDs sitzen mit Vorwiderstand in Reihe zwischen GPIO-Pin und GND.

---

## Schnellstart auf einem frischen Raspberry Pi

### 1. Betriebssystem aufspielen

Mit dem **Raspberry Pi Imager** Raspberry Pi OS (64 Bit, Lite, ohne Desktop) auf die SD-Karte schreiben.
Im Imager vorher festlegen: **Hostname**, **Benutzername und Passwort**, **WLAN** und **SSH aktivieren**.

### 2. Per SSH verbinden

```bash
ssh <benutzername>@<hostname>.local
```

### 3. System aktualisieren und Pakete installieren

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git swig build-essential liblgpio-dev
```

### 4. I2C aktivieren (für den BME280)

```bash
sudo raspi-config nonint do_i2c 0
sudo reboot
```

Nach dem Neustart wieder per SSH verbinden.

### 5. uv installieren

[uv](https://docs.astral.sh/uv/) verwaltet Python und alle Pakete.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env     # oder die SSH-Sitzung neu öffnen
uv --version
```

### 6. Projekt holen

```bash
git clone https://github.com/<GITHUB-USER>/<REPO>.git ~/smart-classroom
cd ~/smart-classroom
```

### 7. Konfiguration anlegen

```bash
cp .env.example .env
nano .env
```

Mindestens anpassen: `GROUP_ID` (zweistellig, z. B. `08`) und – sobald bekannt – `MQTT_HOST`.
Die übrigen Werte passen für die Verkabelung oben. Speichern mit `Strg+O`, Beenden mit `Strg+X`.

### 8. Abhängigkeiten installieren

```bash
uv sync --extra hardware
```

Der Zusatz `--extra hardware` installiert die Pakete für Sensoren und GPIO. Das dauert beim ersten Mal etwas.

### 9. Erster Test im Vordergrund

```bash
uv run smart-classroom
```

Im Browser auf dem Smartphone oder PC öffnen: `http://<hostname>.local:8000` oder `http://<IP-des-Pi>:8000`.
Mit `Strg+C` beenden.

Falls ein Sensor fehlt, steht das im Log (siehe [Fehlersuche](#fehlersuche)).

### 10. Als Dienst einrichten (startet nach jedem Booten)

```bash
bash scripts/install_service.sh
```

**Wichtig:** ohne `sudo` aufrufen, das Skript fragt selbst nach dem Passwort, wenn nötig.
Danach läuft Smart Classroom im Hintergrund, auch nach einem Neustart des Pi.

---

## Konfiguration (.env)

Alle Einstellungen stehen in der Datei `.env` (Vorlage: `.env.example`). Nach Änderungen den Dienst neu starten:
`sudo systemctl restart smart-classroom`.

| Variable | Standard | Bedeutung |
|---|---|---|
| `SIMULATE` | `0` | `1` = ohne Sensoren testen (Zufallswerte) |
| `GROUP_ID` | `01` | Gruppennummer, zweistellig – wird im MQTT-Topic verwendet |
| `SAMPLE_INTERVAL_S` | `60` | Messintervall in Sekunden |
| `RETENTION_DAYS` | `365` | Wie lange Rohdaten gespeichert bleiben (mindestens 30 Tage, kleinere Werte werden angehoben) |
| `DHT22_PIN` | `4` | GPIO-Nummer des DHT22 |
| `BME280_ADDRESS` | `0x76` | I2C-Adresse des BME280 (manche Module: `0x77`) |
| `TRAFFIC_LIGHT` | `1` | LED-Ampel aktiv (`0` = aus) |
| `LED_GREEN_PIN` / `LED_YELLOW_PIN` / `LED_RED_PIN` | `22` / `27` / `17` | GPIO-Pins der Ampel |
| `MQTT_HOST` | – | Adresse des MQTT-Servers; leer = keine Publikation |
| `MQTT_PORT` | `1883` | Port des MQTT-Servers |
| `MQTT_USER` / `MQTT_PASSWORD` | – | Zugangsdaten, falls der Server sie verlangt |
| `MQTT_TOPIC_PREFIX` | `ETV2628` | Präfix der Topics (siehe [Offene Punkte](#offene-punkte)) |
| `LATITUDE` / `LONGITUDE` | `49.4655` / `11.0973` | Standort für Wetter und Sonnenstand (Standard: Rudolf-Diesel-Fachschule Nürnberg). Der Ort aus den Einstellungen im Dashboard hat Vorrang |
| `SENSOR_ALTITUDE_M` | `315` | Höhe des Sensors in Metern (Näherung für 90489 Nürnberg), für die Umrechnung des Luftdrucks |
| `WEATHER_REFRESH_S` | `600` | Wie oft Wetterdaten abgefragt werden |
| `HTTP_PORT` | `8000` | Port des Dashboards |
| `DB_PATH` | `data/smart_classroom.db` | Speicherort der Datenbank |

**Grenzwerte für die Ampel** müssen nicht in der Datei stehen: Sie werden im Dashboard unter
„Einstellungen“ eingestellt und in der Datenbank gespeichert.

---

## Betrieb: starten, stoppen, Logs, Updates per SSH

```bash
sudo systemctl start smart-classroom      # starten
sudo systemctl stop smart-classroom       # stoppen
sudo systemctl restart smart-classroom    # neu starten (z. B. nach .env-Änderung)
systemctl status smart-classroom          # Status anzeigen
journalctl -u smart-classroom -f          # Live-Log (mit Strg+C beenden)
journalctl -u smart-classroom -n 100      # letzte 100 Log-Zeilen
```

Updates vom GitHub-Repo einspielen (holt Code, aktualisiert Pakete, startet neu):

```bash
cd ~/smart-classroom
bash scripts/update.sh
```

Dienst dauerhaft deaktivieren (startet dann nicht mehr nach dem Booten):

```bash
sudo systemctl disable --now smart-classroom
```

---

## Ohne Hardware testen (Simulation am Laptop)

So lässt sich alles ausprobieren, ohne dass ein Pi oder Sensoren vorhanden sind.

```bash
# Laptop mit uv
uv sync
cp .env.example .env          # in .env: SIMULATE=1 setzen
uv run smart-classroom        # Dashboard: http://localhost:8000
```

Im Simulationsmodus liefern beide Sensoren Zufallswerte, die Ampel wird nur im Log angezeigt, und
es wird nichts publiziert, solange `MQTT_HOST` leer ist.

### Tests ausführen

```bash
uv run pytest
```

Die Tests prüfen Statistik, Trend, Lüftungslogik, Speicherung, Grenzwerte, Fehlertoleranz
(ein ausgefallener Sensor stoppt nicht das System), MQTT-Topics und die Web-API.

---

## MQTT-Publikation

Jede Messung wird als einzelnes Topic mit der Zahl als Payload gesendet (QoS 1):

```
ETV2628/<ID>/<sensor>/<messwert>
```

Beispiel für Gruppe 01:

| Topic | Payload |
|---|---|
| `ETV2628/01/dht22/temperatur` | `21.5` |
| `ETV2628/01/dht22/luftfeuchte` | `48.2` |
| `ETV2628/01/bme280/temperatur` | `21.7` |
| `ETV2628/01/bme280/luftfeuchte` | `47.9` |
| `ETV2628/01/bme280/luftdruck` | `1013.2` |

Die Verbindung wird im Hintergrund aufgebaut und bei Abbruch automatisch erneuert. Ist der Server gerade nicht
erreichbar, läuft die Messung trotzdem weiter und speichert lokal.

Mit einem MQTT-Client zum Testen mitlesen (z. B. `mosquitto_sub`, Paket `mosquitto-clients`):

```bash
mosquitto_sub -h <MQTT_HOST> -t 'ETV2628/01/#' -v
```

---

## Lüftungsempfehlung

Die Ampel bewertet den Mittelwert der aktuellen Messungen (Temperatur und Luftfeuchte beider Sensoren):

| Ampel | Bedeutung | Auslöser (Standardwerte) |
|---|---|---|
| 🟢 Grün | Raumluft in Ordnung | keine Grenze überschritten |
| 🟡 Gelb | Bald lüften | Luftfeuchte ≥ 55 % oder Temperatur ≥ 25 °C |
| 🟡 Gelb | Zu kalt – Fenster schließen | Temperatur ≤ 18 °C bei unauffälliger Luftfeuchte |
| 🔴 Rot | Jetzt lüften | Luftfeuchte ≥ 65 % oder Temperatur ≥ 28 °C |

**Kein Flackern an der Grenze (Hysterese):** Eine Farbe geht genau an der eingestellten Grenze an, aber erst mit etwas
Abstand wieder aus: 2 Prozentpunkte bei der Luftfeuchte, 0,5 °C bei der Temperatur. Rot kommt also ab 65 % und endet erst unter 63 %.
Nach geänderten Grenzwerten gilt sofort die neue Einstellung.

**Sensorausfall:** Liefert drei Messrunden lang kein Sensor Werte (bei 60 s Messabstand etwa zwei bis drei Minuten), geht die LED-Ampel aus und das
Dashboard zeigt „Sensorausfall“. Sobald wieder ein Sensor misst, läuft alles von selbst weiter.
Fällt nur ein Sensor aus, zählt der andere.

**Außenluft:** Bei Gelb oder Rot vergleicht das Dashboard den Raum zusätzlich mit dem aktuellen Wetter:

- Es warnt, wenn es draußen nicht kühler ist oder die Außenluft nicht weniger Wasser enthält (absolute Feuchte in g/m³).
- Es nennt die Lüftungsdauer: 5 Minuten unter 5 °C, 10 Minuten unter 15 °C, sonst 20 Minuten. Mit Warnung höchstens 10 Minuten, und höchstens 5, wenn Lüften gegen keinen der Auslöser hilft.
- Die LED-Ampel und ihre Farbe folgen weiterhin nur den einstellbaren Grenzwerten. Ohne Internet gelten nur die Raumwerte.

Das Dashboard zeigt dazu ein gerendertes Klassenzimmerfenster: Bei Grün bleibt es zu, bei Gelb geht ein Flügel einen
Spalt auf, bei Rot öffnen sich beide Flügel. Ist es zu kalt, schließt es sich.
Der Blick nach draußen stellt sich selbst ein:

- **Wetter:** Regen, Schneefall, Nebel und Wolken kommen von Open-Meteo. Schnee liegt nur, wenn es schneit oder eine Schneedecke gemeldet wird.
- **Jahreszeit:** nach dem Datum (Winter ab 1.12., Frühling ab 1.3., Sommer ab 1.6., Herbst ab 1.9.).
- **Licht:** nach dem berechneten Sonnenstand am eingestellten Ort, mit Abendrot und Nacht.

### Tagesplan: lüften und heizen

`planner.py` erstellt aus der Vorhersage, den Raumwerten und den Grenzwerten einen Plan (Seite „Wetter“):

| Lage | Lüften | Heizen |
|---|---|---|
| Kühler Tag | in den mildesten, trockenen zwei Stunden (meist mittags) | ab der Stunde, in der es deutlich kälter wird |
| Milder Tag, kalter Abend | mittags | ab der Stunde, in der es unter 15 °C fällt (Heizgrenze) |
| Heißer Tag | in den kühlsten Stunden, danach abdunkeln | aus |

Regen (ab 0,3 mm oder 60 % Wahrscheinlichkeit) und Wind (ab 45 km/h) verschieben die Lüftungszeit. Am Abend gilt der Plan für den nächsten Tag.
Die Heizung wird nicht geschaltet, es ist nur eine Empfehlung.

Die Grenzwerte lassen sich im Dashboard ändern. Das Programm prüft, dass gelb unter rot liegt.
Die Begründung zeigt das Dashboard gleich mit an (z. B. „Luftfeuchte 68 % ≥ 65 % (Rot-Grenze)“).

---

## Luftdruck auf Meereshöhe

Der BME280 misst den Druck am Standort. Wetterdienste geben ihn auf Meereshöhe umgerechnet an, damit Orte vergleichbar sind.
Das Dashboard rechnet deshalb um (Standardatmosphäre, `h` = `SENSOR_ALTITUDE_M`):

$$p_0 = \frac{p}{\left(1 - \frac{h}{44330}\right)^{5{,}255}}$$

Beispiel: 977,7 hPa gemessen in 315 m Höhe ergeben rund 1015 hPa. In der Datenbank und per MQTT bleibt der Rohwert erhalten.
Weicht der Wert dauerhaft vom angezeigten Wert des Wetterdienstes ab, die Höhe anpassen: 10 m entsprechen etwa 1,2 hPa.

## Speicherung und Recherche

**Gewählt: SQLite** (Datei `data/smart_classroom.db`).

Begründung für die Schule:
- Läuft ohne Serverdienst, eine einzige Datei, im Python-Paket bereits enthalten.
- Bei einem Messwert pro Minute und Größe sind das rund 0,5 Mio. Zeilen pro Jahr und Größe. Das ist für SQLite unproblematisch.
- Zeitreihen werden mit Index auf `(Messgröße, Zeit)` schnell gelesen, Diagramme über Stundenmittel.

Vergleich mit Alternativen:

| Lösung | Vorteil | Nachteil hier |
|---|---|---|
| **SQLite** (gewählt) | Einfach, eine Datei, keine Zusatzdienste | Keine Zeitreihen-Funktionen wie Downsampling per Abfrage (lösen wir in Python) |
| InfluxDB | Speziell für Zeitreihen, Grafana-Anbindung | Eigener Server, mehr Speicher und Pflege auf dem Pi |
| RRDtool | Sehr klein und stabil, Speicher fester Größe | Umständliche Auswertung, feste Auflösung |
| CSV-Dateien | Sehr einfach | Schlechte Abfragen, kein Index |

Ein Export der Daten ist mit jedem SQLite-Werkzeug möglich (Paket `sqlite3`: `sudo apt install sqlite3`), z. B.:

```bash
sqlite3 -header -csv data/smart_classroom.db "SELECT datetime(ts,'unixepoch','localtime') AS zeit, sensor, metric, value FROM measurements;" > export.csv
```

---

## Projektstruktur

```
smart-classroom/
├── README.md                 diese Anleitung
├── pyproject.toml            Abhängigkeiten (uv), Einstiegspunkt
├── .env.example              Vorlage für die Konfiguration
├── src/smart_classroom/
│   ├── main.py               startet Messschleife und Webserver
│   ├── config.py             liest die Einstellungen aus .env
│   ├── sensors.py            DHT22, BME280, Simulator
│   ├── collector.py          Messschleife: lesen, speichern, publizieren, bewerten
│   ├── analysis.py           Statistik, Trend, Lüftungslogik (reine Funktionen)
│   ├── storage.py            SQLite-Speicher und Grenzwerte
│   ├── mqtt_publisher.py     MQTT-Publikation
│   ├── weather.py            Wetter und Vorhersage von Open-Meteo, Ortssuche
│   ├── planner.py            Tagesplan: wann lüften, wann heizen
│   ├── traffic_light.py      LED-Ampel
│   ├── web.py                JSON-API
│   └── static/               Dashboard: index.html, style.css, app.js, scene.js (Fensterszene),
│                             scene/ (mit Blender gerenderte Bilder), vendor/ (Chart.js und Schriften, läuft ohne Internet)
├── tests/                    automatische Tests
├── deploy/smart-classroom.service   systemd-Dienst
├── scripts/
│   ├── install_service.sh    richtet den Dienst ein
│   └── update.sh             Update und Neustart
└── ki-log/                   KI-Unterhaltungen (Pflicht laut Aufgabe), je Person ein Ordner
```

---

## Fehlersuche

| Problem | Prüfen / Lösen |
|---|---|
| Dashboard nicht erreichbar | `systemctl status smart-classroom`; IP mit `hostname -I` ermitteln; Port 8000 |
| „DHT22 konnte nicht initialisiert werden“ | Verkabelung (DATA an GPIO 4, Pin 7); Pull-up-Widerstand; `uv sync --extra hardware` ausgeführt? |
| DHT22 „ohne Antwort nach 3 Versuchen“ | Einzelne Lesefehler fängt das Programm selbst ab. Häufig: zu lange Kabel, fehlender Pull-up, zu schwache Stromversorgung |
| „BME280 konnte nicht initialisiert werden“ | I2C aktiv (`sudo raspi-config nonint do_i2c 0`)? `sudo i2cdetect -y 1` zeigt `76` oder `77`? Adresse in `.env` anpassen |
| Keine MQTT-Nachrichten | `MQTT_HOST` gesetzt? Log prüfen: `journalctl -u smart-classroom -n 50` |
| Ampel leuchtet nicht | Zeigt das Dashboard „Sensorausfall“, zuerst die Sensoren prüfen. Sonst: LED-Polung (langes Bein = Plus, zum GPIO-Pin), Vorwiderstand, Pins in `.env` |
| Wetter „nicht verfügbar“ | Internetverbindung des Pi prüfen; das Dashboard läuft trotzdem weiter |
| Dienst startet nicht | `journalctl -u smart-classroom -n 100` zeigt den Grund; nach `.env`-Änderung `restart` |
| Nach Update Fehler | `uv sync --extra hardware` erneut ausführen, dann `restart` |

---

## Offene Punkte

Diese Punkte sind in der Aufgabe noch offen oder widersprüchlich und sollten geklärt werden:

- **MQTT-Server-Adresse:** wird laut Aufgabe noch bekannt gegeben. Bis dahin `MQTT_HOST` leer lassen.
- **Topic-Präfix:** Die Vorgabe lautet `ETV2628/<ID>/<sensor>/<messwert>`, die Beispiele nennen jedoch `klasse/01/...`.
  Umgesetzt ist die Vorgabe `ETV2628`. Falls die Beispiele gelten, nur `MQTT_TOPIC_PREFIX=klasse` setzen.
- **Gruppennummer:** `GROUP_ID` in `.env` eintragen.
- **Hardware nicht getestet:** Die Sensor- und GPIO-Anbindung ist ohne echten Pi nicht ausprobiert, nur die Logik und die Web-API.
  Beim ersten Start am Pi zuerst `uv run smart-classroom` im Vordergrund nutzen und die Log-Ausgaben prüfen.
