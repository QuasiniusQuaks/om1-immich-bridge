# OM-1 Immich Bridge

Docker-basierter Kamera-Client mit Webinterface für die OM System OM-1. Fotos und Videos werden in getrennt konfigurierbare NAS-Ordner geladen, die von der vorhandenen self-hosted Immich-Instanz automatisch eingelesen werden sollen. Die konfigurierte Ordnerüberwachung ist zu prüfen.

**Status: Demo-Implementierung verfügbar.** Die Anwendung läuft im Demo-Modus mit simulierter Kamera (keine Hardware erforderlich). Webinterface, REST-API, Einstellungsverwaltung und Transfer-Tracking sind implementiert. Für den Produktivbetrieb mit echter OM-1 muss noch om-tether integriert und der Video-Download validiert werden.

## Demo schnellstarten

```bash
# Einfachste Variante: Deploy-Script
./deploy-demo.sh

# Oder direkt mit Docker Compose
docker compose -f docker-compose.demo.yml up -d --build
```

Danach ist das Webinterface unter **http://localhost:8080** erreichbar.

- **Demo-Compose** (`docker-compose.demo.yml`): Für Portainer/Dockhand/etc., mit Port-Mapping `8080:8080`, ohne Host-Netzwerk
- **Produktions-Compose** (`docker-compose.yml`): Mit `network_mode: host` für echten Kamera-Betrieb

Siehe [services/om1-bridge/README.md](services/om1-bridge/README.md) für Details zur Implementierung.

## Projektstatus

Der vorgesehene erste Pfad ist ein read-only PC-Connection-Daemon auf Basis von om-tether und PTP/IP. Pairing, Download und Dauerbetrieb müssen mit der eigenen originalen OM-1 und Firmware validiert werden. Der Download abgeschlossener Videodateien ist Must-have und wird vor Bestandsimport und Produktiventwicklung als Go/No-Go getestet. Nicht gemeint sind Live View oder Remote-Videoaufnahme.

## Ziel

- Zielhardware ist das UGREEN DXP2800 mit UGOS Pro. Der Docker Host bleibt per LAN im Heimnetz. Für den PC-Connection-Spike tritt die Kamera dem bestehenden WLAN bei. Für den Kamera-AP-Fallback wird ein in der UGREEN-Kompatibilitätsliste gelisteter USB-Wireless-Adapter verwendet.
- Ein Docker-Service auf dem Homeserver soll neue Fotos und abgeschlossene Videodateien von der Kamera ziehen. Video ist verpflichtend. Der Bestandsimport ist ein separater Erweiterungspunkt und wird erst nach bestandenem Video-Test behandelt.
- Ein Webinterface steuert Kamera-Discovery, Verbinden und Trennen, Pairing-Status, Download-Einstellungen und Transferstatus. Lange Vorgänge laufen als Hintergrundjobs.
- Foto- und Videoordner sind unabhängig konfigurierbar und werden persistent gespeichert. Standard sind `/data/om1/import/fotos` und `/data/om1/import/videos`.
- Die Ordnerauswahl ist auf deployment-seitig freigegebene Roots begrenzt und wird mit einem Schreibtest geprüft.
- Unfertige Downloads liegen als `.part` in `/data/om1/.staging` außerhalb der Immich-Ordnerüberwachung. Fertige Dateien werden atomar in den passenden Zielordner verschoben.
- Immich muss `/data/om1/import` mit beiden Unterordnern rekursiv automatisch einlesen oder beide Unterordner einzeln überwachen. Ein neuer Root erfordert separate Mount-, Rechte- und Immich-Anpassungen. Das Webinterface konfiguriert Immich nicht selbst. Ein eigener Uploader, eine API-Anbindung und API-Keys entfallen.
- Die Speicherkarte wird nicht gelöscht und die Firmware wird nicht verändert.

## Wichtige Netzwerk-Klarstellung

OI.Share/OPC verwendet typischerweise den Kamera-AP. Dabei verbindet sich der Client mit der Kamera. Weil der Docker Host per LAN im Heimnetz bleibt, ist das mit einem zusätzlichen WLAN-Interface ein pragmatischer Fallback. Die Default Route bleibt über LAN, nur das Kamera-Subnetz wird über WLAN geroutet.

PC Connection ist davon zu unterscheiden. Die Kamera tritt einem bestehenden WLAN bei. Offiziell pusht OM Capture neue Fotos während der Aufnahme an einen gekoppelten Windows-/macOS-Rechner, keine bereits vorhandenen Kartendateien. Ein eigener Client kann stattdessen das von om-tether analysierte PTP/IP-Protokoll auf TCP 15740 mit Olympus-Erweiterungen verwenden. Das ist kein dokumentierter OPC/HTTP-Endpunkt und keine bestätigte Kompatibilität mit der originalen OM-1. ([om-tether Protokollanalyse](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/docs/PROTOCOL.md))

