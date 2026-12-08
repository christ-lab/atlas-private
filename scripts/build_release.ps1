from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

param([switch]$OneFile,[switch]$Clean)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "pytest failed: $LASTEXITCODE" }

& "$PSScriptRoot\build_exe.ps1" -OneFile:$OneFile -Clean:$Clean
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed: $LASTEXITCODE" }

$Dist = Join-Path $Root "dist\ATLAS"
if ($OneFile) { $Dist = Join-Path $Root "dist" }
if (-not (Test-Path $Dist)) { throw "Distribution was not created: $Dist" }
$Validator = Join-Path $Root "scripts\release_validator.py"
python $Validator $Dist
if ($LASTEXITCODE -ne 0) { throw "Distribution validation failed: $LASTEXITCODE" }

$ChecksumFile = Join-Path $Dist "SHA256SUMS.txt"
Remove-Item $ChecksumFile -Force -ErrorAction SilentlyContinue
$Files = Get-ChildItem -Path $Dist -Recurse -File | Where-Object { $_.FullName -ne $ChecksumFile }
foreach ($File in $Files) {
    $Hash = Get-FileHash -Algorithm SHA256 $File.FullName
    "$($Hash.Hash.ToLower())  $($File.FullName.Substring($Dist.Length + 1))" | Out-File -Append -Encoding ascii $ChecksumFile
}
Write-Host "Release package and checksums ready: $Dist"
