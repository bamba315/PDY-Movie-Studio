$ErrorActionPreference = "Stop"
$app = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Get-Command python.exe -ErrorAction SilentlyContinue
$pythonPath = if ($python) { $python.Source } else {
    "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe"
}

$env:PDY_DATABASE_PATH = "$env:LOCALAPPDATA\PDY Movie Studio\data\pdy_movies.db"
$env:PDY_DATA_DIR = "$env:LOCALAPPDATA\PDY Movie Studio\data"
$env:WAN_GENERATE_PY = "$app\Wan2.2\generate.py"
$env:WAN_PYTHON_EXE = $pythonPath
$env:WAN_CHECKPOINT_DIR = "$env:LOCALAPPDATA\PDY Movie Studio\data\models\Wan2.2-TI2V-5B"
$env:DIRECTOR_PYTHON_EXE = $pythonPath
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
Start-Process -FilePath "node.exe" -ArgumentList "server.js" -WorkingDirectory $web -WindowStyle Hidden
Start-Process -FilePath "bun.exe" -ArgumentList "run preview -- --host 127.0.0.1 --port 5173" -WorkingDirectory "$app\OpenCut\apps\web" -WindowStyle Hidden

Start-Sleep -Seconds 4
Start-Process "http://127.0.0.1:3000"
