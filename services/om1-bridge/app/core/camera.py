import asyncio
import io
import random
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Callable

from PIL import Image, ImageDraw, ImageFont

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

    def _generate_sample_jpeg(self, filename: str, width: int = 1920, height: int = 1080) -> bytes:
        """Generate a sample JPEG image for demo purposes."""
        # Create a gradient background with some shapes
        img = Image.new("RGB", (width, height), color="#1a1a2e")
        draw = ImageDraw.Draw(img)

        # Draw gradient-like rectangles
        colors = ["#16213e", "#0f3460", "#533483", "#e94560"]
        for i, color in enumerate(colors):
            x0 = (width // 4) * i
            draw.rectangle([x0, 0, x0 + width // 4, height], fill=color)

        # Draw a circle (simulating a lens/subject)
        center_x, center_y = width // 2, height // 2
        radius = min(width, height) // 4
        draw.ellipse(
            [center_x - radius, center_y - radius, center_x + radius, center_y + radius],
            fill="#e94560",
            outline="#ffffff",
            width=4,
        )

        # Draw filename text
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48)
        except OSError:
            font = ImageFont.load_default()

        text = f"OM-1 Demo\n{filename}"
        draw.text((40, 40), text, fill="#ffffff", font=font)

        # Save to bytes
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        return buffer.getvalue()

    def _generate_sample_raw(self, filename: str) -> bytes:
        """Generate a dummy RAW file (ORF) for demo purposes."""
        # RAW files are complex; for demo we create a file with header + random data
        header = b"IIRO\x08\x00\x00\x00OM1-DEMO-RAW"
        # Add some pseudo-random data to reach approximate size
        data = header + bytes(random.getrandbits(8) for _ in range(1024 * 1024))
        return data

    def _generate_sample_video(self, filename: str) -> bytes:
        """Generate a dummy video file (MOV/MP4) for demo purposes."""
        # Create a minimal valid MP4/MOV header with ftyp box
        if filename.endswith(".mov"):
            ftyp = b"\x00\x00\x00\x18ftypqt  \x00\x00\x00\x00qt  \x00\x00\x00\x00"
        else:
            ftyp = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
        # Add dummy mdat box with some data
        mdat_header = b"\x00\x00\x10\x00mdat"
        dummy_data = bytes(random.getrandbits(8) for _ in range(1024 * 512))
        return ftyp + mdat_header + dummy_data

    def _write_file_atomically(self, target_path: Path, data: bytes, staging_dir: Path) -> None:
        """Write file to staging first, then atomically move to target."""
        staging_dir.mkdir(parents=True, exist_ok=True)
        target_path.parent.mkdir(parents=True, exist_ok=True)

        staging_path = staging_dir / f"{target_path.name}.part"
        staging_path.write_bytes(data)
        staging_path.rename(target_path)

    async def download_file(
        self,
        filename: str,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> dict:
        """Simulate downloading a file from the camera and write real file to disk."""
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
            await asyncio.sleep(0.2)  # Simulate network delay
            downloaded = min(downloaded + chunk_size, file_info["size"])
            progress = int((downloaded / file_info["size"]) * 100)
            self.state.update_transfer(transfer_id, {"progress": progress})
            if progress_callback:
                progress_callback(downloaded, file_info["size"])

        # Determine target directory
        settings = get_settings()
        if file_info["type"] == "photo":
            target_dir = Path(self.state.get_config("photo_dir", settings.OM1_PHOTO_DIR))
        else:
            target_dir = Path(self.state.get_config("video_dir", settings.OM1_VIDEO_DIR))

        staging_dir = Path(settings.OM1_STAGING)
        target_path = target_dir / filename

        # Generate real file content based on type
        try:
            if file_info["format"] == "JPEG":
                data = self._generate_sample_jpeg(filename)
            elif file_info["format"] == "RAW":
                data = self._generate_sample_raw(filename)
            else:  # MOV/MP4
                data = self._generate_sample_video(filename)

            # Write atomically via staging
            self._write_file_atomically(target_path, data, staging_dir)

            self.state.update_transfer(
                transfer_id,
                {
                    "status": "completed",
                    "progress": 100,
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "target_dir": str(target_dir),
                    "size": len(data),
                },
            )
            self.state.mark_downloaded(filename)

            return {
                "success": True,
                "transfer_id": transfer_id,
                "target_dir": str(target_dir),
            }
        except OSError as e:
            self.state.update_transfer(
                transfer_id,
                {"status": "failed", "error": f"Datei konnte nicht geschrieben werden: {e}"},
            )
            return {"success": False, "error": str(e)}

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
