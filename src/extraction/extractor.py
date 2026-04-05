"""
LLM Extraction Pipeline.
Sends article batches to Qwen 3.6 Plus via OpenRouter and parses structured JSON.
"""

from __future__ import annotations

import json
from loguru import logger
import re
import time
import uuid
from datetime import datetime

import httpx

from src.config import (
    LLM_BATCH_SIZE,
    LLM_MAX_TOKENS,
    LLM_MODEL,
    LLM_TEMPERATURE,
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
)
from src.prompts import ARTICLE_TEMPLATE, SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
from src.schemas import IntelligenceBrief, RawArticle, SkippedArticle


class ExtractionResult:
    """Container for extraction results — both briefs and skipped items."""

    def __init__(self):
        self.briefs: list[IntelligenceBrief] = []
        self.skipped: list[SkippedArticle] = []
        self.errors: list[dict] = []

    @property
    def total(self) -> int:
        return len(self.briefs) + len(self.skipped) + len(self.errors)


def extract_batch(articles: list[RawArticle]) -> ExtractionResult:
    """
    Process a batch of articles through the LLM.
    Returns structured IntelligenceBrief objects.
    """
    result = ExtractionResult()

    if not articles:
        return result

    if not OPENROUTER_API_KEY:
        logger.error("OPENROUTER_API_KEY not set — skipping extraction")
        return result

    # Build the articles block
    articles_block = ""
    for i, article in enumerate(articles, 1):
        articles_block += ARTICLE_TEMPLATE.format(
            index=i,
            source_url=article.source_url,
            source_name=article.source_name,
            source_type=article.source_type,
            publication_date=article.publication_date or "unknown",
            headline=article.title,
            body=article.content_for_llm,
        )
        articles_block += "\n"

    # Build the user prompt
    batch_id = str(uuid.uuid4())[:8]
    user_prompt = USER_PROMPT_TEMPLATE.format(
        batch_id=batch_id,
        timestamp=datetime.utcnow().isoformat(),
        count=len(articles),
        articles_block=articles_block,
    )

    # Call the LLM
    raw_response = _call_openrouter(user_prompt)
    if not raw_response:
        for article in articles:
            result.errors.append({
                "article_id": article.article_id,
                "title": article.title,
                "error": "LLM call returned empty response",
            })
        return result

    # Parse the JSON response
    parsed_items = _parse_llm_response(raw_response)
    if not parsed_items:
        logger.error(f"Batch {batch_id}: Failed to parse LLM response as JSON")
        for article in articles:
            result.errors.append({
                "article_id": article.article_id,
                "title": article.title,
                "error": "JSON parse failure",
                "raw_response_preview": raw_response[:300],
            })
        return result

    # Validate each item against Pydantic schema
    for item in parsed_items:
        if item.get("skip"):
            try:
                skipped = SkippedArticle(**item)
                result.skipped.append(skipped)
            except Exception as e:
                logger.debug(f"Skipped item validation error: {e}")
            continue

        try:
            brief = IntelligenceBrief(**item)
            result.briefs.append(brief)
        except Exception as e:
            logger.warning(f"Validation failed for item: {e}")
            result.errors.append({
                "raw_item": item,
                "error": str(e),
            })

    logger.info(
        f"Batch {batch_id}: {len(result.briefs)} briefs, "
        f"{len(result.skipped)} skipped, {len(result.errors)} errors"
    )
    return result


def extract_all(articles: list[RawArticle]) -> ExtractionResult:
    """
    Process all articles in batches.
    Batching controls token usage per LLM call.
    """
    combined = ExtractionResult()

    # Limit to 5 batches for quick results as requested
    MAX_BATCHES = 5
    max_articles = LLM_BATCH_SIZE * MAX_BATCHES
    if len(articles) > max_articles:
        logger.info(f"Restricting processing to first {MAX_BATCHES} batches ({max_articles} articles) for faster execution.")
        articles = articles[:max_articles]

    for i in range(0, len(articles), LLM_BATCH_SIZE):
        batch = articles[i : i + LLM_BATCH_SIZE]
        batch_num = (i // LLM_BATCH_SIZE) + 1
        total_batches = (len(articles) + LLM_BATCH_SIZE - 1) // LLM_BATCH_SIZE

        logger.info(
            f"Processing batch {batch_num}/{total_batches} "
            f"({len(batch)} articles)"
        )

        result = extract_batch(batch)
        combined.briefs.extend(result.briefs)
        combined.skipped.extend(result.skipped)
        combined.errors.extend(result.errors)

        # Rate limit: wait between batches to respect free tier
        if i + LLM_BATCH_SIZE < len(articles):
            time.sleep(2)

    logger.info(
        f"Extraction complete: {len(combined.briefs)} briefs, "
        f"{len(combined.skipped)} skipped, {len(combined.errors)} errors"
    )
    return combined


# ──────────────────────────────────────────────
# Internal helpers
# ──────────────────────────────────────────────
def _call_openrouter(user_prompt: str, retries: int = 3) -> str:
    """
    Call OpenRouter API with the system + user prompt.
    Returns the raw text response.
    """
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/news-shorts",
        "X-Title": "NewsShorts Intelligence Engine",
    }

    payload = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": LLM_MAX_TOKENS,
        "temperature": LLM_TEMPERATURE,
        "response_format": {"type": "json_object"},
    }

    for attempt in range(1, retries + 1):
        try:
            resp = httpx.post(
                f"{OPENROUTER_BASE_URL}/chat/completions",
                json=payload,
                headers=headers,
                timeout=120,
            )

            if resp.status_code == 429:
                wait = min(2 ** attempt * 5, 60)
                logger.warning(
                    f"Rate limited (429). Waiting {wait}s before retry {attempt}/{retries}"
                )
                time.sleep(wait)
                continue

            resp.raise_for_status()
            data = resp.json()

            # Extract the content from the response
            choices = data.get("choices", [])
            if choices:
                content = choices[0].get("message", {}).get("content", "")
                if content:
                    return content

            logger.warning(f"Attempt {attempt}: Empty content in LLM response")

        except httpx.TimeoutException:
            logger.warning(f"Attempt {attempt}: Request timed out")
        except httpx.HTTPStatusError as e:
            logger.error(f"Attempt {attempt}: HTTP {e.response.status_code}: {e.response.text[:200]}")
        except Exception as e:
            logger.error(f"Attempt {attempt}: Unexpected error: {e}")

        if attempt < retries:
            time.sleep(2 ** attempt)

    return ""


def _parse_llm_response(raw: str) -> list[dict] | None:
    """
    Parse the LLM's text response into a list of dicts.
    Handles cases where the model wraps JSON in markdown code blocks.
    """
    text = raw.strip()

    # Strip markdown code fences if present
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*\n?", "", text)
        text = re.sub(r"\n?```\s*$", "", text)
        text = text.strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # Try to find a JSON array or object in the text
        match = re.search(r"(\[[\s\S]*\]|\{[\s\S]*\})", text)
        if match:
            try:
                parsed = json.loads(match.group(1))
            except json.JSONDecodeError:
                logger.error(f"JSON parse failed. Preview: {text[:300]}")
                return None
        else:
            logger.error(f"No JSON found in response. Preview: {text[:300]}")
            return None

    # Normalize: if the model returned a single object, wrap in array
    if isinstance(parsed, dict):
        # Check if it's a wrapper like {"results": [...]}
        for key in ("results", "articles", "briefs", "data", "items"):
            if key in parsed and isinstance(parsed[key], list):
                return parsed[key]
        return [parsed]
    elif isinstance(parsed, list):
        return parsed

    return None
