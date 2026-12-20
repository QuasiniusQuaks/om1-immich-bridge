# Webinterface

Status: Anforderungs- und API-Gerüst, noch keine Implementierung. Frontend-Stack und visuelles Design sind nicht festgelegt.

## Bereiche

1. Verbindung: Kamera-Discovery, Modus, Host und Port, Pairing-Status, Verbinden und Trennen, verbindlicher Status und letzte Fehlermeldung. Die einmalige USB-Kopplung bleibt ein physischer Schritt und wird durch Anweisungen begleitet.
2. Downloads: unabhängige Felder für Foto- und Videoordner, Validierung und Schreibtest, persistente Einstellungen, optionaler Bestandsimport erst nach seiner gesonderten Freigabe.
3. Transfers: aktive, wartende, abgeschlossene und fehlgeschlagene Dateien, Fortschrittsanzeige, Zielordner je Datei, Retry und klare Fehlermeldungen.

Verbindungs- und Download-Vorgänge laufen als Hintergrundjobs. Die Oberfläche blockiert nicht und fragt den Status über eine noch festzulegende Poll- oder Event-Verbindung ab.

## Backend-API-Vertrag

- `GET /api/status`: Kamera-, Web- und Worker-Status.
- `POST /api/discovery`: Discovery als Hintergrundjob starten.
- `PUT /api/connection`: Verbinden oder Trennen auslösen.
- `GET /api/settings` und `PUT /api/settings`: Kamera- und Download-Einstellungen lesen und speichern. Freigegebene Roots sind darin nur lesbar.
- `POST /api/folders/validate`: Zielordner gegen Allowlist prüfen und Schreibtest ausführen.
- `GET /api/transfers`: Transferliste und Fortschritt lesen.
- `POST /api/transfers/{id}/retry`: fehlgeschlagenen Transfer wiederholen.

Es gibt keinen Endpunkt zum Löschen von Kameradateien, für Live View oder für Remote Shutter.

## Ordner- und Routing-Regeln

- `OM1_ALLOWED_ROOTS` wird nur beim Deployment gesetzt und muss für frei wählbare Unterordner von Immich rekursiv eingelesen werden. Das Webinterface darf ausschließlich Unterpfade dieser Roots auswählen. Ein neuer Root erfordert separate Mount-, Rechte- und Immich-Anpassungen.
- Pfade werden normalisiert und inklusive Symlink-Zielen geprüft. Die Prüfung erfolgt bei der Eingabe und erneut vor jedem Schreibzugriff.
- Nicht vorhandene, nicht beschreibbare oder außerhalb liegende Ziele werden mit einer Fehlermeldung am jeweiligen Feld abgelehnt.
- JPEG und RAW werden in den Fotoordner geroutet. MOV und MP4 werden in den Videoordner geroutet. Unbekannte Formate werden sichtbar als Fehler gemeldet und nicht still verworfen.
- Downloads liegen bis zur erfolgreichen Prüfung als `.part` in `/data/om1/.staging`. Erst danach erfolgt das atomare Verschieben in den passenden Zielordner.

Standardziele: `/data/om1/import/fotos` und `/data/om1/import/videos`.

## Sicherheit und Bedienbarkeit

- Standard ist `127.0.0.1:8080`. Eine LAN-Freigabe erfordert Authentifizierung, HTTPS und CSRF-Schutz für ändernde Anfragen. Keine öffentliche Freigabe.
- Sichtbare Formularlabels, Tastaturbedienung, ausreichende Kontraste, Fehler nahe am Feld und Status nicht ausschließlich über Farbe.
- Bedienelemente mindestens 44×44 CSS-Pixel, responsive Darstellung ohne horizontales Scrollen.
- Konfiguration und State bleiben nach einem Container-Neustart erhalten. Zugangsdaten und Pairing-Geheimnisse werden nicht in Logs geschrieben.

## Abnahme

- Kamera kann über die Oberfläche gesucht, verbunden und getrennt werden. Status und Fehler sind sichtbar.
- Beide Zielordner können unabhängig geändert und nach einem Neustart wiedergefunden werden.
- Ungültige Pfade, Path Traversal und Symlink-Ausbrüche werden abgelehnt.
- JPEG/RAW landen nachweislich nur im Fotoordner, MOV/MP4 nur im Videoordner.
- Ein abgeschlossenes Video ist vollständig und abspielbar. Ohne diesen Nachweis ist das Gesamtsystem nicht abgenommen.
