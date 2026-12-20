# Immich-Ordnerimport

Es gibt keinen eigenen Immich-Uploader. Anforderung: Die vorhandene Immich-Instanz muss `/data/om1/import` mit den Unterordnern `fotos` und `videos` rekursiv automatisch einlesen oder beide Unterordner einzeln überwachen. Die tatsächlich konfigurierte Überwachung ist vor dem Produktivbetrieb zu prüfen.

- om1-bridge schreibt unfertige Downloads als `.part` nach `/data/om1/.staging`.
- Staging und State dürfen nicht von Immich überwacht werden.
- JPEG/RAW werden nach Größen- oder Prüfsummenprüfung atomar in den konfigurierten Fotoordner verschoben. MOV/MP4 werden atomar in den unabhängig konfigurierten Videoordner verschoben.
- Immich benötigt Lesezugriff auf die überwachten Importordner, aber keinen Zugriff auf Staging oder State.
- Innerhalb eines rekursiv überwachten Roots können Unterordner ohne Immich-Änderung gewählt werden. Bei einzeln überwachten Ordnern oder einem neuen Root müssen Mounts, Immich-Importpfade und Leserechte angepasst werden. Das Webinterface ändert keine Immich-Konfiguration.
- Es werden weder `IMMICH_URL` noch `IMMICH_API_KEY` oder Upload-State benötigt.

Abnahme: JPEG und RAW erscheinen ohne Uploader aus dem Fotoordner in Immich. Ein abgeschlossenes MOV/MP4 erscheint aus dem Videoordner, ist abspielbar und hat das korrekte Aufnahmedatum. Eine `.part`-Datei darf niemals importiert werden.
