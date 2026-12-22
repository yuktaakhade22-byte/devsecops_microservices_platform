#Requires -Version 5.1
<#
.SYNOPSIS
  Stop and remove platform containers created by scripts/docker-up.ps1 (docker CLI only).
#>

$ErrorActionPreference = "Stop"

$binDir = "$env:ProgramFiles\Docker\Docker\resources\bin"
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    if (Test-Path (Join-Path $binDir "docker.exe")) {
        $env:Path = "$binDir;" + $env:Path
    } else {
        throw "docker.exe not found. Install Docker Desktop and open a new terminal."
    }
}

$Names = @(
    "platform-auth",
    "platform-api",
    "platform-worker",
    "platform-postgres",
    "platform-rabbit"
)

foreach ($Name in $Names) {
    $id = docker ps -aq --filter "name=^/${Name}$"
    if ($id) {
        Write-Host "Removing $Name"
        docker rm -f $Name | Out-Null
    }
}

$Network = "platform-net"
$existingNet = docker network ls --format "{{.Name}}" | Where-Object { $_ -eq $Network }
if ($existingNet) {
    Write-Host "Removing network $Network"
    docker network rm $Network | Out-Null
}

Write-Host "Done. Volume platform-pgdata was left in place (data preserved)."
