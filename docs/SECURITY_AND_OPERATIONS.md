# ATLAS Security and Operations

## External-network policy

ATLAS makes no external sync/update/request unless `privacy.outbound_requests_enabled` is true and the destination host is in `privacy.allowed_hosts`. Provider credentials are read from Windows Credential Manager or an external `.env`; they are never bundled or logged.

## Sync

Sync is disabled by default. Pair devices only over an out-of-band channel, verify the six-digit safety number, and review/revoke paired devices from the Sync panel. Relay servers receive encrypted envelopes only. Pending encrypted work is not transmitted when the kill switch is active.

## Connectors and workflows

Connectors expose explicit capabilities. Sending Gmail, modifying/deleting external calendars, and destructive filesystem/Git operations remain blocked or require an explicit human approval. Workflow definitions are local YAML/JSON; every step passes through typed risk/confidence evaluation and the global kill switch.

## Backups and rollback

Before an update, protected user files and binaries are copied to `data/backups/<timestamp>/`. A failed startup health check restores the protected snapshot automatically. CLI rollback is available with `scripts/apply_update.ps1 --rollback` from the source tree.

## Privacy and deletion

Use the privacy controls to disable memory/context; use the two-step confirmation `confirm clear all memory` to erase local personal state. Unpairing removes protected sync key material and should be followed by local sync pause and outbox clearing on the destination device.
