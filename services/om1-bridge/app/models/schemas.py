from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# Connection models
class ConnectionRequest(BaseModel):
    action: str = Field(..., pattern="^(connect|disconnect)$")
    host: Optional[str] = None
    port: Optional[int] = None


class ConnectionStatus(BaseModel):
    status: str
    camera_ip: Optional[str] = None
    paired: bool = False
    last_error: Optional[str] = None
    connected_since: Optional[str] = None


# Settings models
class SettingsRequest(BaseModel):
    photo_dir: Optional[str] = None
    video_dir: Optional[str] = None
    om1_host: Optional[str] = None
    om1_port: Optional[int] = None
    om1_mode: Optional[str] = None


class SettingsResponse(BaseModel):
    photo_dir: str
    video_dir: str
    om1_host: str
    om1_port: int
    om1_mode: str
    allowed_roots: List[str]
    staging_dir: str


# Folder validation
class FolderValidateRequest(BaseModel):
    path: str
    folder_type: str = Field(..., pattern="^(photo|video)$")


class FolderValidateResponse(BaseModel):
    valid: bool
    writable: bool
    message: str
    normalized_path: Optional[str] = None


# Transfer models
class TransferInfo(BaseModel):
    id: str
    filename: str
    size: int
    type: str
    format: str
    status: str
    progress: int
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None
    target_dir: Optional[str] = None


class TransferRetryRequest(BaseModel):
    transfer_id: str


# Discovery models
class DiscoveryResult(BaseModel):
    ip: str
    port: int
    name: str
    mode: str
    paired: bool


# Status models
class SystemStatus(BaseModel):
    camera: ConnectionStatus
    web: dict
    worker: dict
    demo_mode: bool


# Camera file models
class CameraFile(BaseModel):
    name: str
    size: int
    type: str
    format: str
    downloaded: bool


class DownloadRequest(BaseModel):
    filename: Optional[str] = None  # If None, download all new
