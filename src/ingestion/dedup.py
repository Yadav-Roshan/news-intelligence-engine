"""
Deduplication layer.
Uses content hashing + fuzzy matching to prevent duplicate insights.
"""

from __future__ import annotations

from loguru import logger
from datetime import datetime, timedelta

from rapidfuzz import fuzz

from src.config import DEDUP_SIMILARITY_THRESHOLD, DEDUP_WINDOW_HOURS
from src.schemas import RawArticle


class DeduplicationEngine:
    """
    Maintains a rolling window of seen article hashes and titles.
    Two-phase dedup:
      1. Exact hash match (headline + source_url)
      2. Fuzzy title match (Jaccard via rapidfuzz)
    """

    def __init__(self):
        # {content_hash: (title, timestamp)}
        self._seen: dict[str, tuple[str, datetime]] = {}

    def deduplicate(self, articles: list[RawArticle]) -> list[RawArticle]:
        """
        Filter out duplicates from a batch of articles.
        Returns only unique articles.
        """
        self._prune_old_entries()

        unique = []
        duplicates_found = 0

        for article in articles:
            hash_key = article.content_hash

            # Phase 1: Exact hash match
            if hash_key in self._seen:
                duplicates_found += 1
                continue

            # Phase 2: Fuzzy title match against all seen titles
            title_lower = article.title.lower().strip()
            is_fuzzy_dup = False

            for seen_hash, (seen_title, _) in self._seen.items():
                similarity = fuzz.token_sort_ratio(title_lower, seen_title) / 100.0
                if similarity >= DEDUP_SIMILARITY_THRESHOLD:
                    is_fuzzy_dup = True
                    duplicates_found += 1
                    logger.debug(
                        f"Fuzzy duplicate ({similarity:.0%}): "
                        f"'{article.title[:60]}' ≈ '{seen_title[:60]}'"
                    )
                    break

            if not is_fuzzy_dup:
                self._seen[hash_key] = (title_lower, datetime.utcnow())
                unique.append(article)

        logger.info(
            f"Dedup: {len(articles)} in → {len(unique)} unique "
            f"({duplicates_found} duplicates removed)"
        )
        return unique

    def _prune_old_entries(self):
        """Remove entries older than the dedup window."""
        cutoff = datetime.utcnow() - timedelta(hours=DEDUP_WINDOW_HOURS)
        old_keys = [
            k for k, (_, ts) in self._seen.items() if ts < cutoff
        ]
        for k in old_keys:
            del self._seen[k]

        if old_keys:
            logger.debug(f"Pruned {len(old_keys)} old dedup entries")

    @property
    def seen_count(self) -> int:
        return len(self._seen)
