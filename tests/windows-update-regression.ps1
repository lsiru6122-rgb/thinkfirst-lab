param(
    [string]$Updater = (Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts/update-windows.ps1')
)

$ErrorActionPreference = 'Stop'
# Exercise PowerShell 7's strict native-exit handling, too.
$PSNativeCommandUseErrorActionPreference = $true
$source = Split-Path -Parent $PSScriptRoot
$updater = (Resolve-Path -LiteralPath $Updater).Path
$stage2 = '31dd91c58060932d135b0a75f09c03e99f4cd97c'
$stage21 = '0b8c434627164d882a19abd838eb8a30398d5476'
$root = Join-Path ([IO.Path]::GetTempPath()) ('ThinkFirst-updater-test-' + [guid]::NewGuid().ToString('N'))
$dockerLog = Join-Path $root 'docker.log'
$backupScenario = $null
$staleApiImage = 'sha256:' + ('1' * 64)
$currentApiImage = 'sha256:' + ('2' * 64)
$backupImage = 'sha256:' + ('3' * 64)
$null = New-Item -ItemType Directory -Path $root

function New-ReleaseFixture {
    param([string]$Name, [string]$Commit)
    $archive = Join-Path $root "$Name.zip"
    $path = Join-Path $root $Name
    & git -C $source archive --format=zip --output $archive $Commit
    if ($LASTEXITCODE -ne 0) { throw 'Could not archive the release fixture. Fetch the full repository history.' }
    Expand-Archive -LiteralPath $archive -DestinationPath $path
    & git -C $path init --quiet --initial-branch=main
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the unborn branch.' }
    & git -C $path remote add origin 'https://github.com/lsiru6122-rgb/thinkfirst-lab.git'
    if ($LASTEXITCODE -ne 0) { throw 'Could not set up the fixture remote.' }
    & git -C $path fetch --quiet --no-tags $source "${stage21}:refs/remotes/origin/main"
    if ($LASTEXITCODE -ne 0) { throw 'Could not fetch the fixture history.' }
    Set-Content -LiteralPath (Join-Path $path '.env') -Value 'KEEP=local-test-value' -Encoding Ascii
    return $path
}

function Get-Head {
    param([string]$Path)
    $PSNativeCommandUseErrorActionPreference = $false
    & git -C $Path rev-parse --verify --quiet HEAD
    if ($LASTEXITCODE -notin @(0, 1)) { throw 'Could not inspect the fixture HEAD.' }
}

function Assert-Linked {
    param([string]$Path, [string]$Commit, [string]$EnvHash)
    if ((Get-Head $Path) -ne $Commit) { throw "The fixture did not link to $Commit." }
    $upstream = & git -C $Path rev-parse --symbolic-full-name 'main@{upstream}'
    if ($LASTEXITCODE -ne 0 -or $upstream -ne 'refs/remotes/origin/main') { throw 'Tracking origin/main was not configured.' }
    if ((Get-FileHash -LiteralPath (Join-Path $Path '.env')).Hash -ne $EnvHash) { throw 'The local .env was changed.' }
    if (Test-Path -LiteralPath (Join-Path $Path '.git/thinkfirst-update.json')) { throw 'The fixture entered the update phase.' }
}

# Guard the preflight without starting Docker. The child native process writes stderr and fails.
function docker {
    if (-not $backupScenario) {
        Add-Content -LiteralPath $dockerLog -Value $args[0] -Encoding Ascii
        if ($env:OS -eq 'Windows_NT') {
            & $env:ComSpec /d /c 'echo simulated Docker diagnostic 1>&2 & exit /b 47'
        } else {
            & /bin/sh -c 'echo simulated Docker diagnostic >&2; exit 47'
        }
        return
    }

    $global:LASTEXITCODE = 0
    switch ($args[0]) {
        'info' { return 'linux|fixture-engine' }
        'volume' { return 'fixture_learning|2026-12-10T00:00:00Z' }
        'inspect' {
            if ($args[2] -eq '{{.Image}}') { return $staleApiImage }
            if ($args[2] -eq '{{json .Mounts}}') {
                return '[{"Type":"volume","Destination":"/var/lib/thinkfirst","Name":"fixture_learning"}]'
            }
        }
        'image' {
            if ($args[1] -eq 'ls') { return $backupImage }
            if ($args[-1] -eq 'python:3.11-slim-bookworm') { return $backupImage }
            if ($args[-1] -eq 'fixture-api:latest') { return $currentApiImage }
            if ($args[-1] -eq $staleApiImage) { $global:LASTEXITCODE = 1; return }
        }
        'compose' {
            switch ($args[1]) {
                'config' {
                    return '{"name":"fixture","volumes":{"learning":{"name":"fixture_learning"}},"services":{"api":{"image":"fixture-api:latest","volumes":[{"type":"volume","source":"learning","target":"/var/lib/thinkfirst"}],"environment":{"THINKFIRST_DATABASE":"/var/lib/thinkfirst/thinkfirst.sqlite3"}},"web":{"ports":[{"host_ip":"127.0.0.1","target":8080,"published":"3904","protocol":"tcp"}]}}}'
                }
                'ps' {
                    if ($args -contains '--services') { return $backupScenario.Running }
                    return 'fixture-api-container'
                }
                'stop' {
                    $backupScenario.Events.Add('stop')
                    $backupScenario.Running = @()
                    return
                }
                'start' {
                    $backupScenario.Events.Add('start')
                    $backupScenario.Running = @($args | Select-Object -Skip 2)
                    return
                }
                'build' { $backupScenario.Events.Add('build'); return }
                'up' { $backupScenario.Events.Add('up'); return }
            }
        }
        'run' {
            if ($args -contains $staleApiImage) { $global:LASTEXITCODE = 125; return }
            $mode = $args[-2]
            $backupMount = $args | Where-Object { $_ -match '^type=bind,source=.+,target=/backup$' }
            $mountPath = [regex]::Match([string]$backupMount, '^type=bind,source=(.+),target=/backup$')
            if ($args -notcontains $backupImage -or $mode -notin @('probe', 'backup') -or
                $args -notcontains '--pull=never' -or
                $args -notcontains 'type=volume,source=fixture_learning,target=/learning,readonly,volume-nocopy' -or
                -not $mountPath.Success -or
                ($input | Out-String) -notmatch 'PRAGMA integrity_check') {
                throw 'Expected the verified helper and read-only volume.'
            }
            $backupScenario.Path = $mountPath.Groups[1].Value
            $backupScenario.Events.Add($mode)
            if ($mode -eq $backupScenario.FailAt) { $global:LASTEXITCODE = 125; return }
            if ($mode -eq 'backup') {
                Set-Content -LiteralPath (Join-Path $backupScenario.Path 'learning.tar.gz') -Value 'Verified archive fixture' -Encoding Ascii
            }
            return
        }
    }
    throw "Unexpected Docker call: $args"
}

function Invoke-RestMethod {
    param([string]$Uri, [int]$TimeoutSec)
    if ($Uri -ne 'http://127.0.0.1:3904/health') { throw 'Unexpected fixture health URL.' }
    return @{ status = 'ok' }
}

try {
    Write-Host "Testing on PowerShell $($PSVersionTable.PSVersion)"
    $current = New-ReleaseFixture 'stage21' $stage21
    $envHash = (Get-FileHash -LiteralPath (Join-Path $current '.env')).Hash
    & $updater -ProjectPath $current -Associate
    if ($LASTEXITCODE -ne 0) { throw 'Stage 2.1 association did not finish successfully.' }
    Assert-Linked $current $stage21 $envHash
    if (Test-Path -LiteralPath $dockerLog) { throw 'The up-to-date fixture attempted Docker commands.' }
    Write-Host 'PASS unborn Stage 2.1 repository links to the original commit and finishes without Docker'

    $previous = New-ReleaseFixture 'stage2' $stage2
    $envHash = (Get-FileHash -LiteralPath (Join-Path $previous '.env')).Hash
    & $updater -ProjectPath $previous -Associate 2> (Join-Path $root 'native-stderr.log')
    if ($LASTEXITCODE -ne 1) { throw 'The simulated Docker failure did not stop the updater.' }
    Assert-Linked $previous $stage2 $envHash
    $dockerCalls = @(Get-Content -LiteralPath $dockerLog)
    if ($dockerCalls.Count -ne 1 -or $dockerCalls[0] -ne 'info') { throw 'Only the guarded Docker preflight was expected.' }
    Write-Host 'PASS Stage 2.1 mismatch selects Stage 2, then the native Docker error stops before writes'

    $edited = New-ReleaseFixture 'edited' $stage2
    $readme = Join-Path $edited 'README.md'
    Add-Content -LiteralPath $readme -Value 'Keep this local edit.'
    $readmeHash = (Get-FileHash -LiteralPath $readme).Hash
    & $updater -ProjectPath $edited -Associate
    if ($LASTEXITCODE -ne 1) { throw 'Edited source should stop the updater.' }
    if (Get-Head $edited) { throw 'Edited source should keep the branch unborn.' }
    if ((Get-FileHash -LiteralPath $readme).Hash -ne $readmeHash) { throw 'The local edit was overwritten.' }
    if (@(Get-Content -LiteralPath $dockerLog).Count -ne 1) { throw 'Edited source should not reach Docker.' }
    Write-Host 'PASS modified source is left untouched and the branch remains unborn'

    $active = @('runner', 'api', 'web')
    $cases = @(
        @{ Name = 'stale-images'; Running = @(); FailAt = $null; Events = 'probe,stop,backup,build,up'; Exit = 0; Commit = $stage21 }
        @{ Name = 'failed-probe'; Running = $active; FailAt = 'probe'; Events = 'probe'; Exit = 1; Commit = $stage2 }
        @{ Name = 'failed-backup'; Running = $active; FailAt = 'backup'; Events = 'probe,stop,backup,start'; Exit = 1; Commit = $stage2 }
    )
    foreach ($case in $cases) {
        $path = New-ReleaseFixture $case.Name $stage2
        & git -C $path reset --quiet --mixed $stage2
        if ($LASTEXITCODE -ne 0) { throw 'Could not link the existing fixture to Stage 2.' }
        & git -C $path branch --set-upstream-to=origin/main main
        if ($LASTEXITCODE -ne 0) { throw 'Could not configure the existing fixture branch.' }
        $envHash = (Get-FileHash -LiteralPath (Join-Path $path '.env')).Hash
        $backupScenario = [pscustomobject]@{
            Path = $null
            Running = $case.Running
            FailAt = $case.FailAt
            Events = [System.Collections.Generic.List[string]]::new()
        }
        & $updater -ProjectPath $path -Associate
        if ($LASTEXITCODE -ne $case.Exit) { throw "Unexpected exit in $($case.Name)." }
        Assert-Linked $path $case.Commit $envHash
        if (($backupScenario.Events -join ',') -ne $case.Events) { throw "Unexpected Docker sequence in $($case.Name): $($backupScenario.Events -join ',')" }
        if ($case.FailAt -and ($backupScenario.Running -join ',') -ne ($active -join ',')) {
            throw "The original services were not preserved in $($case.Name)."
        }
        if (-not $case.FailAt) {
            $archive = Join-Path $backupScenario.Path 'learning.tar.gz'
            $hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
            $checksum = Get-Content -LiteralPath "$archive.sha256"
            if ($checksum -ne "$hash  learning.tar.gz") { throw 'The backup checksum does not match.' }
            if ((Get-FileHash -LiteralPath (Join-Path $backupScenario.Path '.env')).Hash -ne $envHash) {
                throw 'The backup did not preserve the original .env.'
            }
        }
        Write-Host "PASS $($case.Name) on an already linked Stage 2 installation"
    }
} finally {
    Remove-Item -LiteralPath $root -Recurse -Force
}
exit 0
