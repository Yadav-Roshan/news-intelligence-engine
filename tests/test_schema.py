"""Quick schema validation smoke test."""
from src.schemas import IntelligenceBrief, DataPoint, ImpactAnalysis, SourceMetadata

try:
    brief = IntelligenceBrief(
        headline="RBI cuts repo rate by 25 bps to 6.0% — signals accommodative stance",
        data_points=[
            DataPoint(
                metric_name="Repo Rate",
                value="6.0",
                unit="%",
                context="Cut by 25 bps from 6.25%",
            ),
            DataPoint(
                metric_name="CRR",
                value="4.0",
                unit="%",
                context="Unchanged",
            ),
        ],
        impact_analysis=ImpactAnalysis(
            impact_vector="Regulatory Compliance",
            affected_sectors=["BFSI", "Real Estate", "Auto"],
            affected_entities=["HDFC Bank", "SBI", "ICICI Bank"],
            geographic_scope="Pan-India",
        ),
        urgency_score=5,
        urgency_rationale="RBI rate cut is market-moving; banks must adjust MCLR within 30 days.",
        strategic_synthesis="The 25 bps repo rate cut to 6.0% will compress NIMs for banks but boost retail credit demand. Real estate developers in Tier-1 cities should prepare for increased housing loan applications under PMAY. Auto OEMs can expect 2-3% demand uplift.",
        verified_source_url="https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13344",
        source_metadata=SourceMetadata(
            source_name="RBI",
            source_type="Regulatory Circular",
            publication_date="2026-04-04",
        ),
        tags=["RBI", "Monetary Policy", "Rate Cut"],
        related_regulations=["RBI MPC Resolution April 2026"],
    )
    print("VALIDATION PASSED")
    print(f"  Headline: {brief.headline}")
    print(f"  Data points: {len(brief.data_points)}")
    print(f"  Urgency: {brief.urgency_score}")
    print(f"  JSON size: {len(brief.model_dump_json())} bytes")
except Exception as e:
    print(f"VALIDATION FAILED: {e}")
