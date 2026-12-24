#Requires -Version 5.1
<#
.SYNOPSIS
  Build and start platform containers with docker CLI only (no Compose).

.NOTES
  Required environment variables (no secrets are hardcoded):
    POSTGRES_PASSWORD
    RABBITMQ_PASSWORD
    AUTH_DEMO_PASSWORD_HASH

  Optional:
    JWT_ISSUER (default: devsecops-platform)
    JWT_AUDIENCE (default: devsecops-api)
    AUTH_DEMO_USERNAME (default: demo)
    AUTH_DEMO_USER_ID (default: demo-user-1)
    LOG_LEVEL (default: INFO)
    KEYS_DIR (default: <repo>/keys)
#>

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Resolve-Docker {
    $cmd = Get-Command docker -ErrorAction SilentlyContinue
    if ($cmd) { return }
    $candidates = @(
        "$env:ProgramFiles\Docker\Docker\resources\bin",
        "$env:ProgramFiles\Docker\Docker\resources\bin\docker.exe"
    )
    $binDir = "$env:ProgramFiles\Docker\Docker\resources\bin"
    if (Test-Path (Join-Path $binDir "docker.exe")) {
        $env:Path = "$binDir;" + $env:Path
        return
    }
    throw "docker.exe not found. Install Docker Desktop and open a new terminal, or start Docker Desktop first."
}

Resolve-Docker

function Require-Env([string]$Name) {
    $value = [Environment]::GetEnvironmentVariable($Name)
    if ([string]::IsNullOrWhiteSpace($value)) {
        throw "Missing required environment variable: $Name"
    }
    return $value
}

$PostgresPassword = Require-Env "POSTGRES_PASSWORD"
$RabbitPassword = Require-Env "RABBITMQ_PASSWORD"
$AuthPasswordHash = Require-Env "AUTH_DEMO_PASSWORD_HASH"

$JwtIssuer = if ($env:JWT_ISSUER) { $env:JWT_ISSUER } else { "devsecops-platform" }
$JwtAudience = if ($env:JWT_AUDIENCE) { $env:JWT_AUDIENCE } else { "devsecops-api" }
$AuthUsername = if ($env:AUTH_DEMO_USERNAME) { $env:AUTH_DEMO_USERNAME } else { "demo" }
$AuthUserId = if ($env:AUTH_DEMO_USER_ID) { $env:AUTH_DEMO_USER_ID } else { "demo-user-1" }
$LogLevel = if ($env:LOG_LEVEL) { $env:LOG_LEVEL } else { "INFO" }

$KeysDir = if ($env:KEYS_DIR) { $env:KEYS_DIR } else { Join-Path $Root "keys" }
$PrivateKey = Join-Path $KeysDir "jwt_private.pem"
$PublicKey = Join-Path $KeysDir "jwt_public.pem"
if (-not (Test-Path $PrivateKey)) { throw "Missing key file: $PrivateKey" }
if (-not (Test-Path $PublicKey)) { throw "Missing key file: $PublicKey" }

$PostgresImage = "postgres@sha256:a57ffd0e539298e6b2e911f39ca6346960ab643ab641953477396810638ff8bb"
$RabbitImage = "rabbitmq@sha256:cc812525e662c68f142fe53766206191c78a0c19de646d126b18a37dd9cb9d6a"

$Network = "platform-net"
$DbUrl = "postgresql://platform:${PostgresPassword}@platform-postgres:5432/platform"
$MqUrl = "amqp://platform:${RabbitPassword}@platform-rabbit:5672/"

