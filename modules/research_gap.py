"""Evidence-based research gap identification module.

Detects author-stated limitations, future work signals, under-covered thematic
intersections, and evaluation/dataset/temporal gaps strictly grounded in the
uploaded papers, preserving verbatim quotes and provenance.
"""

from __future__ import annotations

import re
from typing import Any


LIMITATION_PATTERNS = [
    ("Author-Identified Limitation", r"\b(?:limitation|limitations|drawback|weakness|shortcoming|constraint|bottleneck|caveat)\b"),
    ("Future Work Direction", r"\b(?:future work|future research|future direction|remain(?:s)? open|open challenge|further investigation|warrants further)\b"),
    ("Generalization & Data Gap", r"\b(?:fail(?:s)? to generalize|small sample|limited data|scarce|lack of (?:labeled|annotated|large|diverse)|domain shift|overfit|bias(?:ed)?)\b"),
    ("Scalability & Cost Gap", r"\b(?:computationally expensive|high latency|memory overhead|scalability|resource-constrained|real-time deployment)\b"),
    ("Unresolved Challenge", r"\b(?:however,?\s+(?:few|little|no|existing)|challenging to|struggle(?:s)? with|not yet explored|underexplored|rarely studied)\b"),
]

EVAL_DIMENSIONS = {
    "interpretability / explainability": ("explainab", "interpretab", "shap", "attention weight", "black-box", "transparency"),
    "computational efficiency / latency": ("latency", "inference time", "flops", "memory", "runtime", "efficiency"),
    "cross-domain / external validation": ("external validation", "cross-domain", "generaliz", "out-of-distribution", "multi-center"),
    "statistical significance / error bars": ("p-value", "confidence interval", "standard deviation", "statistical significance", "t-test"),
    "fairness / ethical & bias auditing": ("fairness", "demographic", "ethical", "privacy", "bias"),
}


