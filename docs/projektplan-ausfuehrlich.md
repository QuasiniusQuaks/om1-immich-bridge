# Projektplan OM-1 WLAN-Import nach NAS und Immich

Stand: 20.12.2026

Ziel: Neue Fotos und Videos von der OM System OM-1 sollen ohne OI.Share-App und ohne Firmware-Eingriff automatisch über WLAN auf den Homeserver gezogen werden. Ein Webinterface steuert Kamera-Verbindung, Download-Einstellungen und Transferstatus. Fotos und Videos werden in unabhängig konfigurierbaren Ordnern abgelegt, die von der vorhandenen selbstgehosteten Immich-Instanz automatisch eingelesen werden sollen. Die konfigurierte Ordnerüberwachung ist zu prüfen. Ein eigener Immich-Uploader ist nicht erforderlich.

Nicht-Ziel: Keine Custom-Firmware, kein Live View, keine Fernsteuerung, kein automatisches Löschen von der Speicherkarte.

Video-Anforderung: Der automatische Download abgeschlossener Videodateien ist ein Must-have und ein Go/No-Go-Kriterium. Nicht gemeint sind Live View oder Remote-Videoaufnahme. Eine Variante ohne vollständig und abspielbar übertragenes Video im konfigurierten Videoordner wird nicht abgenommen. Der Bestandsimport bleibt ein separater Punkt.

## 1. Ausgangslage und Annahmen

