# Checks that installing Python returns only its path, even when winget is chatty.
$ErrorActionPreference = "Stop"
$source = Join-Path $PSScriptRoot "bootstrap.ps1"
$ast = [System.Management.Automation.Language.Parser]::ParseFile($source, [ref]$null, [ref]$null)
$isFunction = { param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] }
foreach ($function in $ast.FindAll($isFunction, $true)) {
    if ($function.Name -in "Install-Package", "Get-Python", "Invoke-Checked") { Invoke-Expression $function.Extent.Text }
}

function Update-Path {}
function winget.exe { "Found Python"; "Successfully installed"; $global:LASTEXITCODE = 0 }
$script:calls = 0
function Find-Python([string]$Version) { $script:calls++; if ($script:calls -gt 1) { "C:\Python\python.exe" } }

$result = @(Get-Python "3.11")
if ($result.Count -ne 1 -or $result[0] -ne "C:\Python\python.exe") { throw "Get-Python returned: $result" }
# pip's -e and -r must reach the program, not be read as PowerShell options.
function fake-program { $script:seen = "$args"; $global:LASTEXITCODE = 0 }
Invoke-Checked fake-program -m pip install -e "C:\Some Folder" -r reqs.txt
if ($script:seen -ne "-m pip install -e C:\Some Folder -r reqs.txt") { throw "Arguments arrived as: $script:seen" }
Write-Host "bootstrap functions OK"
