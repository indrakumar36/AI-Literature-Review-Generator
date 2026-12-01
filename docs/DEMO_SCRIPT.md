# Demo Video Presentation Script — AI Literature Review Generator (`AI-PR-010`)

**Target Duration:** 4–5 Minutes

---

### [0:00 – 0:40] Introduction & Problem Statement
- **Visual:** Open the **Dashboard** (`/`) and **About Project** (`/about`) pages.
- **Narration:** "Hello everyone, I am presenting **AI-PR-010: AI Literature Review Generator**, built for the Data Alcott Systems AI & Data Science Internship. Researchers often spend days manually summarizing papers, tracking themes, and hunting for research gaps—while generic LLMs risk hallucinating citations. This application solves that with an explainable, zero-fabrication NLP pipeline."

### [0:40 – 1:40] Multi-PDF Upload & Validation
- **Visual:** Navigate to **Upload Research Papers** (`/upload`), drag and drop 3–4 academic PDFs, set Citation Style to APA, and click **Run NLP Extraction & Generate Literature Review**.
- **Narration:** "Here in the drag-and-drop uploader, each PDF is validated by file header and parsed using PyMuPDF with a pdfplumber fallback. Notice the live 10-step progress bar tracking extraction, text cleaning, TextRank summarization, TF-IDF/NMF theme modeling, citation auditing, and gap detection."

### [1:40 – 2:30] Paper Analysis & Semantic Similarity
- **Visual:** Navigate to **Paper Analysis** (`/papers`). Scroll through paper cards and the LSA Semantic Similarity Matrix.
- **Narration:** "On the Paper Analysis page, every paper displays extracted metadata, missing-field transparency badges, a TextRank summary, verbatim empirical findings, methodology cues, and TF-IDF keywords. Below, the LSA Semantic Similarity Matrix quantifies conceptual overlap across papers."

### [2:30 – 3:20] Themes, Citations & Research Gaps
- **Visual:** Visit **Theme Extraction** (`/themes`), **Citation Analytics** (`/citations`), and **Research Gap Analysis** (`/gaps`).
- **Narration:** "Theme Extraction uses NMF topic modeling and Chart.js visualizations to show shared research pillars with supporting quotes. Citation Analytics tracks publication timelines, parsed bibliography counts, cross-citations, and metadata completeness. Research Gap Analysis separates verbatim author-stated limitations from cross-corpus methodological gaps."

### [3:20 – 4:30] 12-Section Literature Review & PDF/DOCX Export
- **Visual:** Visit **Literature Review** (`/review`), show the Quality Score breakdown and the 12 sections, click **Generate & Save Export Bundle**, then open **Reports & Downloads** (`/reports`) and download the PDF and Word document.
- **Narration:** "Finally, the Literature Review Generator assembles all 12 required academic sections with a 100-point rubric Quality Score. With one click, we export a styled PDF and Microsoft Word (.docx) report ready for academic submission. Thank you!"
