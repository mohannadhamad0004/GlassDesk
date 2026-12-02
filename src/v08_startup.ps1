param([ValidateSet('read', 'enable', 'disable')][string]$Mode)
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = New-Object Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$data = ConvertFrom-Json ([Console]::In.ReadToEnd())
$path = Join-Path $data.directory ('GlassDesk v' + $data.edition + '.lnk')
$shell = New-Object -ComObject WScript.Shell
$marker = 'GlassDesk v' + $data.edition + ' startup launcher'
$exists = [IO.File]::Exists($path)
if ($exists -and $shell.CreateShortcut($path).Description -ne $marker) {
    throw 'The startup shortcut name is already in use.'
}
if ($Mode -eq 'disable' -and $exists) {
    Remove-Item -LiteralPath $path
}
if ($Mode -eq 'enable') {
    if (-not [IO.Directory]::Exists($data.directory)) { throw 'Startup folder is unavailable.' }
    if (-not [IO.File]::Exists($data.python) -or -not [IO.File]::Exists($data.script)) {
        throw 'GlassDesk could not find its launcher.'
    }
    $temporary = Join-Path $data.directory ([Guid]::NewGuid().ToString() + '.lnk')
    $backup = $temporary + '.bak'
    try {
        $link = $shell.CreateShortcut($temporary)
        $link.TargetPath = $data.python
        $link.Arguments = '-B "' + $data.script + '"'
        $link.WorkingDirectory = [IO.Path]::GetDirectoryName($data.script)
        $link.Description = $marker
        $link.Save()
        if ($exists) {
            [IO.File]::Replace($temporary, $path, $backup)
        } else {
            [IO.File]::Move($temporary, $path)
        }
    } finally {
        if ([IO.File]::Exists($temporary)) { Remove-Item -LiteralPath $temporary }
        if ([IO.File]::Exists($backup)) { Remove-Item -LiteralPath $backup }
    }
}
[Console]::WriteLine([IO.File]::Exists($path))
