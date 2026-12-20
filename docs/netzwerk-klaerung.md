# Netzwerk-Klärung OM-1

## Zielrichtung

Der Docker Host bleibt per LAN im Heimnetz. Der erste Spike verwendet PC Connection und einen eigenen PTP/IP-Daemon auf Basis von om-tether. Offizielles OM Capture ist ein separater Push-Workflow nach Windows/macOS und kein Nachweis für die Funktion dieses eigenen Clients. Der Download abgeschlossener Videodateien ist Must-have und Go/No-Go-Kriterium für jeden Protokollpfad.

## Zu unterscheidende Modi

1. PC Connection mit om-tether: Die Kamera tritt dem bestehenden WLAN bei. Der eigene Client nutzt laut Protokollanalyse PTP/IP auf TCP 15740 mit Olympus-Erweiterungen. Pairing speichert Rechnername und MAC-Adressen in der Kamera. Die Initiator-GUID hängt von lokalen MAC-Adressen ab.
2. Offizielles PC Connection/OM Capture: Neue Fotos werden während der Aufnahme an einen gekoppelten Windows-/macOS-Rechner übertragen. Bestehende Kartendateien werden nicht importiert. Videoübertragung ist nicht bestätigt.
3. OI.Share/OPC: Die Kamera stellt typischerweise einen eigenen AP bereit. Clients verbinden sich mit der Kamera. Endpunkte sind unter anderem `get_imglist.cgi` und GET `/DCIM/...`. Ob abgeschlossene Videodateien auf der originalen OM-1 vollständig heruntergeladen werden können, muss ebenfalls ausdrücklich getestet werden.

## Docker-Netzwerk

- Zuerst `network_mode: host` testen. Bridge-NAT kann mDNS, SSDP, Kamera-Callbacks und die MAC-basierte GUID beeinträchtigen.
- Feste Kamera-IP oder DHCP-Reservation verwenden.
- Gepaarte MAC und Initiator-GUID protokollieren. Container- oder veth-MAC-Adressen dürfen nicht unbemerkt an die Stelle der gepaarten Host-MAC treten.
- Ein event-seitiger Listener auf Port 15740 oder einem ephemeren Port ist nur lokal und per Firewall freizugeben.

## WP1-Testplan

- Firmwarestand der originalen OM-1 notieren.
- om-tether-Commit, Lizenz und NOTICE dokumentieren.
- PC Connection aktivieren und die einmalige USB-Kopplung durchführen.
- Mit Host-Netzwerk `discover` und `info` testen.
- Pairing, MAC/GUID und Paketmitschnitt dokumentieren.
- JPEG- und RAW-Download neuer Aufnahmen nach `/data/om1/import/fotos` testen.
- Unmittelbar danach ein abgeschlossenes MOV/MP4 nach `/data/om1/.staging` laden, atomar nach `/data/om1/import/videos` verschieben und Vollständigkeit sowie Wiedergabe prüfen. Das ist das Protokoll-Go/No-Go.
- Den automatischen Immich-Ordnerimport aus beiden Zielordnern als separaten Abnahmetest prüfen. Dafür sind kein Uploader und keine API-Keys vorgesehen.
- Bei negativem Video-Test Variante A als Gesamtlösung stoppen und den Kamera-AP-/OPC-Pfad einschließlich desselben Video-Tests prüfen.
- Erst bei bestandenem Video-Test einen optionalen Bestandsimport über die vorhandenen PTP-Operationen implementieren und testen.
- WLAN-Abbruch, Kamera-Neustart, Docker-Neustart und definierten Dauerbetrieb getrennt prüfen.
- Keine Delete-, Remote-Shutter- oder Live-View-Funktionen aktivieren.

## Fallbacks und Ausschlusskriterien

- Kamera-AP über ein kompatibles zweites WLAN-Interface am Docker Host. Default Route über LAN, nur das Kamera-Subnetz über WLAN routen. Auch dieser Pfad ist nur bei erfolgreichem MOV/MP4-Download als Gesamtlösung zulässig.
- Separate Bridge oder Travel-Router, wenn kein zweites WLAN-Interface möglich ist. Derselbe Video-Nachweis bleibt verpflichtend.
- Offizielles OM Capture auf Windows/macOS mit Ablage neuer Fotos in einen gemounteten NAS-Ordner. Keine Bestandsimporte, kein Docker-nativer Pull und kein bestätigter Video-Download. Damit derzeit keine Must-have-Gesamtlösung.
- In allen Fällen schreibt om1-bridge nach `/data/om1/.staging` und verschiebt JPEG/RAW atomar nach `/data/om1/import/fotos` sowie MOV/MP4 atomar nach `/data/om1/import/videos`. Immich soll beide Ordner automatisch einlesen. Die konfigurierte Überwachung ist zu prüfen.