om-tether bringt Pairing, Discovery, PTP/IP, Keepalive, Reconnect und einen Download-Daemon mit. Der Daemon ignoriert bei leerem State derzeit vorhandene Kartendateien. Ein Bestandsimport erfordert eine Erweiterung. Die vom Autor berichteten Hardwaretests betreffen die OM-1 Mark II mit Firmware 1.00. Dokumentiert sind JPEG/RAW-Downloadformate, aber kein bestätigter Video-Download. Da Video Must-have ist, entscheidet der Video-Test über die weitere Verwendung dieses Pfads. ([om-tether](https://github.com/n0p/om-tether), [om-tether Daemon](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/omtether/daemon.py), [om-tether Status](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/docs/STATUS.md))

## Architektur

```text
Browser <-> Webinterface und Backend-API
             - Kamera suchen, verbinden, trennen
             - Foto- und Videoordner unabhängig einstellen
             - Einstellungen speichern
             - Verbindungs-, Transfer- und Fehlerstatus
             - Standard nur 127.0.0.1:8080
             |
             v
Primärer Spike: PC Connection mit PTP/IP
OM-1 im Heim-WLAN -> DXP2800 per LAN
om1-bridge mit network_mode: host
  - om-tether als gepinnte Clean-room-Basis
  - einmalige USB-Kopplung
  - Discovery oder feste Kamera-IP
  - PTP/IP über TCP 15740
  - Hintergrundjobs für Verbindung und Download
  - Download als .part nach /data/om1/.staging
  - JPEG/RAW atomar nach /data/om1/import/fotos
  - MOV/MP4 atomar nach /data/om1/import/videos
  - Zielordner nur innerhalb freigegebener Roots
  - Retry, Timeout, Dedup-State
  - Video-Download als Go/No-Go vor weiteren Erweiterungen
  - keine Löschung auf der Kamera

/data/om1/import/fotos  ---> Immich automatischer Ordnerimport
/data/om1/import/videos ---> Immich automatischer Ordnerimport

Fallback: OM-1 Kamera-AP über zusätzliches USB-WLAN
  - OI.Share/OPC über HTTP
  - Default Route bleibt über LAN
  - Video-Download ebenfalls als Pflichtnachweis
```

## Schnellstart nach Validierung

1. `.env.example` nach `.env` kopieren und Werte anpassen. Die PC-Connection-Werte sind ein Zielbild, noch keine implementierte Konfiguration.
2. om-tether auf einen geprüften Commit pinnen und dessen MIT-Lizenz sowie NOTICE mitführen.
3. Einmalige USB-Kopplung, Host-Netzwerk, MAC/GUID, Discovery und Beispiel-Downloads mit der eigenen OM-1 validieren. JPEG/RAW müssen im Fotoordner landen. Ein abgeschlossenes MOV/MP4 muss vollständig und abspielbar im Videoordner landen. Das ist das Go/No-Go.
4. Zielspeicher unter `/data/om1` oder als NAS-Mount bereitstellen. Freigegebene Roots, Staging sowie Foto- und Videoordner trennen und Leserechte für Immich auf beide Ordner prüfen.
5. Erst nach Implementierung, Hardware-Test und bestandenem Video-Go/No-Go `docker compose up -d --build` ausführen.
6. Webinterface standardmäßig unter `http://127.0.0.1:8080` prüfen: Kamera verbinden, beide Ordner ändern, Transferstatus beobachten und Einstellungen nach einem Neustart kontrollieren.
7. Logs, State-Datenbank, Reconnect-Verhalten und den automatischen Immich-Import aus beiden Ordnern ohne Uploader prüfen.

## Sicherheit

- Kein automatisches Löschen auf der Speicherkarte.
- Keine öffentliche Exposition der Kamera, des Webinterface oder von Immich.
- Webinterface standardmäßig nur an `127.0.0.1` binden. LAN nur mit Authentifizierung, HTTPS und CSRF-Schutz.
- Ordner nur innerhalb freigegebener Roots akzeptieren. Path Traversal und Symlink-Ausbrüche blockieren.
- Kein Immich-API-Key erforderlich. Immich erhält nur Lesezugriff auf beide Importordner.
- Staging und State nicht in die Immich-Ordnerüberwachung einbeziehen.
- Kamera nach Möglichkeit in einem eigenen WLAN/VLAN ohne Internetzugang betreiben.
- PTP/IP-Event-Listener nur im lokalen Netz und per Firewall begrenzen, niemals öffentlich exponieren.
- Host-Netzwerk verwenden und die aus MAC-Adressen abgeleitete Pairing-GUID prüfen.

## Dokumentation

- [Ausführlicher Projektplan](docs/projektplan-ausfuehrlich.md)
- [Projektplan Kurzform](docs/projektplan.md)
- [Netzwerk-Klärung und WP1-Testplan](docs/netzwerk-klaerung.md)
- [Webinterface und API-Vertrag](docs/web-interface.md)
- [Immich-Ordnerimport](docs/immich-ordnerimport.md)
- [Third-Party-Hinweise](THIRD_PARTY_NOTICES.md)

## Lizenz

Eigene Lizenz noch offen. Bei Wiederverwendung von om-tether müssen dessen MIT-Lizenz, Copyright-Hinweis und NOTICE erhalten bleiben. Keine Vendor-Binärdateien übernehmen.
