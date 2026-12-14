# AI Resume Studio

**Local AI-Powered Resume Optimization & Job Matching Platform**

AI Resume Studio is a local-first web application that lets you upload your master resume once, analyze job descriptions, evaluate ATS compatibility, optimize resumes in Conservative/Balanced/Aggressive modes without fabricating experience, review every AI modification side-by-side, customize ATS-friendly templates, and export selectable-text PDF and DOCX resumes.

## Architecture & Tech Stack

- **Frontend (`frontend/`)**: Next.js (App Router), React, TypeScript, Tailwind CSS, Lucide Icons, Recharts
- **Backend (`backend/`)**: Python, FastAPI, Pydantic, SQLAlchemy, Alembic
- **Database**: Local SQLite (`backend/data/ai_resume_studio.db`)
- **AI Providers**:
  - **Ollama** (local LLM runtime, configurable model & endpoint)
  - **OpenAI API** (optional external provider via server-side `.env`)
  - **Local Smart Engine** (deterministic offline NLP/rule-based fallback so every workflow works out of the box even without Ollama running)
- **Document Processing**: PyMuPDF (`pymupdf`) for PDF extraction & verification, `python-docx` for DOCX extraction & generation, `reportlab` for clean selectable-text PDF generation.

## Features & Navigation

1. **Dashboard**: Job & ATS metrics, weekly activity charts, recent optimization history, latest resumes, skills needing improvement, and career recommendations.
2. **My Master Resume**: Multi-profile support, PDF/DOCX upload & replacement, document preview, structured extraction, full manual editor (source of truth never overwritten by job optimizations).
3. **Optimize Resume**:
   - Paste job description & metadata -> AI requirement extraction & categorized keywords (`Must-have`, `Important`, `Nice-to-have`, `Optional`).
   - Detailed skill-by-skill matching with explanations (`Strong match`, `Partial match`, `Relevant experience found`, `Missing from resume`).
   - Three optimization modes (`Conservative`, `Balanced`, `Aggressive`) with strict factual integrity checks.
   - Side-by-side **Resume Comparison Interface** with Accept, Reject, Edit manually, Regenerate, and Restore original actions.
   - Live template preview & customization (5 templates, font, size, spacing, margins, section order, accent color).
   - Export & download valid PDF and DOCX files.
4. **Job Applications**: Full job application tracker with filtering, searching, sorting, status transitions, and resume reopening.
5. **Resume Library**: Browse, preview, download, and manage all job-specific resume versions.
6. **Market Insights**: Role & industry market intelligence (optional web search or offline mode), skill gap prioritization, portfolio project suggestions, and source URLs with dates.
7. **ATS Analyzer**: Transparent weighted ATS scoring (30% Required keywords, 20% Technical skills, 20% Experience, 15% Responsibilities, 10% Structure/readability, 5% Contact completeness) plus formatting & PDF extractability checks.
8. **Settings**: Configure AI provider (Ollama / OpenAI / Local Smart), toggle Market Research (offline vs online), and export/restore full local JSON backups.

## Local Installation Instructions

### 1. Environment Setup

```powershell
copy .env.example .env
```

### 2. Backend Setup (Python 3.11+)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
```

### 3. Frontend Setup (Node.js 20+)

```powershell
cd frontend
npm install
```

### 4. Ollama Setup (Optional Local LLM)

1. Install Ollama from https://ollama.com/download
2. Pull a model (e.g. Llama 3.1 8B or Qwen 2.5):
   ```powershell
   ollama pull llama3.1:8b
   ```
3. Ensure Ollama is running on `http://127.0.0.1:11434`.
4. Open **Settings** in AI Resume Studio and click **Test Connection** to verify and choose your model. If Ollama is offline, the app seamlessly supports **Local Smart Engine** offline mode.

## Running the Application

### Development Mode

Run the helper script from the project root:

```powershell
.\dev.ps1
```

Or start manually in two terminals:

- **Backend**: `cd backend; .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload`
- **Frontend**: `cd frontend; npm run dev`

Open [http://localhost:3000](http://localhost:3000) in your browser.

### Production Mode

```powershell
.\start.ps1
```

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