- Das UGREEN DXP2800 dient als NAS und Docker Host und ist per LAN direkt ins Heimnetz eingebunden.
- Die Immich-Integration erfolgt ohne API über automatisch überwachte Ordner. Für die Default-Struktur muss `/data/om1/import` mit `fotos` und `videos` rekursiv eingelesen werden oder beide Unterordner müssen einzeln überwacht werden. Der Kamera-Dienst benötigt keinen Immich-API-Key und keinen eigenen Uploader.
- Die OM-1 wird mit Stock-Firmware betrieben.
- Das Heim-WLAN ist vorhanden. PC Connection bringt die OM-1 als WLAN-Client ins Heim-WLAN. Der offizielle OM-Capture-Weg überträgt neue Fotos während der Aufnahme an Windows/macOS, keine bereits vorhandenen Kartendateien. Ein eigener Docker-Client ist über PTP/IP grundsätzlich möglich. Dafür existiert das Clean-room-Projekt om-tether. Die Kompatibilität mit der originalen OM-1 ist noch nicht validiert. ([OM-1-Anleitung, S. 293](https://www.manualslib.de/manual/858752/Olympus-Om-System-Om-1.html?page=293), [OM-1-Anleitung, S. 294](https://www.manualslib.de/manual/858752/Olympus-Om-System-Om-1.html?page=294), [om-tether](https://github.com/n0p/om-tether), [om-tether Status](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/docs/STATUS.md))
- Für Option B wird ein in der UGREEN-Kompatibilitätsliste für das DXP2800 gelisteter USB-Wireless-Adapter benötigt. UGREEN nennt im Knowledge Center kompatible Adapter wie AC1300 oder AX1800. Ein beliebiger USB-WLAN-Stick ist nicht garantiert. ([UGREEN Knowledge Center](https://support.ugnas.com/detail/article/it-IT/655), [UGREEN Kompatibilitätsliste](https://ai.ugreen.com/pages/compatibility))
- Zielspeicher ist ein lokaler Docker-Volume-Pfad oder ein gemountetes NAS-Share. Standard sind `/data/om1/import/fotos` und `/data/om1/import/videos`.
- Das Webinterface darf Zielordner nur innerhalb von deployment-seitig freigegebenen Root-Pfaden auswählen. Ein beliebiger Host-Pfad ist nicht zulässig.
- Das Webinterface bindet standardmäßig an `127.0.0.1`. Eine Freigabe ins Heim-LAN erfordert Authentifizierung und HTTPS, keine öffentliche Freigabe.
- Die Kamera wird nur gelesen. Löschfunktionen bleiben deaktiviert.
- OI.Share/OPC und PC Connection sind getrennte Kamera-Modi. Der offizielle OM-Capture-Weg ist kein dokumentierter Docker-Pull. Ein eigener PC-Connection-Client verwendet dagegen PTP/IP und ist mit om-tether als Clean-room-Implementierung bereits angerissen. Beide Wege müssen getrennt mit der eigenen Kamera getestet werden.

Technische Grundlage: OI.Share nutzt ein proprietäres OPC-Protokoll über HTTP. In diesem Modus stellt die Kamera typischerweise einen eigenen Access Point und einen HTTP-Server unter `192.168.0.10` bereit, Dateilisten kommen über Endpunkte wie `get_imglist.cgi`, Originaldateien per GET auf `/DCIM/...`. Mit der LAN-Anbindung des Docker Hosts ist dieser Weg über ein zusätzliches WLAN-Interface machbar. ([OI.Share Wi-Fi API map](https://github.com/nsud-dev/olympus-firmware-notes/issues/1), [Camera WiFi Manager](https://dpolarov.github.io/olympus-view-and-delete/))

PC Connection verwendet laut der Protokollanalyse von om-tether PTP/IP auf TCP-Port 15740 mit Olympus-spezifischen Erweiterungen. Discovery erfolgt über mDNS, SSDP und Port-Scanning. Die Kopplung speichert Rechnername und MAC-Adressen in der Kamera. Die akzeptierte Initiator-GUID enthält eine gespiegelte gepaarte MAC-Adresse. Das Projekt bringt USB- und WLAN-Unterstützung, Pairing, einen Download-Daemon, Keepalive, Reconnect-Backoff, atomare `.part`-Downloads und persistenten State mit. Es ist MIT-lizenziert. Lizenz und NOTICE müssen bei Wiederverwendung erhalten bleiben. ([om-tether Protokollanalyse](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/docs/PROTOCOL.md), [om-tether Transport](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/omtether/ptpip.py), [om-tether Pairing](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/omtether/pairing.py), [om-tether Lizenz](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/LICENSE), [om-tether NOTICE](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/NOTICE.md))

Wichtige Grenze: Der om-tether-Daemon ignoriert bei leerem State derzeit alle bereits auf der Karte vorhandenen Objekte. Ein Bestandsimport erfordert eine Erweiterung, beispielsweise einen `include-existing`-Modus über `GetObjectHandles`, `GetObjectInfo` und `GetObject`. Die Hardware-Tests des Autors beziehen sich auf die OM-1 Mark II mit Firmware 1.00, nicht auf die originale OM-1. Dokumentiert sind JPEG/RAW-Downloadformate, aber kein bestätigter Video-Download. Wegen der Video-Pflicht ist dieser Test vor Bestandsimport und weiterer Produktiventwicklung durchzuführen. Ein negativer Video-Test schließt den Pfad als alleinige Gesamtlösung aus. ([om-tether](https://github.com/n0p/om-tether), [om-tether Daemon](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/omtether/daemon.py), [om-tether Status](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/docs/STATUS.md))

Immich-Integration: Der Kamera-Dienst schreibt JPEG und RAW in den konfigurierten Fotoordner, abgeschlossene MOV/MP4-Dateien in den unabhängig konfigurierten Videoordner. Standard sind `/data/om1/import/fotos` und `/data/om1/import/videos`. Für frei wählbare Unterordner muss Immich den freigegebenen Root `/data/om1/import` rekursiv einlesen. Alternativ müssen beide festen Unterordner einzeln überwacht werden. Ein neuer Root erfordert angepasste Docker-Mounts, Leserechte und Immich-Importpfade; das Webinterface konfiguriert Immich nicht selbst. Unfertige Downloads liegen in `/data/om1/.staging` außerhalb der Immich-Überwachung und werden erst nach Größen- oder Prüfsummenprüfung atomar in den jeweiligen Zielordner verschoben. Immich benötigt Lesezugriff auf den Import-Root, nicht auf Staging oder State.

Ein Importprojekt hat Olympus/OM System Listing und Download über die HTTP-API bereits implementiert. Das zeigt Machbarkeit, ersetzt aber nicht den Test mit der eigenen OM-1 und Firmware. ([Olympus/OM System over Wi-Fi](https://github.com/marijnvandevoorde/fuji-import/issues/48))

## 2. Zielarchitektur

```text
Browser <-> Webinterface und API von om1-bridge
             - Kamera suchen, verbinden und trennen
             - Foto- und Videoordner unabhängig einstellen
             - Einstellungen prüfen und speichern
             - Verbindungs-, Transfer- und Fehlerstatus anzeigen
             - Standard nur 127.0.0.1:8080
             |
             v
Variante A: PC Connection mit eigenem PTP/IP-Daemon, zunächst Spike
OM-1 -> Heim-WLAN -> DXP2800 per LAN
  om1-bridge auf Basis von om-tether im Docker Host-Netzwerk
    - einmalige USB-Kopplung
    - Discovery oder feste Kamera-IP
    - PTP/IP über TCP 15740
    - neue Fotos und abgeschlossene Videos automatisch laden
    - Video-Download als Go/No-Go vor jeder weiteren Erweiterung
    - Download als .part nach /data/om1/.staging
    - JPEG/RAW atomar nach /data/om1/import/fotos
    - MOV/MP4 atomar nach /data/om1/import/videos
    - Zielordner nur innerhalb freigegebener Roots
    - Retry, Timeout, Dedup-State
    - keine Löschung auf der Kamera

/data/om1/import/fotos  ---> Immich automatischer Ordnerimport
/data/om1/import/videos ---> Immich automatischer Ordnerimport

Variante B: Fallback über OI.Share/OPC
OM-1 Kamera-AP -> zusätzliches USB-WLAN am Docker Host
Docker Host bleibt per LAN im Heimnetz
  om1-bridge Service mit OPC Client und denselben Web-, Staging- und Ordner-Schritten
    - Video-Download ebenfalls als Pflichtnachweis
    - Bestandsimport und Video getrennt testen
```

Empfohlene Vorgehensweise: Variante A zuerst als read-only Spike mit om-tether testen. Der Video-Download ist das erste fachliche Go/No-Go nach Pairing und Discovery. Bei Fehlschlag wird Variante A nicht als Gesamtlösung weiterverfolgt. Variante B muss denselben Video-Nachweis erbringen und bleibt zusätzlich der Fallback für Bestandsdateien. Keine Variante ist ohne erfolgreichen Video-Download abnahmefähig. In beiden Fällen schreibt der Dienst nach `/data/om1/.staging` und verschiebt Fotos und Videos atomar in ihre getrennt konfigurierten Zielordner. Das Webinterface steuert Verbindung, Ordner und Transfers über eine Backend-API; lange Kamera- oder Download-Vorgänge laufen als Hintergrundjobs mit Statusabfrage. Die vorhandene Immich-Instanz soll beide Zielordner automatisch einlesen. Die tatsächliche Ordnerüberwachung ist zu prüfen. Ein Uploader, eine Immich-API-Anbindung und ein API-Key entfallen.

## 3. Scope

In Scope:

- Read-only Pull von der OM-1 über PC Connection/PTP-IP auf Basis von om-tether.
- Fallback über OI.Share/OPC und HTTP für Bestandsdateien.
- Download von JPEG, RAW und abgeschlossenen Videodateien. Video ist verpflichtend und kein optionaler Zusatz.
- Go/No-Go-Test für Video vor Bestandsimport und Produktiventwicklung.
- Erweiterung um einen geprüften Bestandsimport, Deduplizierung, Retry, atomare Ablage und Logging.
- Webinterface für Kamera-Discovery, Verbindungsaufbau und -trennung, Pairing-Status, Download-Einstellungen und Transferstatus.
- Persistente Einstellungen für Kamera und zwei unabhängig konfigurierbare Zielordner.
- Validierung der Ordner gegen freigegebene Roots, Schreibtest und feldbezogene Fehlermeldungen.
- Getrennte Ablage von JPEG/RAW und MOV/MP4 auf Docker-Volume oder NAS-Share mit gemeinsamem Staging außerhalb der Immich-Überwachung.
- Vorhandener automatischer Immich-Ordnerimport für beide Zielordner ohne eigene API-Integration.
- Docker Compose Deployment mit Restart-Policy, Healthchecks und Dateirechten.
- Netzwerksegmentierung und Firewall-Regeln.
- Testplan, Abnahmekriterien, Runbook, Backup und Rollback.

Out of Scope:

- Firmware-Modifikation.
- Live View und Remote Shutter.
- Kamerasettings ändern.
- Automatisches Löschen von der Speicherkarte.
- Öffentliche Exposition der Kamera, des Webinterface oder von Immich.
- Unauthentifizierte Web-Freigabe ins Heim-LAN oder Internet.
- Beliebige Host-Pfade, Path Traversal und Schreibzugriffe außerhalb freigegebener Roots.
- Eigener Immich-Uploader, Immich-API-Keys und eine separate Upload-Datenbank.
- Produktivbetrieb ohne vorherigen Test mit der eigenen OM-1.
- Abnahme oder weitere Produktiventwicklung eines Protokollpfads nach negativem Video-Go/No-Go.

## 4. Rollen

| Rolle | Person | Verantwortung |
| --- | --- | --- |
| Projektleitung und Architektur | Du | Scope, Prioritäten, Abnahme |
| Entwicklung | Du oder extern | PTP/IP- und OPC-Client, Webinterface und Backend-API, Docker Service, Staging und getrennte Ordnerablage |
| Betrieb | Du | Docker Host, Netzwerk, Ordnerrechte, Backup, Monitoring |
| Fachlicher Review | Du oder optional extern | Test der Bildqualität, Video-Wiedergabe, Metadaten und Immich-Darstellung |

## 5. Arbeitspakete

| ID | Arbeitspaket | Haupttätigkeiten | Deliverable | Aufwand in Personentagen | Abhängigkeit |
| --- | --- | --- | --- | --- | --- |
| WP0 | Projektrahmen | Zielbild, Annahmen, Abnahmekriterien, Testdaten einschließlich abgeschlossener MOV/MP4-Dateien, Video-Go/No-Go, Web-Bedienabläufe und Backup-Strategie festlegen | Freigegebener Projektrahmen mit Video- und Web-Pflichtkriterien | 0,5 | keine |
| WP1 | Kamera- und Netzwerkzugang | OM-1-Firmwarestand erfassen. Zuerst Variante A als Spike: om-tether mit PC Connection koppeln, Discovery und `info` testen, MAC/GUID im Host-Netzwerk prüfen, JPEG/RAW und danach unmittelbar Video testen. Video ist Go/No-Go. Bei Fehlschlag Variante A als Gesamtlösung stoppen und Variante B mit LAN plus kompatiblem USB-Wireless-Adapter einschließlich Video testen. Bestandsimport erst nach bestandenem Video-Gate | Validiertes Zugangs-Runbook, Paketmitschnitt und ausdrückliches Video-Urteil | 2 bis 3 | WP0 |
| WP2 | Docker- und Web-Grundgerüst | Compose-Projekt, Staging-, Foto-, Video-, Config- und State-Verzeichnisse, Non-root Container, Logging, Healthchecks, Restart-Policy, Host-Netzwerk, Web-Bind standardmäßig an localhost und freigegebene Roots per Deployment konfigurieren | Lauffähiges Compose-Grundgerüst ohne Immich-Uploader | 1 bis 2 | WP1 |
| WP3 | Kamera-Core und Transfer-API | Nur einen Protokollpfad mit bestandenem Video-Go/No-Go weiterverfolgen. om-tether als gepinnte Basis wiederverwenden, falls Variante A den Video-Test besteht. Hintergrundjobs für Verbindung und Download, Status-API, persistente Einstellungen, getrennte Foto-/Video-Routing-Logik und atomare Ablage ergänzen. Delete deaktiviert | om1-bridge Core mit Status-API und verpflichtendem Video-Download | 3 bis 5 | WP1, WP2 |
| WP4 | Speicher und NAS | Volume oder NAS-Mount, gemeinsames Staging und zwei unabhängige Importverzeichnisse, Schreibrechte für om1-bridge, Leserechte für Immich auf beide Ordner, Quota und atomares Verschieben | Dokumentierter Speicherpfad und Rechtekonzept | 1 | WP2 |
| WP5 | Webinterface | Seiten für Verbindung, Downloads und Transfers. Kamera-Discovery, Verbinden/Trennen, Pairing-Status, zwei Ordnerfelder mit Validierung und Schreibtest, persistente Einstellungen, Fortschritts- und Fehleranzeige. Tastaturbedienung, sichtbare Labels und Fehler nahe am Feld. Frontend-Stack und visuelles Design gesondert festlegen | Bedienbares Webinterface gegen die Transfer-API | 3 bis 5 | WP3, WP4 |
| WP6 | Immich-Ordnerintegration | Automatischen Import beider Zielordner prüfen, Mounts und Leserechte sicherstellen, Foto- und Video-Ankunft sowie Duplikatverhalten testen. Kein API-Uploader und kein API-Key | Automatischer Immich-Import aus beiden Ordnern einschließlich Video nachgewiesen | 0,5 bis 1 | WP3, WP4 |
| WP7 | Sicherheit und Netzwerk | Kamera-Firewall, Web standardmäßig nur localhost, LAN-Freigabe nur mit Authentifizierung und HTTPS, CSRF-Schutz für ändernde Anfragen, Root-Allowlist gegen Path Traversal, minimale Dateirechte und Log-Redaktion | Gehärtetes Netzwerk-, Web- und Rechtekonzept | 1 bis 2 | WP1, WP5 |
| WP8 | Test und Abnahme | Protokoll-, Video-, Web-, Ordner- und Routing-Tests ausführen, Persistenz nach Neustart, unzulässige Pfade, Authentifizierung, Performance, Fehlerfälle, Immich-Ausfall und Datenträger voll | Testprotokoll mit Video-, Web- und Routing-Nachweisen | 2 bis 3 | WP3 bis WP7 |
| WP9 | Betrieb und Dokumentation | Runbook für Webzugang und Kamera, Monitoring, Alerts, Backup/Restore von Config und State, Update- und Rollback-Prozess, Übergabe | Betriebsdokumentation | 1 bis 2 | WP8 |

Gesamtaufwand grob: 15 bis 24,5 Personentage. Der Kalendertermin wird nach dem Video-Go/No-Go und der Festlegung des Frontend-Umfangs bestätigt.

## 6. Zeitplan

| Phase | Zeitraum | Arbeitspakete | Meilenstein |
| --- | --- | --- | --- |
| Phase 1 | 21.12.2026 bis 27.12.2026 | WP0, WP1 | M1: Kamera-Zugang getestet und Video-Go/No-Go für den jeweiligen Protokollpfad entschieden |
| Phase 2 | 28.12.2026 bis 10.01.2027 | WP2, WP3, WP4 | M2: Fotos und Videos landen automatisch, dedupliziert und getrennt in ihren Zielordnern |
| Phase 3 | 11.01.2027 bis 24.01.2027 | WP5, WP6, WP7 | M3: Webinterface, automatischer Immich-Import aus beiden Ordnern und Härtung funktionieren |
| Phase 4 | 25.01.2027 bis 31.01.2027 | WP8, WP9 | M4: Test, Abnahme und Betriebsdoku sind abgeschlossen |

## 7. Geplante Docker Services

| Service | Aufgabe | Eingehende Ports | Volumes | Restart |
| --- | --- | --- | --- | --- |
| om1-bridge | Webinterface, Backend-API, PTP/IP- oder OPC-Client, Hintergrundjobs, Download, Dedup und getrennte Ordnerablage | standardmäßig nur `127.0.0.1:8080`, LAN nur mit Authentifizierung und HTTPS, keine öffentlichen Ports | /data/om1, config und state volumes | unless-stopped |
| immich-server | Bestehende Immich-Instanz mit automatischem Ordnerimport | nur intern oder reverse proxy | bestehende Immich-Volumes plus Leserechte auf /data/om1/import/fotos und /data/om1/import/videos | unless-stopped |
| optional monitoring | Erreichbarkeit, Fehler, Speicherplatz | intern | monitoring data | unless-stopped |

Wichtige Designentscheidungen:

- Der Pull-Service läuft mit Host-Netzwerk. Bei Variante A vermeidet das Probleme mit mDNS/SSDP, Kamera-Callbacks und der aus lokalen MAC-Adressen abgeleiteten GUID. Die gepaarte MAC-Identität muss trotzdem zum Host passen oder ausdrücklich konfiguriert werden. Eine feste Kamera-IP oder DHCP-Reservation ist vorzuziehen.
- Bei Variante B bleibt die Default Route über LAN, nur das Kamera-Subnetz wird über das zusätzliche WLAN-Interface geroutet.
- Die Kamera wird nicht als vertrauenswürdiger Client ins LAN geroutet. Ein etwaiger PTP/IP-Event-Listener wird nicht öffentlich exponiert.
- Das Webinterface bindet standardmäßig an `127.0.0.1:8080`. Eine LAN-Freigabe erfordert Authentifizierung, HTTPS und CSRF-Schutz für ändernde Anfragen.
- Freigegebene Root-Pfade werden beim Deployment gesetzt und müssen für frei wählbare Unterordner von Immich rekursiv eingelesen werden. Das Webinterface darf nur Unterpfade darin auswählen. Pfade werden normalisiert und vor jedem Schreibzugriff erneut gegen die Allowlist geprüft. Ein neuer Root erfordert eine separate Deployment- und Immich-Anpassung.
- Foto- und Videoordner sind unabhängig konfigurierbar und werden persistent gespeichert. Standard sind `/data/om1/import/fotos` und `/data/om1/import/videos`.
- Immich erhält nur Lesezugriff auf beide Importordner. om1-bridge erhält Schreibzugriff auf Staging, beide Importordner und State, aber keinen Immich-API-Key.
- Downloads werden als `.part` in `/data/om1/.staging` geschrieben und erst nach Größen- oder Prüfsummenprüfung atomar in den passenden Zielordner verschoben. Immich soll beide Importordner, nicht das Staging, überwachen.
- Config und State bleiben nach einem Container-Neustart erhalten. Ein State-File oder eine kleine Datenbank merkt sich Einstellungen und bereits geladene Dateien.

## 8. Netzwerkoptionen

Wichtig: Offizielles OM Capture und ein eigener PC-Connection-Client sind nicht dasselbe. OM Capture ist ein Push-Workflow nach Windows/macOS. Ein eigener Client kann stattdessen das PTP/IP-Protokoll verwenden. om-tether liefert dafür bereits eine Clean-room-Basis. Die Kompatibilität mit der originalen OM-1, Bestandsimporten, Video und dauerhaftem Betrieb ist noch zu testen. ([om-tether](https://github.com/n0p/om-tether), [om-tether Status](https://github.com/n0p/om-tether/blob/d157993f938508634273b45ab5524fc49f45602f/docs/STATUS.md), [OM-1-Anleitung, S. 293](https://www.manualslib.de/manual/858752/Olympus-Om-System-Om-1.html?page=293))

| Option | Beschreibung | Vorteil | Risiko | Empfehlung |
| --- | --- | --- | --- | --- |
| A: PC Connection mit om-tether/PTP-IP | Die OM-1 wählt sich ins bestehende WLAN ein. Ein Docker-Daemon auf dem LAN-angebundenen DXP2800 verhält sich wie ein gekoppelter Computer und lädt Dateien über PTP/IP | Kein zusätzlicher WLAN-Adapter am DXP2800, vorhandene Clean-room-Basis, Daemon, Reconnect und atomare Downloads bereits angelegt | Original-OM-1 nicht validiert, dokumentierte Downloadformate sind JPEG/RAW, Video ist Must-have und unbestätigt, Bestandsimport erfordert Codeänderung | Nur weiterverfolgen, wenn der Video-Test mit der originalen OM-1 besteht. Bei Fehlschlag als Gesamtlösung verwerfen |
| B: Kamera-AP über zweites WLAN-Interface | Der Docker Host bleibt per LAN im Heimnetz. Ein zusätzliches USB-WLAN-Interface wählt sich in den Kamera-AP ein. Die Default Route bleibt über LAN, nur das Kamera-Subnetz wird über WLAN geroutet | OI.Share/OPC-Weg für Bestandsdateien, Heim-LAN und Immich bleiben erreichbar | Kompatibler USB-WLAN-Adapter nötig, mögliche Subnetzüberschneidung, OPC-Client und Video-Download auf der OM-1 weiterhin zu validieren | Fallback, aber ebenfalls erst nach positivem Video-Test als Gesamtlösung geeignet |
| C: Offizielles OM Capture mit NAS-Zielordner | OM Capture auf Windows/macOS schreibt neue Fotos in einen Ordner auf einem gemounteten NAS-Share | Offizieller Weg ohne eigene Protokollimplementierung | Zusätzlicher Rechner nötig, keine Bestandsimporte, kein Docker-nativer Pull, die offizielle Übersicht beschreibt Fotoübertragung, nicht Video | Derzeit keine nachweisbare Must-have-Gesamtlösung ([OM Capture Übersicht](https://software.omsystem.com/omcapture/en/)) |

## 9. Sicherheit

- Eigene SSID oder VLAN für die Kamera, keine Freigabe ins Internet.
- Firewall erlaubt nur die notwendige Kommunikation zwischen Docker Host und Kamera, typischerweise TCP 80 für OPC oder TCP 15740 und gegebenenfalls einen Event-Port für PTP/IP. Kein Event-Listener ins Internet oder in unbeteiligte Netze exponieren.
- Webinterface standardmäßig nur an localhost binden. Heim-LAN nur mit Authentifizierung, HTTPS und CSRF-Schutz, niemals öffentlich.
- Ordnerauswahl auf deployment-seitig freigegebene Roots beschränken, normalisierte Pfade prüfen und Path Traversal sowie Symlink-Ausbrüche blockieren.
- Immich erhält nur Lesezugriff auf beide Importordner. om1-bridge erhält keine Immich-API-Zugangsdaten.
- Dateirechte restriktiv setzen und Staging sowie State von der Immich-Ordnerüberwachung ausschließen.
- Logs ohne WLAN-Passwörter, Pairing-Geheimnisse und vollständige Dateipfade mit sensiblen Namen.
- Kein automatisches Löschen auf der Speicherkarte.
- Backup der State-Datenbank und der Compose-Konfiguration.
- Kamera-HTTP ist unverschlüsselt; WPA2 schützt die Funkstrecke, nicht Ende zu Ende. ([OI.Share Wi-Fi API map](https://github.com/nsud-dev/olympus-firmware-notes/issues/1))

## 10. Risiken

| ID | Risiko | Wahrscheinlichkeit | Impact | Maßnahme |
| --- | --- | --- | --- | --- |
| R1 | OPC-Endpunkte unterscheiden sich bei OM-1 Firmware von den dokumentierten Modellen | Mittel | Hoch | Früher Fallback-Test in WP1, Firmwarestand dokumentieren, Variante A separat prüfen |
| R2 | Offizieller OM-Capture-Push und eigener PTP/IP-Client werden funktional gleichgesetzt | Mittel | Hoch | Getrennte Tests und Architekturen. OM Capture nicht als Nachweis für om-tether oder Bestandsimporte werten |
| R3 | RAW-Dateien sind über WLAN langsam oder brechen ab | Hoch | Mittel | Atomare Downloads, Retry, Transferfenster, optionale JPEG-Vorschau |
| R4 | Immich importiert unfertige Dateien oder übersieht neue Dateien in einem der beiden Ordner | Mittel | Hoch | Staging außerhalb der Immich-Überwachung, atomares Verschieben, Foto- und Video-Import aus beiden Ordnern nach jedem Upgrade testen |
| R5 | Falsche Dateirechte verhindern Download oder Immich-Import | Mittel | Hoch | Dedizierter Benutzer oder Gruppe, minimale Schreib- und Leserechte, Rechte nach Host-Update prüfen |
| R6 | Speicher läuft voll | Mittel | Mittel | Quota-Monitoring, Alert, Archivierungsregel |
| R7 | Kamera geht in Sleep oder Akku leer | Mittel | Mittel | Netzteil, Wake-Einstellungen, definiertes Transferfenster |
| R8 | Aufnahmezeit in Immich stimmt nicht | Mittel | Niedrig | mtime, EXIF und vom automatischen Ordnerimport übernommenes Aufnahmedatum prüfen |
| R9 | Kamera-Subnetz 192.168.0.0/24 überschneidet sich mit dem Heim-LAN | Mittel | Hoch | Subnetze vor Option B prüfen, bei Überschneidung Policy Routing, Network Namespace oder separate Bridge einsetzen |
| R10 | om-tether funktioniert nicht mit der originalen OM-1 oder deren Firmware | Mittel | Hoch | Hardware-Spike in WP1 vor weiterer Entwicklung, bei Fehlschlag Variante B verwenden |
| R11 | Container-MAC, gepaarte MAC und Initiator-GUID passen nicht zusammen | Mittel | Hoch | Host-Netzwerk verwenden, Pairing und GUID-Log prüfen, bei Bedarf explizite MAC/GUID-Konfiguration ergänzen |
| R12 | 24-h-Betrieb scheitert an WLAN-Abbrüchen, Kamera-Sleep oder fehlendem Reconnect | Hoch | Hoch | Dauer- und Neustarttests, Keepalive und Backoff prüfen, Kamera-Stromversorgung klären, Alerts auf fehlende Transfers |
| R13 | Der gewählte Protokollpfad überträgt keine abgeschlossenen Videodateien oder bricht große Video-Downloads ab | Unbekannt | Sehr hoch | Video als erstes fachliches Go/No-Go testen, MOV/MP4 vollständig und abspielbar prüfen, Abbruch und Retry testen. Bei Fehlschlag Pfad als Gesamtlösung ausschließen |
| R14 | Das Webinterface erlaubt Schreibzugriffe außerhalb freigegebener Ordner | Niedrig bis mittel | Sehr hoch | Root-Allowlist, normalisierte Pfade, Symlink-Prüfung, erneute Validierung vor jedem Schreibzugriff und negative Pfad-Tests |
| R15 | Das Webinterface wird unauthentifiziert oder unverschlüsselt erreichbar | Mittel | Hoch | Standard nur localhost, LAN nur mit Authentifizierung und HTTPS, CSRF-Schutz, keine öffentliche Freigabe |
| R16 | Fotos und Videos werden vertauscht abgelegt oder Immich liest nur einen der beiden Ordner | Mittel | Hoch | Routing-Tests für JPEG, RAW, MOV und MP4, Importtest aus beiden Ordnern und sichtbare Zielordner-Anzeige je Transfer |

## 11. Testmatrix

| Test | Szenario | Erwartetes Ergebnis |
| --- | --- | --- |
| T1 | Einzelnes JPEG | Datei landet bytegleich ausschließlich im konfigurierten Fotoordner |
| T2 | Einzelnes RAW | ORF landet bytegleich ausschließlich im konfigurierten Fotoordner |
| T3 | RAW+JPEG | Beide Dateien werden erkannt, geladen und gemeinsam im Fotoordner abgelegt |
| T4 | Abgeschlossenes MOV/MP4 nach der Aufnahme | Video wird automatisch erkannt, vollständig und bytegleich ausschließlich im konfigurierten Videoordner geladen und ist abspielbar. Fehlschlag bedeutet: Go/No-Go nicht bestanden |
| T5 | 100 Dateien im Batch | Vollständig, mit Fortschrittslog |
| T6 | Abbruch mitten in einer Foto- oder Videodatei | Keine korrupte Enddatei, sauberer Retry, Video anschließend vollständig und abspielbar |
| T7 | Erneut mit gleicher Karte | Keine Duplikate |
| T8 | Kamera geht zwischendrin aus | Service meldet Fehler und startet später neu |
| T9 | Immich nicht erreichbar | Dateien bleiben vollständig in ihren Zielordnern erhalten, Import nach Immich-Wiederanlauf prüfen |
| T10 | Datenträger voll | Alert, keine stillen Datenverluste |
| T11 | Docker-Host-Neustart | Services kommen per Restart-Policy wieder hoch |
| T12 | Immich-Upgrade | Import funktioniert weiter oder Rollback ist dokumentiert |
| T13 | PC Connection Pairing und Discovery | USB-Kopplung, `discover` und `info` funktionieren mit der originalen OM-1 oder der Fehler ist reproduzierbar dokumentiert |
| T14 | Bestandsdateien nach Erweiterung | Vorhandene JPEG/RAW-Dateien werden ohne Duplikate und ohne Kartenänderung geladen |
| T15 | Dauerbetrieb | Definierter Soak-Test mit WLAN-Abbruch, Kamera-Neustart und Reconnect ohne Datenverlust |
| T16 | Docker-Neustart | Host-Netzwerk, MAC/GUID, State und Restart-Policy führen zu einem kontrollierten Wiederanlauf |
| T17 | Foto und Video im automatischen Immich-Ordnerimport | Beide erscheinen ohne Uploader oder API-Keys aus ihren jeweiligen Ordnern in Immich. Das Video ist abspielbar und hat das korrekte Aufnahmedatum |
| T18 | Laufender Download im Staging | Immich importiert keine `.part`-Datei. Erst die fertige Datei erscheint nach dem atomaren Verschieben im passenden Zielordner |
| T19 | Kamera-Verbindung über das Webinterface | Discovery, Verbinden, Trennen und Pairing-Status sind bedienbar. Laufende Vorgänge blockieren die Oberfläche nicht und zeigen Status oder Fehler |
| T20 | Ordner im Webinterface ändern | Gültige Ziele innerhalb freigegebener Roots werden nach Schreibtest gespeichert. Ungültige, nicht beschreibbare oder außerhalb liegende Pfade werden feldbezogen abgelehnt |
| T21 | Getrennte Ablage mit benutzerdefinierten Ordnern | JPEG und RAW landen nur im eingestellten Fotoordner, MOV und MP4 nur im eingestellten Videoordner. Kein Transfer erscheint im falschen Ziel |
| T22 | Container-Neustart nach Web-Konfiguration | Kamera-Einstellungen, beide Zielordner und Dedup-State bleiben erhalten. Die Verbindung verhält sich kontrolliert und der Status ist wieder sichtbar |
| T23 | Web- und Pfad-Sicherheit | Unauthentifizierte ändernde Aufrufe, CSRF, Path Traversal und Symlink-Ausbrüche werden blockiert. Das Webinterface ist nicht öffentlich erreichbar |

## 12. Abnahmekriterien

- Neue Dateien erscheinen ohne OI.Share-App und ohne OM Capture automatisch in ihren Zielordnern, nachdem der gewählte Protokollpfad mit der originalen OM-1 validiert wurde.
- Ein abgeschlossenes Video wird automatisch, vollständig und abspielbar im konfigurierten Videoordner abgelegt. Ohne diesen Nachweis ist das Gesamtsystem nicht abgenommen.
- Das Webinterface ermöglicht Kamera-Discovery, Verbinden, Trennen, Pairing-Status, persistente Download-Einstellungen und die Anzeige von Transferfortschritt und Fehlern.
- Foto- und Videoordner sind unabhängig einstellbar. Ungültige oder nicht freigegebene Pfade werden abgelehnt. JPEG/RAW und MOV/MP4 werden nachweislich nicht vertauscht abgelegt.
- Bestandsdateien werden nur als unterstützt ausgewiesen, wenn der erweiterte Import mit der eigenen Kamera erfolgreich getestet wurde.
- Die geladene Datei ist größen- und optional prüfsummenidentisch mit der Kameradatei.
- Ein erneuter Lauf erzeugt keine Duplikate.
- Unterbrochene Transfers hinterlassen keine korrupten Enddateien.
- Immich importiert Fotos und Videos ohne eigenen Uploader aus beiden konfigurierten Ordnern. Das Video ist abspielbar und hat das korrekte Aufnahmedatum.
- Immich importiert keine unfertige `.part`-Datei aus dem Staging.
- Die Speicherkarte wird nicht verändert.
- Die Services starten nach einem Reboot selbstständig. Kamera-Einstellungen, beide Zielordner und Dedup-State bleiben erhalten.
- Das Webinterface ist nur über localhost oder eine authentifizierte HTTPS-Verbindung erreichbar. Path Traversal und Symlink-Ausbrüche werden blockiert.
- Fehler erzeugen einen sichtbaren Alert, eine feldbezogene Formularfehlermeldung oder einen klaren Log-Eintrag.
- Es sind keine Immich-API-Keys oder Uploader-Zugangsdaten erforderlich.
- Rollback auf die vorherige Compose-Version ist dokumentiert und getestet.

## 13. Betrieb

- Monitoring: Container- und Web-Status, Kamera-Verbindung, letzter erfolgreicher Download, Staging- sowie Foto- und Videoordner-Größe, freier Speicher, fehlgeschlagene Web-Anmeldungen und ausbleibender Immich-Import aus beiden Ordnern.
- Backup: Config und State-Datenbank, Compose-Dateien, Ordnerrechte und Immich-Importkonfiguration, optional beide Importordner.
- Updates: Erst Immich und Kamera-Firmware in einem Testfenster prüfen, dann produktiv.
- Rollback: Vorherige Compose-Version und State-Backup bereithalten.
- Dokumentation: Webzugang, Anschluss und Verbindung der Kamera, Ordnerwahl, Start des Transfers, Fehlerbild, Wiederanlauf und Immich-Ordnerimport.

## 14. Entscheidungspunkte

- D1: Keine Firmware-Modifikation. Begründung: höheres Risiko, Garantie- und Supportproblem, nicht nötig für den Pull-Weg.
- D2: Variante A mit eigenem PTP/IP-Client auf Basis von om-tether wird zuerst als Spike geprüft. Offizielles OM Capture ist davon getrennt zu behandeln. Variante B über OI.Share/OPC bleibt der Fallback, muss aber ebenfalls den Video-Nachweis erbringen.
- D3: Immich-Integration ausschließlich über den vorhandenen automatischen Ordnerimport. Kein Immich-Uploader, keine API-Anbindung und keine API-Keys.
- D4: Löschen auf der Kamera bleibt aus.
- D5: Kamera-Zugriff wird segmentiert und nicht öffentlich exponiert.
- D6: Reverse Engineering baut auf dem Clean-room-Projekt om-tether auf. Keine Vendor-Binärdateien kopieren, keine Firmware verändern, MIT-Lizenz und NOTICE mitführen.
- D7: Video-Download abgeschlossener Dateien ist Must-have. Ein Protokollpfad ohne erfolgreichen Video-Test wird nicht weiter als Gesamtlösung verfolgt.
- D8: Der Client erhält ein Webinterface für Verbindung, Download-Einstellungen und Transferstatus. Lange Vorgänge laufen als Hintergrundjobs. Frontend-Stack und visuelles Design sind noch offen.
- D9: Foto- und Videoordner sind unabhängig konfigurierbar. Die Auswahl ist auf freigegebene Docker-Mounts begrenzt. Immich soll beide Ordner automatisch einlesen. Die konfigurierte Überwachung ist zu prüfen.

## 15. Nächster konkreter Schritt

WP1 als read-only Spike mit om-tether starten: Firmwarestand der originalen OM-1 notieren, PC Connection aktivieren und die einmalige USB-Kopplung durchführen. Den Daemon zunächst mit Host-Netzwerk und fester Kamera-IP oder DHCP-Reservation testen. Pairing, MAC/GUID, `discover`, `info` und JPEG/RAW-Download nach `/data/om1/import/fotos` protokollieren. Unmittelbar danach ein abgeschlossenes MOV/MP4 über denselben Pfad nach `/data/om1/.staging` laden, atomar nach `/data/om1/import/videos` verschieben und Vollständigkeit sowie Wiedergabe prüfen. Das ist das Protokoll-Go/No-Go für Variante A. Den automatischen Immich-Import aus beiden Ordnern danach separat abnehmen. Erst bei Erfolg mit WP2, WP3 und WP5 fortfahren: om1-bridge mit Backend-API und Webinterface für Discovery, Verbinden/Trennen, zwei validierte Ordnerfelder, persistente Einstellungen und Transferstatus ausbauen. Standardmäßig nur an localhost binden. Bei einem negativen Video-Test Variante A als Gesamtlösung stoppen und Variante B mit kompatiblem USB-WLAN-Adapter einschließlich desselben Video-Tests prüfen. Keine Lösch-, Live-View- oder Kamerasteuerungsfunktionen aktivieren.
