# Prüfstand – isolierte Einrichtung 1.5.0b1 / Controller 0.3.0-beta.1

Stand 04.11.2026. Die stabile Installation wurde nicht umgestellt. Der folgende historische Prüfstand gehört zur veröffentlichten 1.4.1; er ist keine Abnahme des neuen Einrichtungswegs.

## Neue Einrichtung: technischer Beta-Stand

- Integration und Controller getrennt. Keine installierbare HA-App oder zweite Integrationskopie im HACS-/Marketplace-Repository. Neuer Controller ohne Installer und mit Linux-Docker-Betrieb ohne Supervisor.
- Geführte Wiederverwendung, HA-OS-Appinstallation, Docker-Einrichtung, ausdrückliche Kopplung, Statusanzeige und persistente Sperre unklarer Kopplungen implementiert. Recovery verlangt erst einen beobachteten gestoppten Controller und anschließend einen leeren, kompatiblen Controller; kein automatisches Wiederholen.
- Automatisierte Tests verwenden HA-/Transport-Stubs. Gegencheck gleicht Supervisor-Aufrufe mit Core 2026.9 und aiohasupervisor sowie Commissioning-Parameter mit dem gepinnten Matter.js-Server 1.5.2 ab. Dabei gefundene API- und Wiederverwendungsfehler wurden korrigiert.
- Frischer Gesamtstand: 104 JavaScript-Tests und 65 Python-Tests bestanden (Einrichtungsdialog 23, Guided Setup 14, Knotenaktualisierungen 11, Zonennamen 17). Der CI-Aufruf führt die 14 Guided-Tests tatsächlich aus; der fehlende Test-Einstiegspunkt wurde im Gegencheck erkannt und ergänzt. Syntaxprüfung mit Python 3.13 bestanden. Hassfest-Befunde zu optionaler Supervisor-Abhängigkeit und URL-Platzhaltern wurden anschließend ebenfalls korrigiert.
- Versionsübergreifender Dateitest: bisherige Exportimplementierung → neue Importimplementierung erhält binäre Beispieldaten und die alte Quelle. Das ist keine Prüfung realer Matter-Schlüssel oder eines echten Gerätewechsels.
- Neuer Controller: 28 Node-Tests bestanden. [CI-Lauf 41808314322](https://github.com/ckundel2008/fp400-controller/actions/runs/41808314322) erfolgreich: AMD64- und ARM64-Images gebaut; AMD64-Docker-Test mit leerem Controller, Healthcheck, API-Schema und Neustart mit persistentem Volume bestanden. Kein Registry-Image veröffentlicht; Compose baut lokal aus der Quelle.
- Übergangsausgabe 0.2.3-beta.1: 143 Node-Tests seriell und 44 Python-Tests unter 3.13 bestanden. Ein paralleler Lauf zeigte einen nicht reproduzierten Karten-Testfehler; kein Wechsel auf echte Controllerdaten erfolgt.

**Noch offen und Voraussetzung für die breite Freigabe:** HA-OS-Neuinstallation mit echtem Supervisor, neue zusätzliche FP400-Kopplung, realer Quellenwechsel samt Neustart und Rückweg sowie Browser-Abnahme des neuen Dialogs. ARM64 ist ein Image-Build, kein ARM64-Hardwaretest. Der Docker-Smoke-Test hat keine realen Sensoren. Die normale HACS-Version wird durch diesen Entwicklungsstand nicht automatisch ersetzt.

## Historischer Stand: Integration 1.4.1 / FP400 Controller 0.2.2

Stand: 25.10.2026. Diese Übersicht trennt automatisierte Prüfungen, Browserprüfung und reale Hardwaretests. Ein bestandener älterer Hardwaretest ist keine Abnahme neuer Funktionen.

## Raumrasterkorrektur 1.4.1

Das Raumrechteck mit seinem Raster und den Meterangaben bleibt gerade. Sensorposition und Sensordrehung richten Sensor, Zonen, Bereiche und Personen im Raum aus. Beim ausdrücklichen Start von **Bereiche bearbeiten** erscheinen zusätzlich die tatsächlichen Sensorzellen; bei schräger Montage können diese diagonal im Raum liegen. Gespeicherte Zellen und die vollständige Radaransicht behalten ihr bisheriges Verhalten.

**150 JavaScript-Tests und 44 Python-Tests bestanden.** Der neue Regressionstest scheiterte vor der Korrektur am fehlenden eigenständigen Raumraster und besteht nachher bei −45°, 0°, 45° und 90°. Die vorhandenen Tests prüfen außerdem:

- Rückrechnung von Zeigerpositionen und Tastatureingaben in die ursprünglichen Sensorzellen.
- Eingabegrenzen am Raumausschnitt und Erhalt unsichtbarer Originalzellen beim Speichern.
- Getrennte Zonen- und Namensentwürfe, Konflikte und ausstehende Sensorbestätigungen.
- Fehlende, veraltete oder widersprüchliche Positionsdaten; keine Targetaktion auf unzuverlässiger Grundlage.
- Kompatibilität bestehender Karten und der früheren Grundriss-Testkartentypen.
- Identische Frontenddateien für HACS und die gebündelte App sowie aktuelle Paketmanifeste und Anleitungen.

**Chrome-Simulation bestanden:** 8 × 10 m, Sensor oben links, −45° als ausdrücklich angenommene diagonale Blickrichtung. Raumlinien und Meterangaben bleiben gerade; Sensor, Beispielzonen und Beispielperson werden passend transformiert. Bearbeitungsstart, Abbrechen und die neue Editorbeschriftung wurden geprüft. Dabei keine Browserfehler und keine Sensor-Dienstaufrufe. Die Simulation verwendet ausschließlich erfundene Daten.

Ein Pfeil, der nur den Montageort markiert, belegt keine Blickrichtung. Raummaße, Montageort und Blickrichtung müssen zum realen Raum passen.

## Frühere reale Prüfungen

### Sitztest mit einer echten Person – bestanden (historisch)

Die bereits veröffentlichten Bilder zeigen den früheren Sitztest, keine Eckmontage und keine Abnahme der Raumrasterkorrektur:

![Historischer Sitztest: Radarkarte](docs/images/04-radar-sitztest-echt.jpg)

![Historischer Sitztest: Sofa-Belegung](docs/images/05-sofa-belegung-echt.jpg)

Historische Sitz- und Gangtests mit einem echten FP400 sind abgeschlossen. Eine frühere stabile Ausgabe wurde einschließlich Controller-Update und Home-Assistant-Neustart geprüft: gespeicherte Zusatzkopplung wieder online, Zusatzintegration geladen, neue Positionsmeldung und unveränderte Zonen, Namen, Bereiche und Dashboard-Konfigurationen. Diese Ergebnisse gelten für den damals geprüften Stand und ersetzen keine physische Abnahme der Raumrasterkorrektur 1.4.1.

## Verbleibende Grenzen

- Version 1.4.1 wurde vor Veröffentlichung nicht mit einer physischen Eckmontage auf Home Assistant abgenommen.
- Räumliche Genauigkeit und Ausrichtung müssen vor Ort kalibriert werden.
- Mehrere echte FP400 in derselben Grundrisskarte und eine vollständige iPhone-Touchabnahme bleiben offen.
- ARM64-Hardware wurde nicht geprüft.
- Überlappende Sensoren können dieselbe Person mehrfach darstellen. Es gibt keine gemeinsame Personenidentität, sichere Gesamtpersonenzahl oder Tier-/Babyklassifizierung.
- Gespeicherte Zonen sind keine Live-Belegungsanzeige. Die Karten unterscheiden Positionsdaten von Belegungszuständen.

## Update und Erhalt bestehender Daten

App 0.2.2 bündelt Integration 1.4.1. Controller, App-Slug, Ports und Kopplungsspeicher werden durch diese Ausgabe nicht geändert. Ein App-Update allein ersetzt die installierte Integration nicht.

Vor dem Update eine HA-Sicherung einschließlich der Controller-App erstellen. Integration über HACS aktualisieren oder die mitgelieferte Integration ausdrücklich im Einrichtungsdialog installieren. Danach HA neu starten und die Browserseite beziehungsweise Companion-App vollständig neu öffnen. Den bestehenden Integrationseintrag und die gespeicherte FP400-Kopplung weiterverwenden; keine Geräte neu anlernen.

Die Veröffentlichung erfolgt über die bestehenden Paket-, HACS- und Hassfest-Prüfungen. Deren endgültiges Ergebnis ist beim jeweiligen Release-Commit unter GitHub Actions einsehbar.

