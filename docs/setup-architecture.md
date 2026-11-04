# Architektur des neuen Einrichtungswegs

```mermaid
flowchart LR
  M[HACS / Marketplace] --> I[FP400 Integration und Karten]
  I -->|lokal 127.0.0.1:5581| C[FP400 Controller]
  A[HA OS Apps / Linux Docker] --> C
  C -->|zusätzliche Matter-Fabric| F[FP400]
  H[Bisheriger HA Matter-Server] -->|bestehende Fabric| F
```

`aqara_fp400` bleibt die Integrationsdomain. Einträge und Entitäts-IDs werden nicht durch einen neuen Produktnamen migriert. Bestehende Zusatzcontroller werden weiterhin über die gespeicherte Loopback-Adresse verbunden. Karten und Dienstverhalten stammen unverändert aus 1.4.1; unveröffentlichte Kartenexperimente sind nicht enthalten.

Die Integration besitzt den Einrichtungsdialog und überprüft Hersteller, Produkt und eindeutige Seriennummer gegen das bereits in HA vorhandene Matter-Gerät. Der Zusatzcontroller besitzt ausschließlich seine eigene persistente Fabric. Der Controller schreibt niemals Dateien in `custom_components`.

Die automatische zusätzliche Kopplung ist eine bewusste Aktion. Das befristete Freigabefenster wird am ausgewählten bestehenden FP400 geöffnet. Discriminator und Hersteller-/Produktdaten müssen vor dem Commissioning eindeutig passen; anschließend wird die Seriennummer geprüft. Ein unklarer Abschluss führt nicht zu automatischen Wiederholungen oder zum Löschen des Geräts.

Für den gepinnten Matter.js-Server 1.5.2 wurde die WebSocket-Vertragsquelle geprüft: `WebSocketControllerHandler.ts`, Tag `v1.5.2`, Commit `63c77d9a28c01009e5307e8e0994261ab60fa6f0`. Schema 14, Minimum 11; `commission_on_network` verwendet `setup_pin_code`, `filter_type: 2`, `filter` als langen Discriminator und `discovery_timeout_s`. Eine statische Vertragsprüfung ersetzt keinen echten Kopplungstest.

Der Docker-Weg benötigt keinen Supervisor und keine HTTP-Oberfläche. Beide Prozesse laufen auf demselben Linux-Host; Loopback bleibt die einzige vorgesehene WebSocket-Adresse. Die HA-OS-App hat Ingress und liest den HA-Konfigurationsordner nur für einen ausdrücklich gewählten Import. Updates der Integration und des Controllers bleiben getrennte, sichtbare Vorgänge.

Die Repository-Trennung wird zuerst als Beta angeboten. Der alte App-Stand bleibt verfügbar. Erst nach bestätigtem Datenimport, Neustart und Live-Funktion darf der Quellenwechsel für breite Nutzung empfohlen werden.
