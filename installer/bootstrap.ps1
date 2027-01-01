$ErrorActionPreference = "Stop"
$app = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
    throw "winget is required. Update Windows App Installer and run the installer again."
}

winget.exe install --id Python.Python.3.14 --exact --silent --accept-package-agreements --accept-source-agreements
winget.exe install --id OpenJS.NodeJS.LTS --exact --silent --accept-package-agreements --accept-source-agreements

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

Write-Host "PDY Movie Studio dependencies installed."
