param(
    [Parameter(Mandatory)] [string] $Revision,
    [string] $Python,
    [string] $Stage,
    [string] $Sid,
    [string] $ManifestHash,
    [switch] $Child
)
$ErrorActionPreference = 'Stop'

if ($Child) {
    $scratch = Join-Path $Stage 'scratch'
    $bundle = Join-Path $scratch 'Relocated Browser Kit'
    try {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
        $groups = (& "$env:SystemRoot\System32\whoami.exe" /groups /fo csv /nh) -join [Environment]::NewLine
        if ($LASTEXITCODE -ne 0 -or $identity.User.Value -ne $Sid -or
                $groups -notmatch '"S-1-16-8192"' -or $groups -match '"S-1-5-32-544"') {
            throw 'Expected the disposable, non-administrator Windows user with a medium-integrity token'
        }
        $env:TEMP = $env:TMP = Join-Path $scratch 'temp'
        $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
        $runtime = Join-Path $bundle 'runtime\python\python.exe'
        $version = & $runtime -I -B -c 'import platform; print(platform.python_version())' 2>&1
        if ($LASTEXITCODE -ne 0 -or $version -ne '3.15.2') {
            throw "Bundled Python version probe exited $($LASTEXITCODE) with $version"
        }
        $checkOutput = Join-Path $scratch 'checker.json'
        $checkError = Join-Path $scratch 'checker.stderr.log'
        $checker = Join-Path $bundle 'CHECK_BROWSER_BUNDLE.cmd'
        $launch = @{
            FilePath = "$env:SystemRoot\System32\cmd.exe"
            ArgumentList = '/d /s /c ""{0}""' -f $checker
            WorkingDirectory = $bundle
            RedirectStandardOutput = $checkOutput
            RedirectStandardError = $checkError
            Wait = $true
            PassThru = $true
        }
        $checkProcess = Start-Process @launch
        if ($checkProcess.ExitCode -ne 0) { throw "Bundle checker exited $($checkProcess.ExitCode)" }
        $check = Get-Content -Raw -LiteralPath $checkOutput | ConvertFrom-Json
        if (-not $check.ok -or $check.manifest_sha256 -ne $ManifestHash -or $check.host.python -ne '3.15.2') {
            throw 'The relocated bundle checker did not match the prepared manifest and runtime'
        }

        $smokeJson = & $runtime -I -B (Join-Path $Stage 'windows_browser_bundle_smoke.py') $bundle $scratch
        if ($LASTEXITCODE -ne 0) { throw 'Browser and model runtime smoke test failed' }
        $smoke = $smokeJson | ConvertFrom-Json
        $readback = & $runtime -I -B (Join-Path $bundle 'browser_bundle.py') verify --bundle $bundle --expected-manifest-sha256 $ManifestHash | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or -not $readback.ok) { throw 'The sealed bundle changed during execution' }
        @{
            source_commit = $Revision
            manifest_sha256 = $ManifestHash
            verified_files = $check.verified_files
            standard_user = $true
            medium_integrity = $true
            admin_group = $false
            windows_native_execution = $true
            runtime = $smoke
            runner = 'github-hosted'
        } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $scratch 'receipt.json') -Encoding utf8
    } catch {
        $_.Exception.ToString() | Set-Content -LiteralPath (Join-Path $scratch 'failure.log') -Encoding utf8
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
if ((& $Python -I -B -c 'import platform; print(platform.python_version())') -ne '3.15.2') {
    throw 'Bundle preparation requires Python 3.15.2'
}

$workspace = Split-Path $PSScriptRoot -Parent
$forge = Join-Path $workspace 'modules\aegis-forge'
$userName = 'aegisb' + [Guid]::NewGuid().ToString('N').Substring(0, 12)
$stage = Join-Path $env:ProgramData $userName
$scratch = Join-Path $stage 'scratch'
$downloads = Join-Path $stage 'downloads'
$prepared = Join-Path $stage 'prepared'
$relocated = Join-Path $scratch 'Relocated Browser Kit'
$account = $null
$process = $null
try {
    New-Item -ItemType Directory -Path $stage, $downloads, $scratch, (Join-Path $scratch 'temp') | Out-Null
    $catalogue = Get-Content -Raw -LiteralPath (Join-Path $forge 'browser-bundle-inputs.json') | ConvertFrom-Json
    foreach ($entry in $catalogue.artifacts.PSObject.Properties) {
        $asset = $entry.Value
        Write-Host "Staging $($entry.Name)"
        $fetch = @('--fail', '--silent', '--show-error', '--location', '--max-time', '900',
                   '--output', (Join-Path $downloads $asset.filename), $asset.url)
        & "$env:SystemRoot\System32\curl.exe" @fetch
        if ($LASTEXITCODE -ne 0) { throw "Could not stage $($entry.Name)" }
    }
    $buildJson = & $Python -B (Join-Path $forge 'browser_bundle.py') prepare --downloads $downloads --destination $prepared
    if ($LASTEXITCODE -ne 0) { throw ($buildJson -join [Environment]::NewLine) }
    $build = $buildJson | ConvertFrom-Json
    $hash = $build.manifest_sha256
    if (-not $build.ok -or $hash -notmatch '^[a-f0-9]{64}$') { throw 'Bundle assembly did not return a verified manifest hash' }
    Write-Host "Prepared bundle manifest $hash"
    Move-Item -LiteralPath $prepared -Destination $relocated
    $childScript = Join-Path $stage 'windows_browser_bundle_acceptance.ps1'
    Copy-Item -LiteralPath $PSCommandPath -Destination $childScript
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'windows_browser_bundle_smoke.py') -Destination $stage

    $password = ConvertTo-SecureString ('A9!' + [Guid]::NewGuid().ToString('N')) -AsPlainText -Force
    $account = New-LocalUser -Name $userName -Password $password
    if ($account.SID.Value -notin (Get-LocalGroupMember -SID 'S-1-5-32-545').SID.Value) {
        Add-LocalGroupMember -SID 'S-1-5-32-545' -Member $account
    }
    $sid = $account.SID.Value
    & icacls.exe $stage /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' "*$($sid):(OI)(CI)RX" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot protect the staged inputs' }
    & icacls.exe $scratch /grant:r "*$($sid):(OI)(CI)M" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot grant access to the user-writable runtime workspace' }
    # The assembler creates private directories with mode 0700, which Windows
    # preserves on relocation. Grant the test account access to that exact tree.
    & icacls.exe $relocated /grant:r "*$($sid):(OI)(CI)RX" /T /Q | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Cannot grant the standard user access to the relocated bundle' }

    $argumentList = '-NoProfile -NonInteractive -File "{0}" -Child -Stage "{1}" -Sid {2} -Revision {3} -ManifestHash {4}' -f $childScript, $stage, $sid, $Revision, $hash
    $parameters = @{
        FilePath = Join-Path $PSHOME 'pwsh.exe'
        ArgumentList = $argumentList
        Credential = [PSCredential]::new("$env:COMPUTERNAME\$userName", $password)
        UseNewEnvironment = $true
        LoadUserProfile = $true
        WorkingDirectory = $scratch
        PassThru = $true
    }
    $process = Start-Process @parameters
    if (-not $process.WaitForExit(600000)) { throw 'Standard-user browser test timed out' }
    if ($process.ExitCode -ne 0) {
        foreach ($name in ('failure.log', 'checker.stderr.log', 'checker.json', 'llama.log', 'playwright.log')) {
            $log = Join-Path $scratch $name
            if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 30 | Write-Host }
        }
        throw "Standard-user browser test exited $($process.ExitCode)"
    }
    $receipt = Join-Path $scratch 'receipt.json'
    $result = Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json -AsHashtable
    if ($result.source_commit -ne $Revision -or $result.manifest_sha256 -ne $hash -or -not $result.standard_user) {
        throw 'The hosted receipt does not match the expected source and manifest'
    }
    $result.run_id = $env:GITHUB_RUN_ID
    $result.runner_image = $env:ImageOS
    $result.runner_image_version = $env:ImageVersion
    $result | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $env:RUNNER_TEMP 'aegis-windows-browser-bundle.json') -Encoding utf8
    $result | ConvertTo-Json -Depth 5
} finally {
    if ($process -and -not $process.HasExited) { $process.Kill($true) }
    if ($account) { Remove-LocalUser -SID $account.SID }
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
}
