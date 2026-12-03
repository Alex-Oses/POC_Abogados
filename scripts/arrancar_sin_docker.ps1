# Portátil Windows sin Docker ni admin: PostgreSQL 16 portátil + backend + navegador.
# Uso: doble clic en arrancar_sin_docker.bat (o: powershell -File arrancar_sin_docker.ps1 [mock])
# Variables opcionales: PUERTO (app, 8000), PG_PUERTO (5432; si está ocupado usa 5433), PG_VERSION.
param([string]$Modo = "")
$ErrorActionPreference = "Continue"   # PS 5.1: con Stop, cualquier stderr de un .exe aborta; los fallos los mira Run
$ProgressPreference = "SilentlyContinue"

$Root    = Split-Path -Parent $PSScriptRoot
$Tools   = Join-Path $Root "tools"
$PgBin   = Join-Path $Tools "pgsql\bin"
$PgData  = Join-Path $Root "pgdata"
$PgLog   = Join-Path $Tools "postgres.log"
$Backend = Join-Path $Root "backend"
$PgVer   = if ($env:PG_VERSION) { $env:PG_VERSION } else { "16.16-1" }
$Puerto  = if ($env:PUERTO) { [int]$env:PUERTO } else { 8000 }
$Model   = "hf.co/PaddlePaddle/PaddleOCR-VL-1.6-GGUF:latest"

function Salir($msg) { Write-Host $msg -ForegroundColor Red; exit 1 }
function Ocupado([int]$p) {
    $c = New-Object Net.Sockets.TcpClient
    try { $c.Connect("127.0.0.1", $p); $true } catch { $false } finally { $c.Close() }
}
function Run { & $args[0] $args[1..($args.Count - 1)]; if ($LASTEXITCODE) { Salir "Falló: $($args -join ' ')" } }

# 1. Python 3.12
$Py = $null
if (Get-Command py -ErrorAction SilentlyContinue) { & py -3.12 -c "pass" 2>$null; if (-not $LASTEXITCODE) { $Py = @("py", "-3.12") } }
if (-not $Py -and (Get-Command python -ErrorAction SilentlyContinue)) {
    if ((& python --version 2>&1) -match "3\.12") { $Py = @("python") }
}
if (-not $Py) {
    Salir ("Falta Python 3.12: https://www.python.org/downloads/ (marca 'Add to PATH')`n" +
           "o sin admin: winget install Python.Python.3.12 --scope user")
}

# 2. PostgreSQL portátil (binarios zip oficiales de EDB, sin instalador)
if (-not (Test-Path "$PgBin\pg_ctl.exe")) {
    New-Item -ItemType Directory -Force $Tools | Out-Null
    $zip = Join-Path $Tools "pgsql.zip"
    if (-not (Test-Path $zip)) {  # si una extracción anterior falló, no se vuelve a bajar
        Write-Host "Descargando PostgreSQL $PgVer (unos 370 MB, solo la primera vez)..."
        & "$env:SystemRoot\System32\curl.exe" -fL -o "$zip.part" "https://get.enterprisedb.com/postgresql/postgresql-$PgVer-windows-x64-binaries.zip"
        if ($LASTEXITCODE) { Remove-Item "$zip.part" -ErrorAction SilentlyContinue; Salir "No se pudo descargar PostgreSQL (¿proxy o sin internet?)" }
        Move-Item "$zip.part" $zip
    }
    # Ruta completa: con Git for Windows en el PATH, "tar.exe" puede ser el GNU tar de Git, que toma "C:" por un host remoto.
    Run "$env:SystemRoot\System32\tar.exe" -xf $zip -C $Tools --exclude "pgsql/pgAdmin 4" --exclude "pgsql/symbols" --exclude "pgsql/doc"
    Remove-Item $zip
}
$env:PGPASSWORD = "postgres"

if (-not (Test-Path "$PgData\PG_VERSION")) {
    Write-Host "Creando la base de datos local en pgdata\..."
    $pw = Join-Path $Tools "pw.txt"
    Set-Content $pw "postgres" -Encoding ascii
    Run "$PgBin\initdb.exe" -D $PgData -U postgres --pwfile=$pw -A scram-sha-256 -E UTF8 --no-locale
    Remove-Item $pw
}

$pidFile = Join-Path $PgData "postmaster.pid"
& "$PgBin\pg_ctl.exe" status -D $PgData *> $null
if (-not $LASTEXITCODE) {
    $PgPuerto = [int](Get-Content $pidFile)[3]   # ya arrancado de antes: reusar su puerto
} else {
    $PgPuerto = if ($env:PG_PUERTO) { [int]$env:PG_PUERTO } else { 5432 }
    if (Ocupado $PgPuerto) {
        Write-Host "El puerto $PgPuerto está ocupado, uso el $($PgPuerto + 1)."
        $PgPuerto++
        if (Ocupado $PgPuerto) { Salir "También está ocupado el $PgPuerto. Pon otro: set PG_PUERTO=..." }
    }
    Run "$PgBin\pg_ctl.exe" start -D $PgData -l $PgLog -w -o "-p $PgPuerto -c listen_addresses=127.0.0.1"
}
$psql = @("$PgBin\psql.exe", "-h", "127.0.0.1", "-p", "$PgPuerto", "-U", "postgres", "-v", "ON_ERROR_STOP=1", "-q")

