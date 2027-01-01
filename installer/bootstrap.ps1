$ErrorActionPreference = "Stop"
$app = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
    throw "winget is required. Update Windows App Installer and run the installer again."
}

winget.exe install --id Python.Python.3.14 --exact --silent --accept-package-agreements --accept-source-agreements
winget.exe install --id OpenJS.NodeJS.LTS --exact --silent --accept-package-agreements --accept-source-agreements
winget.exe install --id Python.Python.3.10 --exact --silent --accept-package-agreements --accept-source-agreements
winget.exe install --id Python.Python.3.11 --exact --silent --accept-package-agreements --accept-source-agreements
winget.exe install --id Oven-sh.Bun --exact --silent --accept-package-agreements --accept-source-agreements

$python = Get-Command python.exe -ErrorAction SilentlyContinue
if (-not $python) {
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe",
        "$env:ProgramFiles\Python314\python.exe",
        "${env:ProgramFiles(x86)}\Python314\python.exe"
    )
    $pythonPath = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $pythonPath) {
        throw "Python 3.14 was installed but python.exe could not be found."
    }
} else {
    $pythonPath = $python.Source
}

& $pythonPath -m pip install --upgrade pip
& $pythonPath -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
& $pythonPath -m pip install -r "$app\requirements-windows.txt"
& $pythonPath -m pip install "huggingface_hub[cli]"
& $pythonPath -m pip install llama-cpp-python
& $pythonPath -m pip install -e "$app\BeatThis"

$basePython = & py.exe -3.10 -c "import sys; print(sys.executable)" 2>$null
if (-not $basePython) {
    $basePython = "$env:LOCALAPPDATA\Programs\Python\Python310\python.exe"
}
$museVenv = "$env:LOCALAPPDATA\PDY Movie Studio\venv-musetalk"
$portraitVenv = "$env:LOCALAPPDATA\PDY Movie Studio\venv-liveportrait"
$faceVenv = "$env:LOCALAPPDATA\PDY Movie Studio\venv-facefusion"
$voiceVenv = "$env:LOCALAPPDATA\PDY Movie Studio\venv-openvoice"
& $basePython -m venv $museVenv
& $basePython -m venv $portraitVenv
& $basePython -m venv $voiceVenv
$faceBase = & py.exe -3.11 -c "import sys; print(sys.executable)" 2>$null
& $faceBase -m venv $faceVenv
$musePython = "$museVenv\Scripts\python.exe"
$portraitPython = "$portraitVenv\Scripts\python.exe"
$facePython = "$faceVenv\Scripts\python.exe"
$voicePython = "$voiceVenv\Scripts\python.exe"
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
