from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.ai.provider import get_ai_provider
from app.config import get_settings
from app.db.database import get_db
from app.models.models import (
    AISettings,
    ApplicationTracking,
    ATSReport,
    ExportedResume,
    Job,
    MasterResume,
    ResumeChange,
    ResumeVersion,
)
from app.schemas.schemas import (
    ChangeActionRequest,
    OptimizeResumeRequest,
    RegenerateSectionRequest,
    ResumeVersionUpdateRequest,
    TemplateConfig,
)
from app.services.ats_analyzer import run_ats_analysis
from app.services.exporter import (
    TEMPLATE_DEFINITIONS,
    build_export_filename,
    generate_docx_resume,
    generate_pdf_resume,
)
from app.services.optimizer import (
    apply_change_to_structured_content,
    optimize_resume_for_job,
    regenerate_single_change,
)

router = APIRouter(prefix="/resumes", tags=["Resume Versions & Optimization"])


def _requirements_dict(job: Job) -> dict:
    req = job.requirements
    if not req:
        return {"job_title": job.job_title, "company": job.company_name}
    return {
        "job_title": req.extracted_title or job.job_title,
        "company": req.extracted_company or job.company_name,
        "required_experience": req.required_experience,
        "required_skills": req.required_skills,
        "preferred_skills": req.preferred_skills,
        "technical_stack": req.technical_stack,
        "responsibilities": req.responsibilities,
        "education_requirements": req.education_requirements,
        "important_keywords": req.important_keywords,
        "ats_keywords": req.ats_keywords,
        "categorized_keywords": req.categorized_keywords,
    }


