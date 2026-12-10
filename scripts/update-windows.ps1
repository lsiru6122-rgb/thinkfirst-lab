# PowerShell 5.1 or newer, on the same Docker engine as the existing installation.
param(
    [string]$ProjectPath = (Split-Path -Parent $PSScriptRoot),
    [switch]$Associate,
    [switch]$Rollback
)

$ErrorActionPreference = 'Stop'
$ProjectPath = (Resolve-Path -LiteralPath $ProjectPath).Path
$EnvPath = Join-Path $ProjectPath '.env'

function Invoke-Checked {
    param(
        [string]$Tool,
        [string[]]$Arguments,
        [string]$Failure,
        [int[]]$AllowedExitCodes = @(0),
        [string]$InputText
    )
    $command = Get-Command -Name $Tool -ErrorAction Stop
    # PS 5.1 can turn redirected stderr into errors, and PS 7 can do the same for nonzero exits.
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    $global:LASTEXITCODE = $null
    if ($PSBoundParameters.ContainsKey('InputText')) {
        $InputText | & $command @Arguments
    } else {
        & $command @Arguments
    }
    if ($null -eq $global:LASTEXITCODE) { throw "$Failure Could not start $Tool." }
    if ($global:LASTEXITCODE -notin $AllowedExitCodes) { throw "$Failure Exit code: $global:LASTEXITCODE." }
}

function Assert-CleanTree {
    $changes = Invoke-Checked git @('status', '--porcelain=v1', '--untracked-files=no') 'Could not check Git status.'
    if ($changes) { throw 'Tracked files have local changes. Keep or review those changes before updating.' }
}

function Assert-Ancestor {
    param([string]$Before, [string]$After)
    Invoke-Checked git @('merge-base', '--is-ancestor', $Before, $After) 'The update is not a fast-forward. Review local and remote history.'
}

function Connect-ExistingFiles {
    param([string]$Target)
    if (Invoke-Checked git @('ls-files') 'Could not check the empty Git index.') {
        throw 'Files are already staged. Review the index before linking history.'
    }
    $savedIndex = $env:GIT_INDEX_FILE
    $indexName = 'thinkfirst-index-' + [guid]::NewGuid().ToString('N')
    $candidateIndex = Invoke-Checked git @('rev-parse', '--path-format=absolute', '--git-path', $indexName) 'Could not locate the Git index.'
    $baseline = $null
    try {
        $env:GIT_INDEX_FILE = $candidateIndex
        # Check Stage 2.1 first for users who previously updated in place from the ZIP.
        foreach ($commit in @('0b8c434627164d882a19abd838eb8a30398d5476', '31dd91c58060932d135b0a75f09c03e99f4cd97c')) {
            Assert-Ancestor $commit $Target
            Invoke-Checked git @('read-tree', $commit) 'Could not read the official source snapshot.'
            Invoke-Checked git @('diff', '--quiet', '--no-ext-diff', '--') 'Could not compare the existing project files.' -AllowedExitCodes @(0, 1)
            if ($LASTEXITCODE -eq 0) {
                $baseline = $commit
                break
            }
        }
    } finally {
        $env:GIT_INDEX_FILE = $savedIndex
        if (Test-Path -LiteralPath $candidateIndex) { Remove-Item -LiteralPath $candidateIndex }
    }
    if (-not $baseline) {
        throw 'Files do not match the Stage 2 or Stage 2.1 release. Keep this folder and review its files before linking history.'
    }
    # The branch is unborn, and mixed reset sets the index without writing worktree files.
    Invoke-Checked git @('reset', '--mixed', $baseline) 'Could not attach the existing files to official history.'
    Write-Host "Linked the existing files to commit $baseline."
}

function Get-Engine {
    $engine = Invoke-Checked docker @('info', '--format', '{{.OSType}}|{{.ID}}') 'Open Docker Desktop before updating.'
    if ($engine -notmatch '^linux\|.+$') { throw 'Select a Linux Docker engine with the existing ThinkFirst data.' }
    return $engine
}

