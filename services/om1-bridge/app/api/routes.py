import os
import asyncio
import mimetypes
import socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse, Response
from pydantic import BaseModel, Field

from ..core.config import get_settings
from ..core.state import StateManager
from ..core.om1_client import Om1CameraClient
from ..core.pairing import PairingService
from ..models.schemas import (
    ConnectionRequest,
    ConnectionStatus,
    SettingsRequest,
    SettingsResponse,
    FolderValidateRequest,
    FolderValidateResponse,
    TransferInfo,
    DiscoveryResult,
    SystemStatus,
    CameraFile,
    DownloadRequest,
)

router = APIRouter(prefix="/api", tags=["api"])

# These will be initialized in main.py
state_manager: Optional[StateManager] = None
camera_client: Optional[Om1CameraClient] = None
pairing_service: Optional[PairingService] = None


def init_dependencies(state: StateManager, camera: Om1CameraClient) -> None:
    global state_manager, camera_client, pairing_service
    state_manager = state
    camera_client = camera
    pairing_service = PairingService(state)


def get_pairing() -> PairingService:
    if pairing_service is None:
        raise HTTPException(500, "Pairing service not initialized")
    return pairing_service


def get_state() -> StateManager:
    if state_manager is None:
        raise HTTPException(500, "State manager not initialized")
    return state_manager


def get_camera() -> Om1CameraClient:
    if camera_client is None:
        raise HTTPException(500, "Camera client not initialized")
    return camera_client


def _get_worker_status() -> str:
    """Get the current worker status."""
    state = get_state()
    worker = state.get_state("worker", {})
    if worker.get("status") == "running":
        return "running"
    # Check for active downloads
    active = [t for t in state.get_transfers() if t.get("status") == "downloading"]
    return "downloading" if active else "idle"


def validate_path_within_roots(path: str, allowed_roots: list[str]) -> tuple[bool, str]:
    """Validate that a path is within allowed roots and resolve symlinks."""
    try:
        normalized = os.path.normpath(os.path.realpath(path))
        for root in allowed_roots:
            root_normalized = os.path.normpath(os.path.realpath(root))
            if normalized.startswith(root_normalized + os.sep) or normalized == root_normalized:
                return True, normalized
        return False, normalized
    except (OSError, ValueError) as e:
        return False, str(e)


# --- Status ---

@router.get("/status", response_model=SystemStatus)
async def get_status():
    """Get overall system status."""
    state = get_state()
    settings = get_settings()
    conn = state.get_connection()

    return SystemStatus(
        camera=ConnectionStatus(**conn),
        web={
            "host": settings.OM1_WEB_HOST,
            "port": settings.OM1_WEB_PORT,
            "status": "running",
        },
        worker={
            "status": _get_worker_status(),
            "queued_transfers": len([t for t in state.get_transfers() if t.get("status") == "pending"]),
        },
        demo_mode=settings.OM1_DEMO_MODE,
    )


# --- Discovery ---

@router.post("/discovery")
async def start_discovery(background_tasks: BackgroundTasks):
    """Start camera discovery as a background job."""
    camera = get_camera()
    state = get_state()

    state.update_state("connection", {"status": "discovering"})

    async def run_discovery():
        results = await camera.discover()
        state.set_discovery_results(results)
        # Restore previous connection status
        conn = state.get_connection()
        if conn.get("status") == "discovering":
            state.set_connection_status("disconnected")

    background_tasks.add_task(run_discovery)
    return {"message": "Discovery gestartet", "status": "running"}


@router.get("/discovery")
async def get_discovery_results():
    """Get discovery results."""
    state = get_state()
    return {"results": state.get_discovery_results()}


# --- Connection ---

