# One-click setup and launch script for Govt Office AI (Windows PowerShell)
Write-Host "Installing Python dependencies..." -ForegroundColor Cyan
python -m pip install -r requirements.txt
if (Test-Path "requirements-ocr.txt") {
    python -m pip install -r requirements-ocr.txt
}

Write-Host "Pre-downloading faster-whisper 'base' model (cached on first run, ~74 MB)..." -ForegroundColor Cyan
python -c "from faster_whisper import WhisperModel; WhisperModel('base', device='cpu', compute_type='int8'); print('Whisper base model ready.')"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Whisper model download failed; transcription will retry on first use." -ForegroundColor Yellow
}

if (Get-Command ollama -ErrorAction SilentlyContinue) {
    Write-Host "Ensuring Ollama d1:3b System One model is available..." -ForegroundColor Cyan
    ollama pull d1:3b
} else {
    Write-Host "Ollama not found on PATH; app will use deterministic fallback." -ForegroundColor Yellow
}

Write-Host "Starting Govt Office AI on http://localhost:8501 ..." -ForegroundColor Green
python -m streamlit run app.py
