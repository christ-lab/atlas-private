# ATLAS Phase 7–10

Phases 7–10 are implemented in this repository: opt-in AES-GCM sync and pair/revoke foundation, permissioned connectors and declarative workflows, English/Swahili voice configuration and accessibility preferences, and security/release validation tooling.

## Install

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e ".[test,desktop,llm,voice,reliability,build]"
Copy-Item .env.example .env
```

## Test and validate

```powershell
pytest -q
python -m atlas.core.security_audit
powershell -ExecutionPolicy Bypass -File .\scripts\build_release.ps1 -Clean
```

## CLI update/rollback

```powershell
python .\scripts\apply_update.ps1 --rollback
```

API keys must remain in Windows Credential Manager or the external `.env`; never commit them. Sync and all network update behavior remain opt-in and allowlisted.
