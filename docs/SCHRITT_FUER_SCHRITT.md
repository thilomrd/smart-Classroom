Schritt-für-Schritt-Anleitung: Smart Classroom
Diese Anleitung führt euch von der leeren SD-Karte bis zum laufenden System mit Sensoren, Ampel und Dashboard.
Ihr braucht dafür ungefähr 2–3 Stunden, davon etwa eine Stunde Wartezeit (Updates, Installation).
Arbeitet die Schritte der Reihe nach ab. Jeder Schritt hat eine Prüfung am Ende.
---
Teil A – Material
Vor dem Start prüfen, ob alles da ist:
Anzahl	Material	Hinweis
1	Raspberry Pi 4	mit Gehäuse, wenn vorhanden
1	USB-C-Netzteil 5 V / 3 A	schwächere Netzteile führen zu Fehlern
1	microSD-Karte, mind. 16 GB	Markenkarte, Klasse A1 oder A2 empfohlen
1	Kartenleser für die microSD	am Laptop
1	DHT22 (AM2302)	mit 3 oder 4 Pins
1	BME280-Modul	I2C-Version, nicht SPI
1	Steckbrett (Breadboard)	
3	LEDs: grün, gelb, rot	5 mm reicht
3	Widerstände 220 Ω	für die LEDs
1	Widerstand 4,7–10 kΩ	nur, falls der DHT22 keinen eingebauten hat
ca. 10	Jumperkabel (Buchse–Stecker oder Stecker–Stecker)	je nach Pi-Bauform
1	Laptop mit SD-Kartenleser und WLAN	zum Installieren
Prüfung: Alle Teile liegen bereit, die Netzwerkzugangsdaten (WLAN-Name und Passwort) sind bekannt.
---
Teil B – Vorbereitung am Laptop
Schritt 1: Code auf GitHub bereitstellen
Das Repo muss öffentlich sein (Anforderung der Aufgabe).
Entpackt die ZIP-Datei `smart-classroom.zip`. Ihr erhaltet den Ordner `smart-classroom`.
Öffnet ein Terminal im Ordner:
```bash
   cd smart-classroom
   ```
Repo anlegen und hochladen (mit GitHub-CLI, Anmeldung mit `gh auth login` falls nötig):
```bash
   gh repo create smart-classroom --public --source=. --remote=origin --push
   ```
Ohne `gh`: auf github.com ein leeres öffentliches Repo „smart-classroom“ anlegen, dann:
```bash
   git remote add origin https://github.com/<EUER-GITHUB-NAME>/smart-classroom.git
   git push -u origin main
   ```
