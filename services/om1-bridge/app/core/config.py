import os
from pathlib import Path
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Camera settings
    OM1_MODE: str = "pc-connection"
    OM1_HOST: str = "192.168.1.50"
    OM1_PORT: int = 15740
    OM1_PAIR_NAME: str = "om1-immich-bridge"
    OM1_INCLUDE_EXISTING: bool = False

    # Web settings
    OM1_WEB_HOST: str = "127.0.0.1"
    OM1_WEB_PORT: int = 8080

    # Folder settings
    OM1_ALLOWED_ROOTS: str = "/data/om1/import"
    OM1_STAGING: str = "/data/om1/.staging"
    OM1_PHOTO_DIR: str = "/data/om1/import/fotos"
    OM1_VIDEO_DIR: str = "/data/om1/import/videos"

    # State
    OM1_CONFIG: str = "/state/config.json"
    OM1_STATE: str = "/state/state.json"

    # General
    LOG_LEVEL: str = "info"
    TZ: str = "Europe/Berlin"

    # Demo mode - simulates camera without real hardware
    OM1_DEMO_MODE: bool = True

    class Config:
        env_file = ".env"
        case_sensitive = True

    @property
    def allowed_roots_list(self) -> list[str]:
        return [r.strip() for r in self.OM1_ALLOWED_ROOTS.split(",") if r.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