@router.put("/connection")
async def set_connection(request: ConnectionRequest, background_tasks: BackgroundTasks):
    """Connect or disconnect from the camera."""
    camera = get_camera()
    state = get_state()

    if request.action == "connect":
        async def do_connect():
            result = await camera.connect(request.host, request.port)
            if not result.get("success"):
                state.set_connection_status("error", last_error=result.get("error"))

        background_tasks.add_task(do_connect)
        return {"message": "Verbindungsaufbau gestartet", "action": "connect"}

    elif request.action == "disconnect":
        result = await camera.disconnect()
        return {"message": "Verbindung getrennt", "action": "disconnect"}

    else:
        raise HTTPException(400, "Ungültige Aktion. Erlaubt: connect, disconnect")


@router.get("/connection", response_model=ConnectionStatus)
async def get_connection():
    """Get current connection status."""
    state = get_state()
    return ConnectionStatus(**state.get_connection())


@router.post("/connection/pair")
async def pair_camera(background_tasks: BackgroundTasks):
    """Initiate USB pairing with the camera."""
    camera = get_camera()

    async def do_pair():
        await camera.pair()

    background_tasks.add_task(do_pair)
    return {"message": "Pairing gestartet"}


# --- Settings ---

@router.get("/settings", response_model=SettingsResponse)
async def get_settings_endpoint():
    """Get current settings."""
    state = get_state()
    settings = get_settings()

    return SettingsResponse(
        photo_dir=state.get_config("photo_dir", settings.OM1_PHOTO_DIR),
        video_dir=state.get_config("video_dir", settings.OM1_VIDEO_DIR),
        om1_host=state.get_config("om1_host", settings.OM1_HOST),
        om1_port=state.get_config("om1_port", settings.OM1_PORT),
        om1_mode=state.get_config("om1_mode", settings.OM1_MODE),
        allowed_roots=settings.allowed_roots_list,
        staging_dir=settings.OM1_STAGING,
    )


@router.put("/settings")
async def update_settings(request: SettingsRequest):
    """Update settings."""
    state = get_state()
    settings = get_settings()
    updates = {}

    if request.photo_dir is not None:
        valid, normalized = validate_path_within_roots(request.photo_dir, settings.allowed_roots_list)
        if not valid:
            raise HTTPException(400, f"Fotoordner außerhalb der erlaubten Roots: {request.photo_dir}")
        updates["photo_dir"] = normalized

    if request.video_dir is not None:
        valid, normalized = validate_path_within_roots(request.video_dir, settings.allowed_roots_list)
        if not valid:
            raise HTTPException(400, f"Videoordner außerhalb der erlaubten Roots: {request.video_dir}")
        updates["video_dir"] = normalized

    if request.om1_host is not None:
        updates["om1_host"] = request.om1_host

    if request.om1_port is not None:
        updates["om1_port"] = request.om1_port

    if request.om1_mode is not None:
        updates["om1_mode"] = request.om1_mode

    state.update_config(updates)
    return {"message": "Einstellungen gespeichert", "updates": updates}


# --- Folder validation ---

@router.post("/folders/validate", response_model=FolderValidateResponse)
async def validate_folder(request: FolderValidateRequest):
    """Validate a folder path against allowed roots and test writability."""
    settings = get_settings()

    valid, normalized = validate_path_within_roots(request.path, settings.allowed_roots_list)
    if not valid:
        return FolderValidateResponse(
            valid=False,
            writable=False,
            message=f"Pfad außerhalb der erlaubten Roots: {request.path}",
            normalized_path=normalized,
        )

    # Check if path exists and is writable
    path = Path(normalized)
    if path.exists():
        if not path.is_dir():
            return FolderValidateResponse(
                valid=False,
                writable=False,
                message=f"Pfad ist kein Verzeichnis: {normalized}",
                normalized_path=normalized,
            )
        writable = os.access(path, os.W_OK)
        return FolderValidateResponse(
            valid=True,
            writable=writable,
            message="Ordner existiert und ist beschreibbar" if writable else "Ordner existiert, ist aber nicht beschreibbar",
            normalized_path=normalized,
        )
    else:
        # Try to create the directory
        try:
            path.mkdir(parents=True, exist_ok=True)
            return FolderValidateResponse(
                valid=True,
                writable=True,
                message="Ordner wurde erstellt",
                normalized_path=normalized,
            )
        except OSError as e:
            return FolderValidateResponse(
                valid=False,
                writable=False,
                message=f"Ordner konnte nicht erstellt werden: {e}",
                normalized_path=normalized,
            )


