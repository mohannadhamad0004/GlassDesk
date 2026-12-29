# Commit, build, push and release GlassDesk 3.5.0. Run after "Try GlassDesk 3.5.cmd" passes.
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$branch = 'agent/v3.5.0'
$tag = 'v3.5.0'
$github = 'mohannadhamad0004/GlassDesk'
$base = '33cf413'
$zip = Join-Path $repo 'dist\GlassDesk-v3.5.0-portable.zip'
$notes = Join-Path $repo 'docs\release-v3.5.0.md'
$log = Join-Path $repo 'publish.log'

function Say($text) {
    $line = "$(Get-Date -Format 'HH:mm:ss')  $text"
    Write-Host $line
    Add-Content -LiteralPath $log -Value $line -Encoding utf8
}

function Invoke-Checked($program) {
    # Git and gh report progress on stderr, which is not an error.
    $ErrorActionPreference = 'Continue'
    $output = & $program @args 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) { throw "$program $($args -join ' ') failed ($LASTEXITCODE): $($output -join ' | ')" }
    $output
}

try {
    Set-Location -LiteralPath $repo
    Say 'Publishing started'
    $checks = Select-String -LiteralPath (Join-Path $repo 'try-build.log') -Pattern 'Checks: (\d+) of (\d+) groups passed' | Select-Object -Last 1
    if (-not $checks -or $checks.Matches[0].Groups[1].Value -ne $checks.Matches[0].Groups[2].Value) {
        throw 'The last check run did not pass completely.'
    }
    Invoke-Checked gh auth status | Out-Null
    Invoke-Checked git fetch --no-tags origin main | Out-Null
    $remote = Invoke-Checked git rev-parse origin/main
    if (Invoke-Checked git ls-remote --tags origin "refs/tags/$tag") { throw "$tag is already on GitHub." }

    $current = Invoke-Checked git branch --show-current
    if ($current -eq 'main') {
        if (-not $remote.StartsWith($base)) { throw "main moved on GitHub to $remote. Merge that first." }
        Invoke-Checked git switch -c $branch | Out-Null
        Invoke-Checked git add -A --sparse | Out-Null
        Invoke-Checked git commit -m 'GlassDesk v3.5.0: clear glass, open apps in the dock, call controls, seeking and taskbar fixes' | Out-Null
    } elseif ($current -ne $branch) {
        throw "Expected main or $branch, found $current."
    }
    if (Invoke-Checked git status --porcelain) { throw 'The working tree is not clean after the commit.' }
    $commit = Invoke-Checked git rev-parse HEAD
    if ((Invoke-Checked git rev-parse 'HEAD~1') -ne $remote) { throw 'The commit does not follow main on GitHub.' }
    Say "Committed $commit"

    if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip }
    Invoke-Checked py -3 tools/build_portable.py --version 3.5.0 | Out-Null
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash.ToLower()
    Say "ZIP ready: $((Get-Item -LiteralPath $zip).Length) bytes, SHA-256 $hash"

    # Everything below is public.
    if (-not (Invoke-Checked git tag --list $tag)) { Invoke-Checked git tag -a $tag -m 'GlassDesk v3.5.0' | Out-Null }
    Invoke-Checked git push --atomic origin "HEAD:refs/heads/main" "refs/tags/$tag" | Out-Null
    Say 'Pushed main and the tag'
    Invoke-Checked gh release create $tag $zip --repo $github --verify-tag --latest --title 'GlassDesk v3.5.0' --notes-file $notes | Out-Null
    $release = (Invoke-Checked gh release view $tag --repo $github --json 'url,assets') -join '' | ConvertFrom-Json
    $asset = $release.assets | Select-Object -First 1
    if ($asset.digest -and $asset.digest -ne "sha256:$hash") { throw "GitHub stored a different file: $($asset.digest)" }
    Say "Released $($release.url) with $($asset.name), $($asset.size) bytes"
    Invoke-Checked git switch main | Out-Null
    Invoke-Checked git merge --ff-only $branch | Out-Null
    Say 'Done'
} catch {
    Say "Stopped: $_"
    exit 1
}
