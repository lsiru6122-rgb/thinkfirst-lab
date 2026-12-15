$ErrorActionPreference = 'Stop'
$fixture = Join-Path $env:TEMP ('thinkfirst-gemini-test-' + [guid]::NewGuid().ToString('N'))
$oldLocal = $env:LOCALAPPDATA
$source = Join-Path $PSScriptRoot '..\scripts\configure-windows-gemini.ps1'
$global:GeminiFixtureStarts = 0

function global:Read-Host {
    param([string]$Prompt, [switch]$AsSecureString)
    if (-not $AsSecureString) { throw 'The key input must be hidden.' }
    ConvertTo-SecureString 'windows-local-test-fixture' -AsPlainText -Force
}

function global:Invoke-RestMethod {
    param([string]$Uri, [int]$TimeoutSec)
    if ($Uri -ne 'http://127.0.0.1:3000/health') { throw 'Unexpected health check address.' }
    return @{ status = 'ok' }
}

function global:docker {
    $global:LASTEXITCODE = 0
    if ($args[0] -ne 'compose') { throw 'Unexpected Docker invocation.' }
    if ($args[1] -eq 'config') {
        $api = @{ THINKFIRST_TUTOR_AI_ENABLED = '0' }
        if (Test-Path -LiteralPath 'docker-compose.override.yml') {
            $override = (Get-Content -LiteralPath 'docker-compose.override.yml' -Raw) -split '\r?\n', 2
            $api = ($override[1] | ConvertFrom-Json).services.api.environment
        }
        @{
            name = 'thinkfirst-lab'
            volumes = @{ learning = @{ name = 'thinkfirst-lab_learning' } }
            services = @{
                web = @{ ports = @(@{ host_ip = '127.0.0.1'; published = '3000'; protocol = 'tcp'; target = 8080 }) }
                api = @{ environment = $api }
            }
        } | ConvertTo-Json -Depth 8
        return
    }
    if ($args[1] -eq 'up' -and $args -contains 'api' -and $args -contains '--no-deps') {
        $global:GeminiFixtureStarts++
        return
    }
    if ($args[1] -eq 'restart' -and $args[2] -eq 'web') { return }
    throw 'Unexpected service or volume operation.'
}

try {
    $scripts = Join-Path $fixture 'scripts'
    New-Item -ItemType Directory -Path $scripts | Out-Null
    $env:LOCALAPPDATA = $fixture
    $entry = Join-Path $scripts 'configure-windows-gemini.ps1'
    Copy-Item -LiteralPath $source -Destination $entry
    $dotEnv = Join-Path $fixture '.env'
    Set-Content -LiteralPath $dotEnv -Value 'THINKFIRST_WEB_PORT=3000'
    $before = (Get-FileHash -LiteralPath $dotEnv).Hash

    & $entry -ConfirmFreeTier
    $overrideFile = Join-Path $fixture 'docker-compose.override.yml'
    $override = (Get-Content -LiteralPath $overrideFile -Raw) -split '\r?\n', 2
    if ($override[1] -match 'windows-local-test-fixture') { throw 'Credential leaked into Compose settings.' }
    $configuration = $override[1] | ConvertFrom-Json
    if ($configuration.services.api.environment.THINKFIRST_TUTOR_AI_KEY_FILE -ne '/run/secrets/thinkfirst_gemini_key' -or
        $configuration.services.api.environment.THINKFIRST_TUTOR_AI_KEY -ne '' -or
        @($configuration.services.PSObject.Properties).Count -ne 1) { throw 'Credential is not restricted to the API service.' }
    $key = $configuration.secrets.thinkfirst_gemini_key.file
    if ([IO.File]::ReadAllText($key) -ne 'windows-local-test-fixture') { throw 'Local credential file is invalid.' }
    $acl = Get-Acl -LiteralPath (Split-Path -Parent $key)
    if (-not $acl.AreAccessRulesProtected -or $acl.Access.Count -ne 2) { throw 'Unexpected local credential permissions.' }
    & $entry -Disable
    if ((Test-Path -LiteralPath $overrideFile) -or $global:GeminiFixtureStarts -ne 2 -or
        (Get-FileHash -LiteralPath $dotEnv).Hash -ne $before) { throw 'Rules mode or original settings were not retained.' }
    Write-Host 'PASS: local ACL, API-only secret mount, service restart, and rules recovery.'
} finally {
    $env:LOCALAPPDATA = $oldLocal
    if (Test-Path -LiteralPath $fixture) { Remove-Item -LiteralPath $fixture -Recurse -Force }
}
