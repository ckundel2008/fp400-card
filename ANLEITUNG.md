# FP400 einfach einrichten

**Testversion der neuen Einrichtung. Noch nicht als stabiles Update installieren.** Die neue Controller-Quelle ist verfügbar; die vollständige Prüfung mit HA OS und echtem FP400 steht noch aus. Eine bereits funktionierende Installation vorerst weiterverwenden. Unter Docker baut Compose aus der Quelle; ein öffentliches Registry-Image ist dafür nicht erforderlich.

## Vorbereiten

1. Eine vollständige Home-Assistant-Sicherung erstellen, einschließlich der bisherigen FP400-App, falls vorhanden.
2. Der FP400 muss in **Einstellungen → Geräte & Dienste → Matter** bereits vorhanden sein. Nicht löschen oder zurücksetzen. Andere Matter-Geräte bleiben auf ihrem bisherigen Server.
3. Die Integration **FP400** über HACS beziehungsweise den Marketplace installieren und HA neu starten. Die Karten sind enthalten; keine zusätzliche Karten-Ressource eintragen.

## Home Assistant OS

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen → FP400** öffnen.
2. Ist ein funktionierender Zusatzcontroller vorhanden, wird er weiterverwendet. Für einen vorhandenen FP400-Integrationseintrag dessen **Konfigurieren**-Dialog verwenden; keinen zweiten Eintrag anlegen.
3. Fehlt der Controller, dem Assistenten zur neuen App-Quelle folgen. Die Quelle lautet `https://github.com/ckundel2008/fp400-controller`. App-Installation und Start bewusst bestätigen. Falls HA die Quelle noch nicht kennt, führt der Dialog zunächst zum Hinzufügen der Quelle und anschließend zur Prüfung zurück.
4. Den bereits vorhandenen FP400 auswählen. Der Assistent prüft Hersteller, Produkt und Seriennummer. Eine bestehende zusätzliche Verbindung wird wiederverwendet. Nur wenn sie fehlt, die zusätzliche Kopplung ausdrücklich starten. Das Freigabefenster gilt höchstens fünf Minuten; die bisherigen Kopplungen bleiben erhalten.
5. Bei einer unklar abgeschlossenen Kopplung nicht wiederholt starten. Den Status erneut prüfen und nur den Zusatzcontroller entsprechend der Fehlermeldung neu starten. Den normalen Matter-Server unverändert lassen.
6. Nach erfolgreicher Prüfung das Dashboard bearbeiten und **Karte hinzufügen → Nach Karte → FP400 Radar** oder **FP400 Grundriss** auswählen. Die Entitäten müssen zum selben Gerät gehören. [Grundriss-Anleitung](docs/grundriss.md) · [Radar-Anleitung](docs/radar-raumausschnitt.md).

## Home Assistant als Docker-Container auf Linux

1. Die Compose-Vorlage im [Controller-Repository](https://github.com/ckundel2008/fp400-controller) verwenden. Zuerst prüfen, dass kein bisheriger Zusatzcontroller auf Port 5581 läuft. Den normalen Matter-Server behalten.
2. HA und Controller müssen auf demselben Linux-Host laufen und das Host-Netzwerk verwenden. IPv6 und Matter-Multicast müssen funktionieren. Kein Port-Forwarding ins Internet einrichten. Controller-Daten dauerhaft unter `/data/matter` speichern und sichern.
3. Den geprüften Beta-Image-Tag fest einstellen oder das Image aus diesem Teststand lokal bauen. Ein Image-Tag in der Vorlage bedeutet nicht, dass es bereits veröffentlicht wurde. Controller starten und Healthcheck prüfen.
4. In HA **FP400 hinzufügen** öffnen und den Docker-Weg wählen. Die lokale Verbindung `ws://127.0.0.1:5581/ws` wird geprüft; eine freie Serveradresse muss nicht eingegeben werden. Danach Gerät auswählen und gegebenenfalls zusätzlich koppeln wie oben.

Docker Desktop, ein Controller auf einem anderen Host und Bridge-Netzwerk sind in dieser Testversion nicht zugesichert.

## Bestehende Nutzer: nicht neu anlernen

Ein Integrationsupdate verlangt keinen Controllerwechsel. Erst für den Wechsel zur neuen App-Quelle die [Migrationsanleitung](docs/migration.md) vollständig durchgehen. Sie umfasst Export, Prüfsummen, Stoppen der alten App, Import und Rückweg. Die alte App nicht vorher deinstallieren.

## Updates und Fehler

- **Integration/Karten:** HACS oder Marketplace. Nach Dateiaustausch gegebenenfalls HA neu starten und Browser neu öffnen.
- **Controller:** HA-App-Updates beziehungsweise bewusst gewählter Docker-Tag. Zuerst Kompatibilität und Sicherung prüfen; Integration und Controller sind getrennte Komponenten.
- **Port 5581 belegt:** Bisherigen Zusatzcontroller identifizieren und wiederverwenden. Keine fremden Prozesse beenden.
- **Kein passender FP400 / mehrere Treffer:** Keine Zuordnung raten. Matter-Gerätezuordnung und Seriennummern prüfen; nichts löschen.
- **Keine Live-Daten:** Verbindung, Live-Tracking und Zeitstempel prüfen. Eine alte Position ist kein Anwesenheitsnachweis.

Die Version und die tatsächlich geprüften Funktionen stehen im [Prüfstand](PRUEFSTAND.md). Niemals Tokens, Matter-Schlüssel, Freigabecodes oder private Grundrisse in GitHub-Fehlerberichte kopieren.
