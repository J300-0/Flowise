# Starts Flowise at http://127.0.0.1:3000. Its accounts, keys and flows are kept in $data.
param([string]$data = (Join-Path $PSScriptRoot "flowise-server/data"))
New-Item -ItemType Directory -Force $data | Out-Null

$env:HOST = "127.0.0.1"          # reachable from this computer only
$env:PORT = "3000"
$env:DATABASE_PATH = $data
$env:SECRETKEY_PATH = $data
$env:BLOB_STORAGE_PATH = Join-Path $data "storage"
$env:LOG_PATH = Join-Path $data "logs"
$env:DISABLE_FLOWISE_TELEMETRY = "true"

# Flowise blocks requests to private addresses by default, and that would also block our own
# data service and Ollama. This is the default block list minus loopback.
$env:HTTP_SECURITY_CHECK = "false"
$env:HTTP_DENY_LIST = "0.0.0.0,10.0.0.0/8,169.254.0.0/16,172.16.0.0/12,192.168.0.0/16,224.0.0.0/4,240.0.0.0/4,fc00::/7,fe80::/10,ff00::/8"

# npm.cmd, because npm's own PowerShell wrapper loses $PSScriptRoot
npm.cmd --prefix (Join-Path $PSScriptRoot "flowise-server") start
