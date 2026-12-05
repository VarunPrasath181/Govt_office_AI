# Govt Office AI — Government Service Application Portal

## Overview

Streamlit prototype for scheme discovery, document-assisted application checks, human officer review, citizen tracking, and resubmission. It includes:

- 20 configurable catalogue entries and deterministic eligibility checks.
- Six new finance, identity-support, and licensing demonstration entries, each with rule-matched guidance in `knowledge/schemes/<scheme_id>/guideline.md`.
- PDF, image, and text extraction with OCR where installed.
- ChromaDB RAG from markdown guideline files.
- Ollama/System One and configurable provider fallbacks.
- Demonstration DigiLocker consent flow.
- JSONL application persistence for local demonstrations.
- Controlled original-document storage under `application_documents/`.
- Officer decisions, decision history, workflow timeline, and citizen resubmission.

## Important limitations

- The six newly added finance, identity-support, and licensing entries are explicitly fictional demonstrations. Their thresholds and benefits are not government policy; no official source or integration is claimed.
- Other catalogue scheme rules and sample guidelines also require authoritative source verification before any real-world use.
- Official approval always remains with the officer.
- DigiLocker support is a local demonstration only; no real Aadhaar or government database integration is included.
- The officer passcode is demonstration authentication, not production identity/RBAC.
- Language metadata defines the scheduled languages, but voice and translation providers are not all configured.
- JSONL/SQLite-style local storage is suitable only for local demonstration, not production personal-data handling.

## Quick start

Use Python 3.12:

```powershell
python -m venv .venv_py312
.venv_py312\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-ocr.txt
streamlit run app.py
```

To enable local Ollama:

```powershell
ollama pull d1:3b
```

Set values from `.env.example` through environment variables or a deployment secret manager. Never commit real API keys.

## Testing

```powershell
.venv_py312\Scripts\python.exe -m pytest tests/test_backend.py tests/test_extractor.py -q
.venv_py312\Scripts\python.exe -m compileall -q app.py backend views tests
```

## Architecture

- `app.py`: Streamlit entry point and tracking workflow.
- `views/citizen_portal.py`: catalogue, application, upload, and confirmation.
- `views/officer_dashboard.py`: authenticated review dashboard and decisions.
- `backend/schemes.py`: structured catalogue metadata and rule definitions.
- `backend/engine.py`: deterministic catalogue rule evaluation.
- `backend/rules.py`: legacy scholarship document and eligibility engine.
- `backend/ai_processor.py`: RAG plus AI provider orchestration and deterministic guardrails.
- `backend/rag.py`: markdown guideline parsing and ChromaDB retrieval.
- `backend/extractor.py`: safe PDF/image/text reading and field extraction.
- `backend/store.py`: JSONL records, history, resubmission, and document storage.
- `knowledge/`: guideline markdown; only sources found or marked here may be treated as official.

## Production requirements before deployment

- Replace JSONL storage with PostgreSQL and migrations.
- Add hashed officer accounts, sessions, MFA, and role-based access control.
- Store documents in encrypted private object storage with malware scanning and retention controls.
- Complete authoritative scheme metadata and guideline review for every published scheme.
- Integrate approved notification, speech, translation, and identity providers only after onboarding.
- Perform security, privacy, accessibility, backup, and recovery reviews.
