# ATLAS Windows QA checklist

## Clean install and startup (Windows 10/11)

1. Build with `scripts\\build_exe.ps1`, copy `dist\\ATLAS` to a clean user-writable folder, and launch `ATLAS.exe`.
2. Confirm avatar and chat launch without a console window; editable `config.yaml`, `models.yaml`, `data\\`, and `agents\\specs\\` remain beside the executable.
3. Launch `ATLAS.exe` again. Confirm the existing instance is summoned and a duplicate process does not remain.
4. Minimize to tray, restore from the tray, then quit from its menu. Check there is one process and no secrets in application/outbound logs.
5. In Settings, enable autostart; verify the `HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run` ATLAS value. Sign out/in or reboot, then disable and confirm it is removed.

## Interaction and safety

6. Press `Ctrl+Alt+Space` to summon the app (if the hotkey feature is enabled in the installed build).
7. Press `Esc` twice quickly; verify tool and agent activity halts, then explicitly reset the kill switch.
8. Test voice with English and Swahili prompts. Confirm local STT, recognized command, response, and TTS; unplug/disallow the microphone and verify a clear status message.
9. Toggle avatar click-through on/off if enabled; verify mouse interaction reaches the underlying window only while click-through is on.
10. Create a reminder, exit/restart ATLAS, and verify it persists and notifies once when due. Verify `privacy context off` clears conversation history.

## Offline and updater failure modes

11. Disable network access. Chat must fall back without crashing; agent scheduling and local memory remain available; network-backed actions show a clear failure.
12. Disable outbound requests or remove `api.github.com` from `privacy.allowed_hosts`; update checks must be blocked and produce no network request.
13. Corrupt an update checksum; verify staging/application is refused. Apply a valid test update with a failing health check; verify protected config, models, agent specs, database, and executable restore from backup.
14. Run `pytest`. Record Windows version, Python/PySide versions, test output, and any failures without including API keys, OAuth tokens, or personal conversation text.
