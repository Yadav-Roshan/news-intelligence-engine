"""
Scheduler: runs the ingestion pipeline on a configurable schedule
and sends the daily brief at a fixed time.
"""

from __future__ import annotations

from loguru import logger
import time
from datetime import datetime

import schedule

from src.config import BRIEF_SEND_HOUR, BRIEF_SEND_MINUTE, FETCH_INTERVAL_MINUTES
from src.pipeline import run_daily_brief, run_ingestion_cycle


def _ingestion_job():
    """Scheduled job: run one ingestion cycle."""
    try:
        run_ingestion_cycle()
    except Exception as e:
        logger.error(f"Ingestion cycle failed: {e}", exception=True)


def _daily_brief_job():
    """Scheduled job: send the daily brief."""
    try:
        run_daily_brief()
    except Exception as e:
        logger.error(f"Daily brief failed: {e}", exception=True)


def start_scheduler():
    """
    Start the background scheduler.
    - Ingestion: every FETCH_INTERVAL_MINUTES
    - Daily brief: at BRIEF_SEND_HOUR:BRIEF_SEND_MINUTE IST
    """
    # Schedule ingestion cycles
    schedule.every(FETCH_INTERVAL_MINUTES).minutes.do(_ingestion_job)

    # Schedule daily brief
    send_time = f"{BRIEF_SEND_HOUR:02d}:{BRIEF_SEND_MINUTE:02d}"
    schedule.every().day.at(send_time).do(_daily_brief_job)

    logger.info(
        f"Scheduler started:\n"
        f"  - Ingestion: every {FETCH_INTERVAL_MINUTES} minutes\n"
        f"  - Daily Brief: at {send_time}"
    )

    # Run first ingestion immediately
    logger.info("Running initial ingestion cycle...")
    _ingestion_job()

    # Event loop
    while True:
        schedule.run_pending()
        time.sleep(30)