# --- Transfers ---

@router.get("/transfers")
async def get_transfers():
    """Get list of all transfers."""
    state = get_state()
    return {"transfers": state.get_transfers()}


@router.get("/transfers/{transfer_id}")
async def get_transfer(transfer_id: str):
    """Get a specific transfer."""
    state = get_state()
    transfer = state.get_transfer(transfer_id)
    if not transfer:
        raise HTTPException(404, "Transfer nicht gefunden")
    return transfer


@router.post("/transfers/{transfer_id}/retry")
async def retry_transfer(transfer_id: str, background_tasks: BackgroundTasks):
    """Retry a failed transfer."""
    state = get_state()
    camera = get_camera()

    transfer = state.get_transfer(transfer_id)
    if not transfer:
        raise HTTPException(404, "Transfer nicht gefunden")

    if transfer.get("status") != "failed":
        raise HTTPException(400, "Nur fehlgeschlagene Transfers können wiederholt werden")

    async def do_retry():
        state.update_transfer(transfer_id, {"status": "pending", "error": None})
        result = await camera.download_file(transfer["filename"])
        if not result.get("success"):
            state.update_transfer(transfer_id, {"status": "failed", "error": result.get("error")})

    background_tasks.add_task(do_retry)
    return {"message": "Wiederholung gestartet", "transfer_id": transfer_id}


# --- Camera files (demo) ---

@router.get("/camera/files")
async def get_camera_files():
    """Get list of files available on the camera (demo mode)."""
    camera = get_camera()
    return {"files": camera.get_available_files()}


@router.post("/camera/download")
async def download_files(request: DownloadRequest, background_tasks: BackgroundTasks):
    """Download files from the camera."""
    camera = get_camera()

    if not camera.connected:
        raise HTTPException(400, "Kamera nicht verbunden")

    if request.filename:
        async def do_download():
            await camera.download_file(request.filename)

        background_tasks.add_task(do_download)
        return {"message": f"Download von {request.filename} gestartet"}
    else:
        async def do_download_all():
            await camera.download_all_new()

        background_tasks.add_task(do_download_all)
        return {"message": "Download aller neuen Dateien gestartet"}


# --- Downloaded files (gallery) ---

@router.get("/files")
async def list_downloaded_files():
    """List all files in the photo and video target directories."""
    state = get_state()
    settings = get_settings()

    photo_dir = Path(state.get_config("photo_dir", settings.OM1_PHOTO_DIR))
    video_dir = Path(state.get_config("video_dir", settings.OM1_VIDEO_DIR))

    files = []

    for directory, file_type in [(photo_dir, "photo"), (video_dir, "video")]:
        if not directory.exists():
            continue
        for f in sorted(directory.iterdir()):
            if f.is_file() and not f.name.startswith("."):
                stat = f.stat()
                files.append({
                    "name": f.name,
                    "path": str(f),
                    "size": stat.st_size,
                    "type": file_type,
                    "modified": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                    "preview_url": f"/api/files/{file_type}/{f.name}/preview",
                    "download_url": f"/api/files/{file_type}/{f.name}/download",
                })

    return {"files": files, "photo_dir": str(photo_dir), "video_dir": str(video_dir)}


