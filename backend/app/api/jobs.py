import copy
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.ai.prompts import sanitize_untrusted_text
from app.ai.provider import get_ai_provider
from app.db.database import get_db
from app.models.models import (
    AIConversation,
    AIMessage,
    AISettings,
    ApplicationTracking,
    ATSReport,
    Job,
    JobDescription,
    JobRequirement,
    MasterResume,
    ResumeChange,
    ResumeVersion,
    SkillProfile,
    User,
)
from app.schemas.schemas import (
    ChatActionRequest,
    ChatInstructionRequest,
    JobAnalyzeRequest,
    JobStatusUpdate,
    ManualEditSaveRequest,
    RestoreVersionRequest,
    TemplateConfig,
)
from app.services.ats_analyzer import run_ats_analysis
from app.services.conversational_editor import run_conversational_edit
from app.services.exporter import TEMPLATE_DEFINITIONS
from app.services.job_analyzer import analyze_job_description, infer_job_metadata
from app.services.matching_engine import match_resume_to_job
from app.services.optimizer import optimize_resume_for_job

router = APIRouter(prefix="/jobs", tags=["Jobs & Workspaces"])


def _requirements_dict_from_job(job: Job) -> dict:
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


def _serialize_version_brief(rv: ResumeVersion) -> dict:
    return {
        "id": rv.id,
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
        "is_approved": rv.is_approved,
        "created_at": rv.created_at.isoformat() if rv.created_at else None,
        "updated_at": rv.updated_at.isoformat() if rv.updated_at else None,
    }


def _serialize_job(job: Job) -> dict:
    req = job.requirements
    return {
        "id": job.id,
        "master_resume_id": job.master_resume_id,
        "active_version_id": job.active_version_id,
        "current_revision": job.current_revision,
        "company_name": job.company_name,
        "job_title": job.job_title,
        "job_url": job.job_url,
        "location": job.location,
        "work_mode": job.work_mode,
        "status": job.status,
        "match_percentage": job.match_percentage,
        "ats_score": job.ats_score,
        "match_report": job.match_report,
        "date_analyzed": job.date_analyzed.isoformat() if job.date_analyzed else None,
        "description_text": job.job_description.raw_text if job.job_description else "",
        "requirements": {
            "job_title": req.extracted_title,
            "company": req.extracted_company,
            "required_experience": req.required_experience,
            "seniority_level": req.seniority_level,
            "required_skills": req.required_skills,
            "preferred_skills": req.preferred_skills,
            "technical_stack": req.technical_stack,
            "responsibilities": req.responsibilities,
            "education_requirements": req.education_requirements,
            "industry_knowledge": req.industry_knowledge,
            "soft_skills": req.soft_skills,
            "important_keywords": req.important_keywords,
            "ats_keywords": req.ats_keywords,
            "expected_qualifications": req.expected_qualifications,
            "categorized_keywords": req.categorized_keywords,
        }
        if req
        else None,
        "resume_versions": [_serialize_version_brief(rv) for rv in sorted(job.resume_versions, key=lambda x: x.id, reverse=True)],
        "tracking_history": [
            {
                "id": t.id,
                "status": t.status,
                "notes": t.notes,
                "changed_at": t.changed_at.isoformat() if t.changed_at else None,
            }
            for t in job.tracking_events
        ],
    }


def _get_active_version(db: Session, job: Job) -> Optional[ResumeVersion]:
    if job.active_version_id:
        ver = db.query(ResumeVersion).filter(ResumeVersion.id == job.active_version_id, ResumeVersion.job_id == job.id).first()
        if ver:
            return ver
    return (
        db.query(ResumeVersion)
        .filter(ResumeVersion.job_id == job.id)
        .order_by(ResumeVersion.id.desc())
        .first()
    )


def _get_or_create_conversation(db: Session, job: Job) -> AIConversation:
    conv = db.query(AIConversation).filter(AIConversation.job_id == job.id).first()
    if not conv:
        conv = AIConversation(job_id=job.id)
        db.add(conv)
        db.flush()
    return conv


