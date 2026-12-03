$testDir = New-Item -ItemType Directory -Path (
    Join-Path $env:TEMP "tc176-$([guid]::NewGuid().ToString('N'))"
)
python -m http.server 8765 --bind 127.0.0.1 --directory $testDir.FullName