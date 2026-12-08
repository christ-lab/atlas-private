from __future__ import annotations

from datetime import datetime

from atlas.sync.state_store import SyncStateStore


class ConflictResolver:
    POLICIES = {"last_write_wins", "keep_both_branch", "manual_review"}

    def __init__(self, store: SyncStateStore, policy: str = "manual_review"):
        if policy not in self.POLICIES:
            raise ValueError(f"Unknown sync conflict policy: {policy}")
        self.store = store
        self.policy = policy

    def apply_remote(self, remote: dict, *, now: str | None = None) -> str:
        stamp = now or datetime.utcnow().isoformat() + "Z"
        local = self.store.get(remote["entity_id"])
        if local is None:
            self.store.put(remote)
            self.store.audit("pull", remote["entity_id"], "new entity", stamp)
            return "pulled"
        if local["content_hash"] == remote["content_hash"]:
            self.store.audit("skip", remote["entity_id"], "identical content", stamp)
            return "skipped"
        if int(remote["base_version"]) == int(local["seq"]):
            self.store.put(remote)
            self.store.audit("pull", remote["entity_id"], "causal update", stamp)
            return "pulled"
        if self.policy == "last_write_wins":
            chosen = max((local, remote), key=lambda item: (item["updated_at"], item["device_id"]))
            self.store.put(chosen)
            self.store.audit("conflict_resolved", remote["entity_id"], "last_write_wins", stamp)
            return "resolved"
        if self.policy == "keep_both_branch":
            branch = dict(remote)
            branch["entity_id"] = f"{remote['entity_id']}~{remote['device_id']}~{remote['seq']}"
            self.store.put(branch)
            self.store.audit("conflict_resolved", remote["entity_id"], f"branch:{branch['entity_id']}", stamp)
            return "branched"
        self.store.audit("conflict", remote["entity_id"], "manual review required", stamp)
        return "conflict"

    def resolve(self, entity: dict, *, keep_remote: bool) -> None:
        if keep_remote:
            self.store.put(entity)
        self.store.audit("conflict_resolved", entity["entity_id"], "remote selected" if keep_remote else "local selected", datetime.utcnow().isoformat() + "Z")