def _build_workspace_payload(db: Session, job: Job) -> dict:
    master = (
        db.query(MasterResume).filter(MasterResume.id == job.master_resume_id).first()
        if job.master_resume_id
        else db.query(MasterResume).filter(MasterResume.is_active == True).first()  # noqa: E712
    )
    active_ver = _get_active_version(db, job)
    versions = (
        db.query(ResumeVersion)
        .filter(ResumeVersion.job_id == job.id)
        .order_by(ResumeVersion.version_number.desc(), ResumeVersion.id.desc())
        .all()
    )
    conv = _get_or_create_conversation(db, job)
    messages = [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "target_sections": m.target_sections,
            "proposed_changes": m.proposed_changes,
            "applied_version_id": m.applied_version_id,
            "status": m.status,
            "needs_confirmation": m.needs_confirmation,
            "confirmation_question": m.confirmation_question,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in conv.messages
    ]
    latest_ats = (
        db.query(ATSReport)
        .filter(ATSReport.job_id == job.id)
        .order_by(ATSReport.id.desc())
        .first()
    )
    exports = [
        {
            "id": e.id,
            "resume_version_id": e.resume_version_id,
            "format": e.format,
            "filename": e.filename,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in sorted(job.exports, key=lambda x: x.id, reverse=True)
    ]

    return {
        "job": _serialize_job(job),
        "master_resume": {
            "id": master.id,
            "profile_name": master.profile_name,
            "original_filename": master.original_filename,
            "version": master.version,
            "structured_data": master.structured_data,
            "source_references": master.source_references or {},
            "created_at": master.created_at.isoformat() if master.created_at else None,
        }
        if master
        else None,
        "active_version": _serialize_version_brief(active_ver) if active_ver else None,
        "versions": [_serialize_version_brief(v) for v in versions],
        "messages": messages,
        "latest_ats_report": {
            "id": latest_ats.id,
            "resume_version_id": latest_ats.resume_version_id,
            "overall_score": latest_ats.overall_score,
            "category_scores": latest_ats.category_scores,
            "matched_keywords": latest_ats.matched_keywords,
            "missing_keywords": latest_ats.missing_keywords,
            "formatting_issues": latest_ats.formatting_issues,
            "checks_detail": latest_ats.checks_detail,
            "recommendations": latest_ats.recommendations,
            "disclaimer": latest_ats.disclaimer,
            "created_at": latest_ats.created_at.isoformat() if latest_ats.created_at else None,
        }
        if latest_ats
        else None,
        "exports": exports,
    }


def _create_job_and_analysis(payload: JobAnalyzeRequest, db: Session) -> tuple[Job, MasterResume, dict]:
    user = db.query(User).first()
    if not user:
        user = User(name="Local User")
        db.add(user)
        db.commit()
        db.refresh(user)

    master = (
        db.query(MasterResume).filter(MasterResume.id == payload.master_resume_id).first()
        if payload.master_resume_id
        else (
            db.query(MasterResume).filter(MasterResume.is_active == True).first()  # noqa: E712
            or db.query(MasterResume).order_by(MasterResume.updated_at.desc()).first()
        )
    )
    if not master:
        raise HTTPException(
            status_code=400,
            detail="No Master Resume found. Please upload your Master Resume PDF first.",
        )

    ai_cfg = db.query(AISettings).first()
    ai_provider = get_ai_provider(ai_cfg)

    sanitized_desc = sanitize_untrusted_text(payload.description_text)
    inferred_title, inferred_company = infer_job_metadata(
        sanitized_desc, payload.job_title or "", payload.company_name or ""
    )

    req_data, req_engine = analyze_job_description(
        sanitized_desc, inferred_title, inferred_company, ai_provider
    )
    match_data, match_engine = match_resume_to_job(master.structured_data, req_data, ai_provider)

    job = Job(
        user_id=user.id,
        master_resume_id=master.id,
        company_name=inferred_company or "Target Company",
        job_title=inferred_title,
        job_url=payload.job_url or "",
        location=payload.location or "",
        work_mode=payload.work_mode,
        status="Analyzed",
        match_percentage=match_data["overall_compatibility"],
        match_report=match_data,
        current_revision=1,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    db.add(JobDescription(job_id=job.id, raw_text=payload.description_text, sanitized_text=sanitized_desc))
    db.add(
        JobRequirement(
            job_id=job.id,
            extracted_title=req_data.get("job_title") or inferred_title,
            extracted_company=req_data.get("company") or inferred_company,
            required_experience=req_data.get("required_experience", ""),
            seniority_level=req_data.get("seniority_level", ""),
            industry_knowledge=req_data.get("industry_knowledge", []),
            required_skills=req_data.get("required_skills", []),
            preferred_skills=req_data.get("preferred_skills", []),
            technical_stack=req_data.get("technical_stack", []),
            responsibilities=req_data.get("responsibilities", []),
            education_requirements=req_data.get("education_requirements", []),
            soft_skills=req_data.get("soft_skills", []),
            important_keywords=req_data.get("important_keywords", []),
            ats_keywords=req_data.get("ats_keywords", []),
            expected_qualifications=req_data.get("expected_qualifications", []),
            categorized_keywords=req_data.get("categorized_keywords", {}),
        )
    )
    db.add(ApplicationTracking(job_id=job.id, status="Analyzed", notes="Job description analyzed and matched"))

    existing_sk = {s.skill_name.lower() for s in db.query(SkillProfile).filter(SkillProfile.user_id == user.id).all()}
    for miss in match_data.get("missing_requirements", [])[:4]:
        if miss.lower() not in existing_sk:
            db.add(
                SkillProfile(
                    user_id=user.id,
                    skill_name=miss,
                    category="learning_recommendation",
                    status="recommended_to_learn",
                    priority="High Priority",
                    evidence=f"Missing from master resume for {inferred_title}",
                    recommendation=f"Consider building hands-on experience with {miss} before claiming it.",
                )
            )
    db.commit()
    db.refresh(job)
    return job, master, {"req_data": req_data, "req_engine": req_engine, "match_engine": match_engine}


@router.get("")
def list_jobs(
    status: Optional[str] = Query(None),
    work_mode: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sort_by: str = Query("date_desc"),
    db: Session = Depends(get_db),
):
    q = db.query(Job)
    if status and status != "All":
        q = q.filter(Job.status == status)
    if work_mode and work_mode != "All":
        q = q.filter(Job.work_mode == work_mode)
    if search:
        like = f"%{search}%"
        q = q.filter((Job.company_name.ilike(like)) | (Job.job_title.ilike(like)) | (Job.location.ilike(like)))

    if sort_by == "ats_desc":
        q = q.order_by(Job.ats_score.desc())
    elif sort_by == "match_desc":
        q = q.order_by(Job.match_percentage.desc())
    else:
        q = q.order_by(Job.date_analyzed.desc())

    return [_serialize_job(j) for j in q.all()]


@router.post("/analyze")
def analyze_and_save_job(payload: JobAnalyzeRequest, db: Session = Depends(get_db)):
    job, _, meta = _create_job_and_analysis(payload, db)
    res = _serialize_job(job)
    res["analysis_engine"] = meta["req_engine"]
    res["matching_engine"] = meta["match_engine"]
    return res


@router.post("/analyze-and-optimize")
def analyze_and_optimize_job(payload: JobAnalyzeRequest, db: Session = Depends(get_db)):
    """Streamlined 1-step entry point: Analyze JD + Match Master Resume + Generate V1 Resume + Initialize AI Chat."""
    job, master, meta = _create_job_and_analysis(payload, db)

    tmpl_cfg = TemplateConfig().model_dump()
    if payload.template_name in TEMPLATE_DEFINITIONS:
        tmpl_cfg["accent_color"] = TEMPLATE_DEFINITIONS[payload.template_name]["default_accent"]
        tmpl_cfg["font"] = TEMPLATE_DEFINITIONS[payload.template_name]["default_font"]

    ai_cfg = db.query(AISettings).first()
    req_dict = meta["req_data"]
    opt_res = optimize_resume_for_job(
        master.structured_data,
        req_dict,
        payload.optimization_mode,
        tmpl_cfg,
        get_ai_provider(ai_cfg),
    )

    ats_res = run_ats_analysis(opt_res["structured_content"], req_dict, None, opt_res["template_config"])
    display_prefix = f"{job.company_name} – " if job.company_name and job.company_name != "Target Company" else ""
    version_name = f"{display_prefix}{job.job_title} (V1)"

    ver = ResumeVersion(
        master_resume_id=master.id,
        master_resume_version=master.version,
        job_id=job.id,
        version_number=1,
        version_label="V1: Initial AI-generated resume",
        edit_source="initial_ai",
        change_summary=f"Initial {payload.optimization_mode} optimization for {job.job_title}.",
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
    db.flush()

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

    conv = _get_or_create_conversation(db, job)
    missing_note = ""
    if opt_res["missing_info_flags"]:
        missing_skills = ", ".join(f["skill"] for f in opt_res["missing_info_flags"][:5])
        missing_note = f" Note: {missing_skills} were requested in the JD but absent from your Master Resume, so I did not fabricate them."

    db.add(
        AIMessage(
            conversation_id=conv.id,
            role="assistant",
            content=(
                f"I analyzed the **{job.job_title}** job description and generated **V1** of your tailored resume "
                f"(Match: {job.match_percentage}%, ATS: {ats_res['overall_score']}/100).{missing_note} "
                "Tell me what you'd like to refine — for example, 'Make my summary stronger' or 'Focus more on React and Next.js'."
            ),
            target_sections=["headline", "summary", "technical_skills", "experience"],
            proposed_changes=[],
            applied_version_id=ver.id,
            status="applied",
        )
    )

    job.active_version_id = ver.id
    job.ats_score = ats_res["overall_score"]
    job.status = "Resume Optimized"
    db.add(ApplicationTracking(job_id=job.id, status="Resume Optimized", notes="Generated V1 tailored resume"))

    db.commit()
    db.refresh(job)
    return _build_workspace_payload(db, job)


@router.get("/{job_id}")
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _serialize_job(job)


@router.get("/{job_id}/workspace")
def get_job_workspace(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job workspace not found")
    return _build_workspace_payload(db, job)


@router.post("/{job_id}/chat")
def conversational_edit_job_resume(job_id: int, payload: ChatInstructionRequest, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job workspace not found")

    if payload.expected_revision is not None and payload.expected_revision != job.current_revision:
        raise HTTPException(
            status_code=409,
            detail="This workspace was updated in another session. Please refresh to load the latest version.",
        )

    active_ver = _get_active_version(db, job)
    if not active_ver:
        raise HTTPException(status_code=400, detail="No active resume version found for this job.")

    master = (
        db.query(MasterResume).filter(MasterResume.id == (job.master_resume_id or active_ver.master_resume_id)).first()
        or db.query(MasterResume).filter(MasterResume.is_active == True).first()  # noqa: E712
    )
    if not master:
        raise HTTPException(status_code=400, detail="Master resume not found.")

    conv = _get_or_create_conversation(db, job)
    db.add(
        AIMessage(
            conversation_id=conv.id,
            role="user",
            content=payload.instruction,
            target_sections=[],
            proposed_changes=[],
            status="applied",
        )
    )

    ai_cfg = db.query(AISettings).first()
    req_dict = _requirements_dict_from_job(job)
    jd_text = job.job_description.raw_text if job.job_description else ""

    edit_res = run_conversational_edit(
        instruction=payload.instruction,
        current_content=active_ver.structured_content,
        master_data=master.structured_data,
        requirements=req_dict,
        job_description=jd_text,
        ai_provider=get_ai_provider(ai_cfg),
        confirm_claim=payload.confirm_claim,
    )

    if edit_res["needs_confirmation"]:
        assistant_msg = AIMessage(
            conversation_id=conv.id,
            role="assistant",
            content=edit_res["confirmation_question"] or "Please confirm this factual update.",
            target_sections=edit_res["target_sections"],
            proposed_changes=[],
            applied_version_id=active_ver.id,
            status="needs_confirmation",
            needs_confirmation=True,
            confirmation_question=edit_res["confirmation_question"],
        )
        db.add(assistant_msg)
        db.commit()
        return _build_workspace_payload(db, job)

    # Create new version Vn+1
    max_num = max((v.version_number for v in job.resume_versions), default=active_ver.version_number)
    next_num = max_num + 1
    ats_res = run_ats_analysis(edit_res["revised_content"], req_dict, None, active_ver.template_config)

    label_sec = ", ".join(edit_res["target_sections"]).replace("_", " ").title()
    new_ver = ResumeVersion(
        master_resume_id=master.id,
        master_resume_version=master.version,
        job_id=job.id,
        version_number=next_num,
        version_label=f"V{next_num}: AI {label_sec} update",
        edit_source="ai_chat",
        parent_version_id=active_ver.id,
        change_summary=edit_res["change_summary"],
        version_name=f"{job.company_name} – {job.job_title} (V{next_num})",
        optimization_mode=active_ver.optimization_mode,
        template_name=active_ver.template_name,
        template_config=copy.deepcopy(active_ver.template_config),
        structured_content=edit_res["revised_content"],
        missing_info_flags=active_ver.missing_info_flags,
        ats_score=ats_res["overall_score"],
        match_percentage=job.match_percentage,
        is_approved=False,
    )
    db.add(new_ver)
    db.flush()

    for ch in edit_res["proposed_changes"]:
        db.add(
            ResumeChange(
                resume_version_id=new_ver.id,
                section=ch.get("section", "summary"),
                item_key=ch.get("item_key"),
                change_type="rewritten",
                original_text=ch.get("original_text"),
                proposed_text=ch.get("proposed_text"),
                final_text=ch.get("proposed_text"),
                reason=ch.get("reason"),
                keywords_added=[],
                status="accepted" if payload.auto_apply else "pending",
            )
        )

    db.add(
        ATSReport(
            job_id=job.id,
            resume_version_id=new_ver.id,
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

    msg_status = "applied" if payload.auto_apply else "pending"
    if payload.auto_apply:
        job.active_version_id = new_ver.id
        job.ats_score = ats_res["overall_score"]
        job.current_revision += 1

    db.add(
        AIMessage(
            conversation_id=conv.id,
            role="assistant",
            content=f"{edit_res['change_summary']} (Saved as V{next_num}, ATS: {ats_res['overall_score']}/100).",
            target_sections=edit_res["target_sections"],
            proposed_changes=edit_res["proposed_changes"],
            applied_version_id=new_ver.id,
            status=msg_status,
        )
    )
    db.commit()
    db.refresh(job)
    return _build_workspace_payload(db, job)


@router.post("/{job_id}/chat/{message_id}/action")
def act_on_chat_message(job_id: int, message_id: int, payload: ChatActionRequest, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job workspace not found")
    conv = _get_or_create_conversation(db, job)
    msg = db.query(AIMessage).filter(AIMessage.id == message_id, AIMessage.conversation_id == conv.id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")

    if payload.action == "accept" and msg.applied_version_id:
        ver = db.query(ResumeVersion).filter(ResumeVersion.id == msg.applied_version_id, ResumeVersion.job_id == job.id).first()
        if ver:
            job.active_version_id = ver.id
            job.ats_score = ver.ats_score
            job.current_revision += 1
        msg.status = "applied"
    elif payload.action == "reject":
        if msg.applied_version_id:
            ver = db.query(ResumeVersion).filter(ResumeVersion.id == msg.applied_version_id).first()
            if ver and ver.parent_version_id and job.active_version_id == ver.id:
                parent = db.query(ResumeVersion).filter(ResumeVersion.id == ver.parent_version_id).first()
                if parent:
                    job.active_version_id = parent.id
                    job.ats_score = parent.ats_score
                    job.current_revision += 1
        msg.status = "rejected"

    db.commit()
    db.refresh(job)
    return _build_workspace_payload(db, job)


@router.post("/{job_id}/versions/save")
def save_manual_edits(job_id: int, payload: ManualEditSaveRequest, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job workspace not found")

    if payload.expected_revision is not None and payload.expected_revision != job.current_revision:
        raise HTTPException(
            status_code=409,
            detail="A newer revision exists for this workspace. Reload before overwriting.",
        )

    active_ver = _get_active_version(db, job)
    if not active_ver:
        raise HTTPException(status_code=400, detail="No active resume version to save.")

    req_dict = _requirements_dict_from_job(job)
    tmpl_cfg = payload.template_config.model_dump() if payload.template_config else active_ver.template_config
    tmpl_name = payload.template_name or active_ver.template_name
    ats_res = run_ats_analysis(payload.structured_content, req_dict, None, tmpl_cfg)

    if payload.create_version or active_ver.edit_source != "manual_edit":
        max_num = max((v.version_number for v in job.resume_versions), default=active_ver.version_number)
        next_num = max_num + 1
        new_ver = ResumeVersion(
            master_resume_id=active_ver.master_resume_id,
            master_resume_version=active_ver.master_resume_version,
            job_id=job.id,
            version_number=next_num,
            version_label=payload.version_label or f"V{next_num}: User manual edits",
            edit_source=payload.edit_source or "manual_edit",
            parent_version_id=active_ver.id,
            change_summary=payload.change_summary or "Manual resume edits saved by user.",
            version_name=f"{job.company_name} – {job.job_title} (V{next_num})",
            optimization_mode=active_ver.optimization_mode,
            template_name=tmpl_name,
            template_config=tmpl_cfg,
            structured_content=payload.structured_content,
            missing_info_flags=active_ver.missing_info_flags,
            ats_score=ats_res["overall_score"],
            match_percentage=job.match_percentage,
            is_approved=False,
        )
        db.add(new_ver)
        db.flush()
        target_ver = new_ver
    else:
        active_ver.structured_content = payload.structured_content
        active_ver.template_name = tmpl_name
        active_ver.template_config = tmpl_cfg
        active_ver.ats_score = ats_res["overall_score"]
        target_ver = active_ver

    job.active_version_id = target_ver.id
    job.ats_score = ats_res["overall_score"]
    job.current_revision += 1

    db.add(
        ATSReport(
            job_id=job.id,
            resume_version_id=target_ver.id,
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
    db.commit()
    db.refresh(job)
    return _build_workspace_payload(db, job)


@router.post("/{job_id}/versions/restore")
def restore_workspace_version(job_id: int, payload: RestoreVersionRequest, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job workspace not found")
    target = db.query(ResumeVersion).filter(ResumeVersion.id == payload.version_id, ResumeVersion.job_id == job.id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target version not found in this workspace")

    max_num = max((v.version_number for v in job.resume_versions), default=target.version_number)
    next_num = max_num + 1
    restored = ResumeVersion(
        master_resume_id=target.master_resume_id,
        master_resume_version=target.master_resume_version,
        job_id=job.id,
        version_number=next_num,
        version_label=f"V{next_num}: Restored from V{target.version_number}",
        edit_source="restored",
        parent_version_id=job.active_version_id,
        change_summary=f"Restored content from V{target.version_number} ({target.version_label}).",
        version_name=f"{job.company_name} – {job.job_title} (V{next_num})",
        optimization_mode=target.optimization_mode,
        template_name=target.template_name,
        template_config=copy.deepcopy(target.template_config),
        structured_content=copy.deepcopy(target.structured_content),
        missing_info_flags=copy.deepcopy(target.missing_info_flags),
        ats_score=target.ats_score,
        match_percentage=target.match_percentage,
        is_approved=False,
    )
    db.add(restored)
    db.flush()

    job.active_version_id = restored.id
    job.ats_score = restored.ats_score
    job.current_revision += 1
    db.commit()
    db.refresh(job)
    return _build_workspace_payload(db, job)


@router.post("/{job_id}/rematch")
def rematch_job(job_id: int, master_resume_id: Optional[int] = None, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job or not job.requirements:
        raise HTTPException(status_code=404, detail="Job or requirements not found")
    master = (
        db.query(MasterResume).filter(MasterResume.id == master_resume_id).first()
        if master_resume_id
        else db.query(MasterResume).filter(MasterResume.is_active == True).first()  # noqa: E712
    )
    if not master:
        raise HTTPException(status_code=400, detail="Master resume not found")

    req_dict = _requirements_dict_from_job(job)
    ai_cfg = db.query(AISettings).first()
    match_data, _ = match_resume_to_job(master.structured_data, req_dict, get_ai_provider(ai_cfg))
    job.match_percentage = match_data["overall_compatibility"]
    job.match_report = match_data
    db.commit()
    return _serialize_job(job)


@router.patch("/{job_id}/status")
def update_job_status(job_id: int, payload: JobStatusUpdate, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.status = payload.status
    db.add(ApplicationTracking(job_id=job.id, status=payload.status, notes=payload.notes or ""))
    db.commit()
    db.refresh(job)
    return _serialize_job(job)


@router.delete("/{job_id}")
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    db.delete(job)
    db.commit()
    return {"deleted": True, "id": job_id}
