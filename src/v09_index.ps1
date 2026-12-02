# A per-panel Windows Search connection. The pipe carries local filename terms only.
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = New-Object Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$connection = $null
while ($null -ne ($query = [Console]::ReadLine())) {
    $rows = [System.Collections.Generic.List[object]]::new()
    $result = @{ available = $true; items = $rows }
    try {
        $words = @([regex]::Matches($query, '[\p{L}\p{N}]{1,40}') |
            Select-Object -First 6 | ForEach-Object { $_.Value })
        if ($words.Count -gt 0) {
            if ($null -eq $connection) {
                $connection = [System.Data.OleDb.OleDbConnection]::new(
                    'Provider=Search.CollatorDSO.1;Extended Properties="Application=Windows"')
                $connection.Open()
            }
            $conditions = $words | ForEach-Object { "System.FileName LIKE '%$_%'" }
            $command = $connection.CreateCommand()
            $command.CommandTimeout = 3
            $command.CommandText = "SELECT TOP 24 System.ItemNameDisplay, System.ItemPathDisplay " +
                "FROM SYSTEMINDEX WHERE System.ItemUrl LIKE 'file:%' AND " + ($conditions -join ' AND ')
            try {
                $reader = $command.ExecuteReader()
                try {
                    while ($reader.Read()) {
                        if (-not $reader.IsDBNull(0) -and -not $reader.IsDBNull(1)) {
                            $rows.Add(@{ name = [string]$reader[0]; path = [string]$reader[1] })
                        }
                    }
                } finally { $reader.Close() }
            } finally { $command.Dispose() }
        }
    } catch {
        $result = @{ available = $false; items = @() }
        if ($null -ne $connection) { $connection.Dispose(); $connection = $null }
    }
    [Console]::WriteLine(($result | ConvertTo-Json -Compress -Depth 4))
}
if ($null -ne $connection) { $connection.Dispose() }
