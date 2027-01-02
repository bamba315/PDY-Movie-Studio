# Installs what PDY Movie Studio needs. The core (video generation) must succeed;
# each add-on is independent, so one failing does not stop the others.
# Safe to run again: anything already installed is reused.
param([switch]$CoreOnly)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
# Python tools print symbols that Windows' default code page cannot write.
$env:PYTHONUTF8 = "1"
if ($env:PDY_SKIP_BOOTSTRAP) { exit 0 }

$app = Split-Path -Parent $MyInvocation.MyCommand.Path
$data = "$env:LOCALAPPDATA\PDY Movie Studio"
$log = "$data\installer-bootstrap.log"
New-Item -ItemType Directory -Force $data | Out-Null
Start-Transcript -Path $log -Force | Out-Null

# Native programs do not stop a script by themselves when they fail.
# No param() block on purpose: with one, PowerShell reads pip's -e as its own option.
function Invoke-Checked {
    $program, $rest = $args
    & $program @rest
    if ($LASTEXITCODE -ne 0) { throw "Failed with exit code ${LASTEXITCODE}: $program $rest" }
}

# Pick up programs installed a moment ago without opening a new window.
function Update-Path {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$env:Path;$machine;$user;$env:USERPROFILE\.bun\bin;$env:LOCALAPPDATA\Microsoft\WinGet\Links"
}

function Install-Package([string]$Id) {
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw "winget is missing. Update 'App Installer' from the Microsoft Store, then run setup again."
    }
    & winget.exe install --id $Id --exact --silent --accept-package-agreements --accept-source-agreements | Out-Host
    # Out-Host above: otherwise winget's text becomes part of what the calling
    # function returns, such as the path to Python.
    # winget also reports an error for things that are already installed;
    # what matters is whether the program can be found afterwards.
    if ($LASTEXITCODE -ne 0) { Write-Warning "winget returned $LASTEXITCODE for $Id" }
    Update-Path
}

function Find-Python([string]$Version) {
    $short = $Version.Replace(".", "")
    foreach ($path in "$env:LOCALAPPDATA\Programs\Python\Python$short\python.exe", "$env:ProgramFiles\Python$short\python.exe") {
        if (Test-Path $path) { return $path }
    }
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        $found = & py.exe "-$Version" -c "import sys; print(sys.executable)"
        if ($LASTEXITCODE -eq 0) { return "$found".Trim() }
    }
    return $null
}

function Get-Python([string]$Version) {
    $found = Find-Python $Version
    if (-not $found) {
        Install-Package "Python.Python.$Version"
        $found = Find-Python $Version
    }
    if (-not $found) { throw "Python $Version could not be installed." }
    return $found
}

# Returns the Python inside a virtual environment, creating it when needed.
function New-Venv([string]$Name, [string]$Version) {
    $python = "$data\$Name\Scripts\python.exe"
    # An earlier setup may have built it with a Python this tool cannot use.
    if (Test-Path $python) {
        $current = & $python -c "import sys; print('{}.{}'.format(*sys.version_info[:2]))"
        if ("$current".Trim() -ne $Version) { Remove-Item -Recurse -Force "$data\$Name" }
    }
    if (-not (Test-Path $python)) {
        $base = Get-Python $Version
        & $base -m venv "$data\$Name" | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "Could not create $Name" }
    }
    & $python -m pip install --upgrade pip | Out-Host
    return $python
}

$failed = @()
function Install-Addon([string]$Name, [scriptblock]$Steps) {
    Write-Host "`n=== Add-on: $Name ==="
    try { & $Steps }
    catch {
        Write-Warning "$Name was not installed: $_"
        $script:failed += $Name
    }
}

