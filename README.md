# Pixoo Studio 0.1.0 (Preview)

Visueller 32×32-Editor für Home Assistant und Pixoo-Max. Benötigt eine bereits funktionierende [Divoom-Integration](https://github.com/d03n3rfr1tz3/hass-divoom). Keine neue Bluetooth-Firmware, kein Cloud-Dienst.

## Editor

Text und Sensorwerte nutzen eine 3×5-Bitmap-Schrift. Skalierung 1–4. Sensoren können auch Attribute anzeigen, mit Präfix/Suffix und Nachkommastellen. Rechtecke, Fortschrittsbalken und manuell gezeichnete Pixel-Ebenen sind möglich. Die ausgewählte Ebene lässt sich auf der Vorschau verschieben; auf einer Pixel-Ebene wird stattdessen gemalt. Ebenen werden von unten nach oben gezeichnet. Änderungen mit Speichern sichern. Senden speichert ebenfalls.

Mehrere Seiten können rotiert werden, optional abhängig vom exakten Zustand einer Entität. Rotation läuft in dieser Preview **nur solange das Panel offen ist**, nicht als HA-Hintergrunddienst. Live-Vorschau aktualisiert sich bei HA-Zustandsänderungen. Der Server akzeptiert maximal eine laufende Übertragung, verwirft weitere Anforderungen und hält einen Mindestabstand von drei Sekunden ein. Unveränderte automatische Frames werden übersprungen. Manuelle Übertragung kann ein unverändertes Bild erneut senden.

## Grenzen

Experimentelle erste Version, nicht in einem laufenden HAOS oder mit echter Hardware getestet. Keine GIF-Animationen im Editor, kein Bildimport, keine Paula-Aktionen, keine serverseitige Rotation oder Benachrichtigungsprioritäten. Andere Integrationen können weiterhin direkt auf Divoom zugreifen; der Sendeschutz gilt ausschließlich für Pixoo Studio. GIF begrenzt die Palette auf 256 Farben. Bei Sendefehlern zuerst Gerätekennung und Medienverzeichnis prüfen. Das Panel ist nur für Administratoren zugänglich. Kein externer Netzwerkzugriff durch den Editor.

## Entwicklung

Python-Syntax: `python -m compileall custom_components`. JS-Syntax: `node --check custom_components/pixoo_studio/panel.js`. Renderer benötigt Pillow (in HA vorhanden). Siehe `tests/test_renderer.py`.