def _extract_limitation_evidence(papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mine verbatim limitation and future-work sentences across all papers."""
    grouped_gaps: dict[str, dict[str, Any]] = {}

    for paper in papers:
        # Prioritize discussion, limitations, conclusion; fallback to full sentence list
        sections = paper.get("sections", {})
        priority_text = " ".join(
            sections.get(sec, "") for sec in ("limitations", "discussion", "conclusion") if sections.get(sec)
        )
        sentences = paper.get("sentences", [])
        if priority_text:
            # Keep sentences that appear in discussion/limitations/conclusion plus full-body scan
            priority_lower = priority_text.lower()
            ordered_sents = sorted(
                sentences,
                key=lambda s: 0 if s[:35].lower() in priority_lower else 1,
            )
        else:
            ordered_sents = sentences

        seen_categories_for_paper: set[str] = set()
        for sent in ordered_sents:
            words = len(sent.split())
            if words < 9 or words > 60:
                continue
            low = sent.lower()
            for category, pattern in LIMITATION_PATTERNS:
                if category in seen_categories_for_paper:
                    continue
                if re.search(pattern, low):
                    seen_categories_for_paper.add(category)
                    bucket = grouped_gaps.setdefault(
                        category,
                        {
                            "category": category,
                            "quotes": [],
                            "paper_ids": set(),
                        },
                    )
                    bucket["paper_ids"].add(paper["paper_id"])
                    bucket["quotes"].append({
                        "paper_id": paper["paper_id"],
                        "paper_title": paper["title"],
                        "quote": sent,
                    })
                    break

    results: list[dict[str, Any]] = []
    for idx, (category, data) in enumerate(grouped_gaps.items(), start=1):
        count = len(data["paper_ids"])
        severity = "High" if count >= max(2, len(papers) // 2) else "Medium"
        confidence = min(95, 58 + count * 12)
        paper_names = ", ".join(q["paper_title"][:45] for q in data["quotes"][:3])
        results.append({
            "gap_id": f"GAP-EV-{idx}",
            "title": f"{category} Highlighted Across {count} Paper(s)",
            "category": category,
            "severity": severity,
            "confidence": confidence,
            "supporting_papers": count,
            "description": (
                f"Explicit textual cues in {count} uploaded paper(s) ({paper_names}) indicate unresolved issues "
                f"related to {category.lower()}."
            ),
            "evidence_quotes": data["quotes"][:4],
            "interpretation_note": "Evidence-based finding directly extracted from author statements in the uploaded PDFs.",
        })
    return results


def _detect_thematic_and_eval_gaps(
    papers: list[dict[str, Any]],
    themes_data: dict[str, Any],
) -> list[dict[str, Any]]:
    """Identify cross-paper thematic silos and missing evaluation dimensions."""
    analytical_gaps: list[dict[str, Any]] = []
    themes = themes_data.get("themes", [])

    # 1. Under-represented or isolated themes
    if len(papers) >= 2 and themes:
        isolated = [t for t in themes if t.get("paper_count", 0) <= 1]
        for idx, t in enumerate(isolated[:2], start=1):
            analytical_gaps.append({
                "gap_id": f"GAP-TH-{idx}",
                "title": f"Narrow Coverage of '{t['label']}'",
                "category": "Thematic Coverage Gap",
                "severity": "Medium",
                "confidence": 72,
                "supporting_papers": len(papers),
                "description": (
                    f"Theme '{t['label']}' (keywords: {', '.join(t['top_terms'][:4])}) appears prominently in only "
                    f"{t['paper_count']} of {len(papers)} reviewed papers, indicating fragmented cross-study integration."
                ),
                "evidence_quotes": [
                    {
                        "paper_id": s["paper_id"],
                        "paper_title": s["paper_title"],
                        "quote": s["snippet"],
                    }
                    for s in t.get("evidence_snippets", [])[:2]
                ],
                "interpretation_note": "Analytical synthesis derived from NMF topic prevalence across the corpus.",
            })

    # 2. Evaluation & methodological dimensions missing across most papers
    if papers:
        for dim_idx, (dim_name, cues) in enumerate(EVAL_DIMENSIONS.items(), start=1):
            covered_papers = []
            for p in papers:
                txt = (p.get("clean_text", "") or "").lower()
                if any(cue in txt for cue in cues):
                    covered_papers.append(p["title"])
            coverage_ratio = len(covered_papers) / len(papers)
            if coverage_ratio <= 0.34:
                analytical_gaps.append({
                    "gap_id": f"GAP-MT-{dim_idx}",
                    "title": f"Limited Reporting on {dim_name.title()}",
                    "category": "Methodological / Evaluation Gap",
                    "severity": "High" if coverage_ratio == 0 else "Medium",
                    "confidence": 80 if coverage_ratio == 0 else 68,
                    "supporting_papers": len(papers) - len(covered_papers),
                    "description": (
                        f"Only {len(covered_papers)} of {len(papers)} paper(s) explicitly discuss {dim_name}. "
                        f"Absent systematic reporting limits reproducibility and real-world readiness."
                    ),
                    "evidence_quotes": [],
                    "interpretation_note": (
                        "Analytical observation based on corpus-wide absence of explicit evaluation terms "
                        f"({', '.join(cues[:3])})."
                    ),
                })

    return analytical_gaps[:5]


def identify_research_gaps(
    papers: list[dict[str, Any]],
    themes_data: dict[str, Any],
    citations_data: dict[str, Any],
) -> dict[str, Any]:
    """Combine evidence-mined limitations with cross-corpus thematic & methodological gaps."""
    if not papers:
        return {"gaps": [], "summary": {"total_gaps": 0, "high_severity": 0, "evidence_backed": 0}}

    ev_gaps = _extract_limitation_evidence(papers)
    an_gaps = _detect_thematic_and_eval_gaps(papers, themes_data)

    # Flag metadata/citation gaps honestly if most papers lack publication dates or references
    completeness = citations_data.get("metadata_completeness", {})
    year_pct = completeness.get("has_year", {}).get("pct", 100)
    if year_pct < 50:
        an_gaps.append({
            "gap_id": "GAP-MD-1",
            "title": "Incomplete Bibliographic & Temporal Metadata in Corpus",
            "category": "Corpus Metadata Gap",
            "severity": "Low",
            "confidence": 90,
            "supporting_papers": len(papers),
            "description": (
                f"Only {year_pct}% of uploaded PDFs contained detectable publication years, "
                "constraining longitudinal trend reconstruction."
            ),
            "evidence_quotes": [],
            "interpretation_note": "Direct observation from PDF metadata extraction completeness audit.",
        })

    all_gaps = ev_gaps + an_gaps
    severity_rank = {"High": 0, "Medium": 1, "Low": 2}
    all_gaps.sort(key=lambda g: (severity_rank.get(g["severity"], 3), -g["confidence"]))

    return {
        "gaps": all_gaps,
        "summary": {
            "total_gaps": len(all_gaps),
            "high_severity": sum(1 for g in all_gaps if g["severity"] == "High"),
            "evidence_backed": sum(1 for g in all_gaps if g["evidence_quotes"]),
            "categories": sorted({g["category"] for g in all_gaps}),
        },
    }