# Esquema: igual que backend/db/init.sh (V*.sql en orden de versión, vistas, icat_test). Solo la primera vez.
$marca = Join-Path $PgData "icat_migrado.txt"
if (-not (Test-Path $marca)) {
    Write-Host "Aplicando migraciones..."
    Run @psql -d postgres -c "DROP DATABASE IF EXISTS icat_test" -c "DROP DATABASE IF EXISTS icat" -c "CREATE DATABASE icat"
    $mig = Join-Path $Root "docs\architecture\migrations"
    Get-ChildItem "$mig\V*.sql" | Sort-Object { [int]($_.Name -replace '^V(\d+).*', '$1') } | ForEach-Object {
        Write-Host "  aplicando $($_.Name)"
        Run @psql -d icat -f $_.FullName
    }
    Run @psql -d icat -f (Join-Path $Root "docs\architecture\views.sql")
    Run @psql -d postgres -c "CREATE DATABASE icat_test TEMPLATE icat"
    Set-Content $marca (Get-Date -Format s)
}
# Solo para este proceso: el backend\.env del usuario no se toca.
$env:DATABASE_URL = "postgresql://postgres:postgres@127.0.0.1:$PgPuerto/icat"

try {
    # 3. Entorno de Python del backend (solo la primera vez)
    Set-Location $Backend
    $vpy = ".venv\Scripts\python.exe"
    if (-not (Test-Path $vpy)) {
        Write-Host "Creando el entorno de Python, tarda unos minutos la primera vez..."
        Run $Py[0] @($Py | Select-Object -Skip 1) -m venv .venv
        Run $vpy -m pip install --quiet --upgrade pip
        Run $vpy -m pip install --quiet -e ".[dev]"
    }
    & $vpy -c "import es_core_news_md" 2>$null
    if ($LASTEXITCODE) { Run $vpy -m spacy download es_core_news_md }

    # 4. backend\.env con secretos aleatorios (nunca se sube al repo)
    if (-not (Test-Path ".env")) {
        Write-Host "Creando backend\.env con claves nuevas..."
        Run $vpy -c "import re,secrets;from cryptography.fernet import Fernet;s=open('.env.example',encoding='utf-8').read();s=re.sub(r'(?m)^ADMIN_PASSWORD=.*$','ADMIN_PASSWORD='+secrets.token_urlsafe(12),s);s=re.sub(r'(?m)^STORAGE_KEY=.*$','STORAGE_KEY='+Fernet.generate_key().decode(),s);open('.env','w',encoding='utf-8').write(s)"
    }
    $envVals = @{}
    Get-Content ".env" -Encoding UTF8 | Where-Object { $_ -match '^([A-Z_]+)=(.*)$' } | ForEach-Object { $envVals[$Matches[1]] = $Matches[2] }
    $email = if ($env:ADMIN_EMAIL) { $env:ADMIN_EMAIL } else { $envVals["ADMIN_EMAIL"] }
    $clave = if ($env:ADMIN_PASSWORD) { $env:ADMIN_PASSWORD } else { $envVals["ADMIN_PASSWORD"] }
    $sinLlm = -not ($env:LLM_API_KEY -or $envVals["LLM_API_KEY"])

    # 5. OCR: Ollama con el modelo, o simulado (no bloquea la demo)
    $env:OCR_MOCK = "1"
    if ($Modo -ieq "mock") {
        Write-Host "Modo prueba: OCR simulado."
    } elseif (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
        Write-Host "No hay Ollama: OCR simulado (usa la capa de texto del PDF)." -ForegroundColor Yellow
    } else {
        try { Invoke-WebRequest http://localhost:11434/api/tags -UseBasicParsing -TimeoutSec 3 | Out-Null }
        catch { Start-Process ollama -ArgumentList serve -WindowStyle Minimized; Start-Sleep 3 }
        if ((& ollama list 2>$null) -match "PaddleOCR-VL-1.6") { $env:OCR_MOCK = "0" }
        else { Write-Host "Ollama no tiene el modelo ($Model): OCR simulado. Para el real: ollama pull $Model" -ForegroundColor Yellow }
    }

    if (Ocupado $Puerto) { Salir "El puerto $Puerto está ocupado. Pon otro: set PUERTO=8001" }
    if (-not $env:CARPETA_ENTRADA) { $env:CARPETA_ENTRADA = Join-Path $Root "entrada" }

    Write-Host ""
    Write-Host "=================================================="
    Write-Host " App:        http://127.0.0.1:$Puerto/"
    Write-Host " Usuario:    $email"
    Write-Host " Contraseña: $clave"
    Write-Host " PostgreSQL: 127.0.0.1:$PgPuerto   OCR_MOCK=$env:OCR_MOCK"
    if ($sinLlm) { Write-Host " AVISO: pon tu clave de Spark AI en backend\.env (LLM_API_KEY=)" -ForegroundColor Yellow }
    Write-Host " Ctrl+C para parar (también para PostgreSQL)."
    Write-Host "=================================================="
    Write-Host ""

    # 6. Navegador y servidor
    if (-not $env:SIN_NAVEGADOR) {
        Start-Job { Start-Sleep 5; Start-Process "http://127.0.0.1:$using:Puerto/" } | Out-Null
    }
    & $vpy -m uvicorn app.main:app --host 127.0.0.1 --port $Puerto
} finally {
    Write-Host "Parando PostgreSQL..."
    & "$PgBin\pg_ctl.exe" stop -D $PgData -m fast *> $null
}