function Get-ComposePlan {
    $json = Invoke-Checked docker @('compose', 'config', '--format', 'json') 'Could not resolve the Compose configuration.'
    try { $config = ($json -join "`n") | ConvertFrom-Json } catch { throw 'Could not read the Compose configuration.' }
    $mounts = @($config.services.api.volumes | Where-Object { $_.type -eq 'volume' -and $_.target -eq '/var/lib/thinkfirst' -and -not $_.read_only })
    $bindings = @($config.services.web.ports | Where-Object { $_.target -eq 8080 -and $_.protocol -eq 'tcp' })
    $database = [string]$config.services.api.environment.THINKFIRST_DATABASE
    if ($mounts.Count -ne 1 -or $bindings.Count -ne 1 -or $bindings[0].published -notmatch '^\d+$' -or
        $database -notmatch '^/var/lib/thinkfirst/[^/]+\.sqlite3$') {
        throw 'Could not identify the existing SQLite volume and browser port from Compose.'
    }
    $volume = $config.volumes.PSObject.Properties[$mounts[0].source].Value.name
    if (-not $volume -or -not $config.name) { throw 'Could not resolve the existing Compose project and volume names.' }
    [pscustomobject]@{
        Project = $config.name
        Volume = $volume
        Database = $database
        Address = [string]$bindings[0].host_ip
        Port = [string]$bindings[0].published
    }
}

function Assert-ApiVolume {
    param($Plan, [switch]$RequireContainer)
    $api = @(Invoke-Checked docker @('compose', 'ps', '--all', '--quiet', 'api') 'Could not identify the API container.')
    if ($api.Count -eq 0 -and -not $RequireContainer) {
        return
    }
    if ($api.Count -ne 1) { throw 'Expected one API container for this Compose project.' }
    $mounts = (Invoke-Checked docker @('inspect', '--format', '{{json .Mounts}}', $api[0]) 'Could not verify the API volume.') | ConvertFrom-Json
    $activeVolume = ($mounts | Where-Object { $_.Type -eq 'volume' -and $_.Destination -eq '/var/lib/thinkfirst' }).Name
    if ($activeVolume -ne $Plan.Volume) { throw 'The API container is using a different volume. Check the project configuration.' }
}

function Get-VolumeIdentity {
    param([string]$Volume)
    Invoke-Checked docker @('volume', 'inspect', '--format', '{{.Name}}|{{.CreatedAt}}', $Volume) 'The existing SQLite volume is missing. Check your Docker engine and Compose project.'
}

function Assert-DataLocation {
    param($Update)
    if ((Get-Engine) -ne $Update.Engine -or
        (Get-FileHash -LiteralPath $EnvPath -Algorithm SHA256).Hash -ne $Update.EnvHash -or
        (Get-VolumeIdentity $Update.Plan.Volume) -ne $Update.VolumeIdentity) {
        throw 'The Docker engine, SQLite volume or .env changed. Review the existing installation first.'
    }
}

function Assert-ComposePlan {
    param($Update)
    Assert-DataLocation $Update
    $plan = Get-ComposePlan
    foreach ($field in @('Project', 'Volume', 'Database', 'Address', 'Port')) {
        if ($plan.$field -ne $Update.Plan.$field) {
            throw "The Compose setting $field changed. The original volume and browser address are required."
        }
    }
}

