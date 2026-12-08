from __future__ import annotations

import os
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "ATLAS"


def startup_command(*, executable: str | None = None, script: str | None = None, frozen: bool | None = None) -> str:
    frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    executable = executable or sys.executable
    if frozen:
        return f'"{executable}"'
    script_path = Path(script or Path(sys.argv[0]).resolve())
    pythonw = Path(executable)
    if pythonw.name.lower() == "python.exe":
        sibling = pythonw.with_name("pythonw.exe")
        if sibling.exists():
            pythonw = sibling
    return f'"{pythonw}" "{script_path}"'


def is_autostart_enabled(*, winreg_module=None, app_name: str = APP_NAME) -> bool:
    if os.name != "nt" and winreg_module is None:
        return False
    if winreg_module is None:
        import winreg as winreg_module
    try:
        with winreg_module.OpenKey(winreg_module.HKEY_CURRENT_USER, RUN_KEY, 0, winreg_module.KEY_READ) as key:
            value, _ = winreg_module.QueryValueEx(key, app_name)
            return bool(value)
    except FileNotFoundError:
        return False


def set_autostart(enabled: bool, *, winreg_module=None, command: str | None = None, app_name: str = APP_NAME) -> bool:
    if os.name != "nt" and winreg_module is None:
        raise OSError("Windows autostart is only available on Windows.")
    if winreg_module is None:
        import winreg as winreg_module
    access = winreg_module.KEY_SET_VALUE | getattr(winreg_module, "KEY_WOW64_64KEY", 0)
    key = winreg_module.CreateKeyEx(winreg_module.HKEY_CURRENT_USER, RUN_KEY, 0, access)
    try:
        if enabled:
            winreg_module.SetValueEx(key, app_name, 0, winreg_module.REG_SZ, command or startup_command())
        else:
            try:
                winreg_module.DeleteValue(key, app_name)
            except FileNotFoundError:
                pass
    finally:
        winreg_module.CloseKey(key)
    return is_autostart_enabled(winreg_module=winreg_module, app_name=app_name) if enabled else not is_autostart_enabled(winreg_module=winreg_module, app_name=app_name)
