"""Citation, authorship, venue, and bibliographic metadata analytics module.

Extracts verifiable citation metrics, reference counts, publication timelines,
author collaborations, and metadata completeness strictly from uploaded PDFs.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any


def _extract_reference_entries(ref_text: str) -> list[str]:
    """Parse individual bibliography entries from an extracted References section."""
    if not ref_text:
        return []

    # Try numbered references like [1] ... or 1. ...
    numbered = re.split(r"(?:^|\n)\s*(?:\[\d{1,3}\]|\d{1,3}\.)\s+", ref_text)
    entries = [re.sub(r"\s+", " ", e).strip() for e in numbered if len(e.strip()) >= 25]
    if len(entries) >= 2:
        return entries

    # Fallback: line/paragraph grouping where lines end with a year or period
    lines = [ln.strip() for ln in ref_text.splitlines() if ln.strip()]
    grouped: list[str] = []
    buf: list[str] = []
    for ln in lines:
        buf.append(ln)
        if re.search(r"(?:19|20)\d{2}[a-z]?[.)\]]?\s*$", ln) or len(" ".join(buf)) > 180:
            candidate = " ".join(buf)
            if len(candidate) >= 25:
                grouped.append(candidate)
            buf = []
    if buf and len(" ".join(buf)) >= 25:
        grouped.append(" ".join(buf))
    return grouped


def _count_intext_citations(body_text: str) -> int:
    """Count verifiable in-text citation markers like [1], [1, 2], or (Author, 2020)."""
    numeric_cites = re.findall(r"\[(?:\d+(?:\s*[-–,]\s*\d+)*)\]", body_text)
    author_year_cites = re.findall(r"\([A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?,\s*(?:19|20)\d{2}[a-z]?\)", body_text)
    return len(numeric_cites) + len(author_year_cites)


def _extract_reference_years(ref_entries: list[str]) -> list[int]:
    years: list[int] = []
    for entry in ref_entries:
        found = re.findall(r"\b(19[89]\d|20[0-2]\d)\b", entry)
        if found:
            years.append(int(found[-1]))
    return years


def analyze_citations(papers: list[dict[str, Any]]) -> dict[str, Any]:
    """Analyze publication years, authors, venues, references, and cross-citations."""
    if not papers:
        return {
            "summary_metrics": {},
            "year_distribution": [],
            "top_authors": [],
            "venue_distribution": [],
            "per_paper_citations": [],
            "cross_citations": [],
            "metadata_completeness": {},
        }

    year_counter: Counter[str] = Counter()
    author_counter: Counter[str] = Counter()
    venue_counter: Counter[str] = Counter()
    per_paper_citations: list[dict[str, Any]] = []
    all_ref_years: list[int] = []
    total_references = 0
    total_intext = 0

    completeness = {
        "has_verified_title": 0,
        "has_authors": 0,
        "has_year": 0,
        "has_journal": 0,
        "has_doi": 0,
        "has_references": 0,
    }

    paper_ref_blobs: list[tuple[str, str, str]] = []

    for paper in papers:
        authors = paper.get("authors", [])
        year = paper.get("year")
        journal = paper.get("journal", "")
        doi = paper.get("doi", "")
        sections = paper.get("sections", {})
        ref_text = sections.get("references", "")
        ref_entries = _extract_reference_entries(ref_text)
        intext_count = _count_intext_citations(paper.get("clean_text", "") or paper.get("raw_text", ""))
        ref_years = _extract_reference_years(ref_entries)

        all_ref_years.extend(ref_years)
        total_references += len(ref_entries)
        total_intext += intext_count

        if paper.get("title_verified"):
            completeness["has_verified_title"] += 1
        if authors:
            completeness["has_authors"] += 1
            for author in authors:
                author_counter[author] += 1
        if year is not None:
            completeness["has_year"] += 1
            year_counter[str(year)] += 1
        else:
            year_counter["Unknown"] += 1
        if journal:
            completeness["has_journal"] += 1
            venue_counter[journal] += 1
        else:
            venue_counter["Not specified in PDF"] += 1
        if doi:
            completeness["has_doi"] += 1
        if ref_entries:
            completeness["has_references"] += 1

        paper_ref_blobs.append((paper["paper_id"], paper["title"], ref_text.lower()))

        per_paper_citations.append({
            "paper_id": paper["paper_id"],
            "title": paper["title"],
            "authors": authors,
            "year": year,
            "journal": journal or "Not detected",
            "doi": doi or "Not detected",
            "reference_count": len(ref_entries),
            "intext_citation_markers": intext_count,
            "avg_reference_year": round(sum(ref_years) / len(ref_years), 1) if ref_years else None,
            "newest_reference_year": max(ref_years) if ref_years else None,
        })

    # Detect cross-citations among the uploaded papers (paper A citing paper B's title)
    cross_citations: list[dict[str, str]] = []
    for p_id, p_title, ref_blob in paper_ref_blobs:
        if not ref_blob:
            continue
        for target in papers:
            if target["paper_id"] == p_id:
                continue
            target_title = (target.get("title") or "").lower()
            if len(target_title) >= 18 and target_title[:32] in ref_blob:
                cross_citations.append({
                    "citing_paper": p_title,
                    "cited_paper": target["title"],
                })

    numeric_years = sorted([int(y) for y in year_counter if y.isdigit()])
    year_distribution = [{"year": str(y), "count": year_counter[str(y)]} for y in numeric_years]
    if year_counter.get("Unknown"):
        year_distribution.append({"year": "Unknown", "count": year_counter["Unknown"]})

    top_authors = [{"author": name, "papers": count} for name, count in author_counter.most_common(12)]
    venue_distribution = [{"venue": name, "count": count} for name, count in venue_counter.most_common(10)]

    year_span = (
        f"{numeric_years[0]}–{numeric_years[-1]}"
        if len(numeric_years) >= 2
        else (str(numeric_years[0]) if numeric_years else "Not detected")
    )

    return {
        "summary_metrics": {
            "total_papers": len(papers),
            "unique_authors": len(author_counter),
            "unique_venues": len([v for v in venue_counter if v != "Not specified in PDF"]),
            "total_references_extracted": total_references,
            "avg_references_per_paper": round(total_references / len(papers), 1),
            "total_intext_markers": total_intext,
            "year_span": year_span,
            "median_reference_year": int(sorted(all_ref_years)[len(all_ref_years) // 2]) if all_ref_years else None,
        },
        "year_distribution": year_distribution,
        "top_authors": top_authors,
        "venue_distribution": venue_distribution,
        "per_paper_citations": per_paper_citations,
        "cross_citations": cross_citations,
        "metadata_completeness": {
            key: {"count": val, "pct": round((val / len(papers)) * 100, 1)}
            for key, val in completeness.items()
        },
    }
