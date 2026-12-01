"""Theme identification, semantic similarity, and research trend analysis module.

Uses TF-IDF + NMF topic decomposition and TruncatedSVD semantic similarity
to cluster papers into interpretable themes and track trends over time.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np
from sklearn.decomposition import NMF, TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from modules.keyword_extractor import COMBINED_STOPWORDS


def compute_semantic_similarity(papers: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute pairwise semantic similarity matrix across uploaded papers."""
    if not papers:
        return {"labels": [], "paper_ids": [], "matrix": [], "pairs": []}

    labels = [p.get("short_title") or p.get("title", p.get("filename", "Paper"))[:45] for p in papers]
    paper_ids = [p.get("paper_id", str(i)) for i, p in enumerate(papers)]

    if len(papers) == 1:
        return {
            "labels": labels,
            "paper_ids": paper_ids,
            "matrix": [[1.0]],
            "pairs": [],
        }

    texts = [p.get("clean_text", "") or p.get("raw_text", "") for p in papers]
    vectorizer = TfidfVectorizer(
        stop_words=COMBINED_STOPWORDS,
        ngram_range=(1, 2),
        max_features=4000,
        sublinear_tf=True,
    )
    tfidf = vectorizer.fit_transform(texts)

    # Use Latent Semantic Analysis (SVD) when vocabulary allows for richer semantic comparison
    n_components = min(len(papers), tfidf.shape[1] - 1, 50)
    if n_components >= 2:
        svd = TruncatedSVD(n_components=n_components, random_state=42)
        semantic_vecs = svd.fit_transform(tfidf)
        sim_matrix = cosine_similarity(semantic_vecs)
    else:
        sim_matrix = cosine_similarity(tfidf)

    sim_matrix = np.clip(sim_matrix, 0.0, 1.0)
    matrix_list = [[round(float(val), 3) for val in row] for row in sim_matrix]

    pairs: list[dict[str, Any]] = []
    for i in range(len(papers)):
        for j in range(i + 1, len(papers)):
            kw_i = {k["keyword"] for k in papers[i].get("keywords", [])}
            kw_j = {k["keyword"] for k in papers[j].get("keywords", [])}
            shared_kw = sorted(kw_i & kw_j)[:6]
            pairs.append({
                "paper_a_id": paper_ids[i],
                "paper_a_title": papers[i].get("title", labels[i]),
                "paper_b_id": paper_ids[j],
                "paper_b_title": papers[j].get("title", labels[j]),
                "similarity": matrix_list[i][j],
                "shared_keywords": shared_kw,
            })

    pairs.sort(key=lambda item: item["similarity"], reverse=True)
    return {
        "labels": labels,
        "paper_ids": paper_ids,
        "matrix": matrix_list,
        "pairs": pairs,
    }


def _format_theme_label(terms: list[str]) -> str:
    """Construct a clean, non-redundant human-readable theme title from top terms."""
    selected: list[str] = []
    for term in terms:
        words = term.split()
        if any(term in existing or existing in term for existing in selected):
            continue
        selected.append(term.title())
        if len(selected) >= 3:
            break
    return " & ".join(selected) if selected else "General Research Theme"


