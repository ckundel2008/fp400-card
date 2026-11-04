# Controller-Quelle wechseln / change controller source

**Beta: erst nach bestandener Live-Abnahme freigeben.** Integration und neuer Controller sind getrennt. Die freigegebene Integrationsadresse `ckundel2008/fp400-card` bleibt erhalten. Das neue Controller-Repository heißt `ckundel2008/fp400-controller`. Ein Quellenwechsel ändert die interne App-ID; deshalb niemals eine leere neue App anstelle der alten starten und den FP400 neu anlernen.

## Schritt für Schritt (lokale ZIP-App und bisherige GitHub-App)

1. Vollständige HA-Sicherung mit bisheriger Controller-App erstellen. Bisherige Quelle/Version und Integration notieren. Der normale Matter-Server bleibt unberührt.
2. Die Übergangsausgabe **FP400 Controller 0.2.3-beta.1** über denselben bisherigen Installationsweg installieren. Bei der lokalen ZIP-App das separat geprüfte Übergangspaket benutzen, bei der bisherigen Repository-App die dazugehörige Übergangsversion. Diese Ausgabe installiert keine Integration mehr.
3. In der **alten** App `migration_mode: export` einstellen und starten. Sie prüft und exportiert ausschließlich `/data/matter` nach `/homeassistant/fp400-migration`, danach bleibt ihr Controller angehalten. Im Protokoll die bestätigte Exportbereitschaft abwarten. Eine bereits vorhandene Exportablage wird nicht überschrieben; bei einem Konflikt zuerst Herkunft und Sicherung prüfen.
4. Die alte App ausdrücklich **stoppen** und ihren automatischen Start ausschalten. Sie bleibt für den Rückweg installiert. Sie während und nach dem Import nicht parallel starten.
5. Neue App-Quelle hinzufügen, **FP400 Controller** installieren, vor dem Start `migration_mode: import` setzen. Der Konfigurationsordner wird nur lesend eingebunden; Import und Sperre werden im neuen App-Datenverzeichnis abgewickelt. Noch keine neue Kopplung ausführen.
6. Neue App starten. Import akzeptiert nur das bekannte Manifest, unveränderte Dateiprüfsummen und ein leeres oder bereits identisch importiertes Ziel. Bei Fehlern bleibt der Start gesperrt. Kein automatisches Überschreiben bestehender anderer Kopplungsdaten.
7. Nach bestätigtem Import Verbindung und Geräteidentität über **FP400 → Konfigurieren** prüfen, Live-Tracking und eine bisherige Automation kontrollieren. Erst dann `migration_mode: none` setzen und eine neue vollständige Sicherung erstellen.
8. Alte App gestoppt und die Sicherung behalten. Die Transferablage enthält Matter-Schlüssel: nicht veröffentlichen. Erst nach bewusster Abnahme lokal kontrolliert entfernen. Die Software löscht sie nicht automatisch.

## Rückweg

Neue App stoppen und Autostart ausschalten. Alte App auf `migration_mode: none` stellen und starten. Ihr ursprünglicher `/data/matter`-Stand wurde beim Export nicht verändert. Nur einen Controller mit dieser Fabric betreiben. Änderungen, die nach dem Wechsel ausschließlich im neuen Controller entstanden sind, werden dadurch nicht in den alten zurückübertragen; im Zweifel Sicherung verwenden und prüfen, statt Daten zu mischen.

## Docker

Der neue Docker-Weg ist für Linux auf demselben Host vorgesehen. Bei einer bestehenden Docker-Installation das vorhandene persistente Matter-Verzeichnis im gestoppten Zustand sichern und weiterverwenden; nie zwei Container auf dasselbe aktive Verzeichnis zugreifen lassen. Ein automatisierter Wechsel von HA-OS-App-Daten in Docker ist in dieser Beta nicht freigegeben. Keine Live-Dateien kopieren und keine Wiederkopplung als Ersatz für einen fehlenden Export durchführen.

## English checklist

Back up HA and the old app. Install the transition build through the same old source. Set the old app to export and wait for verified readiness. Stop it and disable its autostart. Install the new app from the new repository, select import before starting, then verify logs, serial-based device mapping and live data. Reset import mode to none and make a new backup. Keep the old app stopped for rollback. Never run both fabrics concurrently and never remove/reset the ordinary HA Matter device.

For rollback, stop the new app, disable its autostart, set the old app to none and start it with its preserved original store. This does not merge post-migration changes back. The transfer holds credentials: do not upload it. App-to-Docker migration is not automated in this beta.
