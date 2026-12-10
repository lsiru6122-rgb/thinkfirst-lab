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
    Add-Content -LiteralPath $dockerLog -Value $args[0] -Encoding Ascii
    if ($env:OS -eq 'Windows_NT') {
        & $env:ComSpec /d /c 'echo simulated Docker diagnostic 1>&2 & exit /b 47'
    } else {
        & /bin/sh -c 'echo simulated Docker diagnostic >&2; exit 47'
    }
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
} finally {
    Remove-Item -LiteralPath $root -Recurse -Force
}
exit 0
