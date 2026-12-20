# Projektplan Kurzform

Stand: 20.12.2026

Gesamtaufwand grob: 15 bis 24,5 Personentage.

| Phase | Zeitraum | Inhalt | Meilenstein |
| --- | --- | --- | --- |
| Phase 1 | 21.12.2026 bis 27.12.2026 | WP0, WP1 | Kamera-Zugang getestet und Video-Go/No-Go entschieden |
| Phase 2 | 28.12.2026 bis 10.01.2027 | WP2, WP3, WP4 | Getrennter deduplizierter Download von Fotos und Videos |
| Phase 3 | 11.01.2027 bis 24.01.2027 | WP5, WP6, WP7 | Webinterface, Immich-Import aus beiden Ordnern und Härtung |
| Phase 4 | 25.01.2027 bis 31.01.2027 | WP8, WP9 | Test, Abnahme und Betriebsdokumentation |

Entscheidung: keine Firmware-Modifikation, kein automatisches Löschen. Zuerst PC Connection mit einem eigenen PTP/IP-Daemon auf Basis von om-tether als read-only Spike testen. Der Download abgeschlossener Videodateien ist Must-have und Go/No-Go-Kriterium. Bei Fehlschlag wird der betreffende Pfad nicht als Gesamtlösung weiterverfolgt. OI.Share/OPC über den Kamera-AP muss denselben Video-Nachweis erbringen. Der Client erhält ein Webinterface für Verbindung, persistente Einstellungen und Transferstatus. Foto- und Videoordner sind unabhängig konfigurierbar und auf freigegebene Roots begrenzt. Immich soll beide Ordner automatisch einlesen. Die konfigurierte Überwachung ist zu prüfen. Kein Uploader und keine API-Keys. Bestandsimport und 24-h-Betrieb sind nicht vorauszusetzen.
