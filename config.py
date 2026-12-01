"""Configuration settings for AI Literature Review Generator (AI-PR-010)."""

from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Application configuration with sensible local defaults."""

    APP_NAME = "AI Literature Review Generator"
    TASK_ID = "AI-PR-010"
    ORGANIZATION = "Data Alcott Systems — AI & Data Science Internship"
    VERSION = "1.0.0"

    SECRET_KEY = os.environ.get("SECRET_KEY", "ai-pr-010-litreview-dev-key")

    UPLOAD_FOLDER = BASE_DIR / "uploads"
    OUTPUT_FOLDER = BASE_DIR / "outputs"
    DATA_FOLDER = BASE_DIR / "data"

    STATE_FILE = DATA_FOLDER / "workspace_state.json"

    ALLOWED_EXTENSIONS = {"pdf"}
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB total request cap
    MAX_FILES_PER_UPLOAD = 25

    # NLP & Synthesis configuration
    DEFAULT_SUMMARY_SENTENCES = 5
    DEFAULT_TOP_KEYWORDS = 12
    MIN_TEXT_LENGTH_CHARS = 80

    # Optional Generative AI / Transformers configuration (local NLP is always default/fallback)
    USE_TRANSFORMERS_SUMMARIZER = os.environ.get("USE_TRANSFORMERS", "false").lower() == "true"
    TRANSFORMERS_MODEL = os.environ.get("TRANSFORMERS_MODEL", "sshleifer/distilbart-cnn-12-6")
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

    @classmethod
    def ensure_directories(cls) -> None:
        """Create required runtime directories if they do not exist."""
        for folder in (cls.UPLOAD_FOLDER, cls.OUTPUT_FOLDER, cls.DATA_FOLDER):
            folder.mkdir(parents=True, exist_ok=True)
