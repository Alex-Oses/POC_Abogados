# Arranca el servidor (docker-compose.servidor.yml) en segundo plano y, cuando la app está lista,
# muestra en la terminal la URL y las credenciales que imprime el servicio `aviso`.
# Uso: powershell -ExecutionPolicy Bypass -File scripts/servidor.ps1   (argumentos extra van a `up`)
# Sin ErrorActionPreference=Stop: en PowerShell 5 el progreso que docker escribe en stderr lo cortaría.
Set-Location (Join-Path $PSScriptRoot '..')
cmd /c "docker compose -f docker-compose.servidor.yml rm -fs aviso >nul 2>&1"  # sin la salida de la vez anterior
docker compose -f docker-compose.servidor.yml up -d --build @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
# `logs -f` de un servicio que termina solo: espera a que `aviso` acabe y sale.
docker compose -f docker-compose.servidor.yml logs -f --no-log-prefix aviso
