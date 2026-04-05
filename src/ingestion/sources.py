"""
RSS feed fetcher and SEBI circular scraper.
Handles all data ingestion from external sources.
"""

from __future__ import annotations

from loguru import logger
from datetime import datetime
from typing import Optional
from urllib.parse import quote_plus

import feedparser
import httpx
from bs4 import BeautifulSoup

from src.config import (
    GOOGLE_NEWS_QUERIES,
    GOOGLE_NEWS_RSS_TEMPLATE,
    RSS_SOURCES,
)
from src.schemas import RawArticle


def fetch_rss_feed(
    feed_url: str,
    source_name: str,
    source_type: str,
    max_items: int = 25,
) -> list[RawArticle]:
    """
    Fetch and parse a single RSS feed.
    Returns a list of RawArticle objects.
    """
    articles = []
    try:
        feed = feedparser.parse(feed_url)
        if feed.bozo and not feed.entries:
            logger.warning(f"[{source_name}] Feed error: {feed.bozo_exception}")
            return articles

        for entry in feed.entries[:max_items]:
            title = entry.get("title", "").strip()
            if not title:
                continue

            # Extract the link — handle Google News redirects
            link = entry.get("link", "")
            if "news.google.com" in link:
                # Google News wraps the real URL; the redirect is in the link itself
                link = _resolve_google_news_link(link) or link

            summary = entry.get("summary", entry.get("description", "")).strip()
            # Strip HTML from summary
            if summary:
                summary = BeautifulSoup(summary, "html.parser").get_text(
                    separator=" ", strip=True
                )

            pub_date = _parse_pub_date(entry)

            article = RawArticle(
                source_name=source_name,
                source_type=source_type,
                source_url=link,
                rss_feed_url=feed_url,
                title=title,
                summary=summary[:1500] if summary else "",
                publication_date=pub_date,
                fetched_at=datetime.utcnow(),
            )
            articles.append(article)

    except Exception as e:
        logger.error(f"[{source_name}] Failed to fetch RSS: {e}")

    logger.info(f"[{source_name}] Fetched {len(articles)} articles from RSS")
    return articles


def fetch_all_rss_sources() -> list[RawArticle]:
    """Fetch from all configured RSS sources."""
    all_articles = []

    # Direct RSS feeds
    for name, cfg in RSS_SOURCES.items():
        articles = fetch_rss_feed(
            feed_url=cfg["url"],
            source_name=name,
            source_type=cfg["source_type"],
        )
        all_articles.extend(articles)

    # Google News RSS queries
    for category, cfg in GOOGLE_NEWS_QUERIES.items():
        query_encoded = quote_plus(cfg["query"])
        feed_url = GOOGLE_NEWS_RSS_TEMPLATE.format(query=query_encoded)
        articles = fetch_rss_feed(
            feed_url=feed_url,
            source_name=f"Google News - {category}",
            source_type="News Report",
            max_items=15,
        )
        all_articles.extend(articles)

    logger.info(f"Total articles fetched from all sources: {len(all_articles)}")
    return all_articles


def scrape_sebi_circulars(max_items: int = 20) -> list[RawArticle]:
    """
    Scrape SEBI circulars listing page.
    Falls back gracefully if the page structure changes.
    """
    url = (
        "https://www.sebi.gov.in/sebiweb/home/HomeAction.do"
        "?doListingAll=yes&sid=1&ssid=7&smid=0"
    )
    articles = []

    try:
        headers = {
            "User-Agent": (
                "NewsShorts-IntelligenceBot/1.0 "
                "(business-intelligence-aggregator; contact: admin@example.com)"
            ),
        }
        resp = httpx.get(url, headers=headers, timeout=30, follow_redirects=True)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        # SEBI uses DataTables — look for the table rows
        rows = soup.select("table tbody tr")
        if not rows:
            # Fallback: try finding links in the main content area
            rows = soup.select(".content-area tr, #example tbody tr")

        for row in rows[:max_items]:
            cells = row.find_all("td")
            if len(cells) < 2:
                continue

            # Date is usually first cell, title+link in second
            date_text = cells[0].get_text(strip=True)
            link_tag = cells[1].find("a") if len(cells) > 1 else None

            if not link_tag:
                continue

            title = link_tag.get_text(strip=True)
            href = link_tag.get("href", "")
            if href and not href.startswith("http"):
                href = f"https://www.sebi.gov.in{href}"

            article = RawArticle(
                source_name="SEBI",
                source_type="Regulatory Circular",
                source_url=href,
                rss_feed_url=url,
                title=title,
                summary=title,  # SEBI listings don't have summaries
                publication_date=date_text,
                fetched_at=datetime.utcnow(),
            )
            articles.append(article)

    except Exception as e:
        logger.error(f"[SEBI] Scraping failed: {e}")

    logger.info(f"[SEBI] Scraped {len(articles)} circulars")
    return articles


def fetch_all_sources() -> list[RawArticle]:
    """Master function: fetch from ALL sources (RSS + SEBI scraper)."""
    articles = fetch_all_rss_sources()
    articles.extend(scrape_sebi_circulars())
    return articles


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────
def _resolve_google_news_link(google_url: str) -> Optional[str]:
    """
    Attempt to resolve a Google News redirect URL to the actual publisher URL.
    Does a HEAD request with redirect following.
    """
    try:
        resp = httpx.head(
            google_url,
            follow_redirects=True,
            timeout=10,
            headers={"User-Agent": "NewsShorts-Bot/1.0"},
        )
        final_url = str(resp.url)
        if "news.google.com" not in final_url:
            return final_url
    except Exception:
        pass
    return None


def _parse_pub_date(entry: dict) -> Optional[str]:
    """Extract and normalize publication date from an RSS entry."""
    for field in ("published", "updated", "created"):
        val = entry.get(field)
        if val:
            try:
                # feedparser provides time structs
                ts = entry.get(f"{field}_parsed")
                if ts:
                    dt = datetime(*ts[:6])
                    return dt.strftime("%Y-%m-%d")
            except Exception:
                pass
            return val[:10] if len(val) >= 10 else val
    return None
