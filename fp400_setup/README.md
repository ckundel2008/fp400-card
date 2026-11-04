# FP400 Controller – Übergang / Transition 0.2.3-beta.1

## Deutsch

Diese Beta dient bestehenden Installationen der lokalen ZIP-App und der bisherigen GitHub-App als Übergang zum eigenständigen Repository `https://github.com/ckundel2008/fp400-controller`. Sie betreibt den alten Controller bis zum manuellen Wechsel weiter. Die FP400-Integration wird über HACS verwaltet; diese App installiert sie nicht. Den normalen Matter-Server und seine Geräte unverändert lassen und den FP400 nicht neu koppeln.

1. Ein vollständiges Home-Assistant-Backup einschließlich der alten FP400-App und ihrer Daten erstellen und prüfen. `network_interface` und die bisherigen Autostart- und Watchdog-Einstellungen notieren. Alte App nicht deinstallieren.
2. Die alte App auf diese Übergangsversion aktualisieren. Bei einer GitHub-App die Beta nur aus einer ausdrücklich bereitgestellten Quelle installieren. Bei einer lokalen ZIP-App vor dem Austausch die bisherigen App-Quelldateien sichern und als Administrator den Inhalt von `fp400-app.zip` im lokalen App-Verzeichnis `fp400_setup` ersetzen; App-Katalog neu laden und App neu erstellen/aktualisieren. Der beiliegende Erstinstallationshelfer überschreibt bestehende Dateien bewusst nicht. App-Daten nicht löschen. Ohne bereitgestellte Beta ist dieser Schritt nicht möglich.
3. In der alten App Watchdog deaktivieren, `migration_mode: export` setzen und die App neu starten. Der Controller bleibt nach dem Export angehalten. Im Protokoll muss „Export vollständig geprüft“ stehen. Bei Fehlern abbrechen und die Sicherung behalten.
4. Alte App stoppen und Autostart sowie Watchdog deaktiviert lassen. Erst danach fortfahren. Niemals beide Controller gleichzeitig starten.
5. In Einstellungen → Apps → App-Store → Repositories `https://github.com/ckundel2008/fp400-controller` hinzufügen und die neue Controller-App installieren. Vor ihrem ersten Start die bisherige `network_interface` übernehmen und `migration_mode: import` setzen. Nur starten, wenn die alte App gestoppt ist.
6. Der Import liest den geschützten lokalen Transfer `/config/fp400-migration` (in der App `/homeassistant/fp400-migration`), prüft ihn und startet anschließend den neuen Controller. Im Protokoll „Kopplungsdaten geprüft übernommen“ und anschließend die Verbindung prüfen. `migration_mode` auf `none` zurückstellen. FP400, Zonen und Live-Tracking prüfen; nicht neu koppeln. Die Integration separat über HACS verwalten.
7. Die alte App für den Rückweg installiert und gestoppt lassen. Bei Rückkehr erst die neue App stoppen und ihren Autostart und Watchdog deaktivieren; dann die alte App auf `migration_mode: none` setzen und starten. Den normalen Matter-Server nicht ändern.

Der Transfer enthält vertrauliche Matter-Kopplungsdaten. Nicht veröffentlichen oder Support-Anhängen beifügen. Die Daten werden nicht automatisch gelöscht oder überschrieben. Ein vorhandener Transfer verhindert einen erneuten Export; dessen sichere Verwaltung ist manuell erforderlich. Eine abweichend gefüllte Zielinstallation wird nicht überschrieben.

## English

This beta is a bridge for existing local ZIP and old GitHub app installations to `https://github.com/ckundel2008/fp400-controller`. The old controller keeps running until you switch manually. Manage the FP400 integration through HACS; this app does not install it. Leave the normal Matter server and devices untouched and do not re-pair the FP400.

1. Create and verify a complete Home Assistant backup including the old FP400 app and its data. Record `network_interface`, autostart and watchdog settings. Do not uninstall the old app.
2. Update the old app to this transition version. For a GitHub app, use the beta only when explicitly provided. For a local ZIP app, back up its source files, then as administrator replace the contents of the local `fp400_setup` app directory with `fp400-app.zip`, reload the app store and rebuild/update the app. The included first-install helper deliberately refuses to overwrite an existing app. Do not delete app data. This step requires the beta to be available.
3. Disable the old app's watchdog, set `migration_mode: export` and restart it. The controller remains idle after export. Confirm “Export vollständig geprüft” in the log; stop on errors and keep the backup.
4. Stop the old app and leave autostart and watchdog disabled. Never run both controllers at once.
5. Add `https://github.com/ckundel2008/fp400-controller` under Settings → Apps → App Store → Repositories and install the new controller app. Before its first start, copy the previous `network_interface` and set `migration_mode: import`. Start it only after the old app is stopped.
6. Import reads the protected local transfer `/config/fp400-migration` (inside the app `/homeassistant/fp400-migration`), verifies it and then starts the new controller. Confirm “Kopplungsdaten geprüft übernommen” in the log and check connectivity. Set `migration_mode` back to `none`. Verify FP400, zones and live tracking without re-pairing. Manage the integration separately through HACS.
7. Keep the old app installed and stopped for rollback. To return, first stop the new app and disable its autostart and watchdog; set the old app to `migration_mode: none` and start it. Leave the normal Matter server unchanged.

The transfer contains confidential Matter pairing data. Do not publish it or attach it to support requests. Nothing is automatically deleted or overwritten. An existing transfer prevents another export and requires deliberate manual handling. A nonmatching populated destination is not overwritten.
