"""
NewsShorts — Strategic Intelligence Engine
Entry point with CLI commands.

Usage:
  python main.py run          # Run one full ingestion + send brief
  python main.py ingest       # Run one ingestion cycle only (no email)
  python main.py brief        # Send daily brief from existing data
  python main.py preview      # Generate HTML preview of today's brief
  python main.py schedule     # Start the background scheduler
  python main.py stats        # Show database statistics
"""

from __future__ import annotations

import sys
from pathlib import Path

from src.logger import setup_logging
from loguru import logger


def cmd_run():
    """Run a full pipeline: ingest + send brief."""
    from src.pipeline import run_full_pipeline
    result = run_full_pipeline()
    logger.info(f"Full pipeline result: {result}")


def cmd_ingest():
    """Run one ingestion cycle (fetch → dedup → filter → extract → store)."""
    from src.pipeline import run_ingestion_cycle
    summary = run_ingestion_cycle()
    print("\n📊 Ingestion Summary:")
    for key, value in summary.items():
        print(f"  {key}: {value}")


def cmd_brief():
    """Send the daily brief from existing stored data."""
    from src.pipeline import run_daily_brief
    result = run_daily_brief()
    print(f"\n📧 Email Results: {result}")


def cmd_preview():
    """Generate an HTML preview file of today's brief."""
    from src.pipeline import preview_brief
    html = preview_brief()
    preview_path = Path(__file__).parent / "data" / "preview.html"
    preview_path.write_text(html, encoding="utf-8")
    print(f"✅ Preview saved to: {preview_path}")
    print(f"   Open in browser to view.")


def cmd_schedule():
    """Start the background scheduler."""
    from src.scheduler import start_scheduler
    logger.info("Starting NewsShorts Intelligence Engine scheduler...")
    print("🚀 NewsShorts Intelligence Engine — Scheduler Started")
    print("   Press Ctrl+C to stop.\n")
    try:
        start_scheduler()
    except KeyboardInterrupt:
        print("\n\n🛑 Scheduler stopped.")


def cmd_stats():
    """Show database statistics."""
    from src.storage.database import get_stats
    stats = get_stats()
    print("\n📈 Database Statistics:")
    print(f"  Total briefs (all time): {stats['total_all_time']}")
    print(f"  Total briefs (today):    {stats['total_today']}")
    print(f"  Today's urgency distribution:")
    for score, count in sorted(stats['urgency_distribution'].items(), reverse=True):
        labels = {
            "5": "🔴 Critical",
            "4": "🟠 High",
            "3": "🟡 Noteworthy",
            "2": "🔵 Track",
            "1": "⚪ Monitor",
        }
        label = labels.get(score, f"Score {score}")
        print(f"    {label}: {count}")


def main():
    setup_logging()
    commands = {
        "run": cmd_run,
        "ingest": cmd_ingest,
        "brief": cmd_brief,
        "preview": cmd_preview,
        "schedule": cmd_schedule,
        "stats": cmd_stats,
    }

    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        print(__doc__)
        print("Available commands:")
        for name, func in commands.items():
            print(f"  {name:12s} — {func.__doc__}")
        sys.exit(1)

    cmd = sys.argv[1]
    commands[cmd]()


if __name__ == "__main__":
    main()
