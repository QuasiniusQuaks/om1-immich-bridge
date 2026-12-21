"""USB-Pairing Service — steuert om-tether Pairing über die API.

Ermöglicht das einmalige USB-Pairing direkt über das Webinterface,
ohne dass der Benutzer Bash-Befehle ausführen muss.

Voraussetzung: Container mit USB-Zugriff gestartet:
  devices:
    - /dev/bus/usb:/dev/bus/usb
"""

import logging
import socket
from pathlib import Path
from typing import Optional

from .config import get_settings
from .state import StateManager

log = logging.getLogger(__name__)

# om-tether vendor path
import sys
VENDOR_PATH = Path(__file__).parent.parent.parent / "vendor"
if str(VENDOR_PATH) not in sys.path:
    sys.path.insert(0, str(VENDOR_PATH))

MAX_SLOTS = 4


class PairingService:
    """Service für USB-Pairing mit der OM-1 über om-tether."""

    def __init__(self, state: StateManager):
        self.state = state
        self.settings = get_settings()

    def _get_pairing_module(self):
        """Import om-tether pairing module lazily."""
        try:
            from omtether import pairing
            return pairing
        except ImportError as e:
            raise RuntimeError(f"om-tether pairing nicht verfügbar: {e}")

    def find_usb_cameras(self) -> list[dict]:
        """Finde OM System / Olympus Kameras am USB-Bus."""
        try:
            pairing = self._get_pairing_module()
            cameras = pairing.find_usb_cameras()
            return [
                {
                    "node": c["node"],
                    "vid": f"{c['vid']:04x}",
                    "pid": f"{c['pid']:04x}",
                    "manufacturer": c.get("manufacturer", "Unknown"),
                    "product": c.get("product", "Unknown"),
                }
                for c in cameras
            ]
        except Exception as e:
            log.error(f"USB-Kamera-Suche fehlgeschlagen: {e}")
            return []

    def get_slots(self) -> list[dict]:
        """Lese die 4 Pairing-Slots der Kamera aus."""
        pairing = self._get_pairing_module()
        slots = []

        usb = None
        try:
            usb = pairing.UsbPtp()
            usb.open_session()

            for idx in range(MAX_SLOTS):
                slot_info = {"slot": idx + 1, "occupied": False, "name": None, "macs": []}
                try:
                    rc, _, data = usb.operation(
                        pairing.olympus.OC_GetConnectPcInfo, [idx]
                    )
                    if rc == 0x2001 and data:  # RC_OK
                        parsed = pairing.parse_connect_pc_info(data)
                        slot_info["occupied"] = True
                        slot_info["name"] = parsed.get("name")
                        slot_info["macs"] = parsed.get("macs", [])
                except Exception as e:
                    log.debug(f"Slot {idx + 1} lesbar: {e}")
                slots.append(slot_info)

        except RuntimeError as e:
            raise RuntimeError(f"USB-Verbindung fehlgeschlagen: {e}")
        finally:
            if usb:
                try:
                    usb.close_session()
                    usb.close()
                except Exception:
                    pass

        return slots

    def register(
        self,
        slot: int,
        name: Optional[str] = None,
        macs: Optional[list[str]] = None,
    ) -> dict:
        """Registriere diesen Computer in einem Pairing-Slot der Kamera."""
        if not 1 <= slot <= MAX_SLOTS:
            return {"success": False, "error": f"Slot muss 1..{MAX_SLOTS} sein"}

        pairing = self._get_pairing_module()

        # Standardwerte
        if name is None:
            name = self.settings.OM1_PAIR_NAME or socket.gethostname().split(".")[0][:15]
        if macs is None:
            try:
                from omtether.ptpip import primary_macs
                macs = primary_macs()
            except Exception:
                macs = []

        if not macs:
            return {
                "success": False,
                "error": "Keine MAC-Adresse gefunden. Host-Netzwerk erforderlich?",
            }

        usb = None
        try:
            # Zuerst prüfen ob Kamera per USB verbunden ist
            cameras = pairing.find_usb_cameras()
            if not cameras:
                return {
                    "success": False,
                    "error": "Keine Kamera am USB gefunden. "
                             "Kamera per USB anschließen und 'Camera Control'/'PC-Verbindung' "
                             "auf dem Kamera-Display auswählen.",
                }

            usb = pairing.UsbPtp()
            session_rc = usb.open_session()
            log.info(f"OpenSession -> rc=0x{session_rc:04x}")

            # Payload bauen
            payload = pairing.build_connect_pc_info(name, macs)
            log.info(f"SetConnectPcInfo(slot {slot}) für '{name}' mit {len(macs)} MAC(s)")

            # Pairing schreiben
            rc, _, _ = usb.operation(
                pairing.olympus.OC_SetConnectPcInfo,
                [slot - 1],
                data_out=payload,
            )
            if rc != 0x2001:  # RC_OK
                return {
                    "success": False,
                    "error": f"Pairing fehlgeschlagen (rc=0x{rc:04x}). "
                             "Ist 'Camera Control' auf der Kamera aktiviert?",
                }

            # Zur Verifikation zurücklesen
            rc, _, back = usb.operation(
                pairing.olympus.OC_GetConnectPcInfo, [slot - 1]
            )
            parsed = pairing.parse_connect_pc_info(back) if rc == 0x2001 else {}

            # State aktualisieren
            self.state.update_state("connection", {"paired": True})
            self.state.set_config("pairing_slot", slot)
            self.state.set_config("pairing_name", name)

            log.info(f"Pairing erfolgreich: Slot {slot}, Name '{name}'")
            return {
                "success": True,
                "slot": slot,
                "name": name,
                "macs": macs,
                "verified": parsed,
                "message": f"Pairing in Slot {slot} erfolgreich. "
                           "Kamera kann jetzt per WLAN (PC Connection) verbunden werden.",
            }

        except RuntimeError as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            log.error(f"Pairing-Fehler: {e}")
            return {"success": False, "error": f"Unerwarteter Fehler: {e}"}
        finally:
            if usb:
                try:
                    usb.close_session()
                    usb.close()
                except Exception:
                    pass

    def clear_slot(self, slot: int) -> dict:
        """Lösche einen Pairing-Slot auf der Kamera."""
        if not 1 <= slot <= MAX_SLOTS:
            return {"success": False, "error": f"Slot muss 1..{MAX_SLOTS} sein"}

        pairing = self._get_pairing_module()
        usb = None
        try:
            usb = pairing.UsbPtp()
            usb.open_session()
            rc, _, _ = usb.operation(
                pairing.olympus.OC_ClearConnectPcInfo, [slot - 1]
            )
            if rc == 0x2001:
                return {"success": True, "message": f"Slot {slot} gelöscht"}
            return {"success": False, "error": f"Löschen fehlgeschlagen (rc=0x{rc:04x})"}
        except RuntimeError as e:
            return {"success": False, "error": str(e)}
        finally:
            if usb:
                try:
                    usb.close_session()
                    usb.close()
                except Exception:
                    pass

    def get_host_macs(self) -> list[str]:
        """Gibt die MAC-Adressen des Hosts zurück (für Pairing-Info)."""
        try:
            from omtether.ptpip import primary_macs
            return primary_macs()
        except Exception:
            return []
