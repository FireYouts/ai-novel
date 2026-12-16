# Starts the loopback-only vision backend used by the DIRECT-Claw Windows profile.
param(
    [string]$Runtime = 'E:/AI/GenshinFunkRuntime',
    [string]$Models = 'E:/VidoToStoryModel/models'
)
$ErrorActionPreference = 'Stop'
$exe = (Resolve-Path -LiteralPath "$Runtime/llama/llama-server.exe").Path
$model = (Resolve-Path -LiteralPath "$Models/Qwen3VL-4B-Instruct-Q4_K_M.gguf").Path
$projection = (Resolve-Path -LiteralPath "$Models/mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf").Path
function Test-DirectQwen {
    try {
        $result = Invoke-RestMethod 'http://127.0.0.1:18269/v1/models' -TimeoutSec 2
        return ($result.data.id -contains 'Qwen3VL-4B')
    } catch { return $false }
}
if (Test-DirectQwen) { Write-Output 'Qwen3VL-4B already running on loopback'; return }
$arguments = @('-m', ('"' + $model + '"'), '--mmproj', ('"' + $projection + '"'),
    '--host', '127.0.0.1', '--port', '18269', '-ngl', '99', '-c', '12288', '-np', '1',
    '--temp', '0.2', '--alias', 'Qwen3VL-4B', '--no-webui')
$process = Start-Process -FilePath $exe -WindowStyle Hidden -PassThru -ArgumentList $arguments `
    -RedirectStandardError "$Runtime/llama.err" -RedirectStandardOutput "$Runtime/llama.out"
for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep -Seconds 1
    if ($process.HasExited) { break }
    if (Test-DirectQwen) { Write-Output $process; return }
}
throw "Qwen3VL-4B unavailable. Check $Runtime/llama.err"
