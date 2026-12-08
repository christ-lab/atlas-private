# ATLAS Windows 10/11 Release QA — Phases 7–10

## Install and first launch

- [ ] Clean-install from `dist/ATLAS/ATLAS.exe` or the one-file executable.
- [ ] Confirm `config.yaml`, `models.yaml`, `data/`, and `agents/specs/` are external and editable.
- [ ] Confirm no `.env`, `secrets/`, API key, OAuth token, or sync key is present in the executable or logs.
- [ ] Launch twice; second launch sends `SUMMON` and exits with code 0.

## Sync

- [ ] Sync toggle is off after a clean install.
- [ ] Pairing fails without SAS match; matching SAS succeeds and key material is in Credential Manager.
- [ ] With outbound disabled or relay host not allowlisted, sync fails without network activity.
- [ ] Push/pull uses encrypted envelopes; plain memory/task text is absent from relay logs.
- [ ] Revoke a device; retry sync and confirm transport is denied.
- [ ] Trigger kill switch during sync; transfer pauses immediately and outbox remains.

## Workflows, connectors, and voice

- [ ] Dry-run displays every step and performs no side effects.
- [ ] HIGH-risk workflow steps never auto-execute.
- [ ] Kill switch cancels the next workflow step.
- [ ] Google sending/deleting/modifying actions remain unavailable or require explicit approval.
- [ ] English and Swahili wake/STT/TTS pass with and without network access.
- [ ] `Ctrl+Alt+Space`, avatar drag/pin/resize, captions, high contrast, reduced motion, and `Esc x 2` pass.

## Update and rollback

- [ ] SHA-256 mismatch rejects update.
- [ ] Valid update snapshots protected files into `data/backups/<timestamp>/`.
- [ ] Failed startup health check restores previous executable/config/database/agents.
- [ ] Clean upgrade and uninstall leave no secret or PII outside the documented data locations.
