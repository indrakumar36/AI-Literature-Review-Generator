# Internship Project Report — AI Literature Review Generator (`AI-PR-010`)

**Intern Role:** AI & Data Science Intern  
**Organization:** Data Alcott Systems  
**Task ID:** AI-PR-010  
**Domain:** Project & Research Assistance NLP  

---

## 1. Executive Summary
Conducting a rigorous literature review requires reading dozens of dense PDFs, extracting methodologies and findings, identifying cross-paper themes, auditing citations, and isolating open research gaps. The **AI Literature Review Generator (`AI-PR-010`)** automates this workflow through a modular Python/Flask web application powered by explainable NLP algorithms.

## 2. Problem Statement
Students and researchers spend disproportionate time manually synthesizing academic PDFs. Existing generic chatbots frequently hallucinate citations, invent publication years, or fabricate author names when summarizing multiple documents. This project solves that problem by enforcing **strict document provenance** and separating **evidence-based extractions** from **analytical NLP interpretations**.

## 3. Methodology & NLP Architecture
1. **PDF Ingestion & Structural Parsing (`pdf_extractor.py`):** Uses PyMuPDF font-span weighting and `pdfplumber` fallback to extract body text, titles, authors, publication years, venues, DOIs, abstracts, keywords, and section boundaries.
2. **Linguistic Preprocessing (`text_preprocessing.py`):** Cleans PDF ligatures, hyphenated line breaks, and boilerplate; performs academic-aware sentence tokenization and stopword filtering.
3. **Extractive & Optional Abstractive Summarization (`summarizer.py`):** Builds a sentence similarity graph (TF-IDF + Cosine Similarity) and applies NetworkX PageRank (TextRank) boosted by empirical finding and methodology cues.
4. **Keyword & Theme Modeling (`keyword_extractor.py`, `theme_analyzer.py`):** Extracts corpus-aware TF-IDF unigrams/bigrams/trigrams, decomposes themes via Non-negative Matrix Factorization (NMF), and computes pairwise paper semantic similarity via Latent Semantic Analysis (TruncatedSVD).
5. **Citation & Metadata Auditing (`citation_analyzer.py`):** Parses bibliography entries, counts in-text citation markers, detects cross-citations among uploaded papers, and audits metadata completeness.
6. **Research Gap Engine (`research_gap.py`):** Mines verbatim limitation/future-work quotes and detects cross-corpus thematic silos and under-reported evaluation dimensions.
7. **Literature Synthesizer & Exporter (`literature_generator.py`, `report_exporter.py`):** Compiles a 12-section academic review, scores it on a 6-part 100-point rubric, and exports formatted PDF, DOCX, Markdown, and JSON bundles.

## 4. Key Outcomes & Verification
- Complete 9-page AI SaaS dashboard built with Bootstrap 5 and Chart.js.
- Zero-hallucination design verified with automated tests across multi-paper corpora and corrupted/empty PDF inputs.
- Full local execution without paid API dependencies, with optional support for Hugging Face Transformers, OpenAI, and Gemini.
