from datetime import datetime, timezone
from typing import Any, Dict
from sqlalchemy.orm import Session

from app.models.models import (
    AISettings,
    ApplicationTracking,
    ATSReport,
    Job,
    JobDescription,
    JobRequirement,
    MarketInsight,
    MasterResume,
    ResumeChange,
    ResumeVersion,
    SkillProfile,
    User,
)


def export_full_backup(db: Session) -> Dict[str, Any]:
    """Export all local SQLite data into a portable JSON backup bundle."""
    users = db.query(User).all()
    masters = db.query(MasterResume).all()
    jobs = db.query(Job).all()
    versions = db.query(ResumeVersion).all()
    ats_reports = db.query(ATSReport).all()
    insights = db.query(MarketInsight).all()
    skills = db.query(SkillProfile).all()
    settings = db.query(AISettings).first()

    return {
        "backup_version": "1.0.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "users": [
            {"id": u.id, "name": u.name, "email": u.email, "headline": u.headline}
            for u in users
        ],
        "master_resumes": [
            {
                "id": m.id,
                "user_id": m.user_id,
                "profile_name": m.profile_name,
                "is_active": m.is_active,
                "original_filename": m.original_filename,
                "file_type": m.file_type,
                "raw_text": m.raw_text,
                "structured_data": m.structured_data,
                "version": m.version,
            }
            for m in masters
        ],
        "jobs": [
            {
                "id": j.id,
                "user_id": j.user_id,
                "company_name": j.company_name,
                "job_title": j.job_title,
                "job_url": j.job_url,
                "location": j.location,
                "work_mode": j.work_mode,
                "status": j.status,
                "match_percentage": j.match_percentage,
                "ats_score": j.ats_score,
                "match_report": j.match_report,
                "description": j.job_description.raw_text if j.job_description else "",
                "requirements": {
                    "required_experience": j.requirements.required_experience,
                    "seniority_level": j.requirements.seniority_level,
                    "required_skills": j.requirements.required_skills,
                    "preferred_skills": j.requirements.preferred_skills,
                    "technical_stack": j.requirements.technical_stack,
                    "responsibilities": j.requirements.responsibilities,
                    "education_requirements": j.requirements.education_requirements,
                    "industry_knowledge": j.requirements.industry_knowledge,
                    "soft_skills": j.requirements.soft_skills,
                    "important_keywords": j.requirements.important_keywords,
                    "ats_keywords": j.requirements.ats_keywords,
                    "expected_qualifications": j.requirements.expected_qualifications,
                    "categorized_keywords": j.requirements.categorized_keywords,
                }
                if j.requirements
                else None,
            }
            for j in jobs
        ],
        "resume_versions": [
            {
                "id": rv.id,
                "master_resume_id": rv.master_resume_id,
                "master_resume_version": rv.master_resume_version,
                "job_id": rv.job_id,
                "version_name": rv.version_name,
                "optimization_mode": rv.optimization_mode,
                "template_name": rv.template_name,
                "template_config": rv.template_config,
                "structured_content": rv.structured_content,
                "missing_info_flags": rv.missing_info_flags,
                "ats_score": rv.ats_score,
                "match_percentage": rv.match_percentage,
                "is_approved": rv.is_approved,
                "changes": [
                    {
                        "section": c.section,
                        "item_key": c.item_key,
                        "change_type": c.change_type,
                        "original_text": c.original_text,
                        "proposed_text": c.proposed_text,
                        "final_text": c.final_text,
                        "reason": c.reason,
                        "keywords_added": c.keywords_added,
                        "status": c.status,
                    }
                    for c in rv.changes
                ],
            }
            for rv in versions
        ],
        "ats_reports": [
            {
                "job_id": r.job_id,
                "resume_version_id": r.resume_version_id,
                "overall_score": r.overall_score,
                "category_scores": r.category_scores,
                "matched_keywords": r.matched_keywords,
                "missing_keywords": r.missing_keywords,
                "formatting_issues": r.formatting_issues,
                "checks_detail": r.checks_detail,
                "recommendations": r.recommendations,
            }
            for r in ats_reports
        ],
        "market_insights": [
            {
                "job_id": mi.job_id,
                "target_role": mi.target_role,
                "industry": mi.industry,
                "research_mode": mi.research_mode,
                "trending_skills": mi.trending_skills,
                "in_demand_technologies": mi.in_demand_technologies,
                "missing_from_master": mi.missing_from_master,
                "possessed_skills": mi.possessed_skills,
                "under_described_skills": mi.under_described_skills,
                "recommended_learning": mi.recommended_learning,
                "portfolio_project_suggestions": mi.portfolio_project_suggestions,
                "career_progression": mi.career_progression,
                "matching_job_titles": mi.matching_job_titles,
                "market_relevance_summary": mi.market_relevance_summary,
                "sources": mi.sources,
            }
            for mi in insights
        ],
        "skill_profiles": [
            {
                "skill_name": sp.skill_name,
                "category": sp.category,
                "status": sp.status,
                "priority": sp.priority,
                "evidence": sp.evidence,
                "recommendation": sp.recommendation,
            }
            for sp in skills
        ],
        "ai_settings": {
            "provider": settings.provider,
            "ollama_base_url": settings.ollama_base_url,
            "ollama_model": settings.ollama_model,
            "openai_model": settings.openai_model,
            "enable_market_research": settings.enable_market_research,
            "default_optimization_mode": settings.default_optimization_mode,
            "default_template": settings.default_template,
        }
        if settings
        else None,
    }


