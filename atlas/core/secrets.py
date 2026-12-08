from __future__ import annotations

import os

SERVICE_NAME = "atlas"


def get_secret(name: str, *, keyring_module=None) -> str | None:
    """Credential Manager first, environment fallback; secrets are never logged."""
    if not name or not name.replace("_", "").isalnum():
        raise ValueError("Invalid credential name.")
    try:
        if keyring_module is None:
            import keyring as keyring_module
        value = keyring_module.get_password(SERVICE_NAME, name)
        if value:
            return value
    except Exception:
        pass
    value = os.getenv(name, "").strip()
    return value or None


def load_provider_secrets() -> None:
    """Populate unset provider env vars from Windows Credential Manager."""
    for name in ("NVIDIA_API_KEY", "GEMINI_API_KEY", "PIXABAY_API_KEY"):
        if not os.getenv(name, "").strip():
            value = get_secret(name)
            if value:
                os.environ[name] = value