def _serialize_version(rv: ResumeVersion) -> dict:
    return {
        "id": rv.id,
        "master_resume_id": rv.master_resume_id,
        "master_resume_version": rv.master_resume_version,
        "master_structured_data": rv.master_resume.structured_data if rv.master_resume else None,
        "job_id": rv.job_id,
        "company_name": rv.job.company_name if rv.job else "",
        "job_title": rv.job.job_title if rv.job else "",
        "version_number": rv.version_number,
        "version_label": rv.version_label,
        "edit_source": rv.edit_source,
        "parent_version_id": rv.parent_version_id,
        "change_summary": rv.change_summary,
        "version_name": rv.version_name,
        "optimization_mode": rv.optimization_mode,
        "template_name": rv.template_name,
        "template_config": rv.template_config,
        "structured_content": rv.structured_content,
        "missing_info_flags": rv.missing_info_flags,
        "ats_score": rv.ats_score,
        "match_percentage": rv.match_percentage,
        "pdf_ready": bool(rv.pdf_path and Path(rv.pdf_path).exists()),
        "docx_ready": bool(rv.docx_path and Path(rv.docx_path).exists()),
        "is_approved": rv.is_approved,
        "created_at": rv.created_at.isoformat() if rv.created_at else None,
        "updated_at": rv.updated_at.isoformat() if rv.updated_at else None,
        "changes": [
            {
                "id": c.id,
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


@router.get("/templates")
def list_templates():
    return [
        {"id": key, **val}
        for key, val in TEMPLATE_DEFINITIONS.items()
    ]


@router.get("")
def list_resume_versions(db: Session = Depends(get_db)):
    versions = db.query(ResumeVersion).order_by(ResumeVersion.updated_at.desc()).all()
    return [_serialize_version(v) for v in versions]


@router.post("/optimize")
def create_optimized_resume(payload: OptimizeResumeRequest, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    master = (
        db.query(MasterResume).filter(MasterResume.id == payload.master_resume_id).first()
        if payload.master_resume_id
        else db.query(MasterResume).filter(MasterResume.is_active == True).first()  # noqa: E712
    )
    if not master:
        raise HTTPException(status_code=400, detail="Master resume not found")

    tmpl_cfg = (payload.template_config or TemplateConfig()).model_dump()
    if payload.template_name in TEMPLATE_DEFINITIONS and not payload.template_config:
        tmpl_cfg["accent_color"] = TEMPLATE_DEFINITIONS[payload.template_name]["default_accent"]
        tmpl_cfg["font"] = TEMPLATE_DEFINITIONS[payload.template_name]["default_font"]

    ai_cfg = db.query(AISettings).first()
    req_dict = _requirements_dict(job)
    opt_res = optimize_resume_for_job(
        master.structured_data,
        req_dict,
        payload.optimization_mode,
        tmpl_cfg,
        get_ai_provider(ai_cfg),
    )

    ats_res = run_ats_analysis(opt_res["structured_content"], req_dict, None, opt_res["template_config"])

    version_name = f"{job.company_name} – {job.job_title} ({payload.optimization_mode.title()})"
    ver = ResumeVersion(
        master_resume_id=master.id,
        master_resume_version=master.version,
        job_id=job.id,
        version_name=version_name,
        optimization_mode=payload.optimization_mode,
        template_name=payload.template_name,
        template_config=opt_res["template_config"],
        structured_content=opt_res["structured_content"],
        missing_info_flags=opt_res["missing_info_flags"],
        ats_score=ats_res["overall_score"],
        match_percentage=job.match_percentage,
        is_approved=False,
    )
    db.add(ver)
    db.commit()
    db.refresh(ver)

    for ch in opt_res["changes"]:
        db.add(ResumeChange(resume_version_id=ver.id, **ch))

    db.add(
        ATSReport(
            job_id=job.id,
            resume_version_id=ver.id,
            overall_score=ats_res["overall_score"],
            category_scores=ats_res["category_scores"],
            matched_keywords=ats_res["matched_keywords"],
            missing_keywords=ats_res["missing_keywords"],
            formatting_issues=ats_res["formatting_issues"],
            checks_detail=ats_res["checks_detail"],
            recommendations=ats_res["recommendations"],
            disclaimer=ats_res["disclaimer"],
        )
    )

    job.ats_score = ats_res["overall_score"]
    if job.status == "Analyzed":
        job.status = "Resume Optimized"
        db.add(ApplicationTracking(job_id=job.id, status="Resume Optimized", notes=f"Generated {payload.optimization_mode} resume version"))

    db.commit()
    db.refresh(ver)
    return _serialize_version(ver)


@router.get("/{version_id}")
def get_resume_version(version_id: int, db: Session = Depends(get_db)):
    ver = db.query(ResumeVersion).filter(ResumeVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="Resume version not found")
    return _serialize_version(ver)


@router.patch("/{version_id}")
def update_resume_version(version_id: int, payload: ResumeVersionUpdateRequest, db: Session = Depends(get_db)):
    ver = db.query(ResumeVersion).filter(ResumeVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="Resume version not found")

    if payload.template_name is not None:
        ver.template_name = payload.template_name
    if payload.template_config is not None:
        ver.template_config = payload.template_config.model_dump()
    if payload.structured_content is not None:
        ver.structured_content = payload.structured_content
    if payload.is_approved is not None:
        ver.is_approved = payload.is_approved
        if payload.is_approved:
            max_num = max((v.version_number for v in ver.job.resume_versions), default=ver.version_number) if ver.job else ver.version_number
            ver.version_label = payload.version_label or f"V{ver.version_number}: Final approved version"
            if ver.job:
                ver.job.active_version_id = ver.id
                if ver.job.status in ("Analyzed", "Resume Optimized"):
                    ver.job.status = "Ready to Apply"
                    db.add(ApplicationTracking(job_id=ver.job.id, status="Ready to Apply", notes="User approved final resume"))

    # Recompute ATS score on update
    if ver.job:
        ats_res = run_ats_analysis(ver.structured_content, _requirements_dict(ver.job), ver.pdf_path, ver.template_config)
        ver.ats_score = ats_res["overall_score"]
        ver.job.ats_score = ats_res["overall_score"]

    db.commit()
    db.refresh(ver)
    return _serialize_version(ver)


@router.post("/{version_id}/changes/{change_id}")
def review_resume_change(
    version_id: int,
    change_id: int,
    payload: ChangeActionRequest,
    db: Session = Depends(get_db),
):
    ver = db.query(ResumeVersion).filter(ResumeVersion.id == version_id).first()
    ch = db.query(ResumeChange).filter(ResumeChange.id == change_id, ResumeChange.resume_version_id == version_id).first()
    if not ver or not ch:
        raise HTTPException(status_code=404, detail="Resume version or change item not found")

    ch.status = payload.status
    if payload.status in ("rejected", "restored"):
        ch.final_text = ch.original_text
    elif payload.status == "edited" and payload.final_text is not None:
        ch.final_text = payload.final_text
    else:
        ch.final_text = ch.proposed_text

    master_data = ver.master_resume.structured_data if ver.master_resume else {}
    ver.structured_content = apply_change_to_structured_content(
        ver.structured_content, master_data, ch, payload.status, ch.final_text
    )

    if ver.job:
        ats_res = run_ats_analysis(ver.structured_content, _requirements_dict(ver.job), None, ver.template_config)
        ver.ats_score = ats_res["overall_score"]
        ver.job.ats_score = ats_res["overall_score"]

    db.commit()
    db.refresh(ver)
    return _serialize_version(ver)


@router.post("/{version_id}/changes/{change_id}/regenerate")
def regenerate_change(
    version_id: int,
    change_id: int,
    payload: RegenerateSectionRequest,
    db: Session = Depends(get_db),
):
    ver = db.query(ResumeVersion).filter(ResumeVersion.id == version_id).first()
    ch = db.query(ResumeChange).filter(ResumeChange.id == change_id, ResumeChange.resume_version_id == version_id).first()
    if not ver or not ch:
        raise HTTPException(status_code=404, detail="Resume version or change item not found")

    master_data = ver.master_resume.structured_data if ver.master_resume else {}
    req_dict = _requirements_dict(ver.job) if ver.job else {}
    ai_cfg = db.query(AISettings).first()

    new_text = regenerate_single_change(master_data, req_dict, ch, payload.instruction, get_ai_provider(ai_cfg))
    ch.proposed_text = new_text
    ch.final_text = new_text
    ch.status = "pending"
    ver.structured_content = apply_change_to_structured_content(
        ver.structured_content, master_data, ch, "accepted", new_text
    )
    db.commit()
    db.refresh(ver)
    return _serialize_version(ver)


@router.post("/{version_id}/export/{fmt}")
def export_resume(version_id: int, fmt: str, db: Session = Depends(get_db)):
    fmt_low = fmt.lower()
    if fmt_low not in ("pdf", "docx"):
        raise HTTPException(status_code=400, detail="Format must be 'pdf' or 'docx'")

    ver = db.query(ResumeVersion).filter(ResumeVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="Resume version not found")

    settings = get_settings()
    export_dir = Path(settings.EXPORT_DIR)
    full_name = ver.structured_content.get("personal_info", {}).get("full_name", "Candidate")
    company = ver.job.company_name if ver.job and ver.job.company_name != "Target Company" else ""
    title = ver.job.job_title if ver.job else "Role"

    filename = build_export_filename(full_name, company, title, fmt_low)
    out_path = export_dir / f"v{ver.id}_{filename}"

    if fmt_low == "pdf":
        generate_pdf_resume(ver.structured_content, ver.template_name, ver.template_config or {}, out_path)
        ver.pdf_path = str(out_path)
    else:
        generate_docx_resume(ver.structured_content, ver.template_name, ver.template_config or {}, out_path)
        ver.docx_path = str(out_path)

    if ver.job_id:
        db.add(
            ExportedResume(
                job_id=ver.job_id,
                resume_version_id=ver.id,
                format=fmt_low,
                filename=filename,
                file_path=str(out_path),
            )
        )

    db.commit()
    return {
        "version_id": ver.id,
        "format": fmt_low,
        "filename": filename,
        "download_url": f"/api/resumes/{ver.id}/download/{fmt_low}",
    }


@router.get("/{version_id}/download/{fmt}")
def download_resume(version_id: int, fmt: str, db: Session = Depends(get_db)):
    fmt_low = fmt.lower()
    if fmt_low not in ("pdf", "docx"):
        raise HTTPException(status_code=400, detail="Format must be 'pdf' or 'docx'")

    ver = db.query(ResumeVersion).filter(ResumeVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="Resume version not found")

    settings = get_settings()
    full_name = ver.structured_content.get("personal_info", {}).get("full_name", "Candidate")
    company = ver.job.company_name if ver.job and ver.job.company_name != "Target Company" else ""
    title = ver.job.job_title if ver.job else "Role"
    nice_filename = build_export_filename(full_name, company, title, fmt_low)

    # Always regenerate from the latest structured_content so downloads never serve stale data
    out_path = Path(settings.EXPORT_DIR) / f"v{ver.id}_{nice_filename}"
    if fmt_low == "pdf":
        generate_pdf_resume(ver.structured_content, ver.template_name, ver.template_config or {}, out_path)
        ver.pdf_path = str(out_path)
    else:
        generate_docx_resume(ver.structured_content, ver.template_name, ver.template_config or {}, out_path)
        ver.docx_path = str(out_path)

    if ver.job_id:
        db.add(
            ExportedResume(
                job_id=ver.job_id,
                resume_version_id=ver.id,
                format=fmt_low,
                filename=nice_filename,
                file_path=str(out_path),
            )
        )
    db.commit()

    media_type = (
        "application/pdf"
        if fmt_low == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(path=str(out_path), filename=nice_filename, media_type=media_type)


@router.delete("/{version_id}")
def delete_resume_version(version_id: int, db: Session = Depends(get_db)):
    ver = db.query(ResumeVersion).filter(ResumeVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="Resume version not found")
    db.delete(ver)
    db.commit()
    return {"deleted": True, "id": version_id}
