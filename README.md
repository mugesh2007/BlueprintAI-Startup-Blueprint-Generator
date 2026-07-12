# 🚀 Startup Blueprint AI

> An AI-powered startup blueprint generator built with **IBM watsonx.ai (Granite)**, **LangChain RAG**, and **Flask** — designed for Indian entrepreneurs.

---

## Overview

Startup Blueprint AI takes a raw startup idea and instantly produces a comprehensive, data-driven business blueprint — complete with market analysis, financial projections, legal registration guidance, and a full 30-day launch roadmap. It is powered by IBM's Granite large language model via watsonx.ai and augmented by a local FAISS vector store that can be enriched with your own documents.

---

## Features

| Feature | Description |
|---|---|
| **Blueprint Generation** | 31-section business blueprint (Executive Summary → Exit Strategy) |
| **30-Day Roadmap** | Structured day-by-day launch plan with tasks, deliverables, and free resources |
| **RAG Pipeline** | Upload PDFs/TXT files to ground the AI in your own research |
| **AI Chat** | Context-aware chat assistant tied to each project |
| **PDF Export** | Download any blueprint as a formatted A4 PDF |
| **Dashboard** | View, manage, and revisit all generated projects |
| **India-Focused** | Government schemes (Startup India, MUDRA, PMEGP, SIDBI), legal structures, GST, DPIIT recognition |
| **Readiness Score** | Automated 0–100 score based on blueprint completeness |

---

## Tech Stack

| Layer | Technology |
|---|---|
| **LLM** | IBM watsonx.ai — `ibm/granite-13b-instruct-v2` |
| **LLM Client** | `ibm-watsonx-ai` SDK + `langchain-ibm` |
| **RAG** | LangChain + FAISS (`faiss-cpu`) |
| **Embeddings** | `sentence-transformers/all-MiniLM-L6-v2` (HuggingFace) |
| **Web Framework** | Flask 3.0 + Flask-SQLAlchemy + Flask-CORS |
| **Database** | SQLite (via SQLAlchemy) |
| **PDF Generation** | ReportLab |
| **Frontend** | Jinja2 templates (HTML/CSS/JS) |

---

## Project Structure

```
startup_blueprint/
├── app.py                 # Flask application — routes, models, PDF builder
├── agent_config.py        # All AI agent settings (model, sections, roadmap, RAG)
├── rag_pipeline.py        # LangChain + FAISS RAG pipeline
├── requirements.txt       # Python dependencies
├── .env.example           # Environment variable template
│
├── templates/             # Jinja2 HTML templates
│   ├── base.html
│   ├── index.html         # Landing / idea input page
│   ├── dashboard.html     # Project list
│   ├── blueprint.html     # Full blueprint view
│   ├── roadmap.html       # 30-day roadmap view
│   ├── chat.html          # AI chat interface
│   ├── upload.html        # Document upload page
│   └── setup_guide.html   # watsonx.ai setup walkthrough
│
├── static/                # CSS, JS, images, uploaded files
├── rag_docs/              # Drop PDF/TXT files here for auto-ingestion at startup
├── faiss_index/           # Persisted FAISS vector index (auto-created)
└── exports/               # Generated PDF blueprints
```

---

## Prerequisites

- Python **3.10 – 3.13**
- An **IBM Cloud** account with watsonx.ai access
- A **watsonx.ai project** (create one at [dataplatform.cloud.ibm.com](https://dataplatform.cloud.ibm.com))
- An **IBM Cloud API Key**

---

## Quick Start

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd "STARTUP BULEPRINT/startup_blueprint"
```

### 2. Create and activate a virtual environment

```bash
python -m venv startup_blue
# Windows
startup_blue\Scripts\activate
# macOS / Linux
source startup_blue/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
copy .env.example .env        # Windows
# or
cp .env.example .env           # macOS / Linux
```

Edit `.env` and fill in your credentials:

```env
IBM_API_KEY=<your-ibm-cloud-api-key>
WATSONX_PROJECT_ID=<your-watsonx-project-id>
WATSONX_URL=https://us-south.ml.cloud.ibm.com

FLASK_SECRET_KEY=change-me-in-production
FLASK_ENV=development

DATABASE_URI=sqlite:///startup_blueprint.db
MAX_UPLOAD_MB=50
```

> **Getting your Project ID:** Log in to [dataplatform.cloud.ibm.com](https://dataplatform.cloud.ibm.com) → open your project → **Manage** tab → copy the UUID shown under *General*.

### 5. Run the application

```bash
python app.py
```

Open [http://localhost:5000](http://localhost:5000) in your browser.

---

## Configuration

All AI behaviour is controlled in a single file — [`agent_config.py`](startup_blueprint/agent_config.py). No other file needs to be changed for tuning.

| Key | What it controls |
|---|---|
| `watsonx.model_id` | Granite model variant (`granite-13b-instruct-v2` by default) |
| `watsonx.parameters` | Decoding method, token limits, repetition penalty |
| `blueprint_sections` | The 31 sections generated in every blueprint (order matters) |
| `roadmap.duration_days` | Length of the launch roadmap (default: 30 days) |
| `rag.embedding_model` | HuggingFace embedding model for the vector store |
| `rag.chunk_size` / `chunk_overlap` | RAG document chunking settings |
| `rag.top_k_documents` | Number of retrieved chunks passed to the LLM |
| `country_preference` | Localisation focus (default: India) |

### Alternative Granite models

Edit `agent_config.py`:

```python
"watsonx": {
    "model_id": "ibm/granite-3-8b-instruct",   # faster / smaller
    # "ibm/granite-20b-multilingual"            # multilingual
}
```

---

## Adding Your Own Documents (RAG)

The RAG pipeline accepts **PDF** and **TXT** files.

**Option A — Drop files before startup:**  
Place files in `rag_docs/`. They will be auto-ingested when the app starts.

**Option B — Upload via the UI:**  
Go to [http://localhost:5000/upload](http://localhost:5000/upload) and upload files through the web interface.

The FAISS index is persisted to `faiss_index/` and reloaded on subsequent starts.

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Landing page |
| `GET` | `/dashboard` | All saved projects |
| `GET` | `/project/<id>` | View a blueprint |
| `GET` | `/roadmap/<id>` | View the 30-day roadmap |
| `GET` | `/upload` | Document upload page |
| `GET` | `/chat` | AI chat page |
| `POST` | `/api/generate-blueprint` | Generate blueprint + roadmap JSON |
| `POST` | `/api/chat` | Send a chat message |
| `POST` | `/api/upload-document` | Ingest a PDF or TXT file |
| `GET` | `/api/projects` | List all projects (JSON) |
| `GET` | `/api/projects/<id>` | Get a single project (JSON) |
| `DELETE` | `/api/projects/<id>` | Delete a project |
| `GET` | `/api/export-pdf/<id>` | Download blueprint as PDF |
| `GET` | `/api/watsonx-status` | Check watsonx credentials |

---

## Production Deployment

```bash
gunicorn -w 2 -b 0.0.0.0:8000 "app:app"
```

Set `FLASK_ENV=production` in `.env` before deploying. For persistent storage replace the SQLite `DATABASE_URI` with a PostgreSQL connection string.

---

## Disclaimer

This application generates AI-assisted content for **informational purposes only**. It does not constitute legal, financial, or investment advice. Consult qualified professionals before making any business decisions.

---

## License

MIT License — see `LICENSE` for details.

---

<p align="center">Built with IBM watsonx.ai · Granite · LangChain · Flask</p>
