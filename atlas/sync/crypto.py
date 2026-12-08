from __future__ import annotations

import base64
import hashlib
import hmac
import os
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


@dataclass(frozen=True)
class EncryptedEnvelope:
    nonce: bytes
    ciphertext: bytes
    metadata: bytes


class SyncCrypto:
    """AES-256-GCM sync envelope with purpose-separated HKDF keys."""

    def __init__(self, shared_secret: bytes, salt: bytes):
        if len(shared_secret) < 32 or len(salt) < 16:
            raise ValueError("Sync secret must be >=32 bytes and salt >=16 bytes.")
        self._secret = bytes(shared_secret)
        self._salt = bytes(salt)

    def _derive(self, purpose: str) -> bytes:
        return HKDF(algorithm=hashes.SHA256(), length=32, salt=self._salt, info=f"atlas-sync:{purpose}".encode()).derive(self._secret)

    def derive_payload_key(self) -> bytes:
        return self._derive("payload-aes-256-gcm")

    def derive_device_identity_key(self) -> bytes:
        return self._derive("device-identity")

    def derive_authentication_key(self) -> bytes:
        return self._derive("envelope-authentication")

    def encrypt(self, plaintext: bytes, metadata: bytes = b"") -> EncryptedEnvelope:
        nonce = os.urandom(12)
        ciphertext = AESGCM(self.derive_payload_key()).encrypt(nonce, plaintext, metadata)
        return EncryptedEnvelope(nonce, ciphertext, metadata)

    def decrypt(self, envelope: EncryptedEnvelope) -> bytes:
        return AESGCM(self.derive_payload_key()).decrypt(envelope.nonce, envelope.ciphertext, envelope.metadata)

    def sas(self, peer_public_material: bytes) -> str:
        digest = hmac.new(self.derive_authentication_key(), peer_public_material, hashlib.sha256).digest()
        number = int.from_bytes(digest[:4], "big") % 1_000_000
        return f"{number:06d}"

    @staticmethod
    def encode(envelope: EncryptedEnvelope) -> dict[str, str]:
        return {key: base64.b64encode(value).decode("ascii") for key, value in (("nonce", envelope.nonce), ("ciphertext", envelope.ciphertext), ("metadata", envelope.metadata))}

    @staticmethod
    def decode(value: dict[str, str]) -> EncryptedEnvelope:
        try:
            return EncryptedEnvelope(*(base64.b64decode(value[key], validate=True) for key in ("nonce", "ciphertext", "metadata")))
        except (KeyError, ValueError) as exc:
            raise ValueError("Malformed encrypted sync envelope.") from exc
