"""Comprehensive automated test suite for AI Literature Review Generator (AI-PR-010).

Generates realistic multi-paper academic PDFs and corrupted/empty edge-case files
in a temporary directory, verifies every NLP module, tests all 9 Flask pages,
and validates PDF and DOCX report generation end-to-end.
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from docx import Document
import pymupdf
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app
from config import Config
from modules.pdf_extractor import extract_paper_from_pdf


def _create_sample_academic_pdf(
    path: Path,
    title: str,
    authors: str,
    venue_year: str,
    abstract_text: str,
    body_paragraphs: list[tuple[str, str]],
    references: list[str],
) -> None:
    """Create a realistic structured academic PDF using ReportLab."""
    doc = SimpleDocTemplate(str(path), pagesize=LETTER)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("T", parent=styles["Title"], fontSize=16, leading=20)
    sub_style = ParagraphStyle("S", parent=styles["Normal"], fontSize=10, leading=13)
    h_style = ParagraphStyle("H", parent=styles["Heading2"], fontSize=12, leading=15)
    body_style = styles["Normal"]

    story = [
        Paragraph(title, title_style),
        Spacer(1, 6),
        Paragraph(authors, sub_style),
        Paragraph(venue_year, sub_style),
        Spacer(1, 10),
        Paragraph("Abstract", h_style),
        Paragraph(abstract_text, body_style),
        Spacer(1, 8),
    ]
    for heading, body in body_paragraphs:
        story.append(Paragraph(heading, h_style))
        story.append(Paragraph(body, body_style))
        story.append(Spacer(1, 6))

    story.append(Paragraph("References", h_style))
    for ref in references:
        story.append(Paragraph(ref, body_style))

    doc.build(story)


class TestAILiteratureReviewGenerator(unittest.TestCase):
    """End-to-end tests covering PDF validation, NLP pipeline, Flask routes, and exports."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp_dir.name)

        # Redirect runtime folders into isolated temp directory
        Config.UPLOAD_FOLDER = self.tmp_path / "uploads"
        Config.OUTPUT_FOLDER = self.tmp_path / "outputs"
        Config.DATA_FOLDER = self.tmp_path / "data"
        Config.STATE_FILE = Config.DATA_FOLDER / "workspace_state.json"
        Config.ensure_directories()

        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

        self.paper1 = self.tmp_path / "paper_clinical_nlp.pdf"
        self.paper2 = self.tmp_path / "paper_vision_transformers.pdf"
        self.paper3 = self.tmp_path / "paper_multimodal_ehr.pdf"

        _create_sample_academic_pdf(
            self.paper1,
            title="Transformer Models for Automated Clinical Note Summarization",
            authors="Alice Johnson, Rahul Verma",
            venue_year="IEEE Journal of Biomedical Informatics (2023) DOI: 10.1109/jbmi.2023.1001",
            abstract_text=(
                "Clinical documentation places a substantial cognitive burden on physicians. "
                "We propose a domain-adapted transformer architecture for automated clinical note summarization. "
                "Results show our fine-tuned transformer achieved 89.4% ROUGE-L accuracy and reduced clinician review time."
            ),
            body_paragraphs=[
                (
                    "1. Introduction",
                    "Electronic health records contain dense unstructured narratives [1]. "
                    "Automated text summarization enables rapid retrieval of diagnostic evidence (Johnson et al., 2023)."
                ),
                (
                    "2. Methodology",
                    "We fine-tuned a clinical transformer model on a de-identified hospital dataset of 12,000 discharge summaries. "
                    "Evaluation metrics included ROUGE-L, BERTScore, and human clinician verification [2]."
                ),
                (
                    "3. Results and Limitations",
                    "Experiments confirm a significant improvement over Seq2Seq baselines. "
                    "However, a key limitation is that our model struggles with rare abbreviations and lacks external validation across multi-center hospitals. "
                    "Future work should examine low-latency deployment and explainability."
                ),
            ],
            references=[
                "[1] A. Vaswani et al., Attention is all you need, NeurIPS, 2017.",
                "[2] J. Lee et al., BioBERT pre-trained biomedical language representation, Bioinformatics, 2020.",
            ],
        )

        _create_sample_academic_pdf(
            self.paper2,
            title="Efficient Medical Image Diagnosis with Hierarchical Vision Transformers",
            authors="Elena Rostova, Marcus Chen",
            venue_year="Proceedings of MICCAI Conference (2024) DOI: 10.1007/miccai.2024.204",
            abstract_text=(
                "Deep convolutional networks often fail to capture global spatial context in radiology scans. "
                "We propose a hierarchical vision transformer framework for chest radiograph classification. "
                "Experiments confirm 93.1% AUC while reducing inference latency on edge GPUs."
            ),
            body_paragraphs=[
                (
                    "1. Introduction",
                    "Radiology diagnostic workflows face severe specialist shortages [1]. "
                    "Vision transformers model long-range anatomical dependencies effectively."
                ),
                (
                    "2. Methodology",
                    "The proposed architecture combines shifted-window self-attention with multi-scale feature pyramids. "
                    "We trained on 45,000 labeled chest radiographs using cross-validation."
                ),
                (
                    "3. Discussion and Limitations",
                    "Our method outperformed ResNet-50 baselines on two benchmarks. "
                    "Nevertheless, small sample sizes in pediatric subgroups and domain shift across scanner vendors remain open challenges. "
                    "Future research should explore fairness auditing and interpretability."
                ),
            ],
            references=[
                "[1] A. Dosovitskiy et al., An image is worth 16x16 words, ICLR, 2021.",
                "[2] Z. Liu et al., Swin Transformer hierarchical vision transformer, ICCV, 2021.",
            ],
        )

        _create_sample_academic_pdf(
            self.paper3,
            title="Multimodal Fusion of Clinical Text and Medical Imaging for Prognosis",
            authors="Rahul Verma, Priya Nair",
            venue_year="Nature Digital Medicine (2025) DOI: 10.1038/ndm.2025.88",
            abstract_text=(
                "Integrating clinical narratives with radiology images improves patient risk stratification. "
                "We present a cross-attention multimodal transformer combining clinical notes and chest scans. "
                "Results show 91.2% F1 score on mortality prediction benchmarks."
            ),
            body_paragraphs=[
                (
                    "1. Introduction",
                    "Unimodal models ignore complementary diagnostic signals across text and imaging [1]. "
                    "Building upon Transformer Models for Automated Clinical Note Summarization, we unify multimodal encoders."
                ),
                (
                    "2. Methodology",
                    "A dual-encoder transformer framework aligns clinical token embeddings with visual patch representations. "
                    "Statistical significance was verified via paired t-tests and confidence intervals [2]."
                ),
                (
                    "3. Conclusion and Future Directions",
                    "Multimodal alignment yields consistent gains over single-modality models. "
                    "A major bottleneck is high memory overhead and scarcity of paired annotated clinical datasets."
                ),
            ],
            references=[
                "[1] A. Johnson and R. Verma, Transformer Models for Automated Clinical Note Summarization, 2023.",
                "[2] T. Baltrusaitis et al., Multimodal machine learning survey, IEEE TPAMI, 2019.",
            ],
        )

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_empty_and_corrupted_pdf_handling(self) -> None:
        empty_pdf = self.tmp_path / "empty.pdf"
        empty_pdf.write_bytes(b"")
        res_empty = extract_paper_from_pdf(empty_pdf)
        self.assertEqual(res_empty["status"], "error")

        corrupt_pdf = self.tmp_path / "corrupt.pdf"
        corrupt_pdf.write_bytes(b"%PDF-1.4\nnot-actually-a-valid-pdf-stream")
        res_corrupt = extract_paper_from_pdf(corrupt_pdf)
        self.assertEqual(res_corrupt["status"], "error")

    def test_all_nine_pages_render(self) -> None:
        routes = ["/", "/upload", "/papers", "/themes", "/citations", "/gaps", "/review", "/reports", "/about"]
        for route in routes:
            resp = self.client.get(route)
            self.assertEqual(resp.status_code, 200, f"Route {route} failed with {resp.status_code}")

    def test_full_upload_pipeline_and_exports(self) -> None:
        # Upload 3 valid PDFs + 1 invalid non-PDF file
        data = {
            "files": [
                (io.BytesIO(self.paper1.read_bytes()), self.paper1.name),
                (io.BytesIO(self.paper2.read_bytes()), self.paper2.name),
                (io.BytesIO(self.paper3.read_bytes()), self.paper3.name),
                (io.BytesIO(b"not a pdf"), "notes.txt"),
            ],
            "citation_style": "APA",
        }
        resp = self.client.post("/api/upload", data=data, content_type="multipart/form-data")
        self.assertEqual(resp.status_code, 200)
        payload = resp.get_json()

        self.assertEqual(payload["added_count"], 3)
        self.assertEqual(len(payload["failed"]), 1)

        state = payload["state"]
        self.assertEqual(len(state["papers"]), 3)
        self.assertGreaterEqual(len(state["themes_data"]["themes"]), 2)
        self.assertGreaterEqual(len(state["gaps_data"]["gaps"]), 2)
        self.assertEqual(state["citations_data"]["summary_metrics"]["total_references_extracted"], 6)
        self.assertGreaterEqual(len(state["citations_data"]["cross_citations"]), 1)

        review = state["review"]
        self.assertEqual(review["status"], "success")
        self.assertGreater(review["quality_score"]["overall_score"], 50)
        for key in (
            "title", "abstract", "introduction", "research_background",
            "summary_of_reviewed_papers", "comparative_analysis",
            "key_research_themes", "citation_analysis", "research_gaps",
            "future_research_directions", "conclusion", "references",
        ):
            self.assertTrue(review["sections"].get(key), f"Missing review section: {key}")

        # Export PDF, DOCX, MD, JSON
        exp_resp = self.client.post("/api/export")
        self.assertEqual(exp_resp.status_code, 200)
        bundle = exp_resp.get_json()["bundle"]

        pdf_file = bundle["files"]["pdf"]["filename"]
        docx_file = bundle["files"]["docx"]["filename"]

        # Verify PDF opens cleanly with PyMuPDF
        with self.client.get(f"/api/download/{pdf_file}") as dl_pdf:
            self.assertEqual(dl_pdf.status_code, 200)
            doc_pdf = pymupdf.open(stream=dl_pdf.data, filetype="pdf")
            self.assertGreaterEqual(len(doc_pdf), 1)
            doc_pdf.close()

        # Verify DOCX opens cleanly with python-docx
        with self.client.get(f"/api/download/{docx_file}") as dl_docx:
            self.assertEqual(dl_docx.status_code, 200)
            doc_word = Document(io.BytesIO(dl_docx.data))
            self.assertGreater(len(doc_word.paragraphs), 8)

        # Verify paper deletion & state recomputation
        target_id = state["papers"][0]["paper_id"]
        del_resp = self.client.delete(f"/api/papers/{target_id}")
        self.assertEqual(del_resp.status_code, 200)
        self.assertEqual(len(del_resp.get_json()["state"]["papers"]), 2)

        # Verify state, progress, review regeneration, and workspace clear APIs
        state_resp = self.client.get("/api/state")
        self.assertEqual(state_resp.status_code, 200)
        self.assertEqual(len(state_resp.get_json()["papers"]), 2)

        prog_resp = self.client.get("/api/progress")
        self.assertEqual(prog_resp.status_code, 200)
        self.assertIn("step", prog_resp.get_json())

        regen_resp = self.client.post(
            "/api/review/generate",
            json={"custom_title": "Custom Healthcare AI Review", "citation_style": "IEEE"},
        )
        self.assertEqual(regen_resp.status_code, 200)
        self.assertEqual(regen_resp.get_json()["review"]["sections"]["title"], "Custom Healthcare AI Review")
        self.assertEqual(regen_resp.get_json()["review"]["citation_style"], "IEEE")

        clear_resp = self.client.post("/api/clear")
        self.assertEqual(clear_resp.status_code, 200)
        self.assertEqual(len(clear_resp.get_json()["state"]["papers"]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
