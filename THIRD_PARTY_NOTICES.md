# Third-Party-Hinweise

## om-tether (eingebunden unter `services/om1-bridge/vendor/omtether/`)

- **Quelle:** https://github.com/n0p/om-tether
- **GePinnter Commit:** `d157993f938508634273b45ab5524fc49f45602f` (v0.5.0-beta2)
- **Lizenz:** MIT — siehe `services/om1-bridge/vendor/omtether-LICENSE`
- **NOTICE:** siehe `services/om1-bridge/vendor/omtether-NOTICE.md`

Die Vendor-Kopie ist unverändert aus dem oben genannten Commit übernommen.
Eigene Änderungen am om-tether-Code: keine (die Integration erfolgt über die
Wrapper-Klasse `app/core/om1_client.py`).

**Wichtiger Hinweis:** Die Hardwaretests und Protokollannahmen von om-tether
beziehen sich auf die OM-1 Mark II mit Firmware 1.00. Die Kompatibilität mit
der originalen OM-1 ist nicht bestätigt. Der Video-Download ist ein
Go/No-Go-Kriterium und muss mit der eigenen Kamera validiert werden.
