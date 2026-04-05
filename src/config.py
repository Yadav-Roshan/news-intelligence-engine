"""
Configuration module for the Strategic Intelligence Engine.
All settings, constants, and source definitions.
"""

from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    openrouter_api_key: str = Field(default="", validation_alias="OPENROUTER_API_KEY")
    gmail_address: str = Field(default="", validation_alias="GMAIL_ADDRESS")
    gmail_app_password: str = Field(default="", validation_alias="GMAIL_APP_PASSWORD")
    brief_recipients: str = Field(default="", validation_alias="BRIEF_RECIPIENTS")
    brief_send_hour: int = Field(default=6, validation_alias="BRIEF_SEND_HOUR", ge=0, le=23)
    brief_send_minute: int = Field(default=30, validation_alias="BRIEF_SEND_MINUTE", ge=0, le=59)

settings = AppSettings()

# ──────────────────────────────────────────────
# Paths
# ──────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
JSONL_DIR = DATA_DIR / "briefs"
DB_PATH = DATA_DIR / "intelligence.db"
TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
USER_PROFILES_PATH = BASE_DIR / "user_profiles.json"
LOGS_DIR = BASE_DIR / "logs"

# Ensure directories exist
DATA_DIR.mkdir(exist_ok=True, parents=True)
JSONL_DIR.mkdir(exist_ok=True, parents=True)
TEMPLATE_DIR.mkdir(exist_ok=True, parents=True)
LOGS_DIR.mkdir(exist_ok=True, parents=True)

# ──────────────────────────────────────────────
# OpenRouter (Qwen 3.6 Plus)
# ──────────────────────────────────────────────
OPENROUTER_API_KEY = settings.openrouter_api_key
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
LLM_MODEL = "qwen/qwen3.6-plus:free"
LLM_MAX_TOKENS = 8192
LLM_TEMPERATURE = 0.15  # Low temp for factual extraction

# ──────────────────────────────────────────────
# Gmail SMTP
# ──────────────────────────────────────────────
GMAIL_ADDRESS = settings.gmail_address
GMAIL_APP_PASSWORD = settings.gmail_app_password
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

BRIEF_RECIPIENTS = [
    r.strip()
    for r in settings.brief_recipients.split(",")
    if r.strip()
]

# ──────────────────────────────────────────────
# Scheduling (IST)
# ──────────────────────────────────────────────
BRIEF_SEND_HOUR = settings.brief_send_hour
BRIEF_SEND_MINUTE = settings.brief_send_minute
FETCH_INTERVAL_MINUTES = 240  # 4 hours default

# ──────────────────────────────────────────────
# RSS Source Registry
# ──────────────────────────────────────────────
RSS_SOURCES = {
    # ── Government / Regulatory ──
    "PIB Press Releases": {
        "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=20",
        "source_type": "Government Gazette",
        "refresh_minutes": 240,
        "priority": "high",
    },
    "RBI Notifications": {
        "url": "https://www.rbi.org.in/notifications_rss.xml",
        "source_type": "Regulatory Circular",
        "refresh_minutes": 240,
        "priority": "high",
    },
    "RBI Press Releases": {
        "url": "https://www.rbi.org.in/pressreleases_rss.xml",
        "source_type": "Press Release",
        "refresh_minutes": 240,
        "priority": "high",
    },
    "RBI Speeches": {
        "url": "https://www.rbi.org.in/speeches_rss.xml",
        "source_type": "Press Release",
        "refresh_minutes": 480,
        "priority": "medium",
    },

    # ── Indian Business Newspapers ──
    "Livemint - Companies": {
        "url": "https://www.livemint.com/rss/companies",
        "source_type": "News Report",
        "refresh_minutes": 240,
        "priority": "high",
    },
    "Livemint - Markets": {
        "url": "https://www.livemint.com/rss/markets",
        "source_type": "News Report",
        "refresh_minutes": 240,
        "priority": "high",
    },
    "Livemint - Latest": {
        "url": "https://www.livemint.com/rss/news",
        "source_type": "News Report",
        "refresh_minutes": 240,
        "priority": "medium",
    },
    "Business Standard - Latest": {
        "url": "https://www.business-standard.com/rss/latest.rss",
        "source_type": "News Report",
        "refresh_minutes": 240,
        "priority": "medium",
    },
    "Business Standard - Top Stories": {
        "url": "https://www.business-standard.com/rss/home_page_top_stories.rss",
        "source_type": "News Report",
        "refresh_minutes": 240,
        "priority": "high",
    },
    "Economic Times - Top Stories": {
        "url": "https://economictimes.indiatimes.com/rssfeedstopstories.cms",
        "source_type": "News Report",
        "refresh_minutes": 240,
        "priority": "high",
    },
}

