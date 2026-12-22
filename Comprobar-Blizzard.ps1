# Pide las claves de Blizzard (no se ven ni se guardan) y comprueba la conexion y el mapa de subastas.
$ErrorActionPreference = "Continue"
function Read-Hidden($texto) {
    $s = Read-Host $texto -AsSecureString
    $p = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($p).Trim() } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($p) }
}
Write-Host "Pega las claves de https://develop.battle.net/access/clients (clic derecho para pegar; no se ven al escribir)."
$env:BLIZZARD_CLIENT_ID = Read-Hidden "Client ID"
$env:BLIZZARD_CLIENT_SECRET = Read-Hidden "Client Secret"
$env:PYTHONIOENCODING = "utf-8"
Push-Location (Join-Path $PSScriptRoot "collector")
try {
    python -m pip install --user -q -r requirements.txt
    python -m wts verify --region eu 2>&1 | Tee-Object -FilePath (Join-Path $PSScriptRoot "comprobacion.log")
} finally {
    Pop-Location
    Remove-Item Env:BLIZZARD_CLIENT_ID, Env:BLIZZARD_CLIENT_SECRET -ErrorAction SilentlyContinue
}
