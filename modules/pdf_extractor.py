"""PDF text and academic metadata extraction module.

Uses PyMuPDF (primary) with pdfplumber fallback to extract clean text,
structural sections, and verifiable bibliographic metadata from research PDFs.
Missing metadata is explicitly flagged rather than fabricated.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import pdfplumber
import pymupdf


GENERIC_TITLES = {
    "untitled",
    "microsoft word",
    "document",
    "paper",
    "manuscript",
    "article",
    "draft",
    "latex",
}

VENUE_PATTERNS = [
    r"(?:IEEE|ACM)\s+(?:Transactions|Symposium|Conference|International Conference|Journal|Workshop)[^\n]{3,90}",
    r"(?:Proceedings of the|Proc\. of the|In Proceedings of)\s+[^\n]{5,95}",
    r"(?:Journal of|International Journal of|Annals of|Nature|Science|NeurIPS|ICML|ICLR|CVPR|ACL|EMNLP|AAAI|IJCAI|KDD|arXiv(?:\s+preprint)?)\b[^\n]{0,80}",
    r"(?:Springer|Elsevier|Wiley|MDPI|PLOS ONE|Sensors|Applied Sciences)\b[^\n]{0,60}",
]

SECTION_HEADERS = {
    "abstract": r"^(?:abstract|summary)\b[:.\s-]*",
    "introduction": r"^(?:\d+\.?\s*|i\.?\s*)?introduction\b",
    "background": r"^(?:\d+\.?\s*|ii\.?\s*)?(?:related\s+work|literature\s+review|background|preliminaries)\b",
    "methodology": r"^(?:\d+\.?\s*|[ivx]+\.?\s*)?(?:methodology|methods?|materials\s+and\s+methods|proposed\s+(?:approach|method|framework|system|model)|experimental\s+setup)\b",
    "results": r"^(?:\d+\.?\s*|[ivx]+\.?\s*)?(?:results?(?:\s+and\s+discussion)?|experiments?|evaluation|empirical\s+results)\b",
    "discussion": r"^(?:\d+\.?\s*|[ivx]+\.?\s*)?(?:discussion|analysis)\b",
    "limitations": r"^(?:\d+(?:\.\d+)?\.?\s*|[ivx]+\.?\s*)?(?:limitations?(?:\s+and\s+future\s+work)?|threats\s+to\s+validity|future\s+(?:work|directions?|research))\b",
    "conclusion": r"^(?:\d+\.?\s*|[ivx]+\.?\s*)?(?:conclusions?(?:\s+and\s+future\s+work)?|concluding\s+remarks)\b",
    "references": r"^(?:\d+\.?\s*|[ivx]+\.?\s*)?(?:references|bibliography|works\s+cited)\b",
}


def compute_file_hash(file_path: Path) -> str:
    """Compute a short SHA-256 digest to uniquely identify an uploaded PDF."""
    hasher = hashlib.sha256()
    with file_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()[:16]


def validate_pdf_file(file_path: Path) -> tuple[bool, str]:
    """Validate that a file exists, is non-empty, and has a valid PDF signature."""
    if not file_path.exists() or not file_path.is_file():
        return False, "File does not exist on disk."
    size = file_path.stat().st_size
    if size == 0:
        return False, "Uploaded PDF file is empty (0 bytes)."
    if size < 100:
        return False, "Uploaded file is too small to be a valid PDF document."
    with file_path.open("rb") as handle:
        header = handle.read(1024)
    if b"%PDF" not in header:
        return False, "Invalid PDF header: file does not appear to be a real PDF."
    return True, "Valid PDF file."


def _clean_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip()


def _extract_pages_pymupdf(file_path: Path) -> tuple[list[str], dict[str, Any], str | None]:
    """Extract text per page and document metadata using PyMuPDF."""
    pages_text: list[str] = []
    meta: dict[str, Any] = {}
    first_page_blocks: list[tuple[float, str]] = []

    try:
        doc = pymupdf.open(str(file_path))
    except Exception as exc:
        return [], {}, f"Unable to open PDF with PyMuPDF: {exc}"

    try:
        if doc.is_encrypted:
            try:
                if not doc.authenticate(""):
                    return [], {}, "PDF is password-protected/encrypted and cannot be read."
            except Exception:
                return [], {}, "PDF is encrypted and cannot be decrypted."

        raw_meta = doc.metadata or {}
        meta = {
            "pdf_title": (raw_meta.get("title") or "").strip(),
            "pdf_author": (raw_meta.get("author") or "").strip(),
            "pdf_subject": (raw_meta.get("subject") or "").strip(),
            "pdf_keywords": (raw_meta.get("keywords") or "").strip(),
            "creation_date": (raw_meta.get("creationDate") or "").strip(),
            "page_count": len(doc),
        }

        for page_idx, page in enumerate(doc):
            text = page.get_text("text", sort=True) or ""
            pages_text.append(text)
            if page_idx == 0:
                page_dict = page.get_text("dict")
                for block in page_dict.get("blocks", []):
                    if block.get("type") != 0:
                        continue
                    spans_text: list[str] = []
                    sizes: list[float] = []
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            st = (span.get("text") or "").strip()
                            if st:
                                spans_text.append(st)
                                sizes.append(float(span.get("size", 10.0)))
                    if spans_text:
                        avg_size = sum(sizes) / len(sizes)
                        first_page_blocks.append((avg_size, _clean_line(" ".join(spans_text))))
        meta["first_page_blocks"] = first_page_blocks
    finally:
        doc.close()

    return pages_text, meta, None


def _extract_pages_pdfplumber(file_path: Path) -> list[str]:
    """Fallback text extractor using pdfplumber."""
    pages_text: list[str] = []
    try:
        with pdfplumber.open(str(file_path)) as pdf:
            for page in pdf.pages:
                pages_text.append(page.extract_text() or "")
    except Exception:
        return []
    return pages_text


def _is_meaningful_title(candidate: str, filename: str) -> bool:
    cleaned = candidate.strip().lower()
    if len(cleaned) < 8 or len(cleaned) > 260:
        return False
    stem = Path(filename).stem.lower().replace("_", " ").replace("-", " ")
    if cleaned == stem or cleaned.endswith(".pdf") or cleaned.endswith(".docx"):
        return False
    for generic in GENERIC_TITLES:
        if cleaned == generic or cleaned.startswith(generic + " -"):
            return False
    if re.match(r"^(arxiv:\d|doi:|http|www\.|page \d+)", cleaned):
        return False
    return True


def _infer_title(first_page_text: str, meta: dict[str, Any], filename: str) -> tuple[str, bool]:
    """Infer paper title from font-weighted first-page blocks or PDF metadata."""
    blocks: list[tuple[float, str]] = meta.get("first_page_blocks", [])
    # Prefer large font blocks near the top of page 1 that look like academic titles
    candidates = []
    for size, text in blocks[:15]:
        if len(text) < 10 or len(text) > 250:
            continue
        low = text.lower()
        if any(
            low.startswith(prefix)
            for prefix in ("arxiv:", "published", "proceedings", "ieee ", "acm ", "journal", "abstract", "keywords", "copyright")
        ):
            continue
        if "@" in text or re.match(r"^\d+$", text):
            continue
        candidates.append((size, text))

    if candidates:
        max_size = max(c[0] for c in candidates)
        top_blocks = [t for s, t in candidates if s >= max_size - 1.2]
        joined = _clean_line(" ".join(top_blocks[:2])) if len(top_blocks) > 1 and len(top_blocks[0]) < 85 else top_blocks[0]
        if _is_meaningful_title(joined, filename):
            return joined, True

    pdf_title = meta.get("pdf_title", "")
    if pdf_title and _is_meaningful_title(pdf_title, filename):
        return _clean_line(pdf_title), True

    # Fallback: first substantial line on page 1 before Abstract
    for line in first_page_text.splitlines()[:15]:
        line = _clean_line(line)
        if _is_meaningful_title(line, filename) and "@" not in line:
            return line, True

    # Explicit fallback uses filename stem while flagging title as unverified
    return Path(filename).stem.replace("_", " ").replace("-", " ").strip(), False


def _infer_authors(first_page_text: str, title: str, meta: dict[str, Any]) -> list[str]:
    """Extract author names if visibly present in metadata or header block."""
    pdf_author = (meta.get("pdf_author") or "").strip()
    lines = [_clean_line(ln) for ln in first_page_text.splitlines()[:35] if _clean_line(ln)]

    header_slice: list[str] = []
    past_title = False
    for ln in lines:
        low = ln.lower()
        if re.match(r"^(abstract|1\.?\s*introduction|keywords|index terms)\b", low):
            break
        if not past_title:
            if title and (title[:25].lower() in low or low in title.lower()):
                past_title = True
            continue
        header_slice.append(ln)

    author_candidates: list[str] = []
    affiliation_words = {
        "university", "institute", "department", "college", "school", "laboratory",
        "lab", "corp", "inc", "google", "microsoft", "meta", "stanford", "mit",
        "arxiv", "published", "received", "accepted", "correspondence", "email",
    }

    for ln in header_slice[:6]:
        if "@" in ln or re.search(r"https?://|doi:", ln, re.I):
            continue
        low = ln.lower()
        if any(w in low for w in affiliation_words) and "," in ln:
            # Could still be "John Doe, University of X" -> skip pure affiliation lines
            if not re.search(r"\band\b", ln):
                continue
        # Clean superscripts/numbers like "Alice Smith1*, Bob Jones2"
        cleaned = re.sub(r"[\*\u2020\u2021†‡§¶]+", "", ln)
        cleaned = re.sub(r"(?<=[a-zA-Z])\d+(?:,\d+)*", "", cleaned)
        parts = re.split(r",|\band\b|;", cleaned)
        for part in parts:
            name = _clean_line(part)
            words = name.split()
            if 2 <= len(words) <= 4 and all(re.match(r"^[A-Z][A-Za-z.\-']+$", w) for w in words):
                if not any(w.lower() in affiliation_words for w in words):
                    author_candidates.append(name)

    if author_candidates:
        # Preserve order, deduplicate
        return list(dict.fromkeys(author_candidates))[:12]

    if pdf_author and pdf_author.lower() not in {"unknown", "user", "admin", "author"}:
        parts = [p.strip() for p in re.split(r",|;|\band\b", pdf_author) if len(p.strip()) >= 3]
        if parts:
            return parts[:12]

    return []


def _infer_year(first_page_text: str, meta: dict[str, Any]) -> int | None:
    """Extract a realistic publication year (1980-2029) from page 1 or PDF metadata."""
    # Prioritize explicit year mentions near copyright, published, arXiv, or header
    priority_patterns = [
        r"(?:published|accepted|©|copyright|arxiv:\s*|vol\.\s*\d+[^\n]{0,20})\D{0,15}((?:19[89]\d|20[0-2]\d))",
        r"\(((?:19[89]\d|20[0-2]\d))\)",
        r"\b((?:19[9]\d|20[0-2]\d))\b",
    ]
    top_text = first_page_text[:3000]
    for pattern in priority_patterns:
        match = re.search(pattern, top_text, re.I)
        if match:
            year = int(match.group(1))
            if 1980 <= year <= 2029:
                return year

    cdate = meta.get("creation_date", "")
    m = re.search(r"D:((?:19|20)\d{2})", cdate)
    if m:
        year = int(m.group(1))
        if 1980 <= year <= 2029:
            return year
    return None


def _infer_venue(first_page_text: str, meta: dict[str, Any]) -> str:
    """Detect journal, conference, or preprint venue from first-page text or metadata."""
    top_text = first_page_text[:2800]
    for pattern in VENUE_PATTERNS:
        match = re.search(pattern, top_text, re.I)
        if match:
            venue = _clean_line(match.group(0)).rstrip(".,;:")
            if len(venue) >= 5:
                return venue[:140]

    subject = (meta.get("pdf_subject") or "").strip()
    if subject and len(subject) >= 5 and subject.lower() not in GENERIC_TITLES:
        return subject[:140]
    return ""


def _infer_doi(full_text: str) -> str:
    """Extract first DOI if present in the first 4000 characters."""
    match = re.search(r"\b(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)", full_text[:5000])
    if match:
        return match.group(1).rstrip(".,;)")
    return ""


def _extract_abstract(full_text: str) -> str:
    """Extract abstract section text if explicitly labeled."""
    pattern = re.compile(
        r"(?:^|\n)\s*abstract\s*[:.\-\n]\s*(.+?)(?=\n\s*(?:keywords?|index\s+terms|1\.?\s*introduction|i\.?\s*introduction|introduction\b))",
        re.I | re.S,
    )
    match = pattern.search(full_text[:9000])
    if match:
        abstract = _clean_line(match.group(1))
        if 40 <= len(abstract) <= 3500:
            return abstract
    return ""


def _extract_declared_keywords(full_text: str, meta: dict[str, Any]) -> list[str]:
    """Extract author-supplied keywords from the PDF text or metadata."""
    match = re.search(
        r"(?:^|\n)\s*(?:keywords?|index\s+terms)\s*[:\-—]\s*([^\n]{5,350}(?:\n[^\n]{3,120})?)",
        full_text[:8000],
        re.I,
    )
    raw = ""
    if match:
        raw = match.group(1)
        raw = re.split(r"\n\s*(?:1\.?\s*introduction|i\.?\s*introduction|\d+\.)", raw, flags=re.I)[0]
    elif meta.get("pdf_keywords"):
        raw = meta["pdf_keywords"]

    if not raw:
        return []
    tokens = [re.sub(r"\s+", " ", t).strip(" .;\n\t") for t in re.split(r"[,;•·|]", raw)]
    return [t for t in tokens if 2 <= len(t) <= 60][:15]


def _segment_sections(full_text: str) -> dict[str, str]:
    """Segment research paper text into major academic sections when headings exist."""
    sections: dict[str, list[str]] = {"preamble": []}
    current_section = "preamble"

    for raw_line in full_text.splitlines():
        line = _clean_line(raw_line)
        if not line:
            continue

        matched_section = None
        if len(line) <= 85:
            for sec_name, pattern in SECTION_HEADERS.items():
                if re.match(pattern, line, re.I):
                    matched_section = sec_name
                    break

        if matched_section:
            current_section = matched_section
            sections.setdefault(current_section, [])
        else:
            sections.setdefault(current_section, []).append(line)

    return {k: "\n".join(v).strip() for k, v in sections.items() if v}


def extract_paper_from_pdf(file_path: Path, original_filename: str | None = None) -> dict[str, Any]:
    """Extract full text, academic sections, and verifiable metadata from a PDF.

    Returns a dictionary containing `status` ('success' or 'error') and extracted fields.
    """
    filename = original_filename or file_path.name
    is_valid, reason = validate_pdf_file(file_path)
    if not is_valid:
        return {
            "status": "error",
            "filename": filename,
            "error": reason,
        }

    pages_text, meta, pymupdf_err = _extract_pages_pymupdf(file_path)
    if pymupdf_err and not pages_text:
        fallback_pages = _extract_pages_pdfplumber(file_path)
        if not fallback_pages:
            return {
                "status": "error",
                "filename": filename,
                "error": pymupdf_err,
            }
        pages_text = fallback_pages
        meta = {"page_count": len(fallback_pages)}

    # Check if PyMuPDF yielded nearly empty text; try pdfplumber before declaring empty
    combined_raw = "\n".join(pages_text).strip()
    if len(combined_raw) < 80:
        fallback_pages = _extract_pages_pdfplumber(file_path)
        fallback_raw = "\n".join(fallback_pages).strip()
        if len(fallback_raw) > len(combined_raw):
            pages_text = fallback_pages
            combined_raw = fallback_raw

    if len(combined_raw) < 50:
        return {
            "status": "error",
            "filename": filename,
            "error": "No extractable text found in PDF (file may be blank or scanned image-only without OCR).",
        }

    first_page_text = pages_text[0] if pages_text else combined_raw[:3500]
    title, title_verified = _infer_title(first_page_text, meta, filename)
    authors = _infer_authors(first_page_text, title, meta)
    year = _infer_year(first_page_text, meta)
    journal = _infer_venue(first_page_text, meta)
    doi = _infer_doi(combined_raw)
    sections = _segment_sections(combined_raw)
    abstract = _extract_abstract(combined_raw) or sections.get("abstract", "")
    declared_keywords = _extract_declared_keywords(combined_raw, meta)

    missing_metadata: list[str] = []
    if not title_verified:
        missing_metadata.append("title (inferred from filename)")
    if not authors:
        missing_metadata.append("authors")
    if year is None:
        missing_metadata.append("publication_year")
    if not journal:
        missing_metadata.append("journal_or_venue")
    if not abstract:
        missing_metadata.append("abstract")
    if not doi:
        missing_metadata.append("doi")

    return {
        "status": "success",
        "paper_id": compute_file_hash(file_path),
        "filename": filename,
        "file_size_bytes": file_path.stat().st_size,
        "page_count": meta.get("page_count", len(pages_text)),
        "title": title,
        "title_verified": title_verified,
        "authors": authors,
        "year": year,
        "journal": journal,
        "doi": doi,
        "abstract": abstract,
        "declared_keywords": declared_keywords,
        "sections": sections,
        "raw_text": combined_raw,
        "missing_metadata": missing_metadata,
    }
