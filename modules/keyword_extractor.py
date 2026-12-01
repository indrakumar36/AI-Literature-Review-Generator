"""Keyword and keyphrase extraction module.

Combines TF-IDF corpus weighting with n-gram normalization and author-declared
keywords to extract crisp, non-redundant keywords for each paper and globally.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer

from modules.text_preprocessing import ACADEMIC_BOILERPLATE_STOPWORDS, BUILTIN_STOPWORDS


COMBINED_STOPWORDS = sorted(
    {w for w in (BUILTIN_STOPWORDS | ACADEMIC_BOILERPLATE_STOPWORDS) if "'" not in w}
    | {"aren", "couldn", "didn", "doesn", "don", "hadn", "hasn", "haven", "isn", "mustn", "shan", "shouldn", "wasn", "weren", "won", "wouldn"}
)


def _clean_phrase(phrase: str) -> str:
    return re.sub(r"\s+", " ", phrase.strip().lower())


def _deduplicate_phrases(scored_phrases: list[tuple[str, float]], top_k: int) -> list[dict[str, Any]]:
    """Keep diverse, non-redundant phrases (avoid near-duplicate substrings)."""
    selected: list[dict[str, Any]] = []
    for phrase, score in scored_phrases:
        cleaned = _clean_phrase(phrase)
        if len(cleaned) < 3 or any(char.isdigit() for char in cleaned):
            continue
        # Skip if already covered as a strong substring of a higher-ranked phrase
        redundant = False
        for existing in selected:
            ex = existing["keyword"].lower()
            if cleaned == ex or (len(cleaned.split()) == 1 and cleaned in ex.split()):
                redundant = True
                break
        if not redundant:
            selected.append({"keyword": cleaned, "score": round(float(score), 4)})
        if len(selected) >= top_k:
            break
    return selected


def extract_keywords_for_corpus(
    papers_texts: list[str],
    declared_keywords_list: list[list[str]] | None = None,
    top_k: int = 12,
) -> dict[str, Any]:
    """Compute per-paper TF-IDF keywords and global corpus keyword rankings."""
    if not papers_texts:
        return {"per_paper": [], "global_keywords": []}

    declared_keywords_list = declared_keywords_list or [[] for _ in papers_texts]
    # Use min_df=1 so single-paper or small multi-paper corpora work smoothly
    vectorizer = TfidfVectorizer(
        stop_words=COMBINED_STOPWORDS,
        ngram_range=(1, 3),
        max_features=3000,
        token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z\-]{2,}\b",
        sublinear_tf=True,
    )

    try:
        tfidf_matrix = vectorizer.fit_transform(papers_texts)
        feature_names = vectorizer.get_feature_names_out()
    except ValueError:
        return {"per_paper": [[] for _ in papers_texts], "global_keywords": []}

    per_paper_keywords: list[list[dict[str, Any]]] = []
    global_counter: Counter[str] = Counter()

    for idx, row in enumerate(tfidf_matrix):
        scores = row.toarray().ravel()
        top_indices = scores.argsort()[::-1][: top_k * 4]
        candidates: list[tuple[str, float]] = []

        # Boost author-declared keywords when actually extracted from PDF
        declared = {_clean_phrase(k) for k in declared_keywords_list[idx] if k}
        for dk in declared:
            if len(dk) >= 3:
                candidates.append((dk, 1.0))

        for feat_idx in top_indices:
            score = float(scores[feat_idx])
            if score <= 0:
                continue
            term = str(feature_names[feat_idx])
            if term in declared:
                score *= 1.35
            candidates.append((term, score))

        candidates.sort(key=lambda item: item[1], reverse=True)
        deduped = _deduplicate_phrases(candidates, top_k=top_k)
        per_paper_keywords.append(deduped)

        for item in deduped:
            global_counter[item["keyword"]] += item["score"]

    global_keywords = [
        {"keyword": kw, "score": round(score, 4)}
        for kw, score in global_counter.most_common(20)
    ]

    return {
        "per_paper": per_paper_keywords,
        "global_keywords": global_keywords,
    }
