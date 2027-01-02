# Starts the API and the web app, then opens the browser.
param([switch]$Quiet)

$ErrorActionPreference = "Stop"
$app = Split-Path -Parent $MyInvocation.MyCommand.Path
$data = "$env:LOCALAPPDATA\PDY Movie Studio"
$log = "$data\installer-launch.log"
New-Item -ItemType Directory -Force "$data\data" | Out-Null
Start-Transcript -Path $log -Force | Out-Null

function Test-Url([string]$Url) {
    try { Invoke-WebRequest $Url -UseBasicParsing -TimeoutSec 5 | Out-Null; return $true }
    catch { return $false }
}

# A first start can be slow while Windows scans the new program.
function Wait-Url([string]$Url, [string]$Name) {
    for ($i = 0; $i -lt 90; $i++) {
        if (Test-Url $Url) { return }
        Start-Sleep -Seconds 1
    }
    throw "The $Name did not start."
}

try {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$env:Path;$machine;$user;$env:USERPROFILE\.bun\bin;$env:LOCALAPPDATA\Microsoft\WinGet\Links"
    # Model downloads print symbols that Windows' default code page cannot write.
    $env:PYTHONUTF8 = "1"

    $node = (Get-Command node.exe -ErrorAction SilentlyContinue).Source
    if (-not $node) { throw "Node.js is not installed. Run the PDY Movie Studio installer again." }

    $wan = "$data\venv-wan\Scripts\python.exe"
    $env:PDY_DATABASE_PATH = "$data\data\pdy_movies.db"
    $env:PDY_DATA_DIR = "$data\data"
    $env:WAN_GENERATE_PY = "$app\Wan2.2\pdy_generate.py"
    $env:WAN_PYTHON_EXE = $wan
    $env:WAN_CHECKPOINT_DIR = "$data\data\models\Wan2.2-TI2V-5B"
    $env:DIRECTOR_PYTHON_EXE = "$data\venv-director\Scripts\python.exe"
    $env:DIRECTOR_MODEL_DIR = "$data\data\models\director"
    $env:BEAT_PYTHON_EXE = $wan
    $env:MUSE_PYTHON_EXE = "$data\venv-musetalk\Scripts\python.exe"
    $env:MUSE_SOURCE_DIR = "$app\MuseTalk"
    $env:PORTRAIT_PYTHON_EXE = "$data\venv-liveportrait\Scripts\python.exe"
    $env:PORTRAIT_SOURCE_DIR = "$app\LivePortrait"
    $env:FACE_PYTHON_EXE = "$data\venv-facefusion\Scripts\python.exe"
    $env:FACE_SOURCE_DIR = "$app\FaceFusion"
    $env:VOICE_PYTHON_EXE = "$data\venv-openvoice\Scripts\python.exe"
    $env:VOICE_SOURCE_DIR = "$app\OpenVoice"
    $env:QUALITY_PYTHON_EXE = $wan

    $api = "http://127.0.0.1:8000/api/v1/health"
    if (-not (Test-Url $api)) {
        Start-Process -FilePath "$app\api\pdy-api.exe" -WorkingDirectory "$app\api" -WindowStyle Hidden `
            -RedirectStandardError "$data\api-error.log" -RedirectStandardOutput "$data\api.log"
    }
    Wait-Url $api "backend (see $data\api-error.log)"

    if (-not (Test-Url "http://127.0.0.1:3000")) {
        $env:PORT = "3000"
        $env:HOSTNAME = "127.0.0.1"
        Start-Process -FilePath $node -ArgumentList "server.js" -WorkingDirectory "$app\web" -WindowStyle Hidden
    }
    Wait-Url "http://127.0.0.1:3000" "web app"

    $bun = (Get-Command bun.exe -ErrorAction SilentlyContinue).Source
    if ($bun -and (Test-Path "$app\OpenCut\apps\web\node_modules")) {
        Start-Process -FilePath $bun -ArgumentList "run preview -- --host 127.0.0.1 --port 5173" -WorkingDirectory "$app\OpenCut\apps\web" -WindowStyle Hidden
    }

    if (-not $Quiet) { Start-Process "http://127.0.0.1:3000" }
    Stop-Transcript | Out-Null
} catch {
    $message = "PDY Movie Studio could not start.`n`n$_`n`nLog: $log"
    Write-Host $message
    Stop-Transcript | Out-Null
    if (-not $Quiet) {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show($message, "PDY Movie Studio") | Out-Null
    }
    exit 1
}
