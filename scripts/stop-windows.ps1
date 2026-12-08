# Windows PowerShell 5.1 or newer.
$ErrorActionPreference = 'Stop'
$Project = Split-Path -Parent $PSScriptRoot
Push-Location $Project

try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw "請先安裝並開啟 Docker Desktop。"
    }
    & docker compose stop
    if ($LASTEXITCODE -ne 0) {
        throw "停止失敗。請確認 Docker Desktop 已啟動並查看上方訊息。"
    }
    Write-Host "ThinkFirst Lab 已停止，學習紀錄仍保存在本機資料卷。"
} finally {
    Pop-Location
}