def extract_themes(papers: list[dict[str, Any]], max_themes: int = 5) -> dict[str, Any]:
    """Identify common research themes across papers using NMF topic modeling."""
    if not papers:
        return {"themes": [], "paper_theme_matrix": [], "trends": []}

    # For a single paper, segment into coherent chunks so themes still emerge authentically
    if len(papers) == 1:
        paper = papers[0]
        sentences = paper.get("sentences", [])
        chunk_size = max(4, len(sentences) // 3) if len(sentences) >= 9 else max(1, len(sentences))
        chunks = [" ".join(sentences[i : i + chunk_size]) for i in range(0, len(sentences), chunk_size)]
        chunks = [c for c in chunks if len(c.strip()) > 40] or [paper.get("clean_text", "")]
        docs_for_nmf = chunks
        single_paper_mode = True
    else:
        docs_for_nmf = [p.get("clean_text", "") or p.get("raw_text", "") for p in papers]
        single_paper_mode = False

    vectorizer = TfidfVectorizer(
        stop_words=COMBINED_STOPWORDS,
        ngram_range=(1, 2),
        max_features=2500,
        sublinear_tf=True,
        token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z\-]{2,}\b",
    )

    try:
        tfidf = vectorizer.fit_transform(docs_for_nmf)
        feature_names = vectorizer.get_feature_names_out()
    except ValueError:
        return {"themes": [], "paper_theme_matrix": [], "trends": []}

    n_docs = len(docs_for_nmf)
    n_themes = min(max_themes, max(2, n_docs), tfidf.shape[1]) if n_docs >= 2 else 1

    try:
        nmf = NMF(n_components=n_themes, random_state=42, init="nndsvda", max_iter=400)
        W = nmf.fit_transform(tfidf)
        H = nmf.components_
    except Exception:
        # Safe fallback if sparse matrix is degenerate
        nmf = NMF(n_components=n_themes, random_state=42, init="random", max_iter=300)
        W = nmf.fit_transform(tfidf)
        H = nmf.components_

    # Normalize document-theme weights per document
    row_sums = W.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1.0
    W_norm = W / row_sums

    themes: list[dict[str, Any]] = []
    for t_idx in range(n_themes):
        topic_weights = H[t_idx]
        top_term_indices = topic_weights.argsort()[::-1][:10]
        top_terms = [str(feature_names[i]) for i in top_term_indices if topic_weights[i] > 0]
        label = _format_theme_label(top_terms)

        assigned_papers: list[dict[str, Any]] = []
        if single_paper_mode:
            avg_weight = float(W_norm[:, t_idx].mean())
            if avg_weight > 0.05:
                assigned_papers.append({
                    "paper_id": papers[0]["paper_id"],
                    "title": papers[0]["title"],
                    "weight": round(avg_weight, 3),
                })
        else:
            for p_idx, p in enumerate(papers):
                weight = float(W_norm[p_idx, t_idx])
                if weight >= 0.15:
                    assigned_papers.append({
                        "paper_id": p["paper_id"],
                        "title": p["title"],
                        "weight": round(weight, 3),
                    })
            assigned_papers.sort(key=lambda item: item["weight"], reverse=True)

        # Find representative evidence sentence matching theme terms
        evidence_snippets: list[dict[str, str]] = []
        key_terms_set = set(top_terms[:5])
        source_papers = papers if not single_paper_mode else [papers[0]]
        for p in source_papers:
            if not single_paper_mode and p["paper_id"] not in {ap["paper_id"] for ap in assigned_papers}:
                continue
            best_sent = ""
            best_hits = 0
            for sent in p.get("sentences", [])[:120]:
                low = sent.lower()
                hits = sum(1 for term in key_terms_set if term in low)
                if hits > best_hits and 10 <= len(sent.split()) <= 50:
                    best_hits = hits
                    best_sent = sent
            if best_sent:
                evidence_snippets.append({
                    "paper_id": p["paper_id"],
                    "paper_title": p["title"],
                    "snippet": best_sent,
                })
            if len(evidence_snippets) >= 2:
                break

        prevalence = round(float(W_norm[:, t_idx].mean()) * 100, 1)
        themes.append({
            "theme_id": f"TH-{t_idx + 1}",
            "label": label,
            "top_terms": top_terms[:7],
            "prevalence_pct": prevalence,
            "paper_count": len(assigned_papers),
            "papers": assigned_papers,
            "evidence_snippets": evidence_snippets,
        })

    # Deduplicate/order by prevalence
    themes.sort(key=lambda t: t["prevalence_pct"], reverse=True)

    # Build paper-theme matrix for heatmap / stacked charts
    paper_theme_matrix: list[dict[str, Any]] = []
    if single_paper_mode:
        paper_theme_matrix.append({
            "paper_id": papers[0]["paper_id"],
            "title": papers[0]["title"],
            "weights": {t["label"]: round(float(W_norm[:, i].mean()), 3) for i, t in enumerate(themes)},
        })
    else:
        for p_idx, p in enumerate(papers):
            weights = {}
            for t in themes:
                orig_idx = int(t["theme_id"].split("-")[1]) - 1
                weights[t["label"]] = round(float(W_norm[p_idx, orig_idx]), 3)
            paper_theme_matrix.append({
                "paper_id": p["paper_id"],
                "title": p["title"],
                "weights": weights,
            })

    trends = _compute_research_trends(papers, themes)
    return {
        "themes": themes,
        "paper_theme_matrix": paper_theme_matrix,
        "trends": trends,
    }


def _compute_research_trends(papers: list[dict[str, Any]], themes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate paper counts, average keywords, and active themes by publication year."""
    by_year: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for paper in papers:
        year = paper.get("year")
        if isinstance(year, int):
            by_year[year].append(paper)

    if not by_year:
        return []

    theme_lookup = defaultdict(list)
    for theme in themes:
        for p_ref in theme.get("papers", []):
            theme_lookup[p_ref["paper_id"]].append(theme["label"])

    trends: list[dict[str, Any]] = []
    for year in sorted(by_year.keys()):
        year_papers = by_year[year]
        kw_counts: dict[str, float] = defaultdict(float)
        active_themes: set[str] = set()
        for p in year_papers:
            for kw in p.get("keywords", [])[:6]:
                kw_counts[kw["keyword"]] += kw["score"]
            active_themes.update(theme_lookup.get(p["paper_id"], []))
        top_year_kws = [k for k, _ in sorted(kw_counts.items(), key=lambda x: x[1], reverse=True)[:5]]
        trends.append({
            "year": year,
            "paper_count": len(year_papers),
            "top_keywords": top_year_kws,
            "active_themes": sorted(active_themes),
        })
    return trends
