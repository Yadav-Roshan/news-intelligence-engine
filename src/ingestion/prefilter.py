"""
Rule-based pre-filter.
Tags articles with metadata (HAS_QUANT, HAS_REGULATORY) and rejects noise
BEFORE sending to the LLM, saving tokens and cost.
"""

from __future__ import annotations

from loguru import logger
import re

from src.config import (
    MIN_ARTICLE_LENGTH,
    NOISE_KEYWORDS,
    QUANT_PATTERNS,
    REGULATORY_KEYWORDS,
)
from src.schemas import RawArticle


# Pre-compile patterns for performance
_QUANT_RE = [re.compile(p, re.IGNORECASE) for p in QUANT_PATTERNS]
_NOISE_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in NOISE_KEYWORDS) + r")\b",
    re.IGNORECASE,
)
_REGULATORY_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in REGULATORY_KEYWORDS) + r")\b",
    re.IGNORECASE,
)


def prefilter(articles: list[RawArticle]) -> list[RawArticle]:
    """
    Apply rule-based pre-filtering and tagging.
    Returns articles sorted by priority (quant+regulatory first).
    """
    passed = []
    rejected = 0

    for article in articles:
        content = f"{article.title} {article.summary}"

        # ── Reject: too short ──
        if len(content.strip()) < MIN_ARTICLE_LENGTH:
            rejected += 1
            continue

        # ── Reject: noise content ──
        if _NOISE_RE.search(content):
            article.is_noise = True
            rejected += 1
            continue

        # ── Tag: quantitative signals ──
        article.has_quant = any(p.search(content) for p in _QUANT_RE)

        # ── Tag: regulatory signals ──
        article.has_regulatory = bool(_REGULATORY_RE.search(content))

        passed.append(article)

    # Sort: articles with BOTH quant + regulatory come first,
    # then quant-only, then regulatory-only, then others
    passed.sort(
        key=lambda a: (a.has_quant and a.has_regulatory, a.has_quant, a.has_regulatory),
        reverse=True,
    )

    logger.info(
        f"Pre-filter: {len(articles)} in → {len(passed)} passed, "
        f"{rejected} rejected | "
        f"Quant: {sum(1 for a in passed if a.has_quant)} | "
        f"Regulatory: {sum(1 for a in passed if a.has_regulatory)}"
    )
    return passed
