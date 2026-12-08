from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
import uuid
from dataclasses import dataclass

from atlas.core.secrets import SERVICE_NAME


@dataclass(frozen=True)
class PairingOffer:
    code: str
    sas: str
    device_id: str
    expires_at: float


class PairingManager:
    """Account-free out-of-band pairing. Share the offer secret only with the intended device."""
    def __init__(self, keyring_module=None, *, clock=time.time):
        self._keyring = keyring_module
        self._clock = clock
        self._pending: dict[str, tuple[bytes, float, str]] = {}
        self._devices: dict[str, dict] = {}

    def _backend(self):
        if self._keyring is None:
            import keyring
            self._keyring = keyring
        return self._keyring

    def create_offer(self, ttl_seconds: int = 300) -> PairingOffer:
        if not 30 <= ttl_seconds <= 600:
            raise ValueError("Pairing offer TTL must be 30–600 seconds.")
        device_id = uuid.uuid4().hex
        secret = secrets.token_bytes(32)
        code = secrets.token_urlsafe(24)
        sas = f"{int.from_bytes(hashlib.sha256(secret + device_id.encode()).digest()[:4], 'big') % 1_000_000:06d}"
        expires = self._clock() + ttl_seconds
        self._pending[code] = (secret, expires, device_id)
        return PairingOffer(code, sas, device_id, expires)

    def accept_offer(self, code: str, expected_sas: str, *, device_name: str) -> str:
        entry = self._pending.pop(code, None)
        if not entry:
            raise ValueError("Pairing code is unknown, expired, or already used.")
        secret, expires, peer_id = entry
        if self._clock() > expires:
            raise ValueError("Pairing offer expired.")
        expected = f"{int.from_bytes(hashlib.sha256(secret + peer_id.encode()).digest()[:4], 'big') % 1_000_000:06d}"
        if not hmac.compare_digest(expected, expected_sas):
            raise ValueError("Safety number does not match; pairing cancelled.")
        self._backend().set_password(SERVICE_NAME, f"sync-device:{peer_id}", secret.hex())
        self._devices[peer_id] = {"name": device_name[:80], "paired_at": int(self._clock()), "active": True}
        return peer_id

    def complete_offer(self, offer: PairingOffer, peer_secret_hex: str, *, peer_name: str) -> str:
        try:
            secret = bytes.fromhex(peer_secret_hex)
        except ValueError as exc:
            raise ValueError("Pairing secret is malformed.") from exc
        if len(secret) != 32 or self._clock() > offer.expires_at:
            raise ValueError("Pairing secret is invalid or offer expired.")
        self._backend().set_password(SERVICE_NAME, f"sync-device:{offer.device_id}", secret.hex())
        self._devices[offer.device_id] = {"name": peer_name[:80], "paired_at": int(self._clock()), "active": True}
        return offer.device_id

    def offer_secret(self, code: str) -> str:
        item = self._pending.get(code)
        if not item or self._clock() > item[1]:
            self._pending.pop(code, None)
            raise ValueError("Pairing offer expired or unavailable.")
        return item[0].hex()

    def list_devices(self) -> list[dict]:
        return [{"device_id": key, **value} for key, value in sorted(self._devices.items()) if value["active"]]

    def revoke(self, device_id: str) -> bool:
        item = self._devices.get(device_id)
        if not item or not item["active"]:
            return False
        item["active"] = False
        try:
            self._backend().delete_password(SERVICE_NAME, f"sync-device:{device_id}")
        except Exception:
            pass
        return True

    def device_secret(self, device_id: str) -> bytes:
        item = self._devices.get(device_id)
        if not item or not item["active"]:
            raise KeyError("Device is not paired or has been revoked.")
        value = self._backend().get_password(SERVICE_NAME, f"sync-device:{device_id}")
        if not value:
            raise KeyError("Paired-device key is missing from Credential Manager.")
        return bytes.fromhex(value)
