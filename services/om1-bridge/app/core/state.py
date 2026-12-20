import json
import os
import threading
from pathlib import Path
from typing import Any, Optional
from datetime import datetime, timezone


class StateManager:
    """Manages persistent state and configuration."""

    def __init__(self, config_path: str, state_path: str):
        self.config_path = Path(config_path)
        self.state_path = Path(state_path)
        self._lock = threading.Lock()
        self._config: dict[str, Any] = {}
        self._state: dict[str, Any] = {
            "connection": {
                "status": "disconnected",
                "camera_ip": None,
                "paired": False,
                "last_error": None,
                "connected_since": None,
            },
            "transfers": [],
            "downloaded_files": [],
            "discovery_results": [],
        }
        self._ensure_dirs()
        self._load()

    def _ensure_dirs(self) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> None:
        with self._lock:
            if self.config_path.exists():
                try:
                    self._config = json.loads(self.config_path.read_text())
                except (json.JSONDecodeError, OSError):
                    self._config = {}
            if self.state_path.exists():
                try:
                    self._state = {**self._state, **json.loads(self.state_path.read_text())}
                except (json.JSONDecodeError, OSError):
                    pass

    def _save_config(self) -> None:
        self.config_path.write_text(json.dumps(self._config, indent=2))

    def _save_state(self) -> None:
        self.state_path.write_text(json.dumps(self._state, indent=2, default=str))

    # Config methods
    def get_config(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._config.get(key, default)

    def set_config(self, key: str, value: Any) -> None:
        with self._lock:
            self._config[key] = value
            self._save_config()

    def get_all_config(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._config)

    def update_config(self, updates: dict[str, Any]) -> None:
        with self._lock:
            self._config.update(updates)
            self._save_config()

    # State methods
    def get_state(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._state.get(key, default)

    def set_state(self, key: str, value: Any) -> None:
        with self._lock:
            self._state[key] = value
            self._save_state()

    def update_state(self, key: str, updates: dict[str, Any]) -> None:
        with self._lock:
            if key not in self._state:
                self._state[key] = {}
            self._state[key].update(updates)
            self._save_state()

    def get_all_state(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._state)

    # Connection helpers
    def set_connection_status(self, status: str, **kwargs) -> None:
        with self._lock:
            conn = self._state.get("connection", {})
            conn["status"] = status
            conn.update(kwargs)
            if status == "connected":
                conn["connected_since"] = datetime.now(timezone.utc).isoformat()
            elif status == "disconnected":
                conn["connected_since"] = None
            self._state["connection"] = conn
            self._save_state()

    def get_connection(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._state.get("connection", {}))

    # Transfer helpers
    def add_transfer(self, transfer: dict[str, Any]) -> None:
        with self._lock:
            if "transfers" not in self._state:
                self._state["transfers"] = []
            self._state["transfers"].append(transfer)
            self._save_state()

    def update_transfer(self, transfer_id: str, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
        with self._lock:
            transfers = self._state.get("transfers", [])
            for t in transfers:
                if t.get("id") == transfer_id:
                    t.update(updates)
                    self._save_state()
                    return dict(t)
        return None

    def get_transfers(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._state.get("transfers", []))

    def get_transfer(self, transfer_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            for t in self._state.get("transfers", []):
                if t.get("id") == transfer_id:
                    return dict(t)
        return None

    # Downloaded files (dedup)
    def is_downloaded(self, filename: str) -> bool:
        with self._lock:
            return filename in self._state.get("downloaded_files", [])

    def mark_downloaded(self, filename: str) -> None:
        with self._lock:
            if "downloaded_files" not in self._state:
                self._state["downloaded_files"] = []
            if filename not in self._state["downloaded_files"]:
                self._state["downloaded_files"].append(filename)
                self._save_state()

    # Discovery results
    def set_discovery_results(self, results: list[dict[str, Any]]) -> None:
        with self._lock:
            self._state["discovery_results"] = results
            self._save_state()

    def get_discovery_results(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._state.get("discovery_results", []))
