from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

param(
    [switch]$OneFile,
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Get-Command pyinstaller -ErrorAction SilentlyContinue)) {
    throw "PyInstaller is missing. Install with: python -m pip install -e '.[build]'"
}
if ($Clean) {
    Remove-Item -Recurse -Force build\pyinstaller, dist\ATLAS -ErrorAction SilentlyContinue
}

$Common = @(
    "--noconfirm", "--clean", "--name", "ATLAS", "--windowed",
    "--icon", "NONE",
    "--hidden-import", "PySide6.QtNetwork",
    "--hidden-import", "faster_whisper",
    "--hidden-import", "ctranslate2",
    "--hidden-import", "edge_tts",
    "--hidden-import", "sounddevice",
    "--hidden-import", "webrtcvad",
    "--hidden-import", "apscheduler",
    "--hidden-import", "keyring.backends.Windows",
    "--exclude-module", "pytest",
    "--exclude-module", "tests"
)

$Data = @()
foreach ($Path in @("atlas/agents/specs", "atlas/brain/prompts")) {
    if (Test-Path $Path) { $Data += @("--add-data", "$Path;$Path") }
}
if ($OneFile) {
    python -m PyInstaller @Common @Data --onefile main.py
} else {
    python -m PyInstaller @Common @Data --onedir main.py
}
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed with exit code $LASTEXITCODE" }
Write-Host "Built: $Root\dist\ATLAS\ATLAS.exe"
