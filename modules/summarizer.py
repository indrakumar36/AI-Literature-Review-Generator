"""Individual research paper summarization and finding extraction module.

Implements graph-based TextRank/LexRank extractive summarization with TF-IDF
sentence embeddings as the deterministic default, plus optional Transformers
abstractive summarization when enabled and available.
"""

from __future__ import annotations

import re
from typing import Any

import networkx as nx
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from config import Config


FINDING_CUES = (
    "results show", "we demonstrate", "demonstrates that", "outperform", "achieved",
    "achieve", "accuracy", "f1", "auc", "precision", "recall", "observed that",
    "findings indicate", "we find", "conclude that", "significant improvement",
    "validated on", "experiments confirm", "reveals that",
)

METHOD_CUES = (
    "propose", "architecture", "framework", "algorithm", "trained on", "dataset",
    "benchmark", "transformer", "neural network", "classifier", "regression",
    "clustering", "embedding", "fine-tuned", "pipeline", "cross-validation",
    "evaluation metric", "baseline", "methodology",
)

_TRANSFORMER_PIPELINE = None


def _try_transformers_summary(text: str, max_length: int = 180) -> str | None:
    """Optionally run Hugging Face Transformers summarization if explicitly enabled."""
    global _TRANSFORMER_PIPELINE
    if not Config.USE_TRANSFORMERS_SUMMARIZER:
        return None
    try:
        if _TRANSFORMER_PIPELINE is None:
            from transformers import pipeline
            _TRANSFORMER_PIPELINE = pipeline("summarization", model=Config.TRANSFORMERS_MODEL)
        snippet = text[:3200]
        if len(snippet) < 120:
            return None
        out = _TRANSFORMER_PIPELINE(snippet, max_length=max_length, min_length=60, do_sample=False)
        if out and isinstance(out, list):
            return out[0].get("summary_text", "").strip()
    except Exception:
        return None
    return None


def _score_sentences_textrank(sentences: list[str], abstract: str = "") -> list[tuple[int, float]]:
    """Rank sentences using TF-IDF Cosine Similarity + NetworkX PageRank."""
    if not sentences:
        return []
    if len(sentences) == 1:
        return [(0, 1.0)]

    capped = sentences[:180]  # Keep graph construction fast for very long papers
    try:
        vectorizer = TfidfVectorizer(stop_words="english", max_features=1500)
        tfidf_matrix = vectorizer.fit_transform(capped)
        sim_matrix = cosine_similarity(tfidf_matrix)
    except ValueError:
        return [(i, 1.0 / (i + 1)) for i in range(len(capped))]

    np.fill_diagonal(sim_matrix, 0.0)
    # Zero weak edges to focus PageRank on coherent topical centrality
    sim_matrix[sim_matrix < 0.08] = 0.0

    graph = nx.from_numpy_array(sim_matrix)
    try:
        scores = nx.pagerank(graph, max_iter=150, tol=1e-4)
    except Exception:
        scores = {i: float(sim_matrix[i].sum()) for i in range(len(capped))}

    abstract_lower = (abstract or "").lower()
    ranked: list[tuple[int, float]] = []
    total = len(capped)
    for idx, sent in enumerate(capped):
        score = float(scores.get(idx, 0.0))
        words_len = len(sent.split())
        # Penalize overly short fragments or giant run-on tables/citation blocks
        if words_len < 8 or words_len > 55:
            score *= 0.55
        # Subtle academic position prior: introduction & conclusion carry high synthesis value
        if idx < max(4, int(total * 0.12)) or idx > int(total * 0.82):
            score *= 1.15
        # Boost sentences containing empirical findings or methodological claims
        low = sent.lower()
        if any(cue in low for cue in FINDING_CUES):
            score *= 1.25
        if abstract_lower and sent[:40].lower() in abstract_lower:
            score *= 1.10
        ranked.append((idx, score))

    ranked.sort(key=lambda item: item[1], reverse=True)
    return ranked


def _extract_cue_sentences(sentences: list[str], cues: tuple[str, ...], limit: int = 3) -> list[str]:
    """Select representative evidence sentences matching domain cues."""
    matches: list[tuple[int, str]] = []
    for sent in sentences[:200]:
        words = len(sent.split())
        if words < 8 or words > 55:
            continue
        low = sent.lower()
        hits = sum(1 for cue in cues if cue in low)
        if hits > 0:
            matches.append((hits, sent))
    matches.sort(key=lambda item: item[0], reverse=True)

    selected: list[str] = []
    seen_prefixes: set[str] = set()
    for _, sent in matches:
        prefix = re.sub(r"\W+", "", sent[:35].lower())
        if prefix not in seen_prefixes:
            seen_prefixes.add(prefix)
            selected.append(sent)
        if len(selected) >= limit:
            break
    return selected


def summarize_paper(
    paper: dict[str, Any],
    preprocessed: dict[str, Any],
    num_sentences: int = Config.DEFAULT_SUMMARY_SENTENCES,
) -> dict[str, Any]:
    """Generate an evidence-grounded summary, key findings, and methodology highlights."""
    sentences: list[str] = preprocessed.get("sentences", [])
    clean_text: str = preprocessed.get("clean_text", "")
    abstract: str = paper.get("abstract", "")

    transformer_summary = _try_transformers_summary(abstract or clean_text)
    ranked = _score_sentences_textrank(sentences, abstract=abstract)
    top_indices = sorted(idx for idx, _ in ranked[:num_sentences])
    extractive_sentences = [sentences[i] for i in top_indices if i < len(sentences)]
    extractive_summary = " ".join(extractive_sentences).strip()

    if not extractive_summary and abstract:
        extractive_summary = abstract

    summary_text = transformer_summary or extractive_summary
    method_used = (
        f"Transformers ({Config.TRANSFORMERS_MODEL})"
        if transformer_summary
        else "Local TextRank (TF-IDF + PageRank)"
    )

    key_findings = _extract_cue_sentences(sentences, FINDING_CUES, limit=3)
    methodology_highlights = _extract_cue_sentences(sentences, METHOD_CUES, limit=3)

    return {
        "summary": summary_text,
        "extractive_summary": extractive_summary,
        "key_findings": key_findings,
        "methodology_highlights": methodology_highlights,
        "method_used": method_used,
        "evidence_sentences": extractive_sentences,
    }
