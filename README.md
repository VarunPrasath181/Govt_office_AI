# Govt Office AI — Scholarship Application & Verification Portal

An end-to-end AI-powered government scheme application and verification prototype built for a hackathon. Combines **DigiLocker autofill**, **OCR document extraction**, **RAG over official scheme guidelines**, **local Ollama LLM reasoning**, **deterministic eligibility guardrails**, and an **Officer Dashboard + Citizen Status Tracker**.

## Architecture (8-Step Flow)
1. **Citizen Portal (`app.py`)** — Select the *Scholarship Checking Scheme*, view eligibility criteria, and ask natural-language questions answered with official guideline citations (`backend/rag.py`).
2. **Document Input** — Autofill via simulated DigiLocker OTP/consent (`backend/digilocker.py`) or upload PDF/image/text documents for automated extraction via `pypdf` + `RapidOCR` (`backend/extractor.py`).
3. **AI + RAG Document Processing (`backend/ai_processor.py`)** — Retrieves relevant sections from `knowledge/scholarship_guidelines.md`, cross-checks fields, flags discrepancies, and generates recommendations using local Ollama (`llama3.2:3b` default, with cloud API key placeholder and deterministic fallback).
4. **Eligibility Evaluation Engine (`backend/rules.py`)** — Validates statutory rules (Age 17–25, Income <= ₹2,50,000, Marks >= 60%, document completeness, expiry, name consistency).
5. **Officer Dashboard (`app.py`, `backend/store.py`)** — Officers review applicant data, AI findings, guideline citations, and make the final decision (`Approve`, `Reject`, `Request Info`).
6. **Citizen Status Tracking (`app.py`, `backend/audit.py`)** — Citizens track live application status by Reference Number and download a tamper-evident verification receipt.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt
pip install -r requirements-ocr.txt

# 2. (Optional) Start local Ollama with llama3.2:3b
ollama pull llama3.2:3b

# 3. Run the web app
streamlit run app.py
```

## Running Tests

```bash
python -m pytest tests/test_backend.py tests/test_extractor.py -v
```
