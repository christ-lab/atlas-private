from __future__ import annotations

import json
import threading
from datetime import datetime, timezone

from atlas.sync.conflicts import ConflictResolver
from atlas.sync.crypto import EncryptedEnvelope, SyncCrypto


class SyncEngine:
    """Fail-closed opt-in sync. Kill-switch events cancel active transfers."""
    def __init__(self, store, crypto: SyncCrypto, transport, *, enabled: bool = False, outbound_enabled: bool = False, bus=None, conflict_policy="manual_review", device_id="local"):
        self.store, self.crypto, self.transport = store, crypto, transport
        self.enabled, self.outbound_enabled = bool(enabled), bool(outbound_enabled)
        self.bus, self.device_id = bus, device_id
        self.resolver = ConflictResolver(store, conflict_policy)
        self._cancel = threading.Event()
        self._active = False
        if bus:
            bus.subscribe("safety.kill_switch", lambda _event: self.pause())
            bus.subscribe("safety.kill_switch_reset", lambda _event: self.resume())

    def _allowed(self):
        if not self.enabled or not self.outbound_enabled:
            raise PermissionError("Sync is off: both sync.enabled and outbound requests must be enabled.")
        if self._cancel.is_set():
            raise RuntimeError("Sync is paused by the global kill switch.")

    def pause(self):
        self._cancel.set()

    def resume(self):
        self._cancel.clear()

    @property
    def active(self):
        return self._active

    def queue_entity(self, entity: dict) -> int:
        self._allowed()
        payload = json.dumps(entity, sort_keys=True, separators=(",", ":")).encode()
        metadata = f"{entity['entity_id']}|{entity['entity_type']}|{entity['device_id']}|{entity['seq']}".encode()
        envelope = self.crypto.encrypt(payload, metadata)
        encoded = json.dumps(SyncCrypto.encode(envelope), sort_keys=True).encode()
        timestamp = datetime.now(timezone.utc).isoformat()
        item_id = self.store.enqueue(encoded, timestamp)
        self.store.audit("queued", entity["entity_id"], "encrypted entity queued", timestamp)
        return item_id

    def sync_once(self) -> dict:
        self._allowed()
        self._active = True
        counts = {"pushed": 0, "pulled": 0, "conflicts": 0}
        try:
            for item_id, encoded in self.store.outbox():
                self._allowed()
                self.transport.push(encoded)
                self.store.remove_outbox(item_id)
                counts["pushed"] += 1
            envelopes, cursor = self.transport.pull()
            for raw in envelopes:
                self._allowed()
                envelope = SyncCrypto.decode(json.loads(raw))
                record = json.loads(self.crypto.decrypt(envelope))
                result = self.resolver.apply_remote(record)
                counts["pulled"] += result == "pulled"
                counts["conflicts"] += result == "conflict"
            self.store.audit("sync_complete", None, json.dumps(counts), datetime.now(timezone.utc).isoformat())
            return {**counts, "cursor": cursor}
        finally:
            self._active = False
