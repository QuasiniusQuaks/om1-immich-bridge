"""OM-1 Camera Client — einheitliche Schnittstelle für Demo und Produktivbetrieb.

Im Demo-Modus (OM1_DEMO_MODE=true) wird der CameraSimulator verwendet.
Im Produktiv-Modus (OM1_DEMO_MODE=false) wird om-tether (TetherDaemon) verwendet.

om-tether ist unter vendor/omtether/ gepinnt embedded (MIT-Lizenz, siehe
vendor/omtether-LICENSE und vendor/omtether-NOTICE.md).
GePinnter Commit: siehe vendor/OMTETHER_COMMIT
"""

import logging
import shutil
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Callable

from .config import get_settings
from .state import StateManager
from .camera import CameraSimulator

log = logging.getLogger(__name__)

# om-tether vendor path hinzufügen
VENDOR_PATH = Path(__file__).parent.parent.parent / "vendor"
if str(VENDOR_PATH) not in sys.path:
    sys.path.insert(0, str(VENDOR_PATH))

# Foto/Video Formate für Routing
PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".orf", ".raw", ".cr2", ".nef", ".arw", ".dng", ".pef", ".rw2"}
VIDEO_EXTENSIONS = {".mov", ".mp4", ".avi", ".mkv", ".m4v", ".mpg", ".mpeg"}


def get_file_type(filename: str) -> str:
    """Determine if a file is a photo or video based on extension."""
    ext = Path(filename).suffix.lower()
    if ext in PHOTO_EXTENSIONS:
        return "photo"
    elif ext in VIDEO_EXTENSIONS:
        return "video"
    return "unknown"


class Om1CameraClient:
    """Einheitlicher Kamera-Client für Demo und Produktivbetrieb."""

    def __init__(self, state: StateManager):
        self.state = state
        self.settings = get_settings()
        self._demo_mode = self.settings.OM1_DEMO_MODE

        if self._demo_mode:
            log.info("OM1CameraClient: Demo-Modus aktiv (Simulator)")
            self._impl = CameraSimulator(state)
        else:
            log.info("OM1CameraClient: Produktiv-Modus aktiv (om-tether)")
            self._impl = Om1TetherClient(state)

    @property
    def connected(self) -> bool:
        return self._impl.connected

    @property
    def demo_mode(self) -> bool:
        return self._demo_mode

    async def discover(self) -> list[dict]:
        return await self._impl.discover()

    async def connect(self, host: Optional[str] = None, port: Optional[int] = None) -> dict:
        return await self._impl.connect(host, port)

    async def disconnect(self) -> dict:
        return await self._impl.disconnect()

    async def pair(self) -> dict:
        return await self._impl.pair()

    def get_available_files(self) -> list[dict]:
        return self._impl.get_available_files()

    async def download_file(self, filename: str, progress_callback: Optional[Callable] = None) -> dict:
        return await self._impl.download_file(filename, progress_callback)

    async def download_all_new(self) -> dict:
        return await self._impl.download_all_new()

    def start_background_daemon(self) -> None:
        """Start continuous background download (produktiv only)."""
        if hasattr(self._impl, "start_background_daemon"):
            self._impl.start_background_daemon()

    def stop_background_daemon(self) -> None:
        """Stop continuous background download (produktiv only)."""
        if hasattr(self._impl, "stop_background_daemon"):
            self._impl.stop_background_daemon()


