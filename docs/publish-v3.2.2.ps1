# Run from PowerShell after the two-minute portable acceptance test passes.
$ErrorActionPreference = 'Stop'
$nested = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$repo = Split-Path -Parent $nested
$branch = 'agent/v3.2.2'
$tag = 'v3.2.2'
$zip = Join-Path $nested 'dist\GlassDesk-v3.2.2-portable.zip'
$notes = 'docs/release-v3.2.2.md'
$evidence = Join-Path $nested 'docs/evidence/v3.2.2'

function Invoke-CheckedGit {
    & git @args
    if ($LASTEXITCODE -ne 0) { throw "git $($args -join ' ') failed ($LASTEXITCODE)" }
}

$smoke = Get-Content -Raw (Join-Path $evidence 'portable-idle.json') | ConvertFrom-Json
$built = Get-Content -Raw (Join-Path $evidence 'archive.json') | ConvertFrom-Json
$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash
if (-not $smoke.passed -or $hash -ne $smoke.sha256 -or $hash -ne $built.sha256) {
    throw 'Run the portable idle test on this ZIP before publishing.'
}
if ((Invoke-CheckedGit -C $nested branch --show-current) -ne $branch) {
    throw "Expected $branch in $nested"
}
# Leave unrelated local files in the outer checkout alone.
Invoke-CheckedGit -C $repo diff --quiet
Invoke-CheckedGit -C $repo diff --cached --quiet

$files = @(
    'src/desktop_core.py', 'src/desktop_settings.py', 'src/dock_items.py',
    'src/dock_stacks.py', 'src/island_host.py', 'src/v08_dock.py',
    'src/v08_native.py', 'src/v09_search.py', 'src/v09_taskbar.py',
    'tests/test_dock.py', 'tests/test_dock_items.py', 'tests/test_popup_reentry.py',
    'tests/test_portable_build.py', 'tests/test_v09.py',
    'tools/PortableLauncher.cs', 'tools/build_portable.py',
    'docs/WORKLOG.md', 'docs/evidence/v3.2.2', 'docs/publish-v3.2.2.ps1', $notes
)
Invoke-CheckedGit -C $nested add -- @files
Invoke-CheckedGit -C $nested commit --only -m 'Fix dock flicker and idle work-area broadcasts for v3.2.2' -- @files

Invoke-CheckedGit -C $repo fetch --no-tags $nested "refs/heads/${branch}:refs/heads/${branch}"
Invoke-CheckedGit -C $repo switch main
Invoke-CheckedGit -C $repo pull --ff-only origin main
Invoke-CheckedGit -C $repo merge --squash $branch
Invoke-CheckedGit -C $repo commit -m 'GlassDesk v3.2.2: fix dock flicker, idle fade and work-area loop'
Invoke-CheckedGit -C $repo tag -a $tag -m 'GlassDesk v3.2.2'
Invoke-CheckedGit -C $repo push --atomic origin refs/heads/main "refs/tags/$tag"

& gh release create $tag $zip --repo mohannadhamad0004/GlassDesk --verify-tag --latest --title 'GlassDesk v3.2.2' --notes-file (Join-Path $repo $notes)
if ($LASTEXITCODE -ne 0) { throw "gh release create failed ($LASTEXITCODE)" }
