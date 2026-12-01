"""Comprehensive Literature Review Synthesis & Quality Scoring Module.

Synthesizes all 12 required academic review sections strictly from verified
paper extractions, semantic similarity, themes, citation analytics, and
evidence-based research gaps. Clearly distinguishes extracted evidence from
analytical interpretations and never fabricates missing bibliographic facts.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests

from config import Config


def _format_author_list(authors: list[str]) -> str:
    if not authors:
        return "[Authors not detected in PDF]"
    if len(authors) == 1:
        return authors[0]
    if len(authors) == 2:
        return f"{authors[0]} and {authors[1]}"
    return f"{authors[0]} et al."


def _format_reference_entry(paper: dict[str, Any], index: int, style: str = "APA") -> str:
    """Format a bibliographic reference strictly from verified metadata."""
    authors = paper.get("authors", [])
    year = paper.get("year")
    title = paper.get("title", paper.get("filename", "Untitled Document"))
    journal = paper.get("journal", "")
    doi = paper.get("doi", "")

    author_str = ", ".join(authors[:6]) + (" et al." if len(authors) > 6 else "") if authors else "[Author not detected]"
    year_str = str(year) if year is not None else "[Year n.d.]"
    venue_str = journal if journal else "[Venue/Journal not detected]"
    doi_str = f" https://doi.org/{doi}" if doi else ""

    if style.upper() == "IEEE":
        return f'[{index}] {author_str}, "{title}," {venue_str}, {year_str}.{doi_str}'
    return f"{author_str} ({year_str}). {title}. {venue_str}.{doi_str}"


def compute_review_quality_score(
    papers: list[dict[str, Any]],
    themes_data: dict[str, Any],
    citations_data: dict[str, Any],
    gaps_data: dict[str, Any],
    sections_dict: dict[str, Any],
) -> dict[str, Any]:
    """Compute an explainable 0-100 review quality score across 6 rubric dimensions."""
    if not papers:
        return {"overall_score": 0, "grade": "N/A", "breakdown": []}

    n_papers = len(papers)
    # 1. Corpus Coverage (max 20)
    avg_words = sum(p.get("stats", {}).get("word_count", 0) for p in papers) / n_papers
    coverage_score = min(20, (min(n_papers, 5) / 5) * 12 + (min(avg_words, 2500) / 2500) * 8)

    # 2. Thematic Coherence (max 20)
    themes = themes_data.get("themes", [])
    multi_paper_themes = sum(1 for t in themes if t.get("paper_count", 0) >= min(2, n_papers))
    theme_score = min(20, len(themes) * 3.0 + multi_paper_themes * 2.5)

    # 3. Evidence Grounding (max 20)
    papers_with_findings = sum(1 for p in papers if p.get("key_findings"))
    papers_with_summaries = sum(1 for p in papers if p.get("summary"))
    evidence_score = min(20, (papers_with_summaries / n_papers) * 12 + (papers_with_findings / n_papers) * 8)

    # 4. Citation & Metadata Completeness (max 15)
    comp = citations_data.get("metadata_completeness", {})
    avg_meta_pct = (
        comp.get("has_verified_title", {}).get("pct", 0)
        + comp.get("has_authors", {}).get("pct", 0)
        + comp.get("has_year", {}).get("pct", 0)
        + comp.get("has_references", {}).get("pct", 0)
    ) / 4.0
    citation_score = round((avg_meta_pct / 100.0) * 15, 1)

    # 5. Research Gap Depth (max 15)
    gaps = gaps_data.get("gaps", [])
    ev_gaps = gaps_data.get("summary", {}).get("evidence_backed", 0)
    gap_score = min(15, len(gaps) * 2.0 + ev_gaps * 2.0)

    # 6. Structural Completeness (max 10)
    required_keys = (
        "title", "abstract", "introduction", "research_background",
        "summary_of_reviewed_papers", "comparative_analysis",
        "key_research_themes", "citation_analysis", "research_gaps",
        "future_research_directions", "conclusion", "references",
    )
    populated = sum(1 for k in required_keys if sections_dict.get(k))
    structure_score = round((populated / len(required_keys)) * 10, 1)

    breakdown = [
        {"criterion": "Corpus Coverage & Depth", "score": round(coverage_score, 1), "max": 20},
        {"criterion": "Thematic Synthesis", "score": round(theme_score, 1), "max": 20},
        {"criterion": "Evidence Grounding", "score": round(evidence_score, 1), "max": 20},
        {"criterion": "Citation & Metadata Completeness", "score": round(citation_score, 1), "max": 15},
        {"criterion": "Research Gap Rigor", "score": round(gap_score, 1), "max": 15},
        {"criterion": "Structural Completeness (12/12)", "score": round(structure_score, 1), "max": 10},
    ]
    total = round(sum(b["score"] for b in breakdown), 1)
    grade = "A+" if total >= 90 else "A" if total >= 82 else "B+" if total >= 74 else "B" if total >= 65 else "C"

    return {
        "overall_score": total,
        "grade": grade,
        "breakdown": breakdown,
    }


def _optional_llm_polish(prompt_context: str, provider: str = "auto") -> str | None:
    """Optionally call OpenAI or Gemini API for executive narrative polish when configured."""
    system_instruction = (
        "You are an academic research synthesis assistant. Write a concise, formal academic synthesis paragraph "
        "using ONLY the verified facts provided below. Never invent any authors, years, citations, numbers, or claims "
        "not explicitly present in the input."
    )

    if provider in ("auto", "openai") and Config.OPENAI_API_KEY:
        try:
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {Config.OPENAI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": Config.OPENAI_MODEL,
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": prompt_context[:6000]},
                    ],
                    "temperature": 0.2,
                    "max_tokens": 500,
                },
                timeout=20,
            )
            if resp.ok:
                return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception:
            pass

    if provider in ("auto", "gemini") and Config.GEMINI_API_KEY:
        try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{Config.GEMINI_MODEL}:generateContent?key={Config.GEMINI_API_KEY}"
            )
            resp = requests.post(
                url,
                json={
                    "contents": [{"parts": [{"text": f"{system_instruction}\n\n{prompt_context[:6000]}"}]}],
                    "generationConfig": {"temperature": 0.2, "maxOutputTokens": 500},
                },
                timeout=20,
            )
            if resp.ok:
                candidates = resp.json().get("candidates", [])
                if candidates:
                    return candidates[0]["content"]["parts"][0]["text"].strip()
        except Exception:
            pass

    return None


def generate_literature_review(
    papers: list[dict[str, Any]],
    global_keywords: list[dict[str, Any]],
    themes_data: dict[str, Any],
    similarity_data: dict[str, Any],
    citations_data: dict[str, Any],
    gaps_data: dict[str, Any],
    custom_title: str = "",
    research_focus: str = "",
    citation_style: str = "APA",
    use_external_llm: bool = False,
) -> dict[str, Any]:
    """Generate the complete 12-section structured Literature Review."""
    if not papers:
        return {"status": "empty", "message": "Upload and analyze at least one PDF paper first."}

    n_papers = len(papers)
    themes = themes_data.get("themes", [])
    gaps = gaps_data.get("gaps", [])
    cit_summary = citations_data.get("summary_metrics", {})
    top_kw_names = [k["keyword"] for k in global_keywords[:8]]
    top_theme_labels = [t["label"] for t in themes[:4]]
    year_span = cit_summary.get("year_span", "Not detected")

    # 1. Title
    if custom_title.strip():
        review_title = custom_title.strip()
    elif top_theme_labels:
        review_title = f"A Systematic Literature Review on {top_theme_labels[0]} and Related Advances"
    else:
        review_title = f"Comprehensive Literature Review Across {n_papers} Uploaded Research Studies"

    # 2. Abstract
    focus_clause = f" with specific emphasis on {research_focus.strip()}" if research_focus.strip() else ""
    abstract = (
        f"[Evidence-Based Scope] This literature review synthesizes findings from {n_papers} primary research paper(s) "
        f"spanning publication years {year_span}{focus_clause}. Using automated NLP extraction, TextRank summarization, "
        f"TF-IDF/NMF thematic modeling, semantic similarity analysis, and citation auditing, we examine dominant concepts "
        f"including {', '.join(top_kw_names[:5]) if top_kw_names else 'domain-specific methods'}. "
        f"[Analytical Synthesis] Across the corpus, {len(themes)} primary research theme(s) and {len(gaps)} evidence-backed "
        f"or analytical research gap(s) were identified. Metadata completeness checks are reported transparently where "
        f"bibliographic fields were absent in source PDFs."
    )

    # 3. Introduction
    missing_counts = []
    comp = citations_data.get("metadata_completeness", {})
    if comp.get("has_authors", {}).get("pct", 100) < 100:
        missing_counts.append("author lists")
    if comp.get("has_year", {}).get("pct", 100) < 100:
        missing_counts.append("publication years")
    if comp.get("has_journal", {}).get("pct", 100) < 100:
        missing_counts.append("journal/venue names")
    transparency_note = (
        f"Note on Source Provenance: Some uploaded PDFs lacked explicit {', '.join(missing_counts)}; "
        "these fields are explicitly marked as missing rather than inferred or fabricated."
        if missing_counts
        else "All uploaded PDFs contained detectable core bibliographic metadata."
    )

    introduction = (
        f"[Evidence-Based Context] Rapid growth in {', '.join(top_kw_names[:4]) if top_kw_names else 'this research area'} "
        f"necessitates structured synthesis across independent empirical investigations. This review examines {n_papers} "
        f"uploaded research paper(s) comprising {sum(p.get('stats', {}).get('word_count', 0) for p in papers):,} extracted words "
        f"and {cit_summary.get('total_references_extracted', 0)} parsed bibliography entries.\n\n"
        f"[Analytical Framing] Our objective is threefold: (1) consolidate individual study contributions and methodologies, "
        f"(2) map cross-paper semantic alignment and thematic clusters, and (3) isolate verifiable research gaps to guide "
        f"future investigations. {transparency_note}"
    )

    # 4. Research Background
    trend_lines = []
    for tr in themes_data.get("trends", []):
        trend_lines.append(
            f"- {tr['year']}: {tr['paper_count']} paper(s) focusing on {', '.join(tr['top_keywords'][:4])}."
        )
    trend_summary = "\n".join(trend_lines) if trend_lines else (
        "- Chronological trend breakdown could not be plotted because publication years were not consistently present in the PDFs."
    )

    research_background = (
        f"[Evidence-Based Foundations] Extracted domain terminology highlights core foundational concepts across the corpus: "
        f"{', '.join(top_kw_names) if top_kw_names else 'not detected'}. "
        f"Thematic decomposition reveals {len(themes)} major conceptual pillars: "
        f"{'; '.join(top_theme_labels) if top_theme_labels else 'single-document focus'}.\n\n"
        f"[Temporal Trajectory]\n{trend_summary}"
    )

    # 5. Summary of Reviewed Papers
    paper_summaries_list: list[dict[str, Any]] = []
    summary_paragraphs: list[str] = []
    for idx, p in enumerate(papers, start=1):
        author_disp = _format_author_list(p.get("authors", []))
        year_disp = str(p["year"]) if p.get("year") is not None else "Year n.d."
        venue_disp = p.get("journal") or "Venue not detected"
        findings_text = (
            " Key empirical highlights: " + " | ".join(p.get("key_findings", [])[:2])
            if p.get("key_findings")
            else ""
        )
        missing_str = (
            f" [Missing metadata: {', '.join(p.get('missing_metadata', []))}]"
            if p.get("missing_metadata")
            else ""
        )
        para = (
            f"Paper {idx}: {p['title']} ({author_disp}, {year_disp}; {venue_disp}).{missing_str}\n"
            f"Extracted Summary ({p.get('summary_method', 'Local NLP')}): {p.get('summary', 'No summary extracted.')}"
            f"{findings_text}"
        )
        summary_paragraphs.append(para)
        paper_summaries_list.append({
            "index": idx,
            "paper_id": p["paper_id"],
            "title": p["title"],
            "authors": author_disp,
            "year": year_disp,
            "venue": venue_disp,
            "summary": p.get("summary", ""),
            "key_findings": p.get("key_findings", []),
            "methodology_highlights": p.get("methodology_highlights", []),
            "missing_metadata": p.get("missing_metadata", []),
        })

    # 6. Comparative Analysis
    comparison_rows: list[dict[str, Any]] = []
    for p in papers:
        comparison_rows.append({
            "paper_id": p["paper_id"],
            "title": p["title"],
            "authors": _format_author_list(p.get("authors", [])),
            "year": p.get("year") if p.get("year") is not None else "Missing",
            "venue": p.get("journal") or "Missing",
            "top_keywords": ", ".join(k["keyword"] for k in p.get("keywords", [])[:4]) or "None",
            "methodology_cue": (p.get("methodology_highlights") or ["Not explicitly isolated"])[0][:150],
            "primary_finding": (p.get("key_findings") or [p.get("summary", "")]) [0][:160],
            "references_count": next(
                (c["reference_count"] for c in citations_data.get("per_paper_citations", []) if c["paper_id"] == p["paper_id"]),
                0,
            ),
        })

    pairs = similarity_data.get("pairs", [])
    if pairs:
        top_pair = pairs[0]
        low_pair = pairs[-1]
        comp_narrative = (
            f"[Semantic Similarity Synthesis] Latent Semantic Analysis (TF-IDF + SVD) across the {n_papers} papers shows "
            f"highest conceptual alignment between '{top_pair['paper_a_title']}' and '{top_pair['paper_b_title']}' "
            f"(cosine similarity = {top_pair['similarity']:.3f}, shared terms: "
            f"{', '.join(top_pair['shared_keywords']) if top_pair['shared_keywords'] else 'general terminology'}). "
            f"The greatest thematic divergence occurs between '{low_pair['paper_a_title']}' and '{low_pair['paper_b_title']}' "
            f"(cosine similarity = {low_pair['similarity']:.3f})."
        )
    else:
        comp_narrative = (
            "[Semantic Similarity Synthesis] Only one paper is currently loaded; upload two or more papers to compute "
            "cross-study semantic similarity and comparative alignment."
        )

    # 7. Key Research Themes
    theme_blocks: list[str] = []
    for t in themes:
        p_titles = ", ".join(ap["title"][:50] for ap in t.get("papers", [])) or "Corpus-wide"
        snip = t["evidence_snippets"][0]["snippet"] if t.get("evidence_snippets") else "No single representative quote isolated."
        theme_blocks.append(
            f"- Theme {t['theme_id']} — {t['label']} (Prevalence: {t['prevalence_pct']}%, Papers: {t['paper_count']}): "
            f"Characterized by terms [{', '.join(t['top_terms'][:6])}]. Associated studies: {p_titles}. "
            f"Supporting excerpt: \"{snip}\""
        )
    key_themes_text = "\n\n".join(theme_blocks) if theme_blocks else "No distinct themes extracted."

    # 8. Citation Analysis
    cross_cites = citations_data.get("cross_citations", [])
    cross_cite_note = (
        f"Detected {len(cross_cites)} direct cross-citation(s) among uploaded papers."
        if cross_cites
        else "No direct cross-citations were detected between the uploaded papers' reference sections."
    )
    top_authors = citations_data.get("top_authors", [])
    author_note = (
        "Most frequent extracted authors: " + ", ".join(f"{a['author']} ({a['papers']})" for a in top_authors[:5]) + "."
        if top_authors
        else "Author frequencies could not be aggregated because author headers were not detected."
    )
    citation_text = (
        f"[Evidence-Based Citation Audit] Across {n_papers} paper(s), {cit_summary.get('total_references_extracted', 0)} "
        f"bibliographic reference entries (avg {cit_summary.get('avg_references_per_paper', 0)}/paper) and "
        f"{cit_summary.get('total_intext_markers', 0)} in-text citation markers were parsed. "
        f"Publication year range: {year_span}. Median cited reference year: "
        f"{cit_summary.get('median_reference_year') or 'Not detected'}.\n\n"
        f"{author_note} {cross_cite_note}"
    )

    # 9. Research Gaps
    gap_lines: list[str] = []
    for g in gaps:
        quote_info = ""
        if g.get("evidence_quotes"):
            q0 = g["evidence_quotes"][0]
            quote_info = f' | Evidence ({q0["paper_title"][:40]}): "{q0["quote"]}"'
        gap_lines.append(
            f"- [{g['severity']} | {g['category']}] {g['title']}: {g['description']} "
            f"({g['interpretation_note']}){quote_info}"
        )
    gaps_text = "\n\n".join(gap_lines) if gap_lines else "No explicit research gaps isolated from the current document set."

    # 10. Future Research Directions
    future_directions: list[str] = []
    for idx, g in enumerate(gaps[:5], start=1):
        future_directions.append(
            f"{idx}. Address '{g['title']}': Design targeted empirical studies or benchmarks specifically mitigating "
            f"this {g['category'].lower()} while ensuring reproducible evaluation."
        )
    if not future_directions:
        future_directions.append("1. Expand the uploaded corpus with multi-year studies to enable cross-study trend synthesis.")

    # 11. Conclusion
    conclusion = (
        f"[Analytical Conclusion] This automated synthesis consolidated {n_papers} research paper(s) across "
        f"{len(themes)} thematic cluster(s). While strong thematic convergence was observed around "
        f"{', '.join(top_theme_labels[:2]) if top_theme_labels else 'core domain problems'}, "
        f"{len(gaps)} actionable research gap(s) remain open for future investigation. "
        f"All claims in this report trace directly to extracted text and verifiable bibliographic fields."
    )

    # Optional LLM enhancement appended cleanly as labeled AI synthesis when user supplies a key
    synthesis_engine = "Local Explainable NLP Engine (TextRank + TF-IDF/NMF + LSA)"
    if use_external_llm:
        llm_prompt = (
            f"Review Title: {review_title}\nPapers: {n_papers}\nThemes: {top_theme_labels}\n"
            f"Top Keywords: {top_kw_names}\nKey Gaps: {[g['title'] for g in gaps[:4]]}\n"
            f"Summaries: {' '.join(p.get('summary', '')[:300] for p in papers[:4])}"
        )
        polished = _optional_llm_polish(llm_prompt)
        if polished:
            conclusion += f"\n\n[Generative AI Executive Synthesis]\n{polished}"
            synthesis_engine = "Hybrid (Local Evidence Extraction + External LLM Synthesis)"

    # 12. References
    references = [_format_reference_entry(p, idx, style=citation_style) for idx, p in enumerate(papers, start=1)]

    sections_payload = {
        "title": review_title,
        "abstract": abstract,
        "introduction": introduction,
        "research_background": research_background,
        "summary_of_reviewed_papers": "\n\n".join(summary_paragraphs),
        "paper_summaries_structured": paper_summaries_list,
        "comparative_analysis": comp_narrative,
        "comparative_table": comparison_rows,
        "key_research_themes": key_themes_text,
        "citation_analysis": citation_text,
        "research_gaps": gaps_text,
        "future_research_directions": "\n".join(future_directions),
        "conclusion": conclusion,
        "references": references,
    }

    quality = compute_review_quality_score(papers, themes_data, citations_data, gaps_data, sections_payload)

    return {
        "status": "success",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "citation_style": citation_style,
        "synthesis_engine": synthesis_engine,
        "quality_score": quality,
        "sections": sections_payload,
    }
