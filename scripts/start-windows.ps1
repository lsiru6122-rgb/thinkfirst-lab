# Windows PowerShell 5.1 or newer. Docker Desktop must use Linux containers.
param(
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$Project = Split-Path -Parent $PSScriptRoot
Push-Location $Project

function Invoke-Docker {
    & docker @args
    if ($LASTEXITCODE -ne 0) {
        throw "Docker 指令失敗。請查看上方訊息或 README 的排除方式。"
    }
}

try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw "請先安裝並開啟 Docker Desktop，再執行本腳本。"
    }
    $DockerOS = & docker info --format '{{.OSType}}'
    if ($LASTEXITCODE -ne 0 -or $DockerOS -ne 'linux') {
        throw "請啟動 Docker Desktop，並切換到 Linux 容器。"
    }
    if (-not (Test-Path '.env')) {
        Copy-Item '.env.example' '.env'
    }
    $Config = [IO.File]::ReadAllText((Join-Path $Project '.env'))
    $TokenPattern = '(?m)^THINKFIRST_RUNNER_TOKEN[ \t]*=[ \t]*([^\r\n]*)'
    $TokenLine = [regex]::Match($Config, $TokenPattern)
    if (-not $TokenLine.Success -or -not $TokenLine.Groups[1].Value.Trim()) {
        $Bytes = New-Object byte[] 32
        $Random = [Security.Cryptography.RandomNumberGenerator]::Create()
        try { $Random.GetBytes($Bytes) } finally { $Random.Dispose() }
        $Token = [BitConverter]::ToString($Bytes).Replace('-', '').ToLowerInvariant()
        if ($TokenLine.Success) {
            $Config = $Config.Substring(0, $TokenLine.Index) + "THINKFIRST_RUNNER_TOKEN=$Token" +
                $Config.Substring($TokenLine.Index + $TokenLine.Length)
        } else {
            $Config += "`r`nTHINKFIRST_RUNNER_TOKEN=$Token`r`n"
        }
        [IO.File]::WriteAllText((Join-Path $Project '.env'), $Config, [Text.UTF8Encoding]::new($false))
    }
    Invoke-Docker compose build sandbox
    Invoke-Docker compose up -d --build --wait --wait-timeout 120
    $PortMatch = [regex]::Match($Config, '(?m)^THINKFIRST_WEB_PORT[ \t]*=[ \t]*(\d+)')
    $Port = if ($PortMatch.Success) { $PortMatch.Groups[1].Value } else { '3000' }
    if ($env:THINKFIRST_WEB_PORT) { $Port = $env:THINKFIRST_WEB_PORT }
    $LocalUrl = "http://127.0.0.1:$Port/"
    Write-Host "ThinkFirst Lab 已啟動 $LocalUrl"
    if (-not $NoBrowser) {
        Start-Process $LocalUrl
    }
} finally {
    Pop-Location
}
