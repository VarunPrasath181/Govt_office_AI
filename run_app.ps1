# One-click setup and launch script for Govt Office AI (Windows PowerShell)
Write-Host "Installing Python dependencies..." -ForegroundColor Cyan
python -m pip install -r requirements.txt
if (Test-Path "requirements-ocr.txt") {
    python -m pip install -r requirements-ocr.txt
}

if (Get-Command ollama -ErrorAction SilentlyContinue) {
    Write-Host "Ensuring Ollama d1:3b System One model is available..." -ForegroundColor Cyan
    ollama pull d1:3b
} else {
    Write-Host "Ollama not found on PATH; app will use deterministic fallback." -ForegroundColor Yellow
}

Write-Host "Starting Govt Office AI on http://localhost:8501 ..." -ForegroundColor Green
python -m streamlit run app.py
