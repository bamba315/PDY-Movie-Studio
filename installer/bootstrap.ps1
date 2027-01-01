$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$app = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = "$env:LOCALAPPDATA\PDY Movie Studio\installer-bootstrap.log"
New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\PDY Movie Studio" | Out-Null
Start-Transcript -Path $log -Force | Out-Null

function Invoke-Winget {
    param([string[]]$Arguments)
    & winget.exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "winget failed with exit code $LASTEXITCODE: winget $($Arguments -join ' ')"
    }
}

if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
    throw "winget is required. Update Windows App Installer and run the installer again."
}

Invoke-Winget @("install","--id","Python.Python.3.14","--exact","--silent","--accept-package-agreements","--accept-source-agreements")
Invoke-Winget @("install","--id","OpenJS.NodeJS.LTS","--exact","--silent","--accept-package-agreements","--accept-source-agreements")
Invoke-Winget @("install","--id","Python.Python.3.10","--exact","--silent","--accept-package-agreements","--accept-source-agreements")
Invoke-Winget @("install","--id","Python.Python.3.11","--exact","--silent","--accept-package-agreements","--accept-source-agreements")
Invoke-Winget @("install","--id","Oven-sh.Bun","--exact","--silent","--accept-package-agreements","--accept-source-agreements")

$pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
if ($pyLauncher) {
    $pythonPath = (& py.exe -3.14 -c "import sys; print(sys.executable)").Trim()
} else {
    $python = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($python) {
        $pythonPath = $python.Source
    }
}
if (-not $pythonPath) {
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe",
        "$env:ProgramFiles\Python314\python.exe",
        "${env:ProgramFiles(x86)}\Python314\python.exe"
    )
    $pythonPath = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $pythonPath) {
        throw "Python 3.14 was installed but python.exe could not be found."
    }
}

& $pythonPath -m pip install --upgrade pip
& $pythonPath -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
& $pythonPath -m pip install -r "$app\requirements-windows.txt"
& $pythonPath -m pip install "huggingface_hub[cli]"
& $pythonPath -m pip install -e "$app\BeatThis"

$basePython = (& py.exe -3.10 -c "import sys; print(sys.executable)" 2>$null).Trim()
if (-not $basePython) {
    $basePython = "$env:LOCALAPPDATA\Programs\Python\Python310\python.exe"
}
$museVenv = "$env:LOCALAPPDATA\PDY Movie Studio\venv-musetalk"
$portraitVenv = "$env:LOCALAPPDATA\PDY Movie Studio\venv-liveportrait"
$faceVenv = "$env:LOCALAPPDATA\PDY Movie Studio\venv-facefusion"
$voiceVenv = "$env:LOCALAPPDATA\PDY Movie Studio\venv-openvoice"
$directorVenv = "$env:LOCALAPPDATA\PDY Movie Studio\venv-director"
& $basePython -m venv $museVenv
& $basePython -m venv $portraitVenv
& $basePython -m venv $voiceVenv
& $basePython -m venv $directorVenv
$faceBase = (& py.exe -3.11 -c "import sys; print(sys.executable)" 2>$null).Trim()
& $faceBase -m venv $faceVenv
$musePython = "$museVenv\Scripts\python.exe"
$portraitPython = "$portraitVenv\Scripts\python.exe"
$facePython = "$faceVenv\Scripts\python.exe"
$voicePython = "$voiceVenv\Scripts\python.exe"
$directorPython = "$directorVenv\Scripts\python.exe"
& $directorPython -m pip install --upgrade pip
& $directorPython -m pip install llama-cpp-python "huggingface_hub[cli]"
& $musePython -m pip install --upgrade pip
& $musePython -m pip install torch==2.0.1 torchvision==0.15.2 torchaudio==2.0.2 --index-url https://download.pytorch.org/whl/cu118
& $musePython -m pip install -r "$app\MuseTalk\requirements.txt"
& $musePython -m pip install "huggingface_hub[hf_xet]"
& $portraitPython -m pip install --upgrade pip
& $portraitPython -m pip install torch==2.0.1 torchvision==0.15.2 torchaudio==2.0.2 --index-url https://download.pytorch.org/whl/cu118
& $portraitPython -m pip install -r "$app\LivePortrait\requirements.txt"
& $portraitPython -m pip install "huggingface_hub[hf_xet]"
& $facePython -m pip install --upgrade pip
& $facePython -m pip install -r "$app\FaceFusion\requirements.txt"
Push-Location "$app\FaceFusion"
& $facePython facefusion.py install onnxruntime-gpu
Pop-Location
& $voicePython -m pip install --upgrade pip
& $voicePython -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
& $voicePython -m pip install -r "$app\OpenVoice\requirements.txt"
& $voicePython -m pip install -e "$app\OpenVoice"
Push-Location "$app\OpenCut\apps\web"
bun.exe install
bun.exe run build
Pop-Location

Write-Host "PDY Movie Studio dependencies installed."
Stop-Transcript | Out-Null
