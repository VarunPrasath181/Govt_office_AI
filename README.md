# 🏛️ Digital Governance Portal — AI-Powered Government Services

An AI-powered government services portal that helps citizens apply for government schemes, submit supporting documents, and track applications. It combines document extraction, Retrieval-Augmented Generation (RAG), AI-assisted verification, and an officer review dashboard.

## ✨ Features

### Citizen Portal
- Browse available government schemes and services.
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
- Provide a deterministic fallback when the AI service is unavailable.

### Officer Dashboard
- View and manage submitted applications.
- Review AI-generated verification results.
- Approve, reject, or request additional information.
- Track application statuses and review history.
- View application statistics and export application data.

### Voice Support
- Convert audio into text using local Faster-Whisper.
- Optionally use the OpenAI Whisper API.

---

## 🧠 AI Tools and Models Used

| Technology | Purpose |
|---|---|
| Ollama System One (`d1:3b`) | Primary AI application verification and decision engine |
| Ollama `nomic-embed-text` | Generates embeddings for guideline retrieval |
| ChromaDB | Vector database for storing and retrieving guideline sections |
| Gemini API | Alternative cloud LLM provider |
| OpenAI-compatible API | Alternative cloud LLM provider |
| Faster-Whisper (`base`) | Local speech-to-text |
| OpenAI Whisper (`whisper-1`) | Optional cloud speech-to-text |
| RapidOCR | OCR for scanned PDFs and document images |
| Tesseract OCR | Optional alternative OCR engine |

### RAG Architecture

The application uses Retrieval-Augmented Generation to answer questions and assess applications using scheme guideline documents.

1. Scheme guidelines are stored as Markdown files in `knowledge/`.
2. The guideline loader divides documents into individual sections.
3. Ollama's `nomic-embed-text` generates embeddings.
4. ChromaDB stores the guideline sections and their embeddings.
5. Relevant sections are retrieved for each query.
6. The AI engine uses the retrieved sections to assess the application or answer questions.

The retriever uses the top 3 relevant guideline sections.

If Ollama embeddings are unavailable, the application uses a deterministic hash-based embedding fallback.

### Primary Decision Engine

The default configuration uses **Ollama System One with `d1:3b`**.

It evaluates five dimensions:

1. Document completeness
2. Document validity and expiry
3. Cross-document name consistency
4. Scheme eligibility
5. Final recommendation

A deterministic rule-based guardrail prevents an AI recommendation from overriding certain failing eligibility or document checks. If the AI service is unavailable, the application can fall back to deterministic evaluation.

**Note:** AI recommendations support the application review process. The officer dashboard provides the human review and final decision workflow.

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
| pytesseract | Optional Tesseract OCR integration |
| Pillow | Image processing |
| Faster-Whisper | Local speech recognition |
| SoundFile | Audio file processing |
| python-dateutil | Date handling |
| Requests | HTTP requests |
| Pytest | Automated testing |
| ReportLab | Sample PDF generation for tests |

---

## 📋 Prerequisites

Before installing the project, make sure you have:

- Windows 10/11 or another supported operating system.
- Python 3.12.
- Git.
- Ollama installed for the default local AI configuration.
- Internet access for downloading dependencies and models.

---

