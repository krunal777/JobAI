from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.provider import get_ai_provider
from app.db.database import get_db
from app.models.models import AISettings, Job, MarketInsight, MasterResume
from app.schemas.schemas import MarketResearchRequest
from app.services.market_research import build_career_skill_profiles, generate_market_insights

router = APIRouter(prefix="/market", tags=["Market Insights & Career Recommendations"])


@router.get("/insights")
def list_market_insights(db: Session = Depends(get_db)):
    items = db.query(MarketInsight).order_by(MarketInsight.created_at.desc()).all()
    return [
        {
            "id": m.id,
            "job_id": m.job_id,
            "target_role": m.target_role,
            "industry": m.industry,
            "research_mode": m.research_mode,
            "trending_skills": m.trending_skills,
            "in_demand_technologies": m.in_demand_technologies,
            "missing_from_master": m.missing_from_master,
            "possessed_skills": m.possessed_skills,
            "under_described_skills": m.under_described_skills,
            "recommended_learning": m.recommended_learning,
            "portfolio_project_suggestions": m.portfolio_project_suggestions,
            "career_progression": m.career_progression,
            "matching_job_titles": m.matching_job_titles,
            "market_relevance_summary": m.market_relevance_summary,
            "sources": m.sources,
            "research_date": m.research_date.isoformat() if m.research_date else None,
        }
        for m in items
    ]


@router.post("/insights")
def run_market_research(payload: MarketResearchRequest, db: Session = Depends(get_db)):
    master = (
        db.query(MasterResume).filter(MasterResume.id == payload.master_resume_id).first()
        if payload.master_resume_id
        else db.query(MasterResume).filter(MasterResume.is_active == True).first()  # noqa: E712
    )
    if not master:
        raise HTTPException(status_code=400, detail="Master resume required for personalized market comparison.")

    ai_cfg = db.query(AISettings).first()
    enable_web = payload.use_web_search if payload.use_web_search is not None else bool(ai_cfg and ai_cfg.enable_market_research)

    res = generate_market_insights(
        target_role=payload.target_role,
        industry=payload.industry or "Software & Technology",
        resume_data=master.structured_data,
        enable_web_search=enable_web,
        ai_provider=get_ai_provider(ai_cfg),
    )

    record = MarketInsight(
        job_id=payload.job_id,
        target_role=res["target_role"],
        industry=res["industry"],
        research_mode=res["research_mode"],
        trending_skills=res["trending_skills"],
        in_demand_technologies=res["in_demand_technologies"],
        missing_from_master=res["missing_from_master"],
        possessed_skills=res["possessed_skills"],
        under_described_skills=res["under_described_skills"],
        recommended_learning=res["recommended_learning"],
        portfolio_project_suggestions=res["portfolio_project_suggestions"],
        career_progression=res["career_progression"],
        matching_job_titles=res["matching_job_titles"],
        market_relevance_summary=res["market_relevance_summary"],
        sources=res["sources"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "id": record.id,
        **res,
    }


@router.get("/career-recommendations")
def get_career_recommendations(db: Session = Depends(get_db)):
    master = db.query(MasterResume).filter(MasterResume.is_active == True).first()  # noqa: E712
    if not master:
        return {"skill_profiles": [], "matching_titles": [], "portfolio_projects": []}

    jobs = db.query(Job).all()
    gap_counter: Counter = Counter()
    for j in jobs:
        if j.match_report and isinstance(j.match_report, dict):
            for miss in j.match_report.get("missing_requirements", []):
                gap_counter[miss] += 1

    profiles = build_career_skill_profiles(master.structured_data, dict(gap_counter))
    latest_insight = db.query(MarketInsight).order_by(MarketInsight.created_at.desc()).first()

    return {
        "skill_profiles": profiles,
        "matching_titles": latest_insight.matching_job_titles if latest_insight else [],
        "portfolio_projects": latest_insight.portfolio_project_suggestions if latest_insight else [],
        "career_progression": latest_insight.career_progression if latest_insight else [],
    }
