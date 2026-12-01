"""NLP text cleaning, tokenization, normalization, and linguistic statistics module.

Works seamlessly with NLTK corpora when available and includes a built-in
academic-aware fallback tokenizer/lemmatizer so offline runs remain reliable.
"""

from __future__ import annotations

import re
from typing import Any

import nltk


BUILTIN_STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "aren't", "as", "at", "be", "because", "been", "before", "being",
    "below", "between", "both", "but", "by", "can", "can't", "cannot", "could",
    "couldn't", "did", "didn't", "do", "does", "doesn't", "doing", "don't", "down",
    "during", "each", "few", "for", "from", "further", "had", "hadn't", "has",
    "hasn't", "have", "haven't", "having", "he", "her", "here", "hers", "herself",
    "him", "himself", "his", "how", "i", "if", "in", "into", "is", "isn't", "it",
    "its", "itself", "just", "me", "more", "most", "mustn't", "my", "myself", "no",
    "nor", "not", "now", "of", "off", "on", "once", "only", "or", "other", "our",
    "ours", "ourselves", "out", "over", "own", "same", "shan't", "she", "should",
    "shouldn't", "so", "some", "such", "than", "that", "the", "their", "theirs",
    "them", "themselves", "then", "there", "these", "they", "this", "those",
    "through", "to", "too", "under", "until", "up", "very", "was", "wasn't", "we",
    "were", "weren't", "what", "when", "where", "which", "while", "who", "whom",
    "why", "with", "won't", "would", "wouldn't", "you", "your", "yours", "yourself",
    "yourselves",
}

ACADEMIC_BOILERPLATE_STOPWORDS = {
    "paper", "study", "studies", "research", "approach", "method", "methods",
    "proposed", "propose", "using", "used", "use", "based", "result", "results",
    "show", "shows", "shown", "fig", "figure", "table", "section", "et", "al",
    "also", "however", "therefore", "moreover", "furthermore", "thus", "hence",
    "respectively", "various", "several", "many", "new", "novel", "present",
    "presented", "work", "works", "author", "authors", "data", "dataset",
    "datasets", "model", "models", "system", "systems", "analysis", "performance",
    "different", "first", "second", "two", "three", "one", "may", "might", "well",
    "high", "low", "large", "small", "provide", "provides", "provided", "obtain",
    "obtained", "evaluate", "evaluated", "evaluation", "experiment", "experiments",
    "experimental", "compare", "compared", "comparison", "significant", "significantly",
    "increase", "improve", "improved", "improvement", "existing", "recent", "recently",
    "due", "via", "within", "across", "among", "include", "including", "included",
    "number", "case", "cases", "problem", "problems", "time", "need", "needs",
}

LIGATURES = {
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb00": "ff",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\u2019": "'",
    "\u2018": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u00a0": " ",
}

ABBREVIATIONS = ("et al.", "Fig.", "Figs.", "Eq.", "Eqs.", "Dr.", "Prof.", "Vol.", "No.", "pp.", "e.g.", "i.e.", "vs.", "Sec.", "Ref.")


def _get_nltk_stopwords() -> set[str]:
    try:
        from nltk.corpus import stopwords
        return set(stopwords.words("english"))
    except LookupError:
        return BUILTIN_STOPWORDS


def clean_extracted_text(raw_text: str) -> str:
    """Clean PDF extraction artifacts, hyphenated breaks, ligatures, and noise."""
    text = raw_text or ""
    for src, target in LIGATURES.items():
        text = text.replace(src, target)

    # Rejoin words broken across line endings (e.g., "trans-\nformer")
    text = re.sub(r"([A-Za-z])-\s*\n\s*([A-Za-z])", r"\1\2", text)
    # Remove isolated page numbers on standalone lines
    text = re.sub(r"(?m)^\s*(?:page\s*)?\d{1,4}\s*$", "", text, flags=re.I)
    # Remove URLs for cleaner NLP processing while preserving domain prose
    text = re.sub(r"https?://\S+", " ", text)
    # Collapse multiple spaces/tabs while preserving paragraph breaks
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_sentences(text: str) -> list[str]:
    """Split academic text into clean sentences using NLTK or regex fallback."""
    if not text:
        return []

    try:
        sentences = nltk.sent_tokenize(text)
    except LookupError:
        protected = text
        placeholders: dict[str, str] = {}
        for idx, abbr in enumerate(ABBREVIATIONS):
            token = f"__ABBR_{idx}__"
            placeholders[token] = abbr
            protected = protected.replace(abbr, token)
        protected = re.sub(r"(\d)\.(\d)", r"\1__DOT__\2", protected)
        raw_parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"(])", protected)
        sentences = []
        for part in raw_parts:
            restored = part.replace("__DOT__", ".")
            for token, abbr in placeholders.items():
                restored = restored.replace(token, abbr)
            sentences.append(restored)

    cleaned: list[str] = []
    for sent in sentences:
        s = re.sub(r"\s+", " ", sent).strip()
        # Filter out noisy fragments, pure citation lists, or equations
        if len(s) < 25:
            continue
        alpha_chars = sum(1 for c in s if c.isalpha())
        if alpha_chars < 15 or alpha_chars / max(len(s), 1) < 0.45:
            continue
        cleaned.append(s)
    return cleaned


def tokenize_words(text: str, remove_academic_boilerplate: bool = False) -> list[str]:
    """Tokenize lowercase alphabetic words and strip stopwords."""
    stopwords_set = _get_nltk_stopwords()
    if remove_academic_boilerplate:
        stopwords_set = stopwords_set | ACADEMIC_BOILERPLATE_STOPWORDS

    tokens = re.findall(r"[a-zA-Z][a-zA-Z\-]{1,35}", (text or "").lower())
    filtered: list[str] = []
    for tok in tokens:
        tok = tok.strip("-")
        if len(tok) < 3 or tok in stopwords_set:
            continue
        filtered.append(tok)
    return filtered


def preprocess_paper(paper: dict[str, Any]) -> dict[str, Any]:
    """Run full NLP preprocessing on an extracted paper record."""
    raw_text = paper.get("raw_text", "")
    # Exclude references section from body text used for summarization/theming
    sections = paper.get("sections", {})
    ref_text = sections.get("references", "")
    body_raw = raw_text
    if ref_text and len(ref_text) > 100 and len(raw_text) > len(ref_text) + 200:
        idx = raw_text.rfind(ref_text[:80])
        if idx > 200:
            body_raw = raw_text[:idx]

    clean_text = clean_extracted_text(body_raw)
    sentences = split_sentences(clean_text)
    tokens = tokenize_words(clean_text, remove_academic_boilerplate=False)
    domain_tokens = tokenize_words(clean_text, remove_academic_boilerplate=True)

    word_count = len(re.findall(r"\b\w+\b", clean_text))
    lexical_diversity = round(len(set(tokens)) / max(len(tokens), 1), 3)

    return {
        "clean_text": clean_text,
        "sentences": sentences,
        "tokens": tokens,
        "domain_tokens": domain_tokens,
        "stats": {
            "word_count": word_count,
            "sentence_count": len(sentences),
            "unique_terms": len(set(domain_tokens)),
            "lexical_diversity": lexical_diversity,
        },
    }