def restore_full_backup(db: Session, payload: Dict[str, Any]) -> Dict[str, int]:
    """Restore a local JSON backup into SQLite safely."""
    # Clear existing records in dependency order
    db.query(ResumeChange).delete()
    db.query(ATSReport).delete()
    db.query(ResumeVersion).delete()
    db.query(ApplicationTracking).delete()
    db.query(MarketInsight).delete()
    db.query(JobRequirement).delete()
    db.query(JobDescription).delete()
    db.query(Job).delete()
    db.query(MasterResume).delete()
    db.query(SkillProfile).delete()
    db.query(User).delete()
    db.commit()

    user_map: Dict[int, int] = {}
    for u in payload.get("users", []) or [{"id": 1, "name": "Local User"}]:
        user = User(name=u.get("name", "Local User"), email=u.get("email"), headline=u.get("headline"))
        db.add(user)
        db.flush()
        user_map[u.get("id", 1)] = user.id

    default_uid = next(iter(user_map.values()))
    master_map: Dict[int, int] = {}
    for m in payload.get("master_resumes", []):
        mr = MasterResume(
            user_id=user_map.get(m.get("user_id"), default_uid),
            profile_name=m.get("profile_name", "Primary Master Resume"),
            is_active=m.get("is_active", True),
            original_filename=m.get("original_filename"),
            file_type=m.get("file_type"),
            raw_text=m.get("raw_text"),
            structured_data=m.get("structured_data", {}),
            version=m.get("version", 1),
        )
        db.add(mr)
        db.flush()
        master_map[m.get("id")] = mr.id

    job_map: Dict[int, int] = {}
    for j in payload.get("jobs", []):
        job = Job(
            user_id=user_map.get(j.get("user_id"), default_uid),
            company_name=j["company_name"],
            job_title=j["job_title"],
            job_url=j.get("job_url"),
            location=j.get("location"),
            work_mode=j.get("work_mode", "remote"),
            status=j.get("status", "Analyzed"),
            match_percentage=j.get("match_percentage"),
            ats_score=j.get("ats_score"),
            match_report=j.get("match_report"),
        )
        db.add(job)
        db.flush()
        job_map[j.get("id")] = job.id
        if j.get("description"):
            db.add(JobDescription(job_id=job.id, raw_text=j["description"], sanitized_text=j["description"]))
        if j.get("requirements"):
            req = j["requirements"]
            db.add(JobRequirement(job_id=job.id, **req))

    for rv in payload.get("resume_versions", []):
        new_job_id = job_map.get(rv.get("job_id"))
        if not new_job_id:
            continue
        ver = ResumeVersion(
            master_resume_id=master_map.get(rv.get("master_resume_id")),
            master_resume_version=rv.get("master_resume_version", 1),
            job_id=new_job_id,
            version_name=rv.get("version_name", "Restored Resume"),
            optimization_mode=rv.get("optimization_mode", "balanced"),
            template_name=rv.get("template_name", "modern_professional"),
            template_config=rv.get("template_config", {}),
            structured_content=rv.get("structured_content", {}),
            missing_info_flags=rv.get("missing_info_flags", []),
            ats_score=rv.get("ats_score"),
            match_percentage=rv.get("match_percentage"),
            is_approved=rv.get("is_approved", False),
        )
        db.add(ver)
        db.flush()
        for c in rv.get("changes", []):
            db.add(ResumeChange(resume_version_id=ver.id, **c))

    if payload.get("ai_settings"):
        s = payload["ai_settings"]
        cur = db.query(AISettings).first()
        if not cur:
            cur = AISettings()
            db.add(cur)
        for k, v in s.items():
            if hasattr(cur, k):
                setattr(cur, k, v)

    db.commit()
    return {
        "master_resumes": len(master_map),
        "jobs": len(job_map),
        "resume_versions": len(payload.get("resume_versions", [])),
    }
