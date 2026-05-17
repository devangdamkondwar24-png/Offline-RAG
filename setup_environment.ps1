# Windows PowerShell Environment Setup Script for Offline RAG SQL
# Make sure to run this script in the root directory: c:\Users\hp\OneDrive\Desktop\rag

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Starting Star Schema Offline SQL RAG Environment Setup  " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Check Python installation
if (Get-Command python -ErrorAction SilentlyContinue) {
    $pythonVersion = python --version 2>&1
    Write-Host "[✓] Found Python: $pythonVersion" -ForegroundColor Green
} else {
    Write-Host "[X] Python is not installed or not in system PATH. Please install Python 3.10+ from Python.org or Microsoft Store." -ForegroundColor Red
    Exit
}

# 2. Check Ollama installation
if (Get-Command ollama -ErrorAction SilentlyContinue) {
    Write-Host "[✓] Found Ollama. Pulling Qwen 2.5 Coder 7B (Optimized for SQL)..." -ForegroundColor Green
    # Pulling Qwen 2.5 Coder 7B which fits entirely inside your RTX 4060's VRAM for 0% crash risk and high speed
    ollama pull qwen2.5-coder:7b
} else {
    Write-Host "[!] Ollama is not running or not installed. Please download it from https://ollama.com and run it first." -ForegroundColor Yellow
}

# 3. Create Python Virtual Environment
Write-Host "[*] Creating virtual environment (env)..." -ForegroundColor Cyan
python -m venv env

# 4. Activate Virtual Environment and Install Dependencies
Write-Host "[*] Upgrading pip inside environment..." -ForegroundColor Cyan
.\env\Scripts\python.exe -m pip install --upgrade pip

Write-Host "[*] Installing Python packages from requirements.txt..." -ForegroundColor Cyan
.\env\Scripts\python.exe -m pip install -r requirements.txt

Write-Host "==========================================================" -ForegroundColor Green
Write-Host "[✓] Setup complete! To activate your virtual environment, run:" -ForegroundColor Green
Write-Host "    .\env\Scripts\Activate.ps1" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Green
