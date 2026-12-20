# om1-bridge

Kamera-Client mit Webinterface und Backend-API für die OM System OM-1 zu Immich Bridge.

## Demo-Modus

Die aktuelle Version läuft im **Demo-Modus** mit simulierter Kamera. Es ist keine echte OM-1 Hardware erforderlich.

### Schnellstart (Demo)

```bash
# Variante 1: Deploy-Script
./deploy-demo.sh

# Variante 2: Docker Compose direkt
docker compose -f docker-compose.demo.yml up -d --build

# Variante 3: Lokal ohne Docker
cd services/om1-bridge
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Webinterface: http://localhost:8080
API-Docs: http://localhost:8080/docs

## Architektur

```
┌─────────────────────────────────────────────────┐
│                 Browser                          │
└─────────────────────┬───────────────────────────┘
                      │ HTTP
                      ▼
┌─────────────────────────────────────────────────┐
│              FastAPI Backend                     │
│  ┌─────────────┐  ┌─────────────┐  ┌──────────┐ │
│  │   Web-UI    │  │  REST API   │  │  State   │ │
│  │  (Static)   │  │  /api/*     │  │ Manager  │ │
│  └─────────────┘  └─────────────┘  └──────────┘ │
│                                                  │
│  ┌─────────────────────────────────────────────┐│
│  │           Camera Simulator                   ││
│  │  (Demo) oder om-tether (Produktion)          ││
│  └─────────────────────────────────────────────┘│
└─────────────────────────────────────────────────┘
                      │
                      ▼
        ┌─────────────────────────────┐
        │          Dateisystem         │
        │  /data/om1/.staging          │
        │  /data/om1/import/fotos      │
        │  /data/om1/import/videos     │
        └─────────────────────────────┘
                      │
                      ▼
              ┌──────────────┐
              │    Immich    │
              │ (Ordnerimport)│
              └──────────────┘
```

## API-Endpunkte

| Methode | Endpunkt | Beschreibung |
|---------|----------|--------------|
| GET | `/api/status` | Gesamtstatus (Kamera, Web, Worker) |
| POST | `/api/discovery` | Kamera-Discovery starten |
| GET | `/api/discovery` | Discovery-Ergebnisse abrufen |
| PUT | `/api/connection` | Verbinden/Trennen |
| GET | `/api/connection` | Verbindungsstatus |
| POST | `/api/connection/pair` | Pairing starten |
| GET | `/api/settings` | Einstellungen lesen |
| PUT | `/api/settings` | Einstellungen speichern |
| POST | `/api/folders/validate` | Ordner validieren |
| GET | `/api/transfers` | Transferliste |
| GET | `/api/transfers/{id}` | Einzelner Transfer |
| POST | `/api/transfers/{id}/retry` | Transfer wiederholen |
| GET | `/api/camera/files` | Dateien auf Kamera (Demo) |
| POST | `/api/camera/download` | Download starten (Demo) |
| GET | `/health` | Healthcheck |

## Konfiguration

Siehe `.env.example` für alle Optionen. Wichtige Einstellungen:

| Variable | Default | Beschreibung |
|----------|---------|--------------|
| `OM1_DEMO_MODE` | `true` | Demo-Modus mit simulierter Kamera |
| `OM1_WEB_HOST` | `127.0.0.1` | Web-Bind-Adresse |
| `OM1_WEB_PORT` | `8080` | Web-Port |
| `OM1_ALLOWED_ROOTS` | `/data/om1/import` | Erlaubte Root-Pfade |
| `OM1_PHOTO_DIR` | `/data/om1/import/fotos` | Foto-Zielordner |
| `OM1_VIDEO_DIR` | `/data/om1/import/videos` | Video-Zielordner |
| `OM1_STAGING` | `/data/om1/.staging` | Staging-Verzeichnis |

## Produktionsbetrieb

Für den Produktivbetrieb mit echter OM-1:

1. `OM1_DEMO_MODE=false` setzen
2. om-tether als gepinnte Dependency integrieren (siehe `THIRD_PARTY_NOTICES.md`)
3. `network_mode: host` in docker-compose.yml verwenden
4. Einmalige USB-Kopplung durchführen
5. Video-Download als Go/No-Go testen

Siehe `docs/projektplan-ausfuehrlich.md` für den vollständigen Projektplan.

## Entwicklung

```bash
cd services/om1-bridge
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8080
```

## Lizenz

Eigene Lizenz noch offen. Bei Wiederverwendung von om-tether müssen dessen MIT-Lizenz, Copyright-Hinweis und NOTICE erhalten bleiben.