class Om1TetherClient:
    """Produktiv-Kamera-Client basierend auf om-tether TetherDaemon."""

    def __init__(self, state: StateManager):
        self.state = state
        self.settings = get_settings()
        self._connected = False
        self._daemon = None
        self._daemon_thread: Optional[threading.Thread] = None
        self._download_queue: list[str] = []
        self._available_files: list[dict] = []

    @property
    def connected(self) -> bool:
        return self._connected

    async def discover(self) -> list[dict]:
        """Kamera-Discovery über om-tether (mDNS, SSDP, Port-Scan)."""
        self.state.update_state("connection", {"status": "discovering"})

        try:
            from omtether import discovery as omt_discovery

            # Discovery in Thread ausführen (blockierende Netzwerk-Operationen)
            loop = __import__("asyncio").get_event_loop()
            found = await loop.run_in_executor(None, self._run_discovery)

            results = [
                {
                    "ip": f.host,
                    "port": f.port,
                    "name": f.detail or "OM System Kamera",
                    "mode": f.mode or "ptpip",
                    "paired": self.state.get_connection().get("paired", False),
                }
                for f in found
            ]
            self.state.set_discovery_results(results)
            return results

        except ImportError as e:
            log.error(f"om-tether nicht verfügbar: {e}")
            self.state.set_connection_status("error", last_error="om-tether nicht installiert")
            return []
        except Exception as e:
            log.error(f"Discovery fehlgeschlagen: {e}")
            self.state.set_connection_status("error", last_error=str(e))
            return []

    def _run_discovery(self) -> list:
        """Führe om-tether Discovery aus (blockierend, für Executor)."""
        from omtether import discovery as omt_discovery
        return omt_discovery.discover(timeout=3.0, do_scan=True)

    async def connect(self, host: Optional[str] = None, port: Optional[int] = None) -> dict:
        """Verbinde mit der Kamera über PTP/IP."""
        host = host or self.state.get_config("om1_host", self.settings.OM1_HOST)
        port = port or self.state.get_config("om1_port", self.settings.OM1_PORT)

        self.state.set_connection_status("connecting", camera_ip=host)

        try:
            from omtether.ptpip import PtpIpTransport
            from omtether import ptp, olympus

            loop = __import__("asyncio").get_event_loop()

            def do_connect():
                transport = PtpIpTransport(host, port, timeout=10)
                transport.connect()
                session = ptp.PtpSession(transport)
                session.open()
                # Keepalive aktivieren
                try:
                    session.op(olympus.OC_TransferModeAlive, [1], check=False)
                except Exception:
                    pass
                return transport, session

            self._transport, self._session = await loop.run_in_executor(None, do_connect)
            self._connected = True

            # Verfügbare Dateien auflisten
            await self._refresh_file_list()

            self.state.set_connection_status(
                "connected",
                camera_ip=host,
                paired=True,
                last_error=None,
            )
            log.info(f"Verbunden mit Kamera {host}:{port}")
            return {"success": True, "paired": True}

        except ImportError as e:
            error_msg = f"om-tether nicht verfügbar: {e}"
            log.error(error_msg)
            self.state.set_connection_status("error", last_error=error_msg)
            return {"success": False, "error": error_msg}
        except Exception as e:
            error_msg = f"Verbindung fehlgeschlagen: {e}"
            log.error(error_msg)
            self.state.set_connection_status("error", last_error=error_msg)
            return {"success": False, "error": error_msg}

    async def disconnect(self) -> dict:
        """Trenne die Kamera-Verbindung."""
        self.stop_background_daemon()

        if hasattr(self, "_session") and self._session:
            try:
                self._session.close()
            except Exception:
                pass
            self._session = None
        if hasattr(self, "_transport") and self._transport:
            try:
                self._transport.close()
            except Exception:
                pass
            self._transport = None

        self._connected = False
        self.state.set_connection_status("disconnected", last_error=None)
        return {"success": True}

    async def pair(self) -> dict:
        """USB-Pairing — erfordert physischen USB-Zugriff."""
        return {
            "success": False,
            "error": "USB-Pairing muss manuell durchgeführt werden: "
                     "python3 -m omtether pair --slot 1 (mit Kamera per USB verbunden)",
        }

    async def _refresh_file_list(self) -> None:
        """Liste der verfügbaren Dateien auf der Kamera aktualisieren."""
        if not self._connected or not hasattr(self, "_session"):
            return

        try:
            loop = __import__("asyncio").get_event_loop()

            def get_files():
                handles = self._session.list_files()
                files = []
                for h in handles:
                    try:
                        info = self._session.get_object_info(h)
                        files.append({
                            "handle": h,
                            "name": info.filename,
                            "size": info.size,
                            "format": hex(info.format),
                            "type": get_file_type(info.filename),
                        })
                    except Exception:
                        continue
                return files

            self._available_files = await loop.run_in_executor(None, get_files)

        except Exception as e:
            log.warning(f"Dateiliste konnte nicht geladen werden: {e}")
            self._available_files = []

    def get_available_files(self) -> list[dict]:
        """Gibt die Liste der verfügbaren Kamera-Dateien zurück."""
        downloaded = set(self.state.get_state("downloaded_files", []))
        return [
            {**f, "downloaded": f["name"] in downloaded, "format": f.get("format", "unknown")}
            for f in self._available_files
        ]

    async def download_file(self, filename: str, progress_callback: Optional[Callable] = None) -> dict:
        """Lade eine einzelne Datei von der Kamera herunter."""
        if not self._connected:
            return {"success": False, "error": "Kamera nicht verbunden"}

        # Datei in der Liste finden
        file_info = next((f for f in self._available_files if f["name"] == filename), None)
        if not file_info:
            return {"success": False, "error": f"Datei {filename} nicht auf Kamera gefunden"}

        if self.state.is_downloaded(filename):
            return {"success": False, "error": f"Datei {filename} bereits heruntergeladen"}

        transfer_id = str(uuid.uuid4())
        file_type = get_file_type(filename)

        transfer = {
            "id": transfer_id,
            "filename": filename,
            "size": file_info.get("size", 0),
            "type": file_type,
            "format": file_info.get("format", "unknown"),
            "status": "downloading",
            "progress": 0,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "error": None,
            "target_dir": None,
        }
        self.state.add_transfer(transfer)

        try:
            loop = __import__("asyncio").get_event_loop()

            def do_download():
                handle = file_info["handle"]
                info = self._session.get_object_info(handle)
                data = self._session.get_object(handle, timeout=300)
                return info, data

            info, data = await loop.run_in_executor(None, do_download)

            # Zielordner bestimmen
            if file_type == "photo":
                target_dir = Path(self.state.get_config("photo_dir", self.settings.OM1_PHOTO_DIR))
            elif file_type == "video":
                target_dir = Path(self.state.get_config("video_dir", self.settings.OM1_VIDEO_DIR))
            else:
                self.state.update_transfer(transfer_id, {
                    "status": "failed",
                    "error": f"Unbekanntes Dateiformat: {filename}",
                })
                return {"success": False, "error": f"Unbekanntes Dateiformat: {filename}"}

            # Atomar schreiben via Staging
            staging_dir = Path(self.settings.OM1_STAGING)
            staging_dir.mkdir(parents=True, exist_ok=True)
            target_dir.mkdir(parents=True, exist_ok=True)

            staging_path = staging_dir / f"{filename}.part"
            target_path = target_dir / filename

            staging_path.write_bytes(data)
            staging_path.rename(target_path)

            self.state.update_transfer(transfer_id, {
                "status": "completed",
                "progress": 100,
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "target_dir": str(target_dir),
                "size": len(data),
            })
            self.state.mark_downloaded(filename)

            log.info(f"Download abgeschlossen: {filename} -> {target_path}")
            return {"success": True, "transfer_id": transfer_id, "target_dir": str(target_dir)}

        except Exception as e:
            error_msg = str(e)
            log.error(f"Download fehlgeschlagen: {filename}: {error_msg}")
            self.state.update_transfer(transfer_id, {
                "status": "failed",
                "error": error_msg,
            })
            return {"success": False, "error": error_msg}

    async def download_all_new(self) -> dict:
        """Lade alle neuen Dateien von der Kamera herunter."""
        if not self._connected:
            return {"success": False, "error": "Kamera nicht verbunden"}

        await self._refresh_file_list()
        available = self.get_available_files()
        new_files = [f for f in available if not f["downloaded"]]

        if not new_files:
            return {"success": True, "message": "Keine neuen Dateien", "count": 0}

        results = []
        for f in new_files:
            result = await self.download_file(f["name"])
            results.append({"filename": f["name"], **result})

        return {"success": True, "count": len(results), "results": results}

    def start_background_daemon(self) -> None:
        """Starte den kontinuierlichen Hintergrund-Daemon für Auto-Download."""
        if self._daemon_thread and self._daemon_thread.is_alive():
            log.warning("Daemon läuft bereits")
            return

        if not self._connected:
            log.warning("Kamera nicht verbunden — Daemon nicht gestartet")
            return

        self._daemon_stop = threading.Event()
        self._daemon_thread = threading.Thread(
            target=self._daemon_loop,
            daemon=True,
            name="om1-tether-daemon",
        )
        self._daemon_thread.start()
        log.info("Hintergrund-Daemon gestartet")
        self.state.update_state("worker", {"status": "running"})

    def stop_background_daemon(self) -> None:
        """Stoppe den Hintergrund-Daemon."""
        if hasattr(self, "_daemon_stop"):
            self._daemon_stop.set()
        if self._daemon_thread and self._daemon_thread.is_alive():
            self._daemon_thread.join(timeout=5)
        self._daemon_thread = None
        log.info("Hintergrund-Daemon gestoppt")
        self.state.update_state("worker", {"status": "idle"})

    def _daemon_loop(self) -> None:
        """Hintergrund-Loop: Poll für neue Dateien und lade sie herunter."""
        import asyncio

        while not getattr(self, "_daemon_stop", threading.Event()).is_set():
            try:
                if not self._connected:
                    time.sleep(5)
                    continue

                # Prüfe auf neue Dateien
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    loop.run_until_complete(self._check_and_download_new())
                finally:
                    loop.close()

                # Warte vor nächstem Poll
                for _ in range(30):
                    if getattr(self, "_daemon_stop", threading.Event()).is_set():
                        break
                    time.sleep(1)

            except Exception as e:
                log.error(f"Daemon-Fehler: {e}")
                time.sleep(10)

    async def _check_and_download_new(self) -> None:
        """Prüfe auf neue Dateien und lade sie herunter."""
        try:
            await self._refresh_file_list()
            available = self.get_available_files()
            new_files = [f for f in available if not f["downloaded"]]

            for f in new_files:
                log.info(f"Neuer Download (Daemon): {f['name']}")
                await self.download_file(f["name"])
        except Exception as e:
            log.error(f"Fehler beim Prüfen auf neue Dateien: {e}")
