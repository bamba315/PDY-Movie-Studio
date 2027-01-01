$ErrorActionPreference = "Stop"
$app = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = "$env:LOCALAPPDATA\PDY Movie Studio\installer-launch.log"
New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\PDY Movie Studio" | Out-Null
Start-Transcript -Path $log -Force | Out-Null

$pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
if ($pyLauncher) {
    $pythonPath = (& py.exe -3.14 -c "import sys; print(sys.executable)" 2>$null).Trim()
}
if (-not $pythonPath) {
    $pythonPath = "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe"
}
if (-not (Test-Path $pythonPath)) {
    throw "Python 3.14 was not found. Check $env:LOCALAPPDATA\PDY Movie Studio\installer-bootstrap.log"
}

$nodePath = (Get-Command node.exe -ErrorAction SilentlyContinue).Source
if (-not $nodePath) {
    $nodeCandidates = @(
        "$env:ProgramFiles\nodejs\node.exe",
        "${env:ProgramFiles(x86)}\nodejs\node.exe",
        "$env:LOCALAPPDATA\Programs\nodejs\node.exe"
    )
    $nodePath = $nodeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $nodePath) {
    throw "Node.js was not found. Check $env:LOCALAPPDATA\PDY Movie Studio\installer-bootstrap.log"
}

$bunPath = (Get-Command bun.exe -ErrorAction SilentlyContinue).Source
if (-not $bunPath) {
    $bunPath = "$env:USERPROFILE\.bun\bin\bun.exe"
}

$env:PDY_DATABASE_PATH = "$env:LOCALAPPDATA\PDY Movie Studio\data\pdy_movies.db"
$env:PDY_DATA_DIR = "$env:LOCALAPPDATA\PDY Movie Studio\data"
$env:WAN_GENERATE_PY = "$app\Wan2.2\generate.py"
$env:WAN_PYTHON_EXE = $pythonPath
$env:WAN_CHECKPOINT_DIR = "$env:LOCALAPPDATA\PDY Movie Studio\data\models\Wan2.2-TI2V-5B"
$env:DIRECTOR_PYTHON_EXE = "$env:LOCALAPPDATA\PDY Movie Studio\venv-director\Scripts\python.exe"
$env:DIRECTOR_MODEL_DIR = "$env:LOCALAPPDATA\PDY Movie Studio\data\models\director"
$env:BEAT_PYTHON_EXE = $pythonPath
$env:MUSE_PYTHON_EXE = "$env:LOCALAPPDATA\PDY Movie Studio\venv-musetalk\Scripts\python.exe"
$env:MUSE_SOURCE_DIR = "$app\MuseTalk"
$env:PORTRAIT_PYTHON_EXE = "$env:LOCALAPPDATA\PDY Movie Studio\venv-liveportrait\Scripts\python.exe"
$env:PORTRAIT_SOURCE_DIR = "$app\LivePortrait"
$env:FACE_PYTHON_EXE = "$env:LOCALAPPDATA\PDY Movie Studio\venv-facefusion\Scripts\python.exe"
$env:FACE_SOURCE_DIR = "$app\FaceFusion"
$env:VOICE_PYTHON_EXE = "$env:LOCALAPPDATA\PDY Movie Studio\venv-openvoice\Scripts\python.exe"
$env:VOICE_SOURCE_DIR = "$app\OpenVoice"
$env:QUALITY_PYTHON_EXE = $pythonPath

Start-Process -FilePath "$app\api\pdy-api.exe" -WorkingDirectory "$app\api" -WindowStyle Hidden

$web = "$app\web"
$env:PORT = "3000"
$env:HOSTNAME = "127.0.0.1"
Start-Process -FilePath $nodePath -ArgumentList "server.js" -WorkingDirectory $web -WindowStyle Hidden
if (Test-Path $bunPath) {
    Start-Process -FilePath $bunPath -ArgumentList "run preview -- --host 127.0.0.1 --port 5173" -WorkingDirectory "$app\OpenCut\apps\web" -WindowStyle Hidden
}

Start-Sleep -Seconds 6
try {
    Invoke-WebRequest "http://127.0.0.1:8000/api/v1/health" -UseBasicParsing -TimeoutSec 5 | Out-Null
} catch {
    throw "PDY API did not become healthy. Check $log"
}
Start-Process "http://127.0.0.1:3000"
Stop-Transcript | Out-Null
