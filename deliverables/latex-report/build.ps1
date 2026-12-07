# Build LaTeX report with XeLaTeX (two passes for TOC and cross-references)
$ErrorActionPreference = "Stop"

Push-Location $PSScriptRoot
try {
    xelatex -interaction=nonstopmode -halt-on-error main.tex
    xelatex -interaction=nonstopmode -halt-on-error main.tex

    $targetPdf = Join-Path (Split-Path $PSScriptRoot -Parent) "朱首赫_2023K8009906029_ex2A_report.pdf"
    Copy-Item -Path (Join-Path $PSScriptRoot "main.pdf") -Destination $targetPdf -Force
    Write-Host "Build succeeded: $targetPdf" -ForegroundColor Green
}
finally {
    Pop-Location
}
