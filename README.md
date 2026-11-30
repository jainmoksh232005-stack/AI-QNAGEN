# QnaGen — AI Question Paper & Answer Key Generator

**Live Showcase:** https://ai-qnagen.streamlit.app/

Generate print-ready practice question papers and answer keys from study PDFs using **Streamlit**, **PyMuPDF**, and **ReportLab**, powered by **Google Gemini / Groq / OpenAI-compatible APIs** (for instant cloud deployment) or **local Ollama (`qwen3.5:9b`)** (for 100% offline privacy).

## Features

- **Multi-PDF ingestion & smart sampling**: Extracts selectable text with PyMuPDF (`20 MB` / `600 pages` combined limit) and samples representative excerpts across all uploaded PDFs.
- **Flexible paper setup**:
  - **Standard mode**: Custom mix of MCQs, Short answer, and Long answer questions (up to 15 questions) with difficulty control (`Easy`, `Medium`, `Hard`, `Mixed`).
  - **University exam patterns**: Built-in **IPU Mid-Term (30 Marks)** table layout with Course Outcomes (`CO(s)`) and **IPU End-Term (75 Marks)** unit-wise choice layout.
- **Interactive review & single-question regeneration**: Edit questions, MCQ options, model answers, and `CO(s)`, or regenerate individual questions without losing the rest of the paper.
- **Print-ready PDF export**: Downloads separate Question Paper and Answer Key PDFs formatted cleanly with ReportLab.
- **Hybrid AI backend**: Automatically uses Cloud APIs (`GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENAI_API_KEY`) when deployed, or falls back to local Ollama (`qwen3.5:9b`), with a sidebar selector to switch or supply a key per session.

## Screenshots

| Upload & Paper Setup | Live Generation & PDF Export |
| :---: | :---: |
| ![QnaGen Upload and Setup](docs/screenshots/01_home_upload.png) | ![QnaGen Review and PDF Download](docs/screenshots/02_review_and_export.png) |

**Sample Generated Question Paper PDF (IPU Mid-Term Pattern):**

![Sample Generated IPU Mid-Term Question Paper PDF](docs/screenshots/03_sample_question_paper_pdf.png)

## Run Locally (Windows PowerShell)

1. Clone the repository:

   ```powershell
   git clone https://github.com/jainmoksh232005-stack/AI-QNAGEN.git
   cd AI-QNAGEN
   ```

2. Create a virtual environment and install dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. Choose an AI backend:
   - **Option A — Local Ollama (no API key needed):**
     ```powershell
     ollama pull qwen3.5:9b
     ```
   - **Option B — Cloud API (free tier via Google AI Studio or Groq):**
     Copy `.env.example` to `.env` and add `GEMINI_API_KEY` or `GROQ_API_KEY` (or paste a key in the app sidebar).

4. Start the app:

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app.py
   ```

## Deploy to Streamlit Community Cloud (Free Live Showcase)

1. Push your updated repository (including `services/`, `.streamlit/config.toml`, and `requirements.txt`) to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io/) and click **New app**.
3. Select repository `jainmoksh232005-stack/AI-QNAGEN`, branch `main`, and main file path `app.py`.
4. Open **Advanced settings → Secrets** and add a free API key (e.g. from Google AI Studio or GroqCloud):

   ```toml
   QNAGEN_LLM_PROVIDER = "gemini"
   GEMINI_API_KEY = "your-gemini-api-key"
   ```

   *(If you leave Secrets empty for a public BYOK demo, visitors can still paste their own Gemini/Groq key in the sidebar.)*
5. Click **Deploy** — you get a shareable public URL (`https://...streamlit.app`) for live demos, resumes, and portfolios.

## Project Structure

```text
AI-QNAGEN/
├── app.py                        # Streamlit UI, review workflow, and PDF download
├── config.py                     # Limits, environment / Streamlit secrets configuration
├── requirements.txt              # Python dependencies
├── .streamlit/config.toml        # Upload limit & theme settings
├── services/
│   ├── paper_patterns.py         # IPU Mid-Term & End-Term slot templates
│   ├── pdf_builder.py            # ReportLab Question Paper & Answer Key builders
│   ├── pdf_extractor.py          # PyMuPDF text extraction & size/page checks
│   ├── question_generator.py     # Gemini / Groq / OpenAI / Ollama client & retry loop
│   ├── text_preprocessor.py      # Cleaning, chunking & multi-PDF sampling
│   └── validator.py              # Schema, count & duplicate validation
└── tests/
    └── test_services.py          # Automated unit tests
```
