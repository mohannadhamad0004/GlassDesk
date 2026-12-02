# Line-based helper for Windows' global media-session API.
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = New-Object Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$managerType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType=WindowsRuntime]
$propertiesType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType=WindowsRuntime]
$streamType = [Windows.Storage.Streams.IRandomAccessStreamWithContentType, Windows.Storage.Streams, ContentType=WindowsRuntime]
$async = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name.StartsWith('IAsyncOperation')
} | Select-Object -First 1

function Wait-Result($operation, [Type]$type) {
    $task = $async.MakeGenericMethod($type).Invoke($null, @($operation))
    if (-not $task.Wait(3000)) { throw 'Windows media operation timed out.' }
    return $task.Result
}

function Get-Art($thumbnail) {
    if (-not $thumbnail) { return '' }
    $stream = Wait-Result ($thumbnail.OpenReadAsync()) $streamType
    if (-not $stream) { return '' }
    try {
        if ($stream.Size -gt 2097152 -or $stream.Size -eq 0) { return '' }
        $reader = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream)
        try {
            $output = [System.IO.MemoryStream]::new()
            try {
                $reader.CopyTo($output)
                return [Convert]::ToBase64String($output.ToArray())
            } finally { $output.Dispose() }
        } finally { $reader.Dispose() }
    } finally { $stream.Dispose() }
}

$manager = Wait-Result ($managerType::RequestAsync()) $managerType
$artKey = $null
while ($null -ne ($request = [Console]::ReadLine())) {
    try {
        $session = $manager.GetCurrentSession()
        if (-not $session) {
            $artKey = $null
            $reply = @{available=$true; session=$false}
        } elseif ($request -ne 'read') {
            $success = if ($request -match '^seek ([0-9]+)$' -and $session.GetPlaybackInfo().Controls.IsPlaybackPositionEnabled) {
                $range = $session.GetTimelineProperties()
                $position = [Math]::Min($range.EndTime.Ticks, $range.StartTime.Ticks + [long]$Matches[1])
                Wait-Result ($session.TryChangePlaybackPositionAsync($position)) ([bool])
            } else { switch ($request) {
                'previous' { Wait-Result ($session.TrySkipPreviousAsync()) ([bool]) }
                'toggle' { Wait-Result ($session.TryTogglePlayPauseAsync()) ([bool]) }
                'next' { Wait-Result ($session.TrySkipNextAsync()) ([bool]) }
                default { $false }
            }
            }
            $reply = @{success=$success}
        } else {
            $info = $session.GetPlaybackInfo()
            $metadata = Wait-Result ($session.TryGetMediaPropertiesAsync()) $propertiesType
            $timeline = $session.GetTimelineProperties()
            $start = $timeline.StartTime.TotalSeconds
            $playing = $info.PlaybackStatus.ToString() -eq 'Playing'
            $rate = $info.PlaybackRate
            if ($null -eq $rate) { $rate = 1 }
            $age = ([DateTimeOffset]::UtcNow - $timeline.LastUpdatedTime).TotalSeconds
            $duration = [Math]::Max(0, $timeline.EndTime.TotalSeconds - $start)
            $position = $timeline.Position.TotalSeconds - $start
            if ($playing -and $duration -gt 0) { $position += [Math]::Max(0, $age) * $rate }
            $reply = @{
                available=$true; session=$true; title=$metadata.Title; artist=$metadata.Artist;
                playing=$playing; position=[Math]::Max(0, [Math]::Min($duration, $position));
                seek=$info.Controls.IsPlaybackPositionEnabled; duration=$duration; rate=$rate; previous=$info.Controls.IsPreviousEnabled;
                toggle=$info.Controls.IsPlayPauseToggleEnabled; next=$info.Controls.IsNextEnabled
            }
            $key = @($session.SourceAppUserModelId, $metadata.Title, $metadata.Artist, $metadata.AlbumTitle) -join [char]31
            if ($artKey -ne $key) {
                $artKey = $key
                try { $reply.art = Get-Art $metadata.Thumbnail } catch { $reply.art = '' }
            }
        }
    } catch {
        $artKey = $null
        $reply = @{available=$false; error=$_.Exception.Message}
    }
    [Console]::WriteLine(($reply | ConvertTo-Json -Compress))
}
