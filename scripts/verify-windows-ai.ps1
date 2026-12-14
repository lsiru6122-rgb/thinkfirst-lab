[CmdletBinding()]
param([switch]$ConfirmFreeTier)

$ErrorActionPreference = 'Stop'
if (-not $ConfirmFreeTier) {
    throw 'Check in Google AI Studio that the project is on Free tier with billing disabled, then run with -ConfirmFreeTier.'
}

$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$image = 'thinkfirst-tutor-verify:' + [guid]::NewGuid().ToString('N')
$dockerfile = Join-Path $root 'backend/Dockerfile'
docker build --tag $image --file $dockerfile $root
if ($LASTEXITCODE -ne 0) { throw 'Could not build the isolated ThinkFirst API image. Check Docker Desktop.' }

$previousKey = [Environment]::GetEnvironmentVariable('THINKFIRST_TUTOR_AI_KEY', 'Process')
$secret = $null
try {
    $secret = Read-Host 'Enter the Google Gemini Free tier API key' -AsSecureString
    if ($secret.Length -eq 0) { throw 'No API key was entered.' }
    $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try {
        [Environment]::SetEnvironmentVariable(
            'THINKFIRST_TUTOR_AI_KEY', [Runtime.InteropServices.Marshal]::PtrToStringBSTR($buffer), 'Process'
        )
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer)
        $secret.Dispose()
    }

    foreach ($stage in 1..3) {
        $arguments = @(
            'run', '--rm', '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges=true',
            '--env', 'THINKFIRST_TUTOR_AI_KEY',
            '--env', 'THINKFIRST_TUTOR_AI_ENABLED=1',
            '--env', 'THINKFIRST_TUTOR_AI_URL=https://generativelanguage.googleapis.com/v1beta/openai/chat/completions',
            '--env', 'THINKFIRST_TUTOR_AI_MODEL=gemini-3.5-flash-lite',
            '--env', 'THINKFIRST_TUTOR_AI_TOKEN_FIELD=max_tokens',
            $image, '.venv/bin/python', '-m', 'app.verify_tutor_provider', '--live', '--stage', "$stage"
        )
        docker @arguments
        if ($LASTEXITCODE -ne 0) { throw "L$stage verification stopped. See the result above." }
    }
} finally {
    [Environment]::SetEnvironmentVariable('THINKFIRST_TUTOR_AI_KEY', $previousKey, 'Process')
    docker image rm $image | Out-Null
}
