param([switch]$OneFile,[switch]$Clean)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
& "$PSScriptRoot\build_exe.ps1" -OneFile:$OneFile -Clean:$Clean
$Dist = Join-Path $Root "dist"
if (-not (Test-Path $Dist)) { throw "Distribution folder was not created." }
Get-ChildItem -Recurse $Dist -File | ForEach-Object {
    $Hash = Get-FileHash -Algorithm SHA256 $_.FullName
    "$($Hash.Hash.ToLower())  $($_.FullName.Replace($Root + '\', ''))" | Out-File -Append -Encoding ascii (Join-Path $Dist "SHA256SUMS.txt")
}
Write-Host "Release validation complete: $Dist"
