# 🏛️ Digital Governance Portal — AI-Powered Government Services

An AI-powered government services portal that helps citizens apply for government schemes, submit supporting documents, and track applications. It combines document extraction, Retrieval-Augmented Generation (RAG), AI-assisted verification, and an officer review dashboard.

## ✨ Features

### Citizen Portal
- Browse government schemes and services.
- Submit applications and supporting documents.
- Extract relevant information from uploaded documents.
- Receive AI-assisted application assessments.
- Ask questions about scheme guidelines.
- Track application status.

### AI-Powered Verification
- Extract information from PDFs and document images.
- Retrieve relevant scheme guideline sections using RAG.
- Check document completeness and validity.
- Perform cross-document name consistency checks.
- Evaluate scheme eligibility.
- Generate recommendations: Approve, Reject, or Needs More Information.
- Provide deterministic fallback when AI services are unavailable.

### Officer Dashboard
- View and manage submitted applications.
- Review AI-generated verification results.
- Approve, reject, or request additional information.
- Track application statuses and review history.
- View application statistics.
- Export application data.

### Voice Support
- Local speech-to-text using Faster-Whisper.
- Optional OpenAI Whisper API support.

---

## 🧠 AI Tools and Models Used

| Technology | Purpose |
|---|---|
| Ollama System One (`d1:3b`) | Primary AI verification and decision engine |
| Ollama `nomic-embed-text` | Generates embeddings for scheme guideline retrieval |
| ChromaDB | Vector database for guideline retrieval |
| Gemini API | Alternative cloud AI provider |
| OpenAI-compatible API | Alternative cloud AI provider |
| Faster-Whisper (`base`) | Local speech-to-text |
| OpenAI Whisper (`whisper-1`) | Optional cloud speech-to-text |
| RapidOCR | OCR for scanned PDFs and document images |
| Tesseract OCR | Optional alternative OCR engine |

### RAG Architecture

1. Scheme guidelines are stored as Markdown files in `knowledge/`.
2. The guideline loader divides documents into sections.
3. Ollama's `nomic-embed-text` generates embeddings.
4. ChromaDB stores guideline sections and embeddings.
5. The retriever fetches the top 3 relevant sections.
6. The AI engine uses retrieved guideline information to assess applications and answer questions.

A deterministic hash-based embedding fallback is available when Ollama embeddings are unavailable.

### Primary Decision Engine

The default configuration uses Ollama System One with `d1:3b`.

It evaluates:
1. Document completeness.
2. Document validity.
3. Cross-document name consistency.
4. Scheme eligibility.
5. Final recommendation.

Deterministic guardrails prevent certain failing document or eligibility checks from being overridden by AI recommendations. If the AI service is unavailable, deterministic evaluation can be used as a fallback.

Final administrative decisions remain with the officer.

---

## 🛠️ Technologies and Libraries

| Library / Tool | Purpose |
|---|---|
| Python 3.12 | Main programming language |
| Streamlit | Web application framework |
| ChromaDB | Vector database |
| NumPy | Numerical and audio processing |
| Pandas | Data processing |
| Plotly | Interactive charts |
| Altair | Data visualisation |
| pypdf | PDF text extraction |
| pypdfium2 | PDF rendering for OCR |
| RapidOCR | Optical Character Recognition |
| pytesseract | Optional Tesseract integration |
| Pillow | Image processing |
| Faster-Whisper | Local speech recognition |
| OpenAI | Cloud API integration |
| python-dotenv | Environment variable configuration |
| Requests | HTTP requests |
| Pytest | Automated testing |
| ReportLab | Synthetic PDF generation for tests |

---

## 📋 Prerequisites

Before installing the project, make sure you have:

- Python 3.12
- Git
- Ollama installed for the default local AI configuration
- Internet access to install dependencies and download models

---

## 🚀 Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/VarunPrasath181/Govt_office_AI.git
cd Govt_office_AI
```

### 2. Create a virtual environment

```powershell
py -3.12 -m venv .venv
```

### 3. Activate the virtual environment

```powershell
.venv\Scripts\Activate.ps1
```

### 4. Upgrade pip

```powershell
python -m pip install --upgrade pip
```

### 5. Install main dependencies

```powershell
pip install -r requirements.txt
```

### 6. Install OCR and testing dependencies

```powershell
pip install -r requirements-ocr.txt
```

This installs additional packages for scanned PDF and image processing, as well as testing utilities.

**Optional:** Tesseract OCR requires the separate Tesseract application to be installed on your computer.

---

## ⚙️ Environment Configuration

The project uses `.env` to configure the AI provider, model, API key, Ollama endpoint, and officer demo passcode.

### 1. Create your `.env` file

```powershell
Copy-Item .env.example .env
```

### 2. Configure your settings

Open `.env` and update the values:

```env
LLM_PROVIDER=systemone
LLM_MODEL=d1:3b
LLM_API_KEY=your-api-key-here
OLLAMA_BASE_URL=http://localhost:11434