$PythonImage = "python@sha256:139b4d7d7a59d354cc889099e972f4b3e1652b71ee03209024e74c76660d8ac7"
Write-Host "Building service images (services/Dockerfile)..."
@(
    @{ App = "auth-service"; Port = 8001; Start = "10s"; Tag = "platform-auth:local" },
    @{ App = "api-service"; Port = 8000; Start = "10s"; Tag = "platform-api:local" },
    @{ App = "worker-service"; Port = 8002; Start = "15s"; Tag = "platform-worker:local" }
) | ForEach-Object {
    docker build -f services/Dockerfile `
        --build-arg "PYTHON_IMAGE=$PythonImage" `
        --build-arg "APP=$($_.App)" `
        --build-arg "PORT=$($_.Port)" `
        --build-arg "HEALTH_START=$($_.Start)" `
        -t $_.Tag .
}

$existingNet = docker network ls --format "{{.Name}}" | Where-Object { $_ -eq $Network }
if (-not $existingNet) {
    docker network create $Network | Out-Null
}

foreach ($vol in @("platform-pgdata", "platform-rabbitdata")) {
    $existingVol = docker volume ls --format "{{.Name}}" | Where-Object { $_ -eq $vol }
    if (-not $existingVol) {
        docker volume create $vol | Out-Null
    }
}

function Wait-RabbitMqReady {
    param(
        [string]$Name = "platform-rabbit",
        [int]$MaxAttempts = 90
    )
    for ($i = 0; $i -lt $MaxAttempts; $i++) {
        $running = docker inspect -f '{{.State.Running}}' $Name 2>$null
        if ($running -ne "true") {
            Write-Host "RabbitMQ container exited before becoming ready:" -ForegroundColor Red
            docker logs --tail=200 $Name 2>&1
            throw "RabbitMQ container is not running"
        }
        docker exec -u rabbitmq $Name rabbitmq-diagnostics -q ping 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { return }
        Start-Sleep -Seconds 2
    }
    Write-Host "RabbitMQ did not become ready within $($MaxAttempts * 2)s:" -ForegroundColor Red
    docker logs --tail=200 $Name 2>&1
    throw "RabbitMQ did not become ready in time"
}

function Ensure-Removed([string]$Name) {
    $id = docker ps -aq --filter "name=^/${Name}$"
    if ($id) {
        docker rm -f $Name | Out-Null
    }
}

Ensure-Removed "platform-auth"
Ensure-Removed "platform-api"
Ensure-Removed "platform-worker"
Ensure-Removed "platform-postgres"
Ensure-Removed "platform-rabbit"

Write-Host "Starting PostgreSQL and RabbitMQ..."
docker run -d --name platform-postgres --network $Network `
    -e POSTGRES_USER=platform `
    -e POSTGRES_PASSWORD=$PostgresPassword `
    -e POSTGRES_DB=platform `
    -v platform-pgdata:/var/lib/postgresql/data `
    $PostgresImage | Out-Null

docker run --rm --user root `
    -v platform-rabbitdata:/var/lib/rabbitmq `
    --entrypoint sh $RabbitImage `
    -c 'chown -R rabbitmq:rabbitmq /var/lib/rabbitmq && chmod 700 /var/lib/rabbitmq; if [ -f /var/lib/rabbitmq/.erlang.cookie ]; then chown rabbitmq:rabbitmq /var/lib/rabbitmq/.erlang.cookie && chmod 400 /var/lib/rabbitmq/.erlang.cookie; fi' | Out-Null

docker run -d --name platform-rabbit --network $Network `
    -v platform-rabbitdata:/var/lib/rabbitmq `
    -e RABBITMQ_DEFAULT_USER=platform `
    -e RABBITMQ_DEFAULT_PASS=$RabbitPassword `
    $RabbitImage | Out-Null

Write-Host "Waiting for PostgreSQL..."
$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    docker exec platform-postgres pg_isready -U platform -d platform 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $ready) { throw "PostgreSQL did not become ready in time" }

Write-Host "Waiting for RabbitMQ..."
Wait-RabbitMqReady -Name "platform-rabbit" -MaxAttempts 90

$Secure = @(
    "--read-only",
    "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
    "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges:true"
)

Write-Host "Starting application services..."
docker run -d --name platform-auth --network $Network -p 8001:8001 @Secure `
    -e DATABASE_URL=$DbUrl `
    -e JWT_ISSUER=$JwtIssuer `
    -e JWT_AUDIENCE=$JwtAudience `
    -e JWT_PRIVATE_KEY_PATH=/keys/jwt_private.pem `
    -e JWT_PUBLIC_KEY_PATH=/keys/jwt_public.pem `
    -e JWT_EXPIRE_MINUTES=15 `
    -e AUTH_DEMO_USERNAME=$AuthUsername `
    -e AUTH_DEMO_USER_ID=$AuthUserId `
    -e AUTH_DEMO_PASSWORD_HASH=$AuthPasswordHash `
    -e LOG_LEVEL=$LogLevel `
    -v "${PrivateKey}:/keys/jwt_private.pem:ro" `
    -v "${PublicKey}:/keys/jwt_public.pem:ro" `
    platform-auth:local | Out-Null

docker run -d --name platform-api --network $Network -p 8000:8000 @Secure `
    -e DATABASE_URL=$DbUrl `
    -e RABBITMQ_URL=$MqUrl `
    -e JWT_ISSUER=$JwtIssuer `
    -e JWT_AUDIENCE=$JwtAudience `
    -e JWT_PUBLIC_KEY_PATH=/keys/jwt_public.pem `
    -e LOG_LEVEL=$LogLevel `
    -v "${PublicKey}:/keys/jwt_public.pem:ro" `
    platform-api:local | Out-Null

docker run -d --name platform-worker --network $Network -p 8002:8002 @Secure `
    -e DATABASE_URL=$DbUrl `
    -e RABBITMQ_URL=$MqUrl `
    -e RABBITMQ_RECONNECT_SECONDS=2 `
    -e LOG_LEVEL=$LogLevel `
    platform-worker:local | Out-Null

Write-Host "Containers started: platform-postgres, platform-rabbit, platform-auth, platform-api, platform-worker"