## 🚀 Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/VarunPrasath181/Govt_office_AI.git
cd Govt_office_AI
```

### 2. Create a virtual environment

For Python 3.12:

```bash
py -3.12 -m venv .venv
```

### 3. Activate the virtual environment

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

If activation is blocked, use:

```powershell
.venv\Scripts\activate.bat
```

To bypass policies for one session (Testing):

```powershell
powershell -ExecutionPolicy Bypass -File .\.venv\Scripts\Activate.ps1
```

### 4. Upgrade pip

```bash
python -m pip install --upgrade pip
```

### 5. Install the main dependencies

```bash
python -m pip install -r requirements.txt
```

### 6. Install OCR dependencies

OCR dependencies are maintained separately.

```bash
python -m pip install -r requirements-ocr.txt
```

This installs additional packages for scanned PDF and image processing.

**Optional:** Tesseract OCR requires the separate Tesseract application to be installed on the computer. RapidOCR is the alternative OCR engine.

### 7. Install optional OpenAI API support

If you want to use the OpenAI-compatible chat or Whisper API provider, install:

```bash
python -m pip install openai
```

---

## 🤖 Ollama Setup

The default configuration uses Ollama.

### 1. Install Ollama

Download and install Ollama from:

https://ollama.com/

### 2. Download the AI model

```bash
ollama pull d1:3b
```

### 3. Download the embedding model

```bash
ollama pull nomic-embed-text
```

### 4. Make sure Ollama is running

The default Ollama address is:

```text
http://localhost:11434
```

The System One configuration requires an Ollama runtime that supports the `/v1/systemone` endpoint.

---

## ⚙️ AI Configuration

The application reads its configuration from environment variables.

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `systemone` | Selects the AI provider |
| `LLM_MODEL` | `d1:3b` | Selects the model |
| `LLM_API_KEY` | Empty | API key for supported cloud providers |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server address |

### Default local configuration

No cloud API key is required for the default local configuration.

### Alternative providers

Supported provider values:

- `systemone`
- `ollama`
- `gemini`
- `openai_compatible`
- `mock`

For example, to select Gemini in Windows PowerShell:

```powershell
$env:LLM_PROVIDER = "gemini"
$env:LLM_MODEL = "gemini-3.5-flash-lite"
$env:LLM_API_KEY = "your-api-key"
```

For an OpenAI-compatible provider:

```powershell
$env:LLM_PROVIDER = "openai_compatible"
$env:LLM_MODEL = "gpt-4o-mini"
$env:LLM_API_KEY = "your-api-key"
```

These are session environment variables. Set them again in a new terminal session if needed.

**Security:** Never commit real API keys or passwords to GitHub. Use your own API key when configuring a cloud provider.

---

## ▶️ Running the Application

After installing the dependencies and configuring Ollama:

```bash
streamlit run app.py
```

Streamlit will provide a local URL, usually:

```text
http://localhost:8501
```

Open the URL in your browser to use the application.

---

## 🧪 Running Tests

Run the automated test suite:

```bash
python -m pytest tests -q
```

To run the core tests without the separate voice test module:

```bash
python -m pytest tests -q --ignore=tests/test_voice.py
```

Sample documents can be generated using:

```bash
python tests/make_samples.py
```

The generated documents are synthetic test samples for development and demonstration. They are not valid government-issued documents.

---

## 📁 Project Structure

```text
Govt_office_AI/
│
├── app.py
├── apply_page.py
├── officer_dashboard.py
│
├── backend/
│   ├── ai_processor.py
│   ├── config.py
│   ├── digilocker.py
│   ├── engine.py
│   ├── extractor.py
│   ├── languages.py
│   ├── rag.py
│   ├── rules.py
│   ├── schemes.py
│   └── voice.py
│
├── views/
│   └── citizen_portal.py
│
├── ui/
│   ├── components.py
│   └── theme.py
│
├── knowledge/
│   └── Scheme guideline Markdown files
│
├── tests/
│   ├── make_samples.py
│   └── Test modules
│
├── requirements.txt
├── requirements_ocs.txt
└── README.md
```

Additional folders and modules may exist in the repository.

---

## 🔄 Typical Application Workflow

1. A citizen selects a government scheme.
2. The citizen fills in the application form.
3. Supporting documents are uploaded.
4. The document extraction module reads available information.
5. The RAG retriever fetches relevant guideline sections.
6. The AI verification engine evaluates the application.
7. Deterministic guardrails check the recommendation.
8. The citizen receives the assessment and can track the application.
9. An officer reviews the application and records the final decision.

---

## 🔐 Important Notes

- The default AI provider is local Ollama System One.
- Cloud AI providers require the user's own API key.
- OCR dependencies are installed separately.
- Tesseract is optional; RapidOCR is also supported.
- The application includes deterministic fallback logic.
- Scheme guideline documents should be checked for authenticity and current validity before being treated as official policy.
- AI-generated recommendations should be reviewed by an authorised officer before a final administrative decision.

---

## 👥 Team

Developed as a team project for a hackathon under the **Automation** track.

The project combines AI-assisted document processing, scheme guideline retrieval, application verification, and government service workflow automation.
### Environment Configuration

The project uses a `.env` file to configure the AI provider, model, Ollama endpoint, and demo officer passcode.

**1. Create your environment file**

After cloning the repository, run:

```powershell
Copy-Item .env.example .env
```

**2. Configure your settings**

Open `.env` and adjust the values if required:

```env
LLM_PROVIDER=systemone
LLM_MODEL=d1:3b
LLM_API_KEY=your-api-key-here
OLLAMA_BASE_URL=http://localhost:11434
OFFICER_PASSCODE=change-this-demo-passcode
```

**3. Supported AI providers**

- `systemone` – Local System One model through Ollama (default).
- `ollama` – Local Ollama chat models.
- `gemini` – Google Gemini API.
- `openai_compatible` – OpenAI-compatible API providers.
- `mock` – Demonstration/testing mode.

For cloud providers, add your own API key to `LLM_API_KEY`.

**4. Important security note**

- Never commit your `.env` file or real API keys.
- `.env.example` contains placeholders and is safe to share.
- `OFFICER_PASSCODE` is for local demonstration only, not production authentication.

**5. Install dependencies**

```powershell
pip install -r requirements.txt
```