OFFICER_PASSCODE=govt2026
```

### 3. Configuration variables

| Variable | Purpose |
|---|---|
| `LLM_PROVIDER` | Selects the AI provider |
| `LLM_MODEL` | Selects the AI model |
| `LLM_API_KEY` | API key for supported cloud providers |
| `OLLAMA_BASE_URL` | Local Ollama server address |
| `OFFICER_PASSCODE` | Officer demonstration login passcode |

The default AI provider is `systemone`, using the `d1:3b` model.

### Supported AI providers

- `systemone`
- `ollama`
- `gemini`
- `openai_compatible`
- `mock`

Cloud providers require your own API key.

**Security:** Never commit your `.env` file or real API keys to GitHub. The `.env.example` file is a configuration template and is safe to share.

---

## 🤖 Ollama Setup

### 1. Install Ollama

Download it from:

https://ollama.com/

### 2. Download the System One model

```powershell
ollama pull d1:3b
```

### 3. Download the embedding model

```powershell
ollama pull nomic-embed-text
```

### 4. Check the Ollama endpoint

The default endpoint is:

```text
http://localhost:11434
```

System One requires an Ollama runtime that supports the `/v1/systemone` endpoint.

---

## 🔐 Officer Dashboard Login

The Officer Dashboard uses an Officer ID and a passcode.

| Login field | Demo configuration |
|---|---|
| Officer ID | Enter any non-empty ID, for example `OFFICER001` |
| Passcode | `govt2026` |

**Important:**
- There is no predefined fixed officer username in the current login logic.
- The entered Officer ID is recorded with officer decisions.
- The passcode is read from `OFFICER_PASSCODE` in `.env`.
- If that environment variable is absent, the code uses `govt2026` as its fallback.
- This is demonstration authentication only, not production-grade authentication.

---

## ▶️ Running the Application

After installing dependencies and configuring Ollama:

```powershell
streamlit run app.py
```

Open the local Streamlit URL:

```text
http://localhost:8501
```

---

## 🧪 Running Tests

Run the automated tests:

```powershell
python -m pytest tests -q
```

To run the core tests without the separate voice test module:

```powershell
python -m pytest tests -q --ignore=tests/test_voice.py
```

Generate synthetic sample documents:

```powershell
python tests/make_samples.py
```

The generated documents are for testing and demonstration only. They are not valid government-issued documents.

---

## 📁 Project Structure

```text
Govt_office_AI/
│
├── app.py
├── ui.py
├── apply_page.py
├── run_app.ps1
│
├── backend/
│   ├── ai_processor.py
│   ├── audit.py
│   ├── config.py
│   ├── digilocker.py
│   ├── engine.py
│   ├── extractor.py
│   ├── languages.py
│   ├── rag.py
│   ├── rules.py
│   ├── schemes.py
│   ├── store.py
│   ├── voice.py
│   └── voice_assistant.py
│
├── views/
│   ├── citizen_portal.py
│   └── officer_dashboard.py
│
├── ui/
│   ├── components.py
│   └── theme.py
│
├── knowledge/
│   ├── scholarship_guidelines.md
│   ├── pension_guidelines.md
│   └── schemes/
│       └── [scheme guideline folders]
│
├── assets/
│   └── images/
│
├── tests/
│   ├── make_samples.py
│   ├── test_backend.py
│   ├── test_extractor.py
│   ├── test_voice.py
│   └── samples/
│
├── .env.example
├── .gitignore
├── requirements.txt
├── requirements-ocr.txt
└── README.md
```

---

## 🔄 Typical Application Workflow

1. A citizen selects a government scheme.
2. The citizen fills in the application form.
3. Supporting documents are uploaded.
4. The document extraction module reads available information.
5. The RAG retriever fetches relevant guideline sections.
6. The AI verification engine evaluates the application.
7. Deterministic guardrails check the recommendation.
8. The citizen can track the application.
9. An officer reviews the application and records the final decision.

---

## 🔐 Important Notes

- The default AI provider is local Ollama System One.
- Cloud AI providers require the user's own API key.
- OCR dependencies are installed separately.
- Tesseract is optional.
- The application includes deterministic fallback logic.
- Scheme guidelines should be checked for authenticity and current validity before being treated as official policy.
- AI-generated recommendations should be reviewed by an authorised officer before a final administrative decision.
- The officer login is intended for demonstration purposes only.

---

## 👥 Team Members

This project was developed by a team of four contributors for a hackathon under the **Automation** track.

| GitHub Username | Contributor |
|---|---|
| [@VarunPrasath181](https://github.com/VarunPrasath181) | M. Varun Prasath |
| [@RocketBuddyBro](https://github.com/RocketBuddyBro) | RocketBuddyBro |
| [@Harish-kae](https://github.com/Harish-kae) | EMINENCE |
| [@Fir3TK](https://github.com/Fir3TK) | firetk |

**Project:** Govt Office AI — AI-powered government service automation.
