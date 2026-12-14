from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.provider import LocalSmartProvider
from app.db.database import get_db
from app.models.models import ATSReport, Job, MasterResume, ResumeVersion
from app.schemas.schemas import ATSAnalyzeRequest
from app.services.ats_analyzer import run_ats_analysis
from app.services.job_analyzer import heuristic_analyze_job

router = APIRouter(prefix="/ats", tags=["ATS Analyzer"])


@router.get("/reports")
def list_ats_reports(db: Session = Depends(get_db)):
    reports = db.query(ATSReport).order_by(ATSReport.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "job_id": r.job_id,
            "resume_version_id": r.resume_version_id,
            "overall_score": r.overall_score,
            "category_scores": r.category_scores,
            "matched_keywords": r.matched_keywords,
            "missing_keywords": r.missing_keywords,
            "formatting_issues": r.formatting_issues,
            "checks_detail": r.checks_detail,
            "recommendations": r.recommendations,
            "disclaimer": r.disclaimer,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in reports
    ]


@router.post("/analyze")
def analyze_ats(payload: ATSAnalyzeRequest, db: Session = Depends(get_db)):
    resume_data = None
    pdf_path = None
    tmpl_cfg = None
    job = None

    if payload.resume_version_id:
        ver = db.query(ResumeVersion).filter(ResumeVersion.id == payload.resume_version_id).first()
        if not ver:
            raise HTTPException(status_code=404, detail="Resume version not found")
        resume_data = ver.structured_content
        pdf_path = ver.pdf_path
        tmpl_cfg = ver.template_config
        if ver.job_id and not payload.job_id:
            job = ver.job
    elif payload.job_id:
        job_row = db.query(Job).filter(Job.id == payload.job_id).first()
        if job_row and job_row.active_version_id:
            ver = db.query(ResumeVersion).filter(ResumeVersion.id == job_row.active_version_id).first()
            if ver:
                resume_data = ver.structured_content
                pdf_path = ver.pdf_path
                tmpl_cfg = ver.template_config
                payload.resume_version_id = ver.id

    if not resume_data:
        master = (
            db.query(MasterResume).filter(MasterResume.id == payload.master_resume_id).first()
            if payload.master_resume_id
            else db.query(MasterResume).filter(MasterResume.is_active == True).first()  # noqa: E712
        )
        if not master:
            raise HTTPException(status_code=400, detail="No resume found to analyze")
        resume_data = master.structured_data

    if payload.job_id:
        job = db.query(Job).filter(Job.id == payload.job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

    if payload.custom_job_description and payload.custom_job_description.strip():
        req_dict = heuristic_analyze_job(payload.custom_job_description, "Target Role", "Target Company")
    elif job and job.requirements:
        req = job.requirements
        req_dict = {
            "job_title": req.extracted_title or job.job_title,
            "company": req.extracted_company or job.company_name,
            "required_skills": req.required_skills,
            "preferred_skills": req.preferred_skills,
            "technical_stack": req.technical_stack,
            "responsibilities": req.responsibilities,
            "important_keywords": req.important_keywords,
            "ats_keywords": req.ats_keywords,
            "categorized_keywords": req.categorized_keywords,
        }
    else:
        raise HTTPException(status_code=400, detail="Select a job or provide a job description to analyze against.")

    result = run_ats_analysis(resume_data, req_dict, pdf_path, tmpl_cfg)

    report = ATSReport(
        job_id=job.id if job else None,
        resume_version_id=payload.resume_version_id,
        overall_score=result["overall_score"],
        category_scores=result["category_scores"],
        matched_keywords=result["matched_keywords"],
        missing_keywords=result["missing_keywords"],
        formatting_issues=result["formatting_issues"],
        checks_detail=result["checks_detail"],
        recommendations=result["recommendations"],
        disclaimer=result["disclaimer"],
    )
    db.add(report)
    if payload.resume_version_id:
        ver = db.query(ResumeVersion).filter(ResumeVersion.id == payload.resume_version_id).first()
        if ver:
            ver.ats_score = result["overall_score"]
    if job:
        job.ats_score = result["overall_score"]
    db.commit()
    db.refresh(report)

    return {
        "id": report.id,
        "job_id": report.job_id,
        "resume_version_id": report.resume_version_id,
        **result,
        "created_at": report.created_at.isoformat(),
    }