@router.get("/files/{file_type}/{filename}/preview")
async def preview_file(file_type: str, filename: str):
    """Serve a preview of a downloaded file (images inline, videos as stream)."""
    state = get_state()
    settings = get_settings()

    if file_type == "photo":
        base_dir = Path(state.get_config("photo_dir", settings.OM1_PHOTO_DIR))
    elif file_type == "video":
        base_dir = Path(state.get_config("video_dir", settings.OM1_VIDEO_DIR))
    else:
        raise HTTPException(400, "Ungültiger Dateityp")

    # Security: prevent path traversal
    file_path = (base_dir / filename).resolve()
    if not str(file_path).startswith(str(base_dir.resolve())):
        raise HTTPException(403, "Zugriff verweigert")

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(404, "Datei nicht gefunden")

    mime_type, _ = mimetypes.guess_type(str(file_path))
    if mime_type is None:
        mime_type = "application/octet-stream"

    # For images, serve inline. For RAW and videos, serve as download
    if mime_type.startswith("image/") and file_path.suffix.lower() in [".jpg", ".jpeg", ".png", ".gif", ".webp"]:
        return FileResponse(file_path, media_type=mime_type)
    else:
        return FileResponse(file_path, media_type=mime_type, filename=filename)


@router.get("/files/{file_type}/{filename}/download")
async def download_file_endpoint(file_type: str, filename: str):
    """Download a file from the target directory."""
    state = get_state()
    settings = get_settings()

    if file_type == "photo":
        base_dir = Path(state.get_config("photo_dir", settings.OM1_PHOTO_DIR))
    elif file_type == "video":
        base_dir = Path(state.get_config("video_dir", settings.OM1_VIDEO_DIR))
    else:
        raise HTTPException(400, "Ungültiger Dateityp")

    file_path = (base_dir / filename).resolve()
    if not str(file_path).startswith(str(base_dir.resolve())):
        raise HTTPException(403, "Zugriff verweigert")

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(404, "Datei nicht gefunden")

    return FileResponse(file_path, filename=filename, media_type="application/octet-stream")


# --- USB Pairing ---

class PairingRegisterRequest(BaseModel):
    slot: int = Field(..., ge=1, le=4)
    name: Optional[str] = None


@router.get("/pairing/usb-devices")
async def get_usb_devices():
    """Liste der am USB-Bus gefundenen OM/Olympus Kameras."""
    pairing = get_pairing()
    devices = pairing.find_usb_cameras()
    return {
        "devices": devices,
        "count": len(devices),
        "hint": "Kamera per USB anschließen und 'Camera Control'/'PC-Verbindung' "
                "auf dem Display auswählen" if not devices else None,
    }


@router.get("/pairing/slots")
async def get_pairing_slots():
    """Lese die 4 Pairing-Slots der per USB verbundenen Kamera aus."""
    pairing = get_pairing()
    try:
        slots = pairing.get_slots()
        return {"slots": slots}
    except RuntimeError as e:
        raise HTTPException(400, str(e))


@router.get("/pairing/host-info")
async def get_host_info():
    """Informationen über diesen Host (für Pairing relevant)."""
    pairing = get_pairing()
    settings = get_settings()
    return {
        "hostname": socket.gethostname(),
        "pair_name": settings.OM1_PAIR_NAME,
        "macs": pairing.get_host_macs(),
        "demo_mode": settings.OM1_DEMO_MODE,
    }


@router.post("/pairing/register")
async def register_pairing(request: PairingRegisterRequest):
    """Registriere diesen Host in einem Pairing-Slot der Kamera (USB erforderlich)."""
    pairing = get_pairing()
    result = pairing.register(slot=request.slot, name=request.name)
    if not result.get("success"):
        raise HTTPException(400, result.get("error", "Pairing fehlgeschlagen"))
    return result


@router.delete("/pairing/slots/{slot}")
async def clear_pairing_slot(slot: int):
    """Lösche einen Pairing-Slot auf der Kamera."""
    if not 1 <= slot <= 4:
        raise HTTPException(400, "Slot muss 1..4 sein")
    pairing = get_pairing()
    result = pairing.clear_slot(slot)
    if not result.get("success"):
        raise HTTPException(400, result.get("error", "Löschen fehlgeschlagen"))
    return result
