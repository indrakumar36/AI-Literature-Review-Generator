# AI Literature Review Generator (`AI-PR-010`)

**Organization:** Data Alcott Systems — AI & Data Science Internship  
**Domain:** Project & Research Assistance NLP  
**Stack:** Python, Flask, PyMuPDF, pdfplumber, NLTK, Scikit-learn (TF-IDF, NMF, LSA), NetworkX, Pandas, Bootstrap 5, Chart.js, ReportLab, python-docx

---

## 1. Project Overview

The **AI Literature Review Generator** automates multi-paper academic synthesis. Users upload multiple research PDFs, and an explainable NLP pipeline extracts clean text and bibliographic metadata, summarizes individual papers, discovers shared themes, analyzes citations, identifies evidence-backed research gaps, computes a rubric-based quality score, synthesizes a 12-section structured literature review, and exports publication-ready **PDF** and **Microsoft Word (.docx)** documents.

### Zero-Fabrication & Explainable AI Design
- **Strict Provenance:** Never fabricates papers, authors, publication years, venues, or citations. Missing PDF metadata is explicitly flagged.
- **Evidence vs. Interpretation:** Separates verbatim extracted findings/quotes from analytical NLP synthesis.
- **Offline-Ready Default + Optional LLM:** Runs 100% locally via TextRank, TF-IDF, NMF, and LSA with optional Transformers / OpenAI / Gemini enhancement.

---

## 2. System Architecture Diagram

```mermaid
flowchart TD
    UI["9-Page SaaS Dashboard (Bootstrap 5 + Chart.js)"] -->|Multipart PDFs| API["Flask REST API (app.py)"]
    API --> ORCH["Pipeline Orchestrator (modules/pipeline.py)"]
    ORCH --> PDF["PDF Extractor (PyMuPDF + pdfplumber)"]
    PDF --> PREP["Text Preprocessing (NLTK / Regex Fallback)"]
    PREP --> SUM["TextRank Summarizer (NetworkX + TF-IDF)"]
    PREP --> KW["TF-IDF Keyword Extractor"]
    KW --> THM["Theme & LSA Similarity Analyzer (NMF + SVD)"]
    PDF --> CIT["Citation & Metadata Auditor"]
    THM --> GAP["Evidence-Based Research Gap Engine"]
    CIT --> GAP
    SUM --> LIT["12-Section Literature Synthesizer + Quality Scorer"]
    GAP --> LIT
    LIT --> EXP["Report Exporter (ReportLab PDF + python-docx DOCX + MD/JSON)"]
    ORCH --> STORE[("JSON State Storage (data/workspace_state.json)")]
```

---

## 3. Folder Structure

```text
AI-Literature-Review-Generator/
├── app.py
├── config.py
├── requirements.txt
├── README.md
├── .gitignore
├── modules/
│   ├── __init__.py
│   ├── pdf_extractor.py
│   ├── text_preprocessing.py
│   ├── summarizer.py
│   ├── keyword_extractor.py
│   ├── theme_analyzer.py
│   ├── citation_analyzer.py
│   ├── research_gap.py
│   ├── literature_generator.py
│   ├── report_exporter.py
│   └── pipeline.py
├── templates/
│   ├── base.html
│   ├── dashboard.html
│   ├── upload.html
│   ├── papers.html
│   ├── themes.html
│   ├── citations.html
│   ├── gaps.html
│   ├── review.html
│   ├── reports.html
│   └── about.html
├── static/
│   ├── css/style.css
│   └── js/app.js
├── tests/
│   └── test_pipeline.py
├── docs/
│   ├── TESTING.md
│   ├── INTERNSHIP_REPORT.md
│   └── DEMO_SCRIPT.md
├── uploads/
├── outputs/
└── data/
```

---

## 4. Exact Terminal Commands to Install & Run

### Option A: Windows PowerShell (Using Virtual Environment)
```powershell
cd "AI-Literature-Review-Generator"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

### Option B: Direct Run (If dependencies are already installed globally)
```powershell
cd "AI-Literature-Review-Generator"
python app.py
```

Then open your browser to: **http://127.0.0.1:5000**

### Optional: Enable Transformers or External LLM Synthesis
```powershell
$env:USE_TRANSFORMERS="true"
# Or provide optional API key:
# $env:OPENAI_API_KEY="sk-..."
# $env:GEMINI_API_KEY="..."
python app.py
```

### Run Automated Tests
```powershell
python -m unittest discover -s tests -v
```

---

## 5. GitHub Upload Instructions

```powershell
cd "AI-Literature-Review-Generator"
git init
git add .
git commit -m "feat(AI-PR-010): complete AI Literature Review Generator"
git branch -M main
git remote add origin https://github.com/<your-username>/AI-Literature-Review-Generator.git
git push -u origin main
```
