param(
    [Parameter(Mandatory)] [string] $Revision,
    [string] $Python,
    [string] $Stage,
    [string] $Sid,
    [switch] $Child
)
$ErrorActionPreference = 'Stop'

if ($Child) {
    $application = Join-Path $Stage 'application'
    $scratch = Join-Path $Stage 'scratch'
    try {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
        $groups = (& "$env:SystemRoot\System32\whoami.exe" /groups /fo csv /nh) -join "`n"
        if ($identity.User.Value -ne $Sid -or $groups -notmatch '"S-1-16-8192"') {
            throw 'Expected the disposable user with a medium-integrity token'
        }
        $env:TEMP = $env:TMP = Join-Path $scratch 'temp'
        $env:AEGIS_DATA_ROOT = Join-Path $scratch 'data'
        $env:AEGIS_PYTHON = Join-Path $Stage 'runtime\python\python.exe'
        $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
        Set-Location -LiteralPath $application
        $preflight = & $env:AEGIS_PYTHON -I -B scripts/standard_user_preflight.py | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or $preflight.platform -ne 'Windows' -or
            $preflight.python -ne '3.15.2' -or $preflight.windows_standard_user -ne 'candidate_non_admin' -or
            $preflight.admin_membership -ne $false -or $preflight.elevated_admin -ne $false -or
            -not $preflight.application.ok -or $preflight.application.revisions.workbench -ne $Revision) {
            throw 'Standard-user token, runtime or source verification failed'
        }
        $doctor = & "$env:SystemRoot\System32\cmd.exe" /d /c call START_WINDOWS.cmd | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or -not $doctor.suite.ok -or $doctor.python -ne $preflight.python) {
            throw 'Workbench launcher acceptance failed under the standard user'
        }
        & (Join-Path $scratch 'archive\scripts\windows_portable_acceptance.ps1')
        @{
            source_commit = $Revision
            platform = $preflight.platform
            architecture = $preflight.architecture
            python = $preflight.python
            runtime_sha256 = (Get-FileHash $env:AEGIS_PYTHON).Hash.ToLowerInvariant()
            manifest_sha256 = (Get-FileHash (Join-Path $application 'release-manifest.json')).Hash.ToLowerInvariant()
            standard_user = $true
            medium_integrity = $true
            admin_group = $false
            elevated_admin = $false
            workbench_launcher = 'passed'
            archive_portable = 'passed'
        } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $scratch 'receipt.json')
    } catch {
        $_ | Out-String | Set-Content -LiteralPath (Join-Path $scratch 'failure.log')
        exit 1
    }
    exit 0
}

if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:GITHUB_EVENT_NAME -ne 'workflow_dispatch') {
    throw 'This test creates a temporary account on manually dispatched GitHub-hosted Windows runners only'
}
if ((git rev-parse HEAD) -ne $Revision -or (Get-Service seclogon).StartType -eq 'Disabled') {
    throw 'Exact source and Windows Secondary Logon are required'
}
$workspace = Split-Path $PSScriptRoot -Parent
$userName = 'aegis' + [Guid]::NewGuid().ToString('N').Substring(0, 12)
$stage = Join-Path $env:ProgramData $userName
$application = Join-Path $stage 'application'
$runtime = Join-Path $stage 'runtime'
$scratch = Join-Path $stage 'scratch'
$account = $null
$process = $null
try {
    New-Item -ItemType Directory -Path $stage, $scratch, (Join-Path $scratch 'temp') | Out-Null
    & $Python -I -B (Join-Path $workspace 'scripts/build_bundle.py') --destination $application
    if ($LASTEXITCODE -ne 0) { throw 'Workbench export failed' }
    Copy-Item -LiteralPath (Join-Path $workspace 'modules/aegisarchive/runtime') -Destination $runtime -Recurse
    Copy-Item -LiteralPath (Join-Path $application 'modules/aegisarchive') -Destination (Join-Path $scratch 'archive') -Recurse
    Copy-Item -LiteralPath $runtime -Destination (Join-Path $scratch 'archive/runtime') -Recurse

    $password = ConvertTo-SecureString ('A9!' + [Guid]::NewGuid().ToString('N')) -AsPlainText -Force
    $account = New-LocalUser -Name $userName -Password $password
    if ($account.SID.Value -notin (Get-LocalGroupMember -SID 'S-1-5-32-545').SID.Value) {
        Add-LocalGroupMember -SID 'S-1-5-32-545' -Member $account
    }
    $sid = $account.SID.Value
    & icacls.exe $stage /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' "*${sid}:(OI)(CI)RX" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot protect the staged source and runtime' }
    & icacls.exe $scratch /grant:r "*${sid}:(OI)(CI)M" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot grant the expected scratch-only access' }

    $credential = [PSCredential]::new("$env:COMPUTERNAME\$userName", $password)
    $script = Join-Path $application 'scripts/windows_standard_user_acceptance.ps1'
    $arguments = "-NoProfile -NonInteractive -File `"$script`" -Child -Stage `"$stage`" -Sid $sid -Revision $Revision"
    $process = Start-Process -FilePath (Join-Path $PSHOME 'pwsh.exe') -ArgumentList $arguments -Credential $credential `
        -UseNewEnvironment -LoadUserProfile -WorkingDirectory $application -PassThru
    if (-not $process.WaitForExit(300000)) { throw 'Standard-user test timed out' }
    if ($process.ExitCode -ne 0) {
        $failure = Join-Path $scratch 'failure.log'
        if (Test-Path -LiteralPath $failure) { Get-Content -LiteralPath $failure | Write-Host }
        throw "Standard-user test failed with exit $($process.ExitCode)"
    }
    $receipt = Join-Path $scratch 'receipt.json'
    $result = Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json -AsHashtable
    if ($result.source_commit -ne $Revision -or -not $result.standard_user) { throw 'Missing receipt for the expected source' }
    $result.run_id = $env:GITHUB_RUN_ID
    $result.runner_image = $env:ImageOS
    $result.runner_image_version = $env:ImageVersion
    $destination = Join-Path $env:RUNNER_TEMP 'aegis-windows-standard-user.json'
    $result | ConvertTo-Json | Set-Content -LiteralPath $destination
    Get-FileHash -LiteralPath $destination
} finally {
    $cleanupErrors = @()
    if ($process -and -not $process.HasExited) {
        & taskkill.exe /PID $process.Id /T /F | Out-Null
        if ($LASTEXITCODE -ne 0) { $cleanupErrors += 'test process could not be stopped' }
    }
    if ($account) {
        Get-CimInstance -ClassName Win32_UserProfile -Filter "SID='$($account.SID.Value)'" `
            -ErrorAction Continue -ErrorVariable +cleanupErrors |
            Remove-CimInstance -ErrorAction Continue -ErrorVariable +cleanupErrors
        Remove-LocalUser -SID $account.SID -ErrorAction Continue -ErrorVariable +cleanupErrors
    }
    if (Test-Path -LiteralPath $stage) {
        Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction Continue -ErrorVariable +cleanupErrors
    }
    if ($cleanupErrors.Count) { throw 'Temporary Windows test account or staging cleanup was incomplete' }
}
