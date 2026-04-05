"""
Daily Intelligence Brief — Email generator and Gmail SMTP sender.
Renders the Jinja2 HTML template and sends personalized briefs to each team member.
"""

from __future__ import annotations

import json
from loguru import logger
import smtplib
from datetime import date, datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from src.config import (
    GMAIL_ADDRESS,
    GMAIL_APP_PASSWORD,
    SMTP_PORT,
    SMTP_SERVER,
    TEMPLATE_DIR,
    USER_PROFILES_PATH,
)
from src.schemas import IntelligenceBrief
from src.storage.database import get_todays_briefs


# Jinja2 environment
_jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
    autoescape=True,
)


def render_brief_html(
    briefs: list[IntelligenceBrief],
    recipient_name: str = "Team",
) -> str:
    """
    Render the Daily Intelligence Brief as HTML.
    Groups briefs by urgency score for visual hierarchy.
    """
    template = _jinja_env.get_template("daily_brief.html")

    briefs_5 = [b for b in briefs if b.urgency_score == 5]
    briefs_4 = [b for b in briefs if b.urgency_score == 4]
    briefs_3 = [b for b in briefs if b.urgency_score == 3]
    briefs_low = [b for b in briefs if b.urgency_score <= 2]

    # Collect unique source names
    source_names = set()
    for b in briefs:
        source_names.add(b.source_metadata.source_name)

    html = template.render(
        date_str=date.today().strftime("%B %d, %Y"),
        recipient_name=recipient_name,
        total_count=len(briefs),
        critical_count=len(briefs_5),
        high_count=len(briefs_4) + len(briefs_5),
        briefs_5=briefs_5,
        briefs_4=briefs_4,
        briefs_3=briefs_3,
        briefs_low=briefs_low,
        source_count=len(source_names),
        generation_time=datetime.now().strftime("%I:%M %p IST"),
    )

    return html


def send_brief_email(
    recipient_email: str,
    recipient_name: str,
    html_content: str,
) -> bool:
    """Send the rendered brief via Gmail SMTP."""
    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
        logger.error("Gmail credentials not configured — cannot send email")
        return False

    msg = MIMEMultipart("alternative")
    msg["From"] = f"NewsShorts Intelligence <{GMAIL_ADDRESS}>"
    msg["To"] = recipient_email
    msg["Subject"] = (
        f"📊 Daily Intelligence Brief — {date.today().strftime('%b %d, %Y')}"
    )

    # Plain text fallback
    plain_text = (
        f"Daily Intelligence Brief — {date.today().strftime('%B %d, %Y')}\n\n"
        f"Hi {recipient_name},\n\n"
        "Your intelligence brief is ready. Please view this email in an HTML-capable client.\n\n"
        "— NewsShorts Intelligence Engine"
    )

    msg.attach(MIMEText(plain_text, "plain"))
    msg.attach(MIMEText(html_content, "html"))

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
            server.send_message(msg)

        logger.info(f"Brief sent to {recipient_name} <{recipient_email}>")
        return True

    except smtplib.SMTPAuthenticationError:
        logger.error(
            "Gmail authentication failed. Ensure you're using an App Password, "
            "not your account password. See: https://support.google.com/accounts/answer/185833"
        )
        return False
    except Exception as e:
        logger.error(f"Failed to send email to {recipient_email}: {e}")
        return False


def send_daily_briefs() -> dict:
    """
    Master function: render and send personalized briefs to all team members.
    Reads user_profiles.json for per-user sector filters and urgency thresholds.
    """
    # Load user profiles
    profiles = _load_user_profiles()
    if not profiles:
        logger.warning("No user profiles found — falling back to all recipients")
        # Fallback: send unfiltered brief to BRIEF_RECIPIENTS
        from src.config import BRIEF_RECIPIENTS
        profiles = [
            {"name": f"User {i+1}", "email": email, "sector_filters": ["all"], "min_urgency": 1}
            for i, email in enumerate(BRIEF_RECIPIENTS)
        ]

    results = {"sent": 0, "failed": 0, "details": []}

    for profile in profiles:
        name = profile.get("name", "Team Member")
        email = profile.get("email", "")
        sector_filters = profile.get("sector_filters", ["all"])
        min_urgency = profile.get("min_urgency", 1)

        if not email:
            logger.warning(f"Skipping user {name} — no email configured")
            continue

        # Get filtered briefs for this user
        briefs = get_todays_briefs(
            min_urgency=min_urgency,
            sector_filter=sector_filters,
        )

        if not briefs:
            logger.info(f"No briefs for {name} after filtering — skipping email")
            results["details"].append({
                "name": name,
                "email": email,
                "status": "skipped",
                "reason": "no briefs after filtering",
            })
            continue

        # Render personalized HTML
        html = render_brief_html(briefs, recipient_name=name)

        # Send
        success = send_brief_email(email, name, html)

        if success:
            results["sent"] += 1
            results["details"].append({
                "name": name,
                "email": email,
                "status": "sent",
                "brief_count": len(briefs),
            })
        else:
            results["failed"] += 1
            results["details"].append({
                "name": name,
                "email": email,
                "status": "failed",
            })

    logger.info(
        f"Daily brief distribution: {results['sent']} sent, {results['failed']} failed"
    )
    return results


def generate_preview_html() -> str:
    """
    Generate a preview of today's brief as HTML (for local testing).
    Returns the rendered HTML string.
    """
    briefs = get_todays_briefs()
    if not briefs:
        return "<h1>No briefs available for today</h1>"
    return render_brief_html(briefs, recipient_name="Preview")


def _load_user_profiles() -> list[dict]:
    """Load user profiles from JSON file."""
    try:
        with open(USER_PROFILES_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("users", [])
    except FileNotFoundError:
        logger.warning(f"User profiles not found at {USER_PROFILES_PATH}")
        return []
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in user profiles: {e}")
        return []