try {
    Update-Path

    $free = [math]::Round((New-Object IO.DriveInfo $env:LOCALAPPDATA.Substring(0, 3)).AvailableFreeSpace / 1GB)
    if ($free -lt 60 -and -not $CoreOnly) {
        Write-Warning "Only $free GB is free. All add-ons and their models can need 60 GB or more."
    }

    if (-not (Get-Command node.exe -ErrorAction SilentlyContinue)) { Install-Package "OpenJS.NodeJS.LTS" }
    if (-not (Get-Command node.exe -ErrorAction SilentlyContinue)) { throw "Node.js could not be installed." }

    Write-Host "`n=== Video generation (several GB, please wait) ==="
    # Wan 2.2 needs numpy below 2, which does not exist for Python 3.14.
    $wan = New-Venv "venv-wan" "3.11"
    Invoke-Checked $wan -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
    Invoke-Checked $wan -m pip install -r "$app\requirements-windows.txt"

    if (-not $CoreOnly) {
        Install-Addon "beat analysis" {
            Invoke-Checked $wan -m pip install -e "$app\BeatThis"
        }
        Install-Addon "director" {
            $python = New-Venv "venv-director" "3.11"
            Invoke-Checked $python -m pip install llama-cpp-python "huggingface_hub[cli]<1" --prefer-binary --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
        }
        Install-Addon "lip sync (MuseTalk)" {
            $python = New-Venv "venv-musetalk" "3.10"
            Invoke-Checked $python -m pip install torch==2.0.1 torchvision==0.15.2 torchaudio==2.0.2 --index-url https://download.pytorch.org/whl/cu118
            Invoke-Checked $python -m pip install -r "$app\MuseTalk\requirements.txt" "huggingface_hub[hf_xet]"
            # Pose detection, which MuseTalk's requirements file leaves out.
            # chumpy's old build script only works without build isolation.
            Invoke-Checked $python -m pip install "setuptools<70" wheel
            Invoke-Checked $python -m pip install --no-build-isolation chumpy==0.70
            Invoke-Checked $python -m pip install mmengine mmcv==2.0.1 --find-links https://download.openmmlab.com/mmcv/dist/cu118/torch2.0/index.html
            Invoke-Checked $python -m pip install mmdet==3.1.0 mmpose==1.1.0
        }
        Install-Addon "expression animation (LivePortrait)" {
            $python = New-Venv "venv-liveportrait" "3.10"
            Invoke-Checked $python -m pip install torch==2.0.1 torchvision==0.15.2 torchaudio==2.0.2 --index-url https://download.pytorch.org/whl/cu118
            Invoke-Checked $python -m pip install -r "$app\LivePortrait\requirements.txt" "huggingface_hub[hf_xet]"
        }
        # Face identity and voice cloning both call FFmpeg.
        Install-Addon "FFmpeg" {
            if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue)) { Install-Package "Gyan.FFmpeg" }
            if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue)) { throw "ffmpeg is still not available." }
        }
        Install-Addon "character identity (FaceFusion)" {
            # FaceFusion refuses to run on anything older than 3.12.
            $python = New-Venv "venv-facefusion" "3.12"
            Invoke-Checked $python -m pip install -r "$app\FaceFusion\requirements.txt"
            # Swap the processor-only runtime for the NVIDIA one.
            Invoke-Checked $python -m pip uninstall -y onnxruntime
            Invoke-Checked $python -m pip install "onnxruntime-gpu[cuda,cudnn]==1.24.4"
        }
        Install-Addon "cloned voices (OpenVoice)" {
            $python = New-Venv "venv-openvoice" "3.10"
            Invoke-Checked $python -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
            # Its speech recogniser pins an audio library (av 10) with no Windows build,
            # so the recogniser goes in on its own with a newer one that works.
            $wanted = "$data\openvoice-requirements.txt"
            Get-Content "$app\OpenVoice\requirements.txt" | Where-Object { $_ -notmatch "^faster-whisper" } | Set-Content $wanted
            # openai-whisper's build script needs an older setuptools.
            Invoke-Checked $python -m pip install "setuptools<70" wheel
            Invoke-Checked $python -m pip install --no-build-isolation openai-whisper==20250625
            Invoke-Checked $python -m pip install -r $wanted av==12.3.0 "ctranslate2>=3.17,<4" "tokenizers>=0.13,<0.15" "huggingface_hub<1" "onnxruntime>=1.14,<2"
            Invoke-Checked $python -m pip install --no-deps faster-whisper==0.9.0
            Invoke-Checked $python -m pip install --no-deps -e "$app\OpenVoice"
        }
        Install-Addon "timeline editor (OpenCut)" {
            if (-not (Get-Command bun.exe -ErrorAction SilentlyContinue)) { Install-Package "Oven-sh.Bun" }
            Push-Location "$app\OpenCut\apps\web"
            try {
                Invoke-Checked bun.exe install
                Invoke-Checked bun.exe run build
            } finally { Pop-Location }
        }
    }

    Write-Host "`nSetup finished."
    if ($failed) { Write-Warning "These add-ons failed: $($failed -join ', '). The app still opens. Details: $log" }
    $code = 0
} catch {
    Write-Host "`nSETUP FAILED: $_" -ForegroundColor Red
    Write-Host "Details are in $log"
    $code = 1
}
Stop-Transcript | Out-Null
# Keep the window open so the message can be read.
if (($code -ne 0 -or $failed) -and -not $CoreOnly -and -not $env:PDY_NO_PAUSE) { Read-Host "Press Enter to close" | Out-Null }
exit $code
