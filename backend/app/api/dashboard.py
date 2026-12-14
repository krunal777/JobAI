from datetime import datetime, timedelta, timezone
from typing import Dict
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.models import ATSReport, Job, MasterResume, ResumeVersion, SkillProfile

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard_summary(db: Session = Depends(get_db)):
    jobs = db.query(Job).order_by(Job.created_at.desc()).all()
    versions = db.query(ResumeVersion).order_by(ResumeVersion.created_at.desc()).all()
    reports = db.query(ATSReport).all()
    skills = db.query(SkillProfile).all()
    active_master = db.query(MasterResume).filter(MasterResume.is_active == True).first()  # noqa: E712

    total_jobs = len(jobs)
    total_resumes = len(versions)
    ats_scores = [v.ats_score for v in versions if v.ats_score is not None] or [r.overall_score for r in reports]
    avg_ats = round(sum(ats_scores) / len(ats_scores), 1) if ats_scores else 0.0
    shortlisted = sum(1 for j in jobs if j.status in ("Shortlisted", "Interview", "Offer"))

    # Weekly optimization activity (last 7 days)
    today = datetime.now(timezone.utc).date()
    day_map: Dict[str, Dict[str, int]] = {}
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        label = d.strftime("%a")
        day_map[d.isoformat()] = {"day": label, "date": d.isoformat(), "jobs_analyzed": 0, "resumes_generated": 0}

    for j in jobs:
        if j.created_at:
            iso = j.created_at.date().isoformat()
            if iso in day_map:
                day_map[iso]["jobs_analyzed"] += 1
    for v in versions:
        if v.created_at:
            iso = v.created_at.date().isoformat()
            if iso in day_map:
                day_map[iso]["resumes_generated"] += 1

    recent_jobs = [
        {
            "id": j.id,
            "company_name": j.company_name,
            "job_title": j.job_title,
            "status": j.status,
            "match_percentage": j.match_percentage,
            "ats_score": j.ats_score,
            "work_mode": j.work_mode,
            "date_analyzed": j.date_analyzed.isoformat() if j.date_analyzed else None,
        }
        for j in jobs[:6]
    ]

    latest_resumes = [
        {
            "id": v.id,
            "job_id": v.job_id,
            "version_name": v.version_name,
            "optimization_mode": v.optimization_mode,
            "template_name": v.template_name,
            "ats_score": v.ats_score,
            "match_percentage": v.match_percentage,
            "is_approved": v.is_approved,
            "created_at": v.created_at.isoformat() if v.created_at else None,
        }
        for v in versions[:5]
    ]

    skills_improvement = [
        {
            "skill_name": s.skill_name,
            "status": s.status,
            "priority": s.priority,
            "evidence": s.evidence,
            "recommendation": s.recommendation,
        }
        for s in skills
        if s.status in ("under_described", "needs_improvement")
    ]

    recommended_skills = [
        {
            "skill_name": s.skill_name,
            "status": s.status,
            "priority": s.priority,
            "evidence": s.evidence,
            "recommendation": s.recommendation,
        }
        for s in skills
        if s.status == "recommended_to_learn"
    ]

    return {
        "metrics": {
            "total_jobs_analyzed": total_jobs,
            "total_resumes_generated": total_resumes,
            "average_ats_score": avg_ats,
            "shortlisted_jobs": shortlisted,
        },
        "active_master_resume": {
            "id": active_master.id,
            "profile_name": active_master.profile_name,
            "version": active_master.version,
            "updated_at": active_master.updated_at.isoformat(),
        }
        if active_master
        else None,
        "weekly_activity": list(day_map.values()),
        "recent_jobs": recent_jobs,
        "latest_resumes": latest_resumes,
        "skills_needing_improvement": skills_improvement,
        "recommended_career_skills": recommended_skills,
    }
