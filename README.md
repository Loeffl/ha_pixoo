# Pixoo Studio 0.2.1 (Preview)

Visueller 32×32-Editor für Home Assistant und Pixoo-Max. Benötigt die bestehende [Divoom-Integration](https://github.com/d03n3rfr1tz3/hass-divoom). Keine neue Bluetooth-Firmware oder Cloud.

## Update von 0.1.0

1. Home-Assistant-Backup erstellen. Optional `/config/.storage/pixoo_studio` separat sichern (nicht manuell bearbeiten, während HA läuft).
2. Alle Dateien dieses Repositorys in den Root des bisherigen GitHub-Repositories übernehmen. Bestehende eigene Dokumentations-URL in `manifest.json` beibehalten. Release `v0.2.1` erstellen, falls Releases verwendet werden.
3. HACS → Pixoo Studio → aktualisieren bzw. erneut herunterladen. HA neu starten, Browser hart aktualisieren (Strg+F5).
4. Die bestehende Integration **nicht löschen**. Die gespeicherten Seiten und Geräte-/Pfadangaben nutzen denselben Storage-Schlüssel und dieselbe Version wie 0.1.0.
5. Erst einen manuellen Frame senden. Dann Rotation starten und Panel schließen. Rotation nach dem Test wieder stoppen.

Neuinstallation: Repository als benutzerdefinierte Integration in HACS hinzufügen, installieren, HA neu starten, Einstellungen → Geräte & Dienste → Pixoo Studio hinzufügen. Alternativ den Ordner `custom_components/pixoo_studio` nach `/config/custom_components/` kopieren.

## Bedienung

- Verbindung: bisher funktionierenden Divoom-Namen beibehalten. Die Auswahl bietet zusätzlich Kandidaten aus Divoom-Notify-Aktionen und ggf. Geräte-Registry; keine garantierte Erkennung sämtlicher Divoom-Geräte. Bei Bedarf manuell den Wert aus `divoom.image` / `data.device` eintragen. Medienverzeichnis wie zuvor, relativ zu `/config`.
- Entitäten: Suchfeld filtert das Dropdown nach Anzeigename oder Entity-ID. Ausgewählte Entität liefert die Attribute für ein separates Dropdown.
- Text/Sensor: 3×5-Schrift mit korrigierten Satzzeichen und kleinen Umlaut-Glyphen, Skalierung 1–4. Links: X = Position; Mitte: X = Versatz (normal 0); Rechts: X = Abstand zum rechten Rand. Sensorwerte mit Nachkommastellen, Präfix und Suffix.
- Balken: Messbereich, Richtung (rechts, links, oben, unten), optionale Farbschwelle. Für abnehmende Werte, die einen zunehmenden Fortschritt ergeben sollen, Minimum und Maximum vertauschen. Der Wert bei Minimum entspricht leer, der bei Maximum voll. Unbekannte Zustände ergeben einen leeren Balken.
- Ebenen: Duplizieren, Verschieben, Entfernen; Pixel-Art-Ebene mit Stift/Radierer, einem Undo-Schritt und Bildimport. Bilder werden ohne Glättung auf 32×32 skaliert; Seitenverhältnis kann sich ändern, GIF nur statisch (kein Animationsimport). Transparente Pixel unter 50 % Deckkraft werden ignoriert.
- Speichern sichert die komplette Konfiguration. Manuelles Senden speichert ebenfalls und stoppt eine laufende Rotation. Die Rotation startet explizit per Button und läuft im HA-Backend auch bei geschlossenem Browser. Sie liest die Sensorwerte bei jeder Runde neu und berücksichtigt Seitenbedingungen. Eine einzelne Seite funktioniert als periodisch aktualisierte Anzeige. Nach einem HA-Neustart muss Rotation erneut gestartet werden. Nach drei aufeinanderfolgenden Übertragungs-/Renderfehlern stoppt die Rotation; Details im HA-Protokoll.

## Schutz und Grenzen

Nur Admin-Websocket-Aktionen, ein laufender Versand, 3 Sekunden Mindestabstand, keine Warteschlange, identische automatische Frames werden übersprungen. Rotation mindestens 5 Sekunden pro Durchlauf; 30 Sekunden Timeout für den Divoom-Service-Aufruf (kein garantiertes Hardware-Timeout, falls die Fremdintegration einen abgebrochenen Aufruf im Hintergrund weiterverarbeitet). Kein Autostart. Keine neuen Python-Abhängigkeiten. Andere Integrationen können unabhängig weiter Divoom aufrufen. GIF hat maximal 256 Farben. Vorschau und Server nutzen dieselben Glyphen, aber numerische Rundung und Farbquantisierung können leicht abweichen. Keine Paula-Aktionen, keine Music-Assistant-Cover, kein animierter GIF-Import, keine native HA-Entitätsauswahlkomponente. Browser- und HAOS-Laufzeittests stehen noch aus.

Bei Problemen Rotation stoppen, HA-Protokoll prüfen. Für Rollback v0.1.0 wieder herunterladen und HA neu starten. Alte Version ignoriert die neuen Felder; bei Bedarf gesicherte Konfiguration wiederherstellen.

## Tests

`python -m unittest discover -s tests` · `node --check custom_components/pixoo_studio/panel.js` · `python -m compileall custom_components`.

## v0.3.0

Bestehende Seiten behalten ihre Reihenfolge und Bedingungen. Seiten ohne bisherige Bedingung rotieren weiterhin. Neue Seiten können immer, bedingt, nur auf Abruf oder deaktiviert sein. Sensor-Einheiten, Nachkommastellen und Ebenenliste wurden verbessert. Die Rotationszeit ist weiterhin global.

```yaml
action: pixoo_studio.show_page
data:
  page: "Druck fertig"
  duration: 30
```

Seitennamen müssen eindeutig sein. Dauer 0 hält die Anzeige bis zum nächsten Aufruf oder bis `pixoo_studio.resume_rotation`. Bei zuvor laufender Rotation wird diese nach Ablauf automatisch fortgesetzt; war sie aus, bleibt das zuletzt gesendete Bild stehen. Ein neuer Aufruf ersetzt den alten, ohne Warteschlange. Alert2 kann die Priorisierung übernehmen. `pixoo_studio.start_rotation` und `pixoo_studio.stop_rotation` sind ebenfalls verfügbar. Der Aufruf bestätigt die Anforderung, nicht die physische Übertragung. Der gemeinsame Hintergrundworker hält die bisherigen Sendelimits ein und stoppt nach drei aufeinanderfolgenden Fehlern. Kein Autostart nach Neustart.

Vor dem Update ein Backup erstellen. HACS-Update installieren, HA neu starten und Browser aktualisieren. Die HA-Laufzeit und Browserbedienung müssen vor Ort getestet werden.

## v0.4.0 (Preview)

Update wie bisher, Release `v0.4.0`. Backup vorher; bestehende Integration nicht entfernen. Nach Neustart Browser hart aktualisieren. Seiten-IDs werden beim Laden ergänzt und beim Speichern persistent. `show_page` akzeptiert Namen oder ID. Namen bleiben aus Kompatibilitätsgründen gültig. Alert2 bleibt für Prioritäten zuständig.

### Editor in einem bestehenden Dashboard

In HA unter Einstellungen → Dashboards → Ressourcen (erweiterter Modus ggf. aktivieren) eine JavaScript-Modul-Ressource hinzufügen: `/pixoo_studio/panel.js?v=0.4.0`. Danach in der gewünschten Dashboard-Unteransicht folgende YAML verwenden:

```yaml
title: Pixoo Studio
path: pixoo-studio
subview: true
type: panel
cards:
  - type: custom:pixoo-studio-card
```

Kompakte Karte: `type: custom:pixoo-status-card`. Zeigt das zuletzt erfolgreich übertragene Bild (bei GIFs erster Frame), Status sowie Start/Stopp und Weiter. Keine direkte Rückmeldung vom physischen Display. Adminrechte bleiben erforderlich. In den Verbindungseinstellungen kann der Seitenleisteneintrag nach einem HA-Neustart ausgeblendet werden. Erst die Karte testen, dann ausblenden.

### Neue Funktionen

- Globales Speichern mit Änderungsindikator, einklappbare Verbindungseinstellungen, kompakteres Layout, begrenzte Farbpicker, Ebenennamen, Sichtbarkeit, Drag & Drop, sofortige Namensaktualisierung in Seitenauswahl, aktuelle Seite und verbleibende Zeit als Status, Weiter-Button. Kein Schutzdialog beim Verlassen. Rotation bleibt global, Minimum jetzt 3 Sekunden; tatsächlicher Wechsel kann durch Übertragungsdauer länger dauern.
- Uhr-/Datumsebene nutzt HA-Zeitzone ohne Zeitentität. HH:mm, Datum und Wochentag; regelmäßige Aktualisierung bei laufender Rotation, unveränderte Frames werden übersprungen. Keine Sekundenanzeige, kein beliebiges Format. Statische manuelle Übertragung aktualisiert sich nicht automatisch.
- Dynamisches Bild: Media-Player auswählen, verwendet dessen `entity_picture`. Nur lokale HA-Proxy-Pfade `/api/media_player_proxy/` und `/api/image_proxy/` werden akzeptiert. Keine beliebigen URLs, keine Redirects, maximal 2 MB, 4 Megapixel, vier Bild-Ebenen pro Seite, Cache max. 16 Bilder/60 Sekunden, je Abruf 5 Sekunden Timeout. Proxy muss mit vorhandener URL (inkl. Token) erreichbar sein; sonst bleibt die Ebene leer. Music Assistant muss in HA ein entsprechendes Attribut bereitstellen. Vorschau kann von Backend abweichen. Bei Problemen mit Proxy-Authentifizierung oder HA-interner URL bitte Protokolle/Attribut prüfen (Token nicht veröffentlichen).
- Optionale Laufschrift auf Text-/Sensor-Ebenen: animiertes GIF, feste 120 ms pro Frame, 2 Pixel Schritt, maximal 160 Frames. Statische Vorschau; Unterstützung durch Pixoo/Divoom muss vor Ort getestet werden. Kein Streaming einzelner Frames. Keine einstellbare Geschwindigkeit oder Pause in dieser Version. Lange Seitenrotation kann Animation unterbrechen.

### Teststand

Python-/JS-Syntax und lokale Renderer-Tests; keine HAOS- oder Browser-Laufzeittests. Zuerst gespeicherte Seiten, manuelles Senden, Uhr, Rotation und Aktionen testen, dann Albumcover/GIF und Dashboard-Karten. Keine neuen Python-Pakete. GIF-Erzeugung kann mehr CPU benötigen als statische Frames. Bei Problemen auf v0.3.0 zurückgehen, bei Bedarf Backup wiederherstellen.
