"""
End-to-end pipeline: Fetch → Dedup → Pre-filter → Extract → Store → Email.
This is the core orchestration module.
"""

from __future__ import annotations

from loguru import logger
from datetime import datetime

from src.ingestion.dedup import DeduplicationEngine
from src.notification.email import generate_preview_html, send_daily_briefs
from src.extraction.extractor import extract_all
from src.ingestion.prefilter import prefilter
from src.ingestion.sources import fetch_all_sources
from src.storage.database import get_stats, store_briefs


# Singleton dedup engine (persists across runs within the same process)
_dedup_engine = DeduplicationEngine()


def run_ingestion_cycle() -> dict:
    """
    Execute one full ingestion cycle:
    1. Fetch from all sources (RSS + SEBI scraper)
    2. Deduplicate
    3. Pre-filter (keyword tagging, noise rejection)
    4. LLM extraction (Qwen 3.6 Plus via OpenRouter)
    5. Store results (JSONL + SQLite)

    Returns a summary dict with counts at each stage.
    """
    logger.info("=" * 60)
    logger.info(f"INGESTION CYCLE STARTED — {datetime.now().isoformat()}")
    logger.info("=" * 60)

    summary = {
        "timestamp": datetime.now().isoformat(),
        "fetched": 0,
        "after_dedup": 0,
        "after_prefilter": 0,
        "extracted_briefs": 0,
        "skipped": 0,
        "errors": 0,
        "stored": 0,
    }

    # ── Step 1: Fetch ──
    logger.info("Step 1: Fetching from all sources...")
    articles = fetch_all_sources()
    summary["fetched"] = len(articles)
    
    # Dump raw articles to logs so the user can audit them
    if articles:
        import json
        from src.config import LOGS_DIR
        today_str = datetime.now().strftime("%Y-%m-%d")
        raw_dump_path = LOGS_DIR / f"raw_scraped_{today_str}.jsonl"
        logger.info(f"💾 Auditing: Logging {len(articles)} raw scraped articles to {raw_dump_path}")
        with open(raw_dump_path, "a", encoding="utf-8") as f:
            for article in articles:
                f.write(article.model_dump_json() + "\n")

    if not articles:
        logger.warning("No articles fetched — ending cycle")
        return summary

    # ── Step 2: Deduplicate ──
    logger.info("Step 2: Deduplicating...")
    articles = _dedup_engine.deduplicate(articles)
    summary["after_dedup"] = len(articles)
    
    if articles:
        dedup_dump_path = LOGS_DIR / f"post_dedup_{today_str}.jsonl"
        logger.info(f"💾 Auditing: Logging {len(articles)} post-dedup articles to {dedup_dump_path}")
        with open(dedup_dump_path, "a", encoding="utf-8") as f:
            for article in articles:
                f.write(article.model_dump_json() + "\n")
                
    if not articles:
        logger.info("All articles were duplicates — ending cycle")
        return summary

    # ── Step 3: Pre-filter ──
    logger.info("Step 3: Pre-filtering...")
    articles = prefilter(articles)
    summary["after_prefilter"] = len(articles)
    
    if articles:
        prefilter_dump_path = LOGS_DIR / f"post_prefilter_{today_str}.jsonl"
        logger.info(f"💾 Auditing: Logging {len(articles)} post-prefilter articles to {prefilter_dump_path}")
        with open(prefilter_dump_path, "a", encoding="utf-8") as f:
            for article in articles:
                f.write(article.model_dump_json() + "\n")
                
    if not articles:
        logger.info("All articles filtered out — ending cycle")
        return summary

    # ── Step 4: LLM Extraction ──
    logger.info("Step 4: Extracting intelligence via LLM...")
    result = extract_all(articles)
    summary["extracted_briefs"] = len(result.briefs)
    summary["skipped"] = len(result.skipped)
    summary["errors"] = len(result.errors)
    
    if result.skipped:
        skipped_dump_path = LOGS_DIR / f"llm_skipped_{today_str}.jsonl"
        logger.info(f"💾 Auditing: Logging {len(result.skipped)} LLM skipped items to {skipped_dump_path}")
        with open(skipped_dump_path, "a", encoding="utf-8") as f:
            for skipped in result.skipped:
                f.write(skipped.model_dump_json() + "\n")
                
    if result.errors:
        errors_dump_path = LOGS_DIR / f"llm_errors_{today_str}.jsonl"
        logger.info(f"💾 Auditing: Logging {len(result.errors)} LLM errors to {errors_dump_path}")
        with open(errors_dump_path, "a", encoding="utf-8") as f:
            for err in result.errors:
                f.write(json.dumps(err) + "\n")

    # ── Step 5: Store ──
    if result.briefs:
        logger.info("Step 5: Storing results...")
        stored = store_briefs(result.briefs)
        summary["stored"] = stored

    # ── Summary ──
    logger.info("=" * 60)
    logger.info(f"INGESTION CYCLE COMPLETE")
    for key, value in summary.items():
        logger.info(f"  {key}: {value}")
    logger.info("=" * 60)

    return summary


def run_daily_brief() -> dict:
    """
    Generate and send the Daily Intelligence Brief to all team members.
    Should be called after ingestion cycles are complete for the day.
    """
    logger.info("Generating and sending Daily Intelligence Brief...")
    return send_daily_briefs()


def run_full_pipeline() -> dict:
    """
    Run a complete cycle: ingest + send brief.
    Useful for manual/testing runs.
    """
    ingestion = run_ingestion_cycle()
    email_results = run_daily_brief()

    return {
        "ingestion": ingestion,
        "email": email_results,
        "db_stats": get_stats(),
    }


def preview_brief() -> str:
    """Generate an HTML preview of today's brief (for local testing)."""
    return generate_preview_html()
