# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs, collect_submodules

ROOT = Path(SPECPATH).resolve().parent.parent

def optional_tree(directory):
    path = ROOT / directory
    return [(str(item), str(Path(directory) / item.relative_to(path).parent)) for item in path.rglob("*") if item.is_file()] if path.exists() else []

datas = optional_tree("atlas/agents/specs") + optional_tree("atlas/brain/prompts")
binaries = []
hiddenimports = ["PySide6.QtNetwork", "keyring.backends.Windows"]
for package in ("PySide6", "faster_whisper", "ctranslate2", "edge_tts", "sounddevice", "webrtcvad", "apscheduler", "keyring", "yaml"):
    try:
        package_datas, package_binaries, package_hidden = collect_all(package)
        datas += package_datas
        binaries += package_binaries
        hiddenimports += package_hidden
    except Exception:
        try:
            hiddenimports += collect_submodules(package)
            binaries += collect_dynamic_libs(package)
        except Exception:
            pass

# Sensitive and machine-specific state is intentionally not collected.
for sensitive in (".env", "secrets", "data", "config.yaml", "models.yaml"):
    datas = [entry for entry in datas if sensitive not in str(entry[0]).replace("\\", "/").split("/")]

block_cipher = None
a = Analysis([str(ROOT / "main.py")], pathex=[str(ROOT)], binaries=binaries, datas=datas, hiddenimports=hiddenimports, hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=["tests", "pytest"], win_no_prefer_redirects=False, win_private_assemblies=False, cipher=block_cipher, noarchive=False)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(pyz, a.scripts, a.binaries, a.zipfiles, a.datas, [], name="ATLAS", debug=False, bootloader_ignore_signals=False, strip=False, upx=True, console=False, disable_windowed_traceback=False, argv_emulation=False, target_arch=None, codesign_identity=None, entitlements_file=None, version="build/version_info.txt")
