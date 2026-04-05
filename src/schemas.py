"""
Pydantic v2 data models for the Intelligence Brief schema.
Enforces strict validation on every extracted insight.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# ──────────────────────────────────────────────
# Enums
# ──────────────────────────────────────────────
class MetricUnit(str, Enum):
    INR_CR = "₹ Cr"
    INR_LAKH_CR = "₹ Lakh Cr"
    USD_MN = "$ Mn"
    USD_BN = "$ Bn"
    PERCENT = "%"
    BPS = "bps"
    UNITS = "units"
    MN_TONNES = "Mn tonnes"
    DAYS = "days"
    RATIO = "ratio"
    OTHER = "other"


class ImpactVector(str, Enum):
    REGULATORY_COMPLIANCE = "Regulatory Compliance"
    COMPETITIVE_THREAT = "Competitive Threat"
    FINANCIAL_OPPORTUNITY = "Financial Opportunity"
    MACRO_RISK = "Macro-Risk"
    POLICY_TAILWIND = "Policy Tailwind"
    DEMAND_SIGNAL = "Demand Signal"


class SourceType(str, Enum):
    GOVERNMENT_GAZETTE = "Government Gazette"
    REGULATORY_CIRCULAR = "Regulatory Circular"
    PRESS_RELEASE = "Press Release"
    NEWS_REPORT = "News Report"
    EARNINGS_REPORT = "Earnings Report"
    INDUSTRY_REPORT = "Industry Report"


class GeographicScope(str, Enum):
    PAN_INDIA = "Pan-India"
    METRO_TIER1 = "Metro Tier-1"
    TIER2_3 = "Tier-2/3"
    STATE_SPECIFIC = "State-specific"
    GLOBAL_INDIA = "Global-India"


# ──────────────────────────────────────────────
# Sub-Models
# ──────────────────────────────────────────────
class DataPoint(BaseModel):
    """A single quantitative fact extracted from the source."""

    metric_name: str = Field(
        ...,
        description="e.g., 'Revenue', 'FDI Inflow', 'Repo Rate', 'Market Cap'",
    )
    value: str = Field(
        ...,
        description="Exact numeric value as stated. e.g., '4,500', '18', '6.5', or 'not disclosed'",
    )
    unit: MetricUnit = Field(
        ...,
        description="Standardized unit",
    )
    context: str = Field(
        ...,
        description="Qualifier: YoY, QoQ, MoM, etc. e.g., '18% YoY growth in Q3 FY26'",
    )
    comparison_baseline: Optional[str] = Field(
        None,
        description="What this is compared to. e.g., '₹3,800 Cr in Q3 FY25'",
    )
    period: Optional[str] = Field(
        None,
        description="Fiscal period: Q1 FY26, H1 FY26, CY2025, etc.",
    )


class ImpactAnalysis(BaseModel):
    """Classification of the news item's business impact."""

    impact_vector: ImpactVector
    affected_sectors: list[str] = Field(
        ...,
        description="e.g., ['BFSI', 'E-commerce', 'Automotive']",
    )
    affected_entities: list[str] = Field(
        default_factory=list,
        description="Specific companies/orgs. e.g., ['Reliance Retail', 'HDFC Bank']",
    )
    compliance_deadline: Optional[date] = Field(
        None,
        description="If regulatory: the compliance deadline.",
    )
    geographic_scope: Optional[GeographicScope] = None


class SourceMetadata(BaseModel):
    """Provenance information about the source."""

    source_name: str = Field(
        ...,
        description="e.g., 'RBI', 'Livemint', 'PIB'",
    )
    source_type: SourceType
    publication_date: Optional[date] = None
    author: Optional[str] = None
    circular_number: Optional[str] = Field(
        None,
        description="For regulatory sources: the circular/notification number",
    )
    raw_rss_url: Optional[str] = Field(
        None,
        description="The RSS feed URL this item came from",
    )
    ingestion_timestamp: Optional[datetime] = None
    wire_service: Optional[str] = Field(
        None,
        description="PTI, ANI, Reuters, etc. if agency copy",
    )
    access_note: Optional[str] = Field(
        None,
        description="e.g., 'paywalled — subscriber access required'",
    )


# ──────────────────────────────────────────────
# Main Model
# ──────────────────────────────────────────────
class IntelligenceBrief(BaseModel):
    """
    A single extracted intelligence insight from a news source.
    This is the core data unit of the system.
    """

    extraction_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="UUID v4 — unique per extracted insight",
    )
    extraction_timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="UTC timestamp of extraction",
    )
    headline: str = Field(
        ...,
        max_length=200,
        description="Concise, fact-dense headline. Should contain quantitative element.",
    )
    data_points: list[DataPoint] = Field(
        ...,
        min_length=1,
        description="Every quantitative fact extracted. At least one required.",
    )
    impact_analysis: ImpactAnalysis
    urgency_score: int = Field(
        ...,
        ge=1,
        le=5,
        description="1=Monitor to 5=CEO Brief / Immediate Action",
    )
    urgency_rationale: str = Field(
        ...,
        description="Why this urgency score was assigned.",
    )
    strategic_synthesis: str = Field(
        ...,
        min_length=50,
        max_length=600,
        description="The 'So What?' for an Indian CEO. Must reference India-specific constraints.",
    )
    verified_source_url: str = Field(
        ...,
        description="Exact URL from ingestion stream or 'NO_URL_PROVIDED'.",
    )
    source_metadata: SourceMetadata
    tags: list[str] = Field(
        default_factory=list,
        description="Freeform tags for cross-referencing.",
    )
    related_regulations: list[str] = Field(
        default_factory=list,
        description="e.g., ['GST Section 16(4)', 'SEBI LODR Reg 30']",
    )

    @field_validator("urgency_score")
    @classmethod
    def validate_urgency_range(cls, v: int) -> int:
        if not 1 <= v <= 5:
            raise ValueError(f"urgency_score must be 1-5, got {v}")
        return v

    @field_validator("verified_source_url")
    @classmethod
    def validate_source_url(cls, v: str) -> str:
        if v != "NO_URL_PROVIDED" and not v.startswith(("http://", "https://")):
            raise ValueError(
                f"verified_source_url must start with http(s):// or be 'NO_URL_PROVIDED', got: {v}"
            )
        return v


class SkippedArticle(BaseModel):
    """Returned by the LLM when an article has no business intelligence value."""

    extraction_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
    )
    skip: bool = True
    skip_reason: str = Field(
        ...,
        description="Why this article was skipped. e.g., 'non-business content'",
    )


class RawArticle(BaseModel):
    """An article as ingested from the RSS feed, before LLM processing."""

    article_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
    )
    source_name: str
    source_type: str
    source_url: str
    rss_feed_url: str
    title: str
    summary: str = ""
    full_text: str = ""
    publication_date: Optional[str] = None
    fetched_at: datetime = Field(default_factory=datetime.utcnow)

    # Pre-filter tags
    has_quant: bool = False
    has_regulatory: bool = False
    is_noise: bool = False

    @property
    def content_for_llm(self) -> str:
        """Best available content to send to the LLM."""
        text = self.full_text or self.summary or self.title
        # Cap at ~2000 chars to control token usage
        return text[:2000]

    @property
    def content_hash(self) -> str:
        """Hash for deduplication."""
        import hashlib
        raw = f"{self.title.lower().strip()}|{self.source_url}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]
