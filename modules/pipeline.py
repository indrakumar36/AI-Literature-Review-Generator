"""End-to-end NLP Literature Review Pipeline Orchestrator & JSON State Manager."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import Config
from modules.citation_analyzer import analyze_citations
from modules.keyword_extractor import extract_keywords_for_corpus
from modules.literature_generator import generate_literature_review
from modules.pdf_extractor import extract_paper_from_pdf
from modules.report_exporter import generate_export_bundle
from modules.research_gap import identify_research_gaps
from modules.summarizer import summarize_paper
from modules.text_preprocessing import preprocess_paper
from modules.theme_analyzer import compute_semantic_similarity, extract_themes


_STATE_LOCK = threading.Lock()
_PROGRESS: dict[str, Any] = {
    "running": False,
    "step": 0,
    "total_steps": 10,
    "message": "Idle",
    "updated_at": None,
}


def _set_progress(running: bool, step: int, message: str) -> None:
    _PROGRESS["running"] = running
    _PROGRESS["step"] = step
    _PROGRESS["message"] = message
    _PROGRESS["updated_at"] = datetime.now(timezone.utc).isoformat()


def get_progress() -> dict[str, Any]:
    return dict(_PROGRESS)


def _default_state() -> dict[str, Any]:
    return {
        "updated_at": None,
        "papers": [],
        "global_keywords": [],
        "themes_data": {"themes": [], "paper_theme_matrix": [], "trends": []},
        "similarity_data": {"labels": [], "paper_ids": [], "matrix": [], "pairs": []},
        "citations_data": {
            "summary_metrics": {},
            "year_distribution": [],
            "top_authors": [],
            "venue_distribution": [],
            "per_paper_citations": [],
            "cross_citations": [],
            "metadata_completeness": {},
        },
        "gaps_data": {"gaps": [], "summary": {"total_gaps": 0, "high_severity": 0, "evidence_backed": 0}},
        "review": {"status": "empty", "message": "Upload research PDFs to generate a literature review."},
        "exports": [],
        "failed_uploads": [],
    }


def load_state() -> dict[str, Any]:
    Config.ensure_directories()
    with _STATE_LOCK:
        if not Config.STATE_FILE.exists():
            return _default_state()
        try:
            data = json.loads(Config.STATE_FILE.read_text(encoding="utf-8"))
            base = _default_state()
            base.update(data)
            return base
        except Exception:
            return _default_state()


def save_state(state: dict[str, Any]) -> None:
    Config.ensure_directories()
    with _STATE_LOCK:
        state["updated_at"] = datetime.now(timezone.utc).isoformat()
        Config.STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _recompute_corpus_analytics(
    papers: list[dict[str, Any]],
    custom_title: str = "",
    research_focus: str = "",
    citation_style: str = "APA",
    use_external_llm: bool = False,
) -> dict[str, Any]:
    """Run Steps 5-9 across the current paper list."""
    if not papers:
        empty = _default_state()
        return empty

    _set_progress(True, 5, "Extracting TF-IDF keywords across corpus...")
    kw_result = extract_keywords_for_corpus(
        [p.get("clean_text", "") for p in papers],
        [p.get("declared_keywords", []) for p in papers],
        top_k=Config.DEFAULT_TOP_KEYWORDS,
    )
    for idx, paper in enumerate(papers):
        paper["keywords"] = kw_result["per_paper"][idx] if idx < len(kw_result["per_paper"]) else []

    _set_progress(True, 6, "Analyzing authors, journals, years & citations...")
    citations_data = analyze_citations(papers)

    _set_progress(True, 7, "Computing semantic similarity & identifying common themes...")
    similarity_data = compute_semantic_similarity(papers)
    themes_data = extract_themes(papers)

    _set_progress(True, 8, "Identifying evidence-based research gaps...")
    gaps_data = identify_research_gaps(papers, themes_data, citations_data)

    _set_progress(True, 9, "Synthesizing comprehensive 12-section literature review...")
    review = generate_literature_review(
        papers=papers,
        global_keywords=kw_result["global_keywords"],
        themes_data=themes_data,
        similarity_data=similarity_data,
        citations_data=citations_data,
        gaps_data=gaps_data,
        custom_title=custom_title,
        research_focus=research_focus,
        citation_style=citation_style,
        use_external_llm=use_external_llm,
    )

    return {
        "papers": papers,
        "global_keywords": kw_result["global_keywords"],
        "themes_data": themes_data,
        "similarity_data": similarity_data,
        "citations_data": citations_data,
        "gaps_data": gaps_data,
        "review": review,
    }


def process_uploaded_pdfs(
    file_paths: list[tuple[Path, str]],
    custom_title: str = "",
    research_focus: str = "",
    citation_style: str = "APA",
    use_external_llm: bool = False,
) -> dict[str, Any]:
    """Execute the full 10-step AI literature processing pipeline on uploaded PDFs."""
    state = load_state()
    existing_by_id = {p["paper_id"]: p for p in state.get("papers", [])}
    failed_uploads: list[dict[str, str]] = []
    newly_added: list[dict[str, str]] = []

    _set_progress(True, 1, f"Validating {len(file_paths)} uploaded PDF file(s)...")

    for idx, (path, orig_name) in enumerate(file_paths, start=1):
        _set_progress(True, 2, f"Extracting text & metadata ({idx}/{len(file_paths)}): {orig_name}")
        extracted = extract_paper_from_pdf(path, original_filename=orig_name)
        if extracted.get("status") != "success":
            failed_uploads.append({
                "filename": orig_name,
                "error": extracted.get("error", "Unknown PDF extraction error"),
            })
            continue

        _set_progress(True, 3, f"Cleaning & preprocessing text ({idx}/{len(file_paths)}): {orig_name}")
        prep = preprocess_paper(extracted)

        _set_progress(True, 4, f"Generating extractive summary ({idx}/{len(file_paths)}): {orig_name}")
        paper_record: dict[str, Any] = {
            "paper_id": extracted["paper_id"],
            "filename": extracted["filename"],
            "saved_path": str(path),
            "file_size_bytes": extracted["file_size_bytes"],
            "page_count": extracted["page_count"],
            "title": extracted["title"],
            "short_title": extracted["title"][:48],
            "title_verified": extracted["title_verified"],
            "authors": extracted["authors"],
            "year": extracted["year"],
            "journal": extracted["journal"],
            "doi": extracted["doi"],
            "abstract": extracted["abstract"],
            "declared_keywords": extracted["declared_keywords"],
            "sections": {
                k: v[:12000] for k, v in extracted.get("sections", {}).items()
            },
            "missing_metadata": extracted["missing_metadata"],
            "clean_text": prep["clean_text"][:45000],
            "sentences": prep["sentences"][:240],
            "stats": prep["stats"],
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
        }

        summary_info = summarize_paper(paper_record, prep)
        paper_record["summary"] = summary_info["summary"]
        paper_record["extractive_summary"] = summary_info["extractive_summary"]
        paper_record["key_findings"] = summary_info["key_findings"]
        paper_record["methodology_highlights"] = summary_info["methodology_highlights"]
        paper_record["summary_method"] = summary_info["method_used"]

        existing_by_id[paper_record["paper_id"]] = paper_record
        newly_added.append({"paper_id": paper_record["paper_id"], "title": paper_record["title"]})

    papers = list(existing_by_id.values())
    if papers and newly_added:
        analytics = _recompute_corpus_analytics(
            papers,
            custom_title=custom_title,
            research_focus=research_focus,
            citation_style=citation_style,
            use_external_llm=use_external_llm,
        )
        state.update(analytics)
    elif not papers:
        state = _default_state()

    state["failed_uploads"] = failed_uploads
    save_state(state)
    _set_progress(False, 10, "Pipeline completed successfully." if newly_added else "Completed with errors.")

    return {
        "added_count": len(newly_added),
        "added": newly_added,
        "failed": failed_uploads,
        "state": get_public_state(state),
    }


def remove_paper_from_workspace(paper_id: str) -> dict[str, Any]:
    """Delete a paper from the workspace and recompute corpus analytics."""
    state = load_state()
    papers = [p for p in state.get("papers", []) if p.get("paper_id") != paper_id]
    if len(papers) == len(state.get("papers", [])):
        return {"deleted": False, "message": "Paper ID not found."}

    if papers:
        analytics = _recompute_corpus_analytics(papers)
        state.update(analytics)
    else:
        exports = state.get("exports", [])
        state = _default_state()
        state["exports"] = exports

    save_state(state)
    return {"deleted": True, "state": get_public_state(state)}


def regenerate_review_only(
    custom_title: str = "",
    research_focus: str = "",
    citation_style: str = "APA",
    use_external_llm: bool = False,
) -> dict[str, Any]:
    """Regenerate the 12-section review using existing analyzed papers."""
    state = load_state()
    papers = state.get("papers", [])
    if not papers:
        return {"status": "empty", "message": "No analyzed papers found in workspace."}

    review = generate_literature_review(
        papers=papers,
        global_keywords=state.get("global_keywords", []),
        themes_data=state.get("themes_data", {}),
        similarity_data=state.get("similarity_data", {}),
        citations_data=state.get("citations_data", {}),
        gaps_data=state.get("gaps_data", {}),
        custom_title=custom_title,
        research_focus=research_focus,
        citation_style=citation_style,
        use_external_llm=use_external_llm,
    )
    state["review"] = review
    save_state(state)
    return {"status": "success", "review": review}


def export_current_review() -> dict[str, Any]:
    """Create downloadable PDF, DOCX, Markdown, and JSON reports for current review."""
    state = load_state()
    review = state.get("review", {})
    if review.get("status") != "success":
        return {"status": "error", "message": "Generate a literature review before exporting."}

    bundle = generate_export_bundle(review, Config.OUTPUT_FOLDER)
    exports = state.get("exports", [])
    exports.insert(0, bundle)
    state["exports"] = exports[:25]
    save_state(state)
    return {"status": "success", "bundle": bundle}


def clear_workspace_state() -> dict[str, Any]:
    """Reset workspace state and remove uploaded/generated files cleanly."""
    Config.ensure_directories()
    for folder in (Config.UPLOAD_FOLDER, Config.OUTPUT_FOLDER):
        for item in folder.iterdir():
            if item.is_file():
                try:
                    item.unlink()
                except OSError:
                    pass
    empty = _default_state()
    save_state(empty)
    _set_progress(False, 0, "Workspace cleared.")
    return get_public_state(empty)


def get_public_state(state: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return UI-friendly state without bulky raw text arrays."""
    raw = state if state is not None else load_state()
    public_papers = []
    for p in raw.get("papers", []):
        public_papers.append({
            "paper_id": p["paper_id"],
            "filename": p["filename"],
            "file_size_kb": round(p.get("file_size_bytes", 0) / 1024, 1),
            "page_count": p.get("page_count", 0),
            "title": p.get("title", ""),
            "title_verified": p.get("title_verified", False),
            "authors": p.get("authors", []),
            "year": p.get("year"),
            "journal": p.get("journal", ""),
            "doi": p.get("doi", ""),
            "abstract": p.get("abstract", ""),
            "keywords": p.get("keywords", []),
            "missing_metadata": p.get("missing_metadata", []),
            "stats": p.get("stats", {}),
            "summary": p.get("summary", ""),
            "key_findings": p.get("key_findings", []),
            "methodology_highlights": p.get("methodology_highlights", []),
            "summary_method": p.get("summary_method", ""),
            "uploaded_at": p.get("uploaded_at", ""),
        })

    return {
        "updated_at": raw.get("updated_at"),
        "papers": public_papers,
        "global_keywords": raw.get("global_keywords", []),
        "themes_data": raw.get("themes_data", {}),
        "similarity_data": raw.get("similarity_data", {}),
        "citations_data": raw.get("citations_data", {}),
        "gaps_data": raw.get("gaps_data", {}),
        "review": raw.get("review", {}),
        "exports": raw.get("exports", []),
        "failed_uploads": raw.get("failed_uploads", []),
    }