function New-BackupFolder {
    $root = Join-Path (Split-Path -Parent $ProjectPath) 'ThinkFirst-backups'
    $folder = Join-Path $root ((Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
    $null = New-Item -ItemType Directory -Path $folder -Force
    return $folder
}

function Get-BackupImage {
    # Same official Python distribution as the app, with its own lifecycle.
    $reference = 'python:3.11-slim-bookworm'
    $cached = Invoke-Checked docker @('image', 'ls', '--quiet', $reference) 'Could not check for the backup image.'
    if (-not $cached) {
        Invoke-Checked docker @('pull', $reference) 'Could not download the backup image.' | Out-Host
    }
    $image = Invoke-Checked docker @('image', 'inspect', '--format', '{{.Id}}', $reference) 'Could not resolve the backup image.'
    if ($image -notmatch '^sha256:[0-9a-f]{64}$') { throw 'Docker returned an invalid backup image ID.' }
    return $image
}

function Invoke-BackupTool {
    param($Update, [string]$Image, [ValidateSet('probe', 'backup')][string]$Mode)

    # Keep the helper in this file so it is available before the updater switches Git versions.
    $program = @'
import gzip
import shutil
import sqlite3
import sys
import tarfile
import tempfile
from contextlib import closing
from pathlib import Path


def archive_and_verify(source, db_name, archive_path):
    with tarfile.open(archive_path, "x:gz") as archive:
        archive.add(source, arcname=".")

    # Read through the gzip trailer to check CRC and detect truncation.
    with gzip.open(archive_path, "rb") as compressed:
        while compressed.read(1024 * 1024):
            pass

    # SQLite may replay WAL or journal data. Let it write only to a disposable copy.
    with tempfile.TemporaryDirectory() as restore_dir, tarfile.open(archive_path, "r:gz") as archive:
        restored = Path(restore_dir)
        for suffix in ("", "-wal", "-journal"):
            name = db_name + suffix
            try:
                entry = archive.getmember("./" + name)
            except KeyError:
                if not suffix:
                    raise RuntimeError("The SQLite database is missing from the archive.") from None
                continue
            if not entry.isfile():
                raise RuntimeError("The archived SQLite file is not a regular file: " + name)
            with archive.extractfile(entry) as source_file, (restored / name).open("wb") as copy:
                shutil.copyfileobj(source_file, copy)
        uri = (restored / db_name).as_uri() + "?mode=rw"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("SQLite integrity_check failed on the restored backup.")


mode, db_name = sys.argv[1:]
learning = Path("/learning")
backup = Path("/backup")
with (learning / db_name).open("rb") as db_file:
    if db_file.read(16) != b"SQLite format 3\x00":
        raise RuntimeError("The existing volume does not contain an initialized SQLite database.")

if mode == "probe":
    with tempfile.TemporaryDirectory() as probe_source, tempfile.TemporaryDirectory(dir=backup) as probe_output:
        source = Path(probe_source)
        with closing(sqlite3.connect(source / "probe.sqlite3")) as db:
            db.execute("CREATE TABLE probe (value INTEGER)")
            db.execute("INSERT INTO probe VALUES (1)")
            db.commit()
        archive_and_verify(source, "probe.sqlite3", Path(probe_output) / "probe.tar.gz")
else:
    partial = backup / "learning.tar.gz.partial"
    archive_and_verify(learning, db_name, partial)
    partial.rename(backup / "learning.tar.gz")
'@

    $database = $Update.Plan.Database.Substring('/var/lib/thinkfirst/'.Length)
    $failure = if ($Mode -eq 'probe') { 'Could not validate the SQLite backup tools before stopping services.' } else { 'Could not create a recoverable SQLite backup.' }
    Invoke-Checked docker @(
        'run', '--rm', '--interactive', '--pull=never', '--network', 'none', '--user', '0', '--entrypoint', 'python',
        '--mount', "type=volume,source=$($Update.Plan.Volume),target=/learning,readonly,volume-nocopy",
        '--mount', "type=bind,source=$($Update.Backup),target=/backup",
        $Image, '-B', '-', $Mode, $database
    ) $failure -InputText $program
}

function Save-Backup {
    param($Update, [string]$Image)
    $envCopy = Join-Path $Update.Backup '.env'
    Copy-Item -LiteralPath $EnvPath -Destination $envCopy
    if ((Get-FileHash -LiteralPath $envCopy -Algorithm SHA256).Hash -ne $Update.EnvHash) {
        throw 'The backup .env does not match the existing installation.'
    }
    Invoke-BackupTool $Update $Image 'backup'
    $archive = Join-Path $Update.Backup 'learning.tar.gz'
    $hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -LiteralPath "$archive.sha256" -Value "$hash  learning.tar.gz" -Encoding Ascii
}

function Stop-RecordedProject {
    param($Update)
    if ((Get-Engine) -ne $Update.Engine) { throw 'Select the original Docker engine before recovery.' }
    $running = @(Invoke-Checked docker @('ps', '--quiet', '--filter', "label=com.docker.compose.project=$($Update.Plan.Project)") 'Could not check running services.')
    if ($running.Count -gt 0) {
        Invoke-Checked docker (@('stop') + $running) 'Could not stop the recorded Compose project.'
    }
}

function Start-AndCheck {
    param($Update)
    Invoke-Checked docker @('compose', 'build', 'sandbox') 'Could not build the sandbox image.'
    Assert-ComposePlan $Update
    $script:StartAttempted = $true
    Invoke-Checked docker @('compose', 'up', '-d', '--build', '--wait', '--wait-timeout', '120') 'Compose build, startup or health check failed.'
    Assert-ComposePlan $Update
    Assert-ApiVolume $Update.Plan -RequireContainer
    $address = $Update.Plan.Address
    if (-not $address -or $address -eq '0.0.0.0') { $address = '127.0.0.1' }
    if ($address -eq '::') { $address = '::1' }
    if ($address.Contains(':')) { $address = "[$address]" }
    $healthUrl = 'http://{0}:{1}/health' -f $address, $Update.Plan.Port
    $health = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 10
    if ($health.status -ne 'ok') { throw 'The website health check did not return ok.' }
    Write-Host 'Website health check passed. Refresh the original browser tab.'
}

$state = $null
$statePath = $null
$recoveryPath = $null
$lock = $null
$startAttempted = $false
$stoppedForBackup = $false
$servicesBeforeBackup = @()
Push-Location -LiteralPath $ProjectPath
try {
    if ($Associate -and $Rollback) { throw 'Choose either association or rollback.' }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Install Git for Windows first.' }
    $top = Invoke-Checked git @('rev-parse', '--show-toplevel') 'Run the one-time Git setup in docs/windows-update.md.'
    if ((Resolve-Path -LiteralPath $top).Path -ne $ProjectPath) { throw 'Run the updater from the ThinkFirst project directory.' }
    $origin = Invoke-Checked git @('config', '--get-all', 'remote.origin.url') 'Set the private repository as origin using the one-time setup.'
    if ($origin -notin @('https://github.com/lsiru6122-rgb/thinkfirst-lab.git', 'https://github.com/lsiru6122-rgb/thinkfirst-lab')) {
        throw 'Origin must be the ThinkFirst Lab private GitHub HTTPS repository.'
    }
    if ((Invoke-Checked git @('branch', '--show-current') 'Could not identify the local branch.') -ne 'main') {
        throw 'Switch to the local main branch before using the updater.'
    }
    $lockPath = Invoke-Checked git @('rev-parse', '--path-format=absolute', '--git-path', 'thinkfirst-update.lock') 'Could not locate the update lock.'
    try { $lock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None') } catch { throw 'Could not acquire the update lock. Close other updater windows.' }
    $statePath = Invoke-Checked git @('rev-parse', '--path-format=absolute', '--git-path', 'thinkfirst-update.json') 'Could not locate the update state.'
    $recoveryPath = Invoke-Checked git @('rev-parse', '--path-format=absolute', '--git-path', 'thinkfirst-update-recovery.ps1') 'Could not locate the recovery script.'
    $hasState = Test-Path -LiteralPath $statePath
    if ($hasState -and -not $Rollback) { throw 'An update is incomplete. Run recovery before updating again.' }
    if ($Rollback -and -not $hasState) { throw 'There is no incomplete update to recover.' }

    $current = Invoke-Checked git @('rev-parse', '--verify', '--quiet', 'HEAD') 'Could not check the local HEAD.' -AllowedExitCodes @(0, 1)
    if ($LASTEXITCODE -eq 1) {
        if (-not $Associate) { throw 'Run the one-time setup to attach the existing source files to Git history.' }
        $target = Invoke-Checked git @('rev-parse', '--verify', 'refs/remotes/origin/main') 'Fetch origin/main using the one-time setup first.'
        Connect-ExistingFiles $target
        $current = Invoke-Checked git @('rev-parse', 'HEAD') 'Could not identify the linked commit.'
    }
    Assert-CleanTree

    if ($Rollback) {
        $state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
        if ($current -ne $state.Target -and $current -ne $state.Previous) {
            throw 'Git has moved since the failed update. Keep the backup and review the branch before recovery.'
        }
        Assert-Ancestor $state.Previous $state.Target
        Assert-DataLocation $state
        Stop-RecordedProject $state
        if ($current -ne $state.Previous) {
            Invoke-Checked git @('switch', '--no-overwrite-ignore', '-C', 'main', $state.Previous) 'Could not switch to the saved local version.'
        }
        Assert-ComposePlan $state
        Start-AndCheck $state
        Remove-Item -LiteralPath $statePath
        Write-Host "Restored code at $($state.Previous). Backup: $($state.Backup)"
    } else {
        if (-not $Associate) {
            Invoke-Checked git @('fetch', '--no-tags', 'origin', 'refs/heads/main:refs/remotes/origin/main') 'Could not fetch origin/main. Check the network and GitHub sign-in.'
        }
        $target = Invoke-Checked git @('rev-parse', '--verify', 'refs/remotes/origin/main') 'Could not identify the fetched commit.'
        Assert-Ancestor $current $target
        if ($Associate) {
            Invoke-Checked git @('branch', '--set-upstream-to=origin/main', 'main') 'Could not set tracking for main.'
        }
        if ($current -eq $target) {
            Write-Host "Already up to date at $current."
            return
        }
        $paths = Invoke-Checked git @('ls-tree', '-r', '--name-only', $target) 'Could not check the target files.'
        if ($paths -match '^(?:\.env(?:/|$)|\.data(?:/|$))') {
            throw 'The target tracks local configuration or data. Review the remote commit before updating.'
        }
        $engine = Get-Engine
        $envHash = (Get-FileHash -LiteralPath $EnvPath -Algorithm SHA256).Hash
        $plan = Get-ComposePlan
        $identity = Get-VolumeIdentity $plan.Volume
        Assert-ApiVolume $plan
        $state = [pscustomobject]@{
            Previous = $current
            Target = $target
            Engine = $engine
            EnvHash = $envHash
            Plan = $plan
            VolumeIdentity = $identity
            Backup = New-BackupFolder
        }
        $backupImage = Get-BackupImage
        Invoke-BackupTool $state $backupImage 'probe'
        Assert-ComposePlan $state
        $servicesBeforeBackup = @(Invoke-Checked docker @('compose', 'ps', '--services', '--status', 'running') 'Could not record running services.')
        Write-Host "Backing up Compose project $($plan.Project), volume $($plan.Volume)."
        $stoppedForBackup = $true
        Invoke-Checked docker @('compose', 'stop') 'Could not stop the existing site.'
        Assert-DataLocation $state
        Save-Backup $state $backupImage
        Write-Host "Verified SQLite backup: $($state.Backup)"
        Copy-Item -LiteralPath $PSCommandPath -Destination $recoveryPath -Force
        $record = $state | ConvertTo-Json -Depth 5
        Set-Content -LiteralPath (Join-Path $state.Backup 'update.json') -Value $record -Encoding UTF8
        Set-Content -LiteralPath "$statePath.tmp" -Value $record -Encoding UTF8
        Move-Item -LiteralPath "$statePath.tmp" -Destination $statePath

        Assert-CleanTree
        if ((Invoke-Checked git @('rev-parse', 'HEAD') 'Could not recheck the installed commit.') -ne $current) {
            throw 'The installed commit changed during backup. Review the Git history before recovery.'
        }
        Invoke-Checked git @('merge', '--ff-only', '--no-overwrite-ignore', $target) 'Could not fast-forward. Check local files before recovery.'
        Assert-ComposePlan $state
        Start-AndCheck $state
        Remove-Item -LiteralPath $statePath
        Write-Host "Updated to $target."
    }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    if ($startAttempted) {
        try { Stop-RecordedProject $state } catch { [Console]::Error.WriteLine('Could not stop the services. Check Docker Desktop before proceeding.') }
    }
    if ($statePath -and (Test-Path -LiteralPath $statePath)) {
        Write-Host "Recovery from $ProjectPath (PowerShell):"
        Write-Host "powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File `"$recoveryPath`" -ProjectPath `"$ProjectPath`" -Rollback"
    } elseif ($stoppedForBackup -and $servicesBeforeBackup.Count -gt 0) {
        try {
            if ((Invoke-Checked git @('rev-parse', 'HEAD') 'Could not verify the original commit.') -ne $state.Previous) {
                throw 'The installed commit changed during the backup.'
            }
            Assert-ComposePlan $state
            Invoke-Checked docker (@('compose', 'start') + $servicesBeforeBackup) 'Could not restart the original services.'
            Write-Host 'Restarted the services that were running before the backup.'
        } catch {
            [Console]::Error.WriteLine("Service recovery failed: $($_.Exception.Message)")
            Write-Host 'Check Docker Desktop and retry starting the installed version with Start_ThinkFirst_Lab.cmd.'
        }
    }
    exit 1
} finally {
    if ($lock) { $lock.Dispose() }
    Pop-Location
}