Die Adresse des Repos notieren, sie brauchen wir auf dem Pi: `https://github.com/<EUER-NAME>/smart-classroom.git`
Prüfung: Die Dateien `README.md`, `pyproject.toml` und der Ordner `src/` sind auf GitHub sichtbar.
---
Teil C – Betriebssystem auf die SD-Karte
Schritt 2: Raspberry Pi Imager installieren
Auf raspberrypi.com/software den Raspberry Pi Imager für euer Betriebssystem laden und installieren.
Die microSD-Karte in den Kartenleser stecken.
Schritt 3: Image schreiben
Im Imager nacheinander wählen:
Gerät: Raspberry Pi 4
Betriebssystem: Raspberry Pi OS (other) → Raspberry Pi OS Lite (64-bit) (ohne Desktop)
Speicher: eure microSD-Karte
Dann auf Weiter klicken. Bei der Frage „Vorhandene Daten löschen?“ bestätigen.
Schritt 4: Vorkonfiguration (wichtig)
Vor dem Schreiben erscheint die Frage nach den OS-Anpassungen (Zahnrad-Symbol oder „Einstellungen bearbeiten“). Dort eintragen:
Einstellung	Wert
Hostname	`smartclass` (oder ein anderer Name, sich den merken)
Benutzername	`pi` oder euer Wunschname, z. B. `klasse`
Passwort	ein sicheres Passwort, notieren
WLAN	Name und Passwort eures WLANs, Land: Deutschland
Zeitzone	Europe/Berlin
SSH	aktivieren, Passwort-Authentifizierung
Dann schreiben lassen. Das dauert einige Minuten. Danach die Karte sicher auswerfen.
Prüfung: Der Imager meldet „Schreiben erfolgreich“.
---
Teil D – Ersteinrichtung des Pi
Schritt 5: Pi starten
Die microSD-Karte in den Pi stecken.
Den Pi per Netzteil mit Strom versorgen. Er startet automatisch.
Etwa 2 Minuten warten, bis er im WLAN ist.
Schritt 6: Per SSH verbinden
Am Laptop ein Terminal öffnen (Windows: PowerShell oder Terminal-App):
```bash
ssh <benutzername>@<hostname>.local
```
Beispiel: `ssh pi@smartclass.local`. Beim ersten Mal fragt SSH nach, ob der Fingerabdruck stimmt. Mit `yes` bestätigen, dann das Passwort eingeben.
Falls `.local` nicht funktioniert: die IP-Adresse aus dem Router-Menü holen und `ssh <benutzer>@<IP>` nutzen.
Prüfung: Die Eingabeaufforderung zeigt den Hostnamen, z. B. `pi@smartclass:~ $`.
---
Teil E – Software installieren
Ab hier alle Befehle auf dem Pi (in der SSH-Sitzung).
Schritt 7: System aktualisieren und Pakete installieren
```bash
sudo apt update
sudo apt full-upgrade -y
sudo apt install -y git swig build-essential liblgpio-dev sqlite3 mosquitto-clients
```
Das dauert einige Minuten. Die Pakete `swig`, `build-essential` und `liblgpio-dev` braucht der Build von `lgpio` in Schritt 16. Ohne sie bricht die Installation ab.
Hinweis zu libgpiod: Die Bibliothek heißt je nach Systemversion `libgpiod2` oder `libgpiod3`. Falls ihr sie braucht, sucht zuerst mit `apt-cache search libgpiod` den passenden Namen und installiert ihn.
Das Python-Paket `gpiod` installiert Schritt 16 automatisch.
Am Ende kann der Pi einen Neustart verlangen. Dann:
```bash
sudo reboot
```
Nach etwa einer Minute erneut per SSH verbinden.
Prüfung: `git --version` zeigt eine Version an.
Schritt 8: I2C für den BME280 aktivieren
```bash
sudo raspi-config nonint do_i2c 0
sudo reboot
```
Nach dem Neustart erneut verbinden.
Prüfung:
```bash
ls /dev/i2c-1
```
Die Ausgabe `/dev/i2c-1` bedeutet: I2C ist aktiv.
Schritt 9: uv installieren
uv verwaltet Python und alle Pakete für das Projekt.
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env
uv --version
```
Prüfung: `uv --version` zeigt eine Versionsnummer. Falls „Befehl nicht gefunden“: die SSH-Sitzung neu öffnen.
Schritt 10: Projekt holen
```bash
git clone https://github.com/<EUER-NAME>/smart-classroom.git ~/smart-classroom
cd ~/smart-classroom
```
Prüfung: `ls` zeigt `README.md`, `pyproject.toml`, `src`, `scripts`.
---
Teil F – Verkabelung
Schritt 11: Pi ausschalten und Strom trennen
Vor jedem Anstecken von Kabeln:
```bash
sudo shutdown -h now
```
Warten, bis die grüne LED am Pi nicht mehr blinkt (ca. 20 Sekunden). Dann das Netzteil herausziehen.
Warum: Bei Kabeln am falschen Pin kann der Pi dauerhaft beschädigt werden.
Schritt 12: Pinbelegung prüfen
Am besten mit dem Bild auf pinout.xyz vergleichen. Die Pins sind physische Nummern (1–40).
Die GPIO-Nummern (BCM) in der Tabelle unten sind die Nummern, die die Software verwendet. Die Pin-Nummer ist die Stelle am Stecker.
Pin 1 ist die Ecke oben links, wenn der Pi so liegt, dass die Stiftleiste oben und die Anschlüsse (USB, HDMI) sichtbar sind. Auf dem Pi ist die Ecke außerdem mit einem kleinen Symbol oder „1“ markiert.
Schritt 13: Sensoren und LEDs anschließen
Alle Verbindungen gemäß dieser Tabelle:
Bauteil	Kabel vom Bauteil	Pi-Pin (physisch)	Funktion
DHT22	VCC / +	Pin 1 (3,3 V)	Strom
	DATA	Pin 7	GPIO 4
	GND / –	Pin 9	Masse
BME280	VCC	Pin 17 (3,3 V)	Strom
	SDA	Pin 3	GPIO 2 (I2C-Daten)
	SCL	Pin 5	GPIO 3 (I2C-Takt)
	GND	Pin 6	Masse
LED grün	langes Bein über 220 Ω an	Pin 15	GPIO 22
LED gelb	langes Bein über 220 Ω an	Pin 13	GPIO 27
LED rot	langes Bein über 220 Ω an	Pin 11	GPIO 17
Alle LEDs	kurzes Bein (–)	Pin 14	Masse
Wichtig:
Strom für Sensoren immer 3,3 V (Pin 1 oder 17), nie 5 V.
Die Widerstände kommen zwischen den GPIO-Pin und das lange Bein der LED.
Das kurze Bein der LEDs geht über die gemeinsame Masse an Pin 14.
Beim DHT22 prüft, ob auf dem Modul ein Pull-up-Widerstand aufgelötet ist (kleiner Widerstand zwischen DATA und VCC). Falls nicht: 4,7–10 kΩ zwischen DATA und VCC einsetzen.
Bei sehr kurzen Kabeln (unter 20 cm) geht es oft auch ohne externen Widerstand. Das Programm schaltet dafür beim Start den internen Pull-up des Pi ein. Von Hand geht das mit `pinctrl set 4 pu` (ältere Systeme: `raspi-gpio set 4 pu`). Er ist schwach und ersetzt bei längeren Kabeln keinen externen Widerstand.
Beim BME280 die Beschriftung auf dem Modul beachten (VCC, GND, SCL, SDA, ggf. CSB und SDO). CSB muss mit VCC verbunden sein, damit das Modul im I2C-Modus läuft. Bei Modulen mit eingebauten Pull-ups ist nichts weiter nötig.
Prüfung: Jedes Kabel einmal nachzählen. Der Pi ist noch ausgeschaltet.
Schritt 14: Pi wieder starten und prüfen
Netzteil einstecken, Pi startet.
Erneut per SSH verbinden.
Den BME280 suchen:
```bash
   sudo i2cdetect -y 1
   ```
In der Tabelle erscheint 76 oder 77. Das ist die Adresse des BME280.
76 → in `.env` `BME280_ADDRESS=0x76`
77 → in `.env` `BME280_ADDRESS=0x77`
Nichts zu sehen → Verkabelung von SDA und SCL prüfen
---
Teil G – Konfiguration und Tests
Schritt 15: Konfiguration anlegen
```bash
cd ~/smart-classroom
cp .env.example .env
nano .env
```
In `nano` mindestens folgende Werte setzen:
Zeile	Wert
`SIMULATE=0`	echte Sensoren
`GROUP_ID=`	eure Gruppennummer, zweistellig, z. B. `08`
`BME280_ADDRESS=`	aus Schritt 14 (`0x76` oder `0x77`)
`MQTT_HOST=`	leer lassen, bis die Adresse bekannt ist
`LATITUDE=` und `LONGITUDE=`	bereits auf die Rudolf-Diesel-Fachschule Nürnberg eingestellt
Wichtig: Kommentare nur in eigenen Zeilen schreiben, nie hinter einem Wert. Sonst startet der Dienst nicht, weil systemd den Kommentar als Teil des Wertes liest.
Speichern mit Strg+O, Enter, dann beenden mit Strg+X.
Prüfung: `cat .env` zeigt die geänderten Werte (ausnahmsweise dieses `cat` verwenden, ist nur eine Kontrolle).
Schritt 16: Abhängigkeiten installieren
```bash
cd ~/smart-classroom
uv sync --extra hardware
```
Beim ersten Mal dauert das einige Minuten. Dabei wird `lgpio` aus dem Quellcode gebaut, die Ausgabe zeigt `Built lgpio`. Am Ende darf keine Fehlermeldung stehen.
Falls der Build fehlschlägt: Prüft, ob Schritt 7 vollständig lief (`swig`, `build-essential`, `liblgpio-dev`), und wiederholt dann `uv sync --extra hardware`.
Das Paket `gpiod` ist in der `pyproject.toml` eingetragen und kommt damit automatisch mit. Ihr müsst es nicht von Hand installieren.
Schritt 17: Hardware-Check
Dieser Check prüft jeden Sensor und jede LED einzeln:
```bash
uv run python scripts/hardware_check.py
```
Was passieren soll:
DHT22: Werte für Temperatur und Luftfeuchte. Mehrere „[WARTEN]“-Zeilen sind normal.
BME280: Werte für Temperatur, Luftfeuchte und Luftdruck.
LED-Ampel: Grün, dann gelb, dann rot leuchten nacheinander je 1,5 Sekunden.
Am Ende: ALLES OK.
Falls ein Test fehlschlägt, die Fehlersuche in Teil K nutzen und den Check danach wiederholen.
Schritt 18: Testlauf mit Dashboard
```bash
uv run smart-classroom
```
Auf dem Smartphone oder PC im gleichen WLAN öffnen:
`http://<hostname>.local:8000`, oder
`http://<IP-des-Pi>:8000` (IP mit `hostname -I` herausfinden)
Prüfung:
Die Messwerte erscheinen.
Die Ampel zeigt im Dashboard grün, gelb oder rot.
Im Terminal erscheinen regelmäßig Log-Zeilen.
Mit Strg+C beenden.
Schritt 19: Grenzwerte testen
Im Dashboard unter „Einstellungen“ die Luftfeuchte-Grenze für gelb vorübergehend auf einen Wert unter der aktuellen Luftfeuchte setzen, z. B. 30 %.
Prüfung:
Die Empfehlung wird gelb oder rot.
Die LED-Ampel am Pi wechselt. Die Ampel wird nach der nächsten Messung (ca. 1 Minute) aktualisiert.
Danach die Grenzwerte wieder auf 55 % (gelb) und 65 % (rot) setzen.
---
Teil H – Dauerbetrieb als Dienst
Schritt 20: Dienst installieren
```bash
bash scripts/install_service.sh
```
Nicht mit `sudo` aufrufen. Das Skript fragt bei Bedarf nach dem Passwort.
Prüfung: Die Ausgabe zeigt `active (running)`.
Schritt 21: Neustart-Test
```bash
sudo reboot
```
Nach 2 Minuten das Dashboard im Browser öffnen. Es muss ohne weiteres Zutun laufen.
Schritt 22: Start und Stopp per SSH
```bash
sudo systemctl stop smart-classroom     # stoppen
sudo systemctl start smart-classroom    # starten
systemctl status smart-classroom        # Status
journalctl -u smart-classroom -f        # Live-Log, mit Strg+C beenden
```
---
Teil I – MQTT (sobald die Adresse bekannt ist)
Schritt 23: MQTT-Adresse eintragen
In `.env` die Zeile `MQTT_HOST=` mit der Adresse des Servers füllen.
Falls der Server Zugangsdaten verlangt: `MQTT_USER` und `MQTT_PASSWORD` setzen.
Dienst neu starten:
```bash
   sudo systemctl restart smart-classroom
   ```
