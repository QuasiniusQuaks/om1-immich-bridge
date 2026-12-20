import asyncio
import random
import uuid
from datetime import datetime, timezone
from typing import Optional, Callable

from .config import get_settings
from .state import StateManager


# Simulated files on the camera SD card
SIMULATED_FILES = [
    {"name": "P001001.JPG", "size": 4_532_121, "type": "photo", "format": "JPEG"},
    {"name": "P001001.ORF", "size": 18_234_567, "type": "photo", "format": "RAW"},
    {"name": "P001002.JPG", "size": 5_123_456, "type": "photo", "format": "JPEG"},
    {"name": "P001002.ORF", "size": 19_876_543, "type": "photo", "format": "RAW"},
    {"name": "P001003.JPG", "size": 4_789_012, "type": "photo", "format": "JPEG"},
    {"name": "P001003.ORF", "size": 17_654_321, "type": "photo", "format": "RAW"},
    {"name": "P001004.MOV", "size": 156_789_012, "type": "video", "format": "MOV"},
    {"name": "P001005.MOV", "size": 234_567_890, "type": "video", "format": "MOV"},
    {"name": "P001006.MP4", "size": 89_012_345, "type": "video", "format": "MP4"},
]


class CameraSimulator:
    """Simulates an OM-1 camera for demo purposes."""

    def __init__(self, state: StateManager):
        self.state = state
        self.settings = get_settings()
        self._connected = False
        self._discovering = False
        self._downloading = False

    @property
    def connected(self) -> bool:
        return self._connected

    async def discover(self) -> list[dict]:
        """Simulate camera discovery on the network."""
        self._discovering = True
        await asyncio.sleep(2)  # Simulate network discovery time
        self._discovering = False

        results = [
            {
                "ip": self.settings.OM1_HOST,
                "port": self.settings.OM1_PORT,
                "name": "OM-1",
                "mode": self.settings.OM1_MODE,
                "paired": self.state.get_connection().get("paired", False),
            }
        ]
        self.state.set_discovery_results(results)
        return results

    async def connect(self, host: Optional[str] = None, port: Optional[int] = None) -> dict:
        """Simulate connecting to the camera."""
        host = host or self.settings.OM1_HOST
        port = port or self.settings.OM1_PORT

        self.state.set_connection_status("connecting", camera_ip=host)
        await asyncio.sleep(1.5)  # Simulate connection time

        # Simulate occasional connection failure for realism
        if random.random() < 0.1:
            self.state.set_connection_status(
                "error",
                last_error="Verbindung zur Kamera fehlgeschlagen (Timeout)",
            )
            return {"success": False, "error": "Verbindung zur Kamera fehlgeschlagen"}

        self._connected = True
        paired = self.state.get_connection().get("paired", False)
        self.state.set_connection_status(
            "connected",
            camera_ip=host,
            paired=paired,
            last_error=None,
        )
        return {"success": True, "paired": paired}

    async def disconnect(self) -> dict:
        """Simulate disconnecting from the camera."""
        self._connected = False
        self.state.set_connection_status("disconnected", last_error=None)
        return {"success": True}

    async def pair(self) -> dict:
        """Simulate USB pairing with the camera."""
        if not self._connected:
            return {"success": False, "error": "Kamera nicht verbunden"}

        self.state.update_state("connection", {"paired": True})
        await asyncio.sleep(1)
        return {"success": True, "message": "Pairing erfolgreich"}

    def get_available_files(self) -> list[dict]:
        """Return list of files available on the camera."""
        downloaded = set(self.state.get_state("downloaded_files", []))
        return [
            {**f, "downloaded": f["name"] in downloaded}
            for f in SIMULATED_FILES
        ]

    async def download_file(
        self,
        filename: str,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> dict:
        """Simulate downloading a file from the camera."""
        if not self._connected:
            return {"success": False, "error": "Kamera nicht verbunden"}

        file_info = next((f for f in SIMULATED_FILES if f["name"] == filename), None)
        if not file_info:
            return {"success": False, "error": f"Datei {filename} nicht gefunden"}

        if self.state.is_downloaded(filename):
            return {"success": False, "error": f"Datei {filename} bereits heruntergeladen"}

        transfer_id = str(uuid.uuid4())
        transfer = {
            "id": transfer_id,
            "filename": filename,
            "size": file_info["size"],
            "type": file_info["type"],
            "format": file_info["format"],
            "status": "downloading",
            "progress": 0,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "error": None,
            "target_dir": None,
        }
        self.state.add_transfer(transfer)

        # Simulate download with progress
        chunk_size = file_info["size"] // 20
        downloaded = 0
        for i in range(20):
            await asyncio.sleep(0.3)  # Simulate network delay
            downloaded = min(downloaded + chunk_size, file_info["size"])
            progress = int((downloaded / file_info["size"]) * 100)
            self.state.update_transfer(transfer_id, {"progress": progress})
            if progress_callback:
                progress_callback(downloaded, file_info["size"])

        # Determine target directory
        settings = get_settings()
        if file_info["type"] == "photo":
            target_dir = self.state.get_config("photo_dir", settings.OM1_PHOTO_DIR)
        else:
            target_dir = self.state.get_config("video_dir", settings.OM1_VIDEO_DIR)

        self.state.update_transfer(
            transfer_id,
            {
                "status": "completed",
                "progress": 100,
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "target_dir": target_dir,
            },
        )
        self.state.mark_downloaded(filename)

        return {
            "success": True,
            "transfer_id": transfer_id,
            "target_dir": target_dir,
        }

    async def download_all_new(self) -> dict:
        """Download all new files from the camera."""
        if not self._connected:
            return {"success": False, "error": "Kamera nicht verbunden"}

        available = self.get_available_files()
        new_files = [f for f in available if not f["downloaded"]]

        if not new_files:
            return {"success": True, "message": "Keine neuen Dateien", "count": 0}

        results = []
        for f in new_files:
            result = await self.download_file(f["name"])
            results.append({"filename": f["name"], **result})

        return {
            "success": True,
            "count": len(results),
            "results": results,
        }
