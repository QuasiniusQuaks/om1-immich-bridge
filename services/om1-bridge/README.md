# om1-bridge

Platzhalter für den read-only Kamera-Client mit Webinterface und Backend-API.

Der primäre Spike soll om-tether als gepinnte Clean-room-Basis für PC Connection und PTP/IP wiederverwenden. Vorhanden sind dort bereits Pairing, Discovery, Keepalive, Reconnect, atomare Downloads und State. Eigene Arbeit konzentriert sich auf Docker, Hintergrundjobs, Status-API, Webinterface, persistente Einstellungen, Deduplizierung und den verpflichtenden Video-Download.

Das Webinterface bietet Bereiche für Verbindung, Downloads und Transfers. Kamera-Discovery, Verbinden/Trennen und Pairing-Status werden ebenso abgebildet wie zwei unabhängige Ordnerfelder, Schreibtests, Fortschrittsanzeige und Fehler. Frontend-Stack und visuelles Design sind noch nicht festgelegt.

Downloads werden als `.part` nach `/data/om1/.staging` geschrieben. JPEG/RAW werden nach Prüfung atomar in den konfigurierten Fotoordner verschoben, MOV/MP4 in den unabhängig konfigurierten Videoordner. Standard sind `/data/om1/import/fotos` und `/data/om1/import/videos`. Beide Ordner liegen innerhalb der deployment-seitig freigegebenen Roots. Immich soll beide Ordner, nicht Staging oder State, einlesen. Die konfigurierte Überwachung ist zu prüfen. Ein Uploader und API-Keys sind nicht vorgesehen.

Der vorhandene Daemon ignoriert bei leerem State bereits vorhandene Kartendateien. `OM1_INCLUDE_EXISTING` ist deshalb zunächst nur eine geplante Erweiterung und wird erst nach bestandenem Video-Test behandelt. Dokumentiert sind JPEG/RAW-Downloadformate, nicht Video. Ein abgeschlossenes MOV/MP4 muss mit der originalen OM-1 vollständig und abspielbar übertragen werden. Bei Fehlschlag ist dieser Pfad als Gesamtlösung ausgeschlossen. Niemals auf der Kamera löschen und keine Vendor-Binärdateien übernehmen. MIT-Lizenz und NOTICE von om-tether mitführen.
