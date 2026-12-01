# Testing Documentation — AI Literature Review Generator (`AI-PR-010`)

## 1. Test Strategy

Testing covers both **automated unit/integration verification** (`tests/test_pipeline.py`) and **manual UI verification** across all 9 dashboard pages.

### Automated Test Cases (`tests/test_pipeline.py`)
1. **PDF Validation & Edge Cases (`test_empty_and_corrupted_pdf_handling`)**
   - Verifies 0-byte empty PDFs are rejected gracefully with clear error messages.
   - Verifies malformed/corrupted PDF streams do not crash the pipeline.
   - Verifies non-`.pdf` files uploaded via `/api/upload` are rejected cleanly without aborting valid PDFs in the same batch.
2. **All 9 Dashboard Routes (`test_all_nine_pages_render`)**
   - Confirms HTTP 200 responses for `/`, `/upload`, `/papers`, `/themes`, `/citations`, `/gaps`, `/review`, `/reports`, and `/about`.
3. **End-to-End Multi-Paper NLP Pipeline & Export (`test_full_upload_pipeline_and_exports`)**
   - Generates 3 structured multi-section academic PDFs covering Clinical NLP, Vision Transformers, and Multimodal EHR Fusion (including cross-citations, DOIs, authors, years, limitations, and references).
   - Verifies text extraction, TextRank summarization, TF-IDF keyword extraction, NMF themes, LSA semantic similarity, citation counts, cross-citation detection, and evidence-backed research gaps.
   - Verifies all 12 required Literature Review sections and rubric quality scoring.
   - Verifies `/api/export` and `/api/download/<file>` produce readable PDF (verified with PyMuPDF) and Word `.docx` (verified with `python-docx`) files.
   - Verifies `DELETE /api/papers/<id>` cleanly removes a paper and recomputes corpus analytics.

## 2. Running the Tests

```powershell
python -m unittest discover -s tests -v
```