Schritt 24: Veröffentlichung prüfen
In einem zweiten SSH-Fenster mitlesen (`<MQTT_HOST>` durch die Adresse ersetzen, `01` durch eure Gruppennummer):
```bash
mosquitto_sub -h <MQTT_HOST> -t 'ETV2628/01/#' -v
```
Prüfung: Alle 60 Sekunden erscheinen Zeilen wie `ETV2628/01/dht22/temperatur 21.5`.
Falls die Beispiele in der Aufgabe `klasse/01/…` verwenden, `MQTT_TOPIC_PREFIX=klasse` in `.env` setzen und den Dienst neu starten.
---
Teil J – Abschlusscheckliste
Alles abhaken, bevor ihr am Marktplatz präsentiert:
[ ] Repo ist auf GitHub öffentlich und aktuell
[ ] Pi startet nach Stromausfall und Neustart selbstständig
[ ] Dashboard ist vom Smartphone und vom PC erreichbar
[ ] Hardware-Check meldet „ALLES OK“
[ ] Ampel wechselt bei geänderten Grenzwerten
[ ] Diagramm zeigt Verlauf, Auswertung zeigt Statistik
[ ] Wetter wird angezeigt (Internetverbindung des Pi vorausgesetzt)
[ ] MQTT-Nachrichten kommen an (sobald die Adresse vorliegt)
[ ] Ordner `ki-log/` enthält eure KI-Unterhaltungen
[ ] Jede Person im Team kann Start, Stopp und Update per SSH erklären
---
Teil K – Fehlersuche
Die ausführliche Tabelle steht in der `README.md` (Abschnitt „Fehlersuche“). Die häufigsten Fälle:
Symptom	Erste Maßnahme
SSH geht nicht	Pi im selben WLAN? Mit IP statt `.local` versuchen
Pi startet nicht	Netzteil wechseln (5 V / 3 A), SD-Karte prüfen
`i2cdetect` zeigt nichts	I2C-Schritt 8 wiederholen, SDA und SCL vertauscht?
DHT22 „sensor not found“	Kein Signal am Pi: Kabel an Pin 7 (DATA), Pin 1 (VCC) und Pin 9 (GND) prüfen, sitzen alle fest?
DHT22 „ohne Antwort nach 3 Versuchen“	Pull-up-Widerstand, Kabellänge, Pin 7 prüfen
`lgpio` lässt sich nicht bauen	`swig`, `build-essential` und `liblgpio-dev` installieren, dann `uv sync --extra hardware` wiederholen
„gpiod … not found“	`uv sync --extra hardware` erneut ausführen
LED leuchtet nicht	Polung (langes Bein zum Widerstand, Pin prüfen), Pin 14 als Masse
Dienst startet nicht, Log zeigt `ValueError`	In `.env` Kommentare hinter Werten entfernen (nur in eigenen Zeilen erlaubt)
Dashboard zeigt keine Werte	`journalctl -u smart-classroom -n 50` lesen
Wetter nicht verfügbar	Internetzugang des Pi prüfen
Niemals bei eingeschaltetem Pi Kabel umstecken. Immer erst herunterfahren und Strom trennen.