# ── Google News RSS - Precision Queries ──
GOOGLE_NEWS_QUERIES = {
    "RBI Policy": {
        "query": 'RBI circular OR "monetary policy" OR "repo rate" OR CRR OR SLR',
        "refresh_minutes": 240,
        "priority": "high",
    },
    "SEBI Regulatory": {
        "query": 'SEBI circular OR "market regulation" OR "FPI disclosure" OR "listing obligations"',
        "refresh_minutes": 360,
        "priority": "high",
    },
    "GST Council": {
        "query": '"GST Council" OR "GST rate" OR "input tax credit" OR "e-invoice" OR GSTR',
        "refresh_minutes": 360,
        "priority": "high",
    },
    "Quick Commerce": {
        "query": 'Blinkit OR Zepto OR "Swiggy Instamart" OR "quick commerce" OR "dark store" revenue OR GMV OR funding',
        "refresh_minutes": 480,
        "priority": "medium",
    },
    "E-Commerce Wars": {
        "query": '"Reliance Retail" OR "Tata Digital" OR Flipkart OR Meesho "market share" OR revenue OR acquisition',
        "refresh_minutes": 480,
        "priority": "medium",
    },
    "FDI / Funding": {
        "query": 'India FDI OR "Series A" OR "Series B" OR acquisition OR IPO crore OR million OR billion',
        "refresh_minutes": 360,
        "priority": "medium",
    },
    "CAPEX Announcements": {
        "query": 'India capex OR "capital expenditure" OR plant OR facility OR PLI crore OR investment',
        "refresh_minutes": 480,
        "priority": "medium",
    },
    "Quarterly Results": {
        "query": '"quarterly results" OR "Q4 results" OR EBITDA OR PAT India crore',
        "refresh_minutes": 240,
        "priority": "high",
    },
}

GOOGLE_NEWS_RSS_TEMPLATE = (
    "https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
)

# ──────────────────────────────────────────────
# Pre-filter Settings
# ──────────────────────────────────────────────
NOISE_KEYWORDS = [
    "cricket", "bollywood", "ipl", "entertainment", "celebrity",
    "horoscope", "weather forecast", "recipe", "lifestyle",
    "zodiac", "astrology", "sports score", "movie review",
    "web series", "ott release", "wedding", "fashion week",
]

QUANT_PATTERNS = [
    r"₹[\d,]+",            # ₹4,500
    r"Rs\.?\s*[\d,]+",     # Rs 4,500 or Rs. 4,500
    r"INR\s*[\d,]+",       # INR 4500
    r"\$[\d,]+",           # $50
    r"\d+\.?\d*\s*%",      # 18% or 18.5%
    r"\d+\s*(?:bps|basis\s*points)",  # 25 bps
    r"\d+\.?\d*\s*(?:Cr|Lakh\s*Cr|crore|lakh\s*crore)", # 4500 Cr
    r"(?:YoY|QoQ|MoM|CAGR)",  # Growth qualifiers
]

REGULATORY_KEYWORDS = [
    "circular", "notification", "gazette", "compliance",
    "regulation", "amendment", "directive", "SEBI", "RBI",
    "GST", "FEMA", "PLI", "DPIIT", "customs duty",
    "income tax", "TDS", "TCS",
]

# Minimum article length (chars) to process
MIN_ARTICLE_LENGTH = 100

# Deduplication
DEDUP_WINDOW_HOURS = 72
DEDUP_SIMILARITY_THRESHOLD = 0.70  # Jaccard for fuzzy match

# Extraction batching
LLM_BATCH_SIZE = 5  # Articles per LLM call
