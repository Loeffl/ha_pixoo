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
