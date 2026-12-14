from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.ai.provider import get_ai_provider
from app.config import get_settings
from app.db.database import get_db
from app.models.models import (
    AISettings,
    ColdEmailConversation,
    ColdEmailDraft,
    ColdEmailMessage,
    ColdEmailVersion,
    Company,
    CompanyContact,
    EmailAttachment,
    EmailProviderSettings,
    FollowUpReminder,
    Job,
    MasterEmailProfile,
    MasterResume,
    OutreachCampaign,
    ResumeVersion,
    SentEmail,
    User,
)
from app.schemas.schemas import (
    ColdEmailAttachmentRequest,
    ColdEmailChatRequest,
    ColdEmailGenerateRequest,
    ColdEmailManualSaveRequest,
    ColdEmailSendRequest,
    ContactFinderRequest,
    EmailProviderSettingsUpdate,
    ManualContactRequest,
    MasterEmailProfilePayload,
    OutreachStatusUpdateRequest,
)
from app.services.cold_email_engine import (
    evaluate_relocation_intelligence,
    generate_cold_email_variations,
    run_cold_email_edit,
)
from app.services.contact_finder import (
    discover_company_contacts,
    normalize_domain,
    validate_email_syntax,
    verify_email_status,
)
from app.services.email_sender import (
    build_mailto_link,
    compose_full_email_text,
    get_email_provider,
)
from app.services.exporter import (
    build_export_filename,
    generate_docx_resume,
    generate_pdf_resume,
)
from app.services.skills_taxonomy import flatten_technical_skills

router = APIRouter(prefix="/cold-email", tags=["AI Cold Email Outreach"])


def _get_active_master(db: Session) -> Optional[MasterResume]:
    return (
        db.query(MasterResume).filter(MasterResume.is_active == True).first()  # noqa: E712
        or db.query(MasterResume).order_by(MasterResume.updated_at.desc()).first()
    )


def _get_or_create_user(db: Session) -> User:
    u = db.query(User).first()
    if not u:
        u = User(name="Local User")
        db.add(u)
        db.commit()
        db.refresh(u)
    return u


def _prefill_profile_from_master(master: Optional[MasterResume]) -> dict:
    if not master:
        return {
            "id": None,
            "is_approved": False,
            "full_name": "",
            "professional_email": "",
            "phone_number": "",
            "current_location": "",
            "country": "India",
            "linkedin_url": "",
            "portfolio_url": "",
            "github_url": "",
            "current_title": "",
            "years_of_experience": None,
            "professional_summary": "",
            "main_technical_skills": [],
            "additional_skills": [],
            "key_achievements": [],
            "relevant_projects": [],
            "preferred_job_titles": [],
            "preferred_countries": ["United States", "United Kingdom", "Germany", "Netherlands", "Canada", "Singapore"],
            "remote_opportunities": True,
            "relocation_opportunities": True,
            "full_time_opportunities": True,
            "contract_opportunities": False,
            "preferred_industries": ["Technology", "SaaS", "FinTech"],
            "currently_based_in_india": True,
            "open_to_international_relocation": True,
            "open_to_employer_sponsored_visa": True,
            "open_to_relocation_assistance": True,
            "willing_to_relocate": True,
            "preferred_destination_countries": ["United States", "United Kingdom", "Germany", "Netherlands", "Canada"],
        }

    sd = master.structured_data or {}
    pi = sd.get("personal_info", {})
    prof = sd.get("profile", {})
    all_skills = flatten_technical_skills(sd.get("technical_skills", {}))
    achievements = list(sd.get("relevant_achievements", []) or [])
    for exp in sd.get("work_experience", []):
        achievements.extend(exp.get("achievements", []) or [])

    return {
        "id": None,
        "master_resume_id": master.id,
        "is_approved": False,
        "full_name": pi.get("full_name", ""),
        "professional_email": pi.get("email", ""),
        "phone_number": pi.get("phone", ""),
        "current_location": pi.get("location", ""),
        "country": "India",
        "linkedin_url": pi.get("linkedin", ""),
        "portfolio_url": pi.get("portfolio", ""),
        "github_url": pi.get("github", ""),
        "current_title": prof.get("headline") or (sd.get("work_experience", [{}])[0].get("job_title", "") if sd.get("work_experience") else ""),
        "years_of_experience": prof.get("years_of_experience"),
        "professional_summary": prof.get("summary", ""),
        "main_technical_skills": all_skills[:10],
        "additional_skills": all_skills[10:],
        "key_achievements": achievements[:5],
        "relevant_projects": [
            {"name": p.get("name", ""), "description": p.get("description", ""), "technologies": p.get("technologies", [])}
            for p in (sd.get("projects", []) or [])[:4]
        ],
        "preferred_job_titles": [prof.get("headline")] if prof.get("headline") else [],
        "preferred_countries": ["United States", "United Kingdom", "Germany", "Netherlands", "Canada", "Singapore"],
        "remote_opportunities": True,
        "relocation_opportunities": True,
        "full_time_opportunities": True,
        "contract_opportunities": False,
        "preferred_industries": ["Technology", "SaaS", "FinTech"],
        "currently_based_in_india": True,
        "open_to_international_relocation": True,
        "open_to_employer_sponsored_visa": True,
        "open_to_relocation_assistance": True,
        "willing_to_relocate": True,
        "preferred_destination_countries": ["United States", "United Kingdom", "Germany", "Netherlands", "Canada"],
    }


def _serialize_profile(p: MasterEmailProfile) -> dict:
    return {
        "id": p.id,
        "master_resume_id": p.master_resume_id,
        "is_approved": p.is_approved,
        "full_name": p.full_name,
        "professional_email": p.professional_email,
        "phone_number": p.phone_number,
        "current_location": p.current_location,
        "country": p.country,
        "linkedin_url": p.linkedin_url,
        "portfolio_url": p.portfolio_url,
        "github_url": p.github_url,
        "current_title": p.current_title,
        "years_of_experience": p.years_of_experience,
        "professional_summary": p.professional_summary,
        "main_technical_skills": p.main_technical_skills,
        "additional_skills": p.additional_skills,
        "key_achievements": p.key_achievements,
        "relevant_projects": p.relevant_projects,
        "preferred_job_titles": p.preferred_job_titles,
        "preferred_countries": p.preferred_countries,
        "remote_opportunities": p.remote_opportunities,
        "relocation_opportunities": p.relocation_opportunities,
        "full_time_opportunities": p.full_time_opportunities,
        "contract_opportunities": p.contract_opportunities,
        "preferred_industries": p.preferred_industries,
        "currently_based_in_india": p.currently_based_in_india,
        "open_to_international_relocation": p.open_to_international_relocation,
        "open_to_employer_sponsored_visa": p.open_to_employer_sponsored_visa,
        "open_to_relocation_assistance": p.open_to_relocation_assistance,
        "willing_to_relocate": p.willing_to_relocate,
        "preferred_destination_countries": p.preferred_destination_countries,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


def _get_or_create_company(db: Session, name: str, website: str = "", country: str = "") -> Company:
    clean_name = name.strip()
    comp = db.query(Company).filter(Company.name.ilike(clean_name)).first()
    if not comp:
        comp = Company(
            name=clean_name,
            website=website or "",
            domain=normalize_domain(website or ""),
            country=country or "",
        )
        db.add(comp)
        db.flush()
    else:
        if website and not comp.website:
            comp.website = website
            comp.domain = normalize_domain(website)
        if country and not comp.country:
            comp.country = country
    return comp


def _resolve_attachment(
    db: Session,
    draft_id: int,
    attachment_type: str,
    master_resume_id: Optional[int],
    resume_version_id: Optional[int],
    fmt: str,
    company_name: str,
    target_role: str,
) -> EmailAttachment:
    cfg = get_settings()
    export_dir = Path(cfg.EXPORT_DIR)

    if attachment_type in ("optimized_resume", "resume_version"):
        if not resume_version_id:
            raise HTTPException(status_code=400, detail="Please select an optimized resume version to attach.")
        ver = db.query(ResumeVersion).filter(ResumeVersion.id == resume_version_id).first()
        if not ver:
            raise HTTPException(status_code=404, detail="Selected optimized resume version does not exist.")
        full_name = (ver.structured_content or {}).get("personal_info", {}).get("full_name", "Candidate")
        fname = build_export_filename(full_name, company_name, target_role, fmt)
        out_path = export_dir / f"email_{draft_id}_{fname}"
        if fmt == "pdf":
            generate_pdf_resume(ver.structured_content, ver.template_name, ver.template_config or {}, out_path)
        else:
            generate_docx_resume(ver.structured_content, ver.template_name, ver.template_config or {}, out_path)
        att = EmailAttachment(
            draft_id=draft_id,
            attachment_type=attachment_type,
            master_resume_id=ver.master_resume_id,
            resume_version_id=ver.id,
            filename=fname,
            file_path=str(out_path),
            format=fmt,
        )
        db.add(att)
        db.flush()
        return att

    # master_resume
    master = (
        db.query(MasterResume).filter(MasterResume.id == master_resume_id).first()
        if master_resume_id
        else _get_active_master(db)
    )
    if not master:
        raise HTTPException(status_code=404, detail="Selected master resume was not found.")

    if fmt == "pdf" and master.file_path and Path(master.file_path).exists() and str(master.file_path).lower().endswith(".pdf"):
        fname = master.original_filename or f"{master.profile_name.replace(' ', '_')}.pdf"
        fpath = str(master.file_path)
    else:
        full_name = (master.structured_data or {}).get("personal_info", {}).get("full_name", "Candidate")
        fname = build_export_filename(full_name, company_name, target_role, fmt)
        out_path = export_dir / f"email_{draft_id}_master_{fname}"
        if fmt == "pdf":
            generate_pdf_resume(master.structured_data, "modern_professional", {}, out_path)
        else:
            generate_docx_resume(master.structured_data, "modern_professional", {}, out_path)
        fpath = str(out_path)

    att = EmailAttachment(
        draft_id=draft_id,
        attachment_type="master_resume",
        master_resume_id=master.id,
        resume_version_id=None,
        filename=fname,
        file_path=fpath,
        format=fmt,
    )
    db.add(att)
    db.flush()
    return att


def _serialize_draft_workspace(db: Session, draft: ColdEmailDraft) -> dict:
    camp = draft.campaign
    comp = db.query(Company).filter(Company.id == draft.company_id).first()
    conv = db.query(ColdEmailConversation).filter(ColdEmailConversation.draft_id == draft.id).first()
    msgs = (
        [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "target_sections": m.target_sections,
                "applied_version_id": m.applied_version_id,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in conv.messages
        ]
        if conv
        else []
    )
    versions = [
        {
            "id": v.id,
            "version_number": v.version_number,
            "version_label": v.version_label,
            "edit_source": v.edit_source,
            "variation_key": v.variation_key,
            "subject": v.subject,
            "greeting": v.greeting,
            "body": v.body,
            "relocation_paragraph": v.relocation_paragraph,
            "closing": v.closing,
            "change_summary": v.change_summary,
            "created_at": v.created_at.isoformat() if v.created_at else None,
        }
        for v in sorted(draft.versions, key=lambda x: x.version_number, reverse=True)
    ]
    attachments = [
        {
            "id": a.id,
            "attachment_type": a.attachment_type,
            "master_resume_id": a.master_resume_id,
            "resume_version_id": a.resume_version_id,
            "filename": a.filename,
            "format": a.format,
            "exists": Path(a.file_path).exists() if a.file_path else False,
        }
        for a in draft.attachments
    ]
    sent_logs = [
        {
            "id": s.id,
            "provider": s.provider,
            "recipient_email": s.recipient_email,
            "subject": s.subject,
            "attachment_filename": s.attachment_filename,
            "provider_message_id": s.provider_message_id,
            "status": s.status,
            "error_message": s.error_message,
            "sent_at": s.sent_at.isoformat() if s.sent_at else None,
        }
        for s in sorted(draft.sent_emails, key=lambda x: x.id, reverse=True)
    ]

    # Recommend optimized resume for this company/role if one exists
    recommended_version = None
    if draft.job_id:
        recommended_version = db.query(ResumeVersion).filter(ResumeVersion.job_id == draft.job_id).order_by(ResumeVersion.id.desc()).first()
    if not recommended_version and comp:
        matching_job = db.query(Job).filter(Job.company_name.ilike(comp.name)).order_by(Job.id.desc()).first()
        if matching_job:
            recommended_version = db.query(ResumeVersion).filter(ResumeVersion.job_id == matching_job.id).order_by(ResumeVersion.id.desc()).first()

    provider_row = db.query(EmailProviderSettings).first()
    smtp_configured = get_email_provider(provider_row) is not None
    full_body = compose_full_email_text(draft)

    return {
        "draft": {
            "id": draft.id,
            "campaign_id": draft.campaign_id,
            "company_id": draft.company_id,
            "company_name": comp.name if comp else "",
            "company_website": comp.website if comp else "",
            "company_country": draft.company_country,
            "recipient_name": draft.recipient_name,
            "recipient_email": draft.recipient_email,
            "department": draft.department,
            "target_role": draft.target_role,
            "job_id": draft.job_id,
            "job_description": draft.job_description,
            "skills_to_highlight": draft.skills_to_highlight,
            "experience_to_highlight": draft.experience_to_highlight,
            "additional_context": draft.additional_context,
            "tone": draft.tone,
            "length": draft.length,
            "language": draft.language,
            "relocation_enabled": draft.relocation_enabled,
            "relocation_reason": draft.relocation_reason,
            "active_version_id": draft.active_version_id,
            "current_revision": draft.current_revision,
            "selected_variation": draft.selected_variation,
            "variations": draft.variations,
            "subject": draft.subject,
            "greeting": draft.greeting,
            "body": draft.body,
            "relocation_paragraph": draft.relocation_paragraph,
            "closing": draft.closing,
            "full_body": full_body,
            "is_approved_to_send": draft.is_approved_to_send,
            "status": draft.status,
            "notes": camp.notes if camp else "",
            "follow_up_date": draft.follow_up_date.isoformat() if draft.follow_up_date else None,
            "sent_at": draft.sent_at.isoformat() if draft.sent_at else None,
            "created_at": draft.created_at.isoformat() if draft.created_at else None,
            "updated_at": draft.updated_at.isoformat() if draft.updated_at else None,
        },
        "versions": versions,
        "messages": msgs,
        "attachments": attachments,
        "sent_emails": sent_logs,
        "smtp_configured": smtp_configured,
        "mailto_url": build_mailto_link(draft.recipient_email, draft.subject, full_body),
        "recommended_resume": {
            "id": recommended_version.id,
            "version_name": recommended_version.version_name,
            "ats_score": recommended_version.ats_score,
        }
        if recommended_version
        else None,
    }


@router.get("/dashboard")
def get_cold_email_dashboard(db: Session = Depends(get_db)):
    drafts = db.query(ColdEmailDraft).order_by(ColdEmailDraft.updated_at.desc()).all()
    sent = db.query(SentEmail).filter(SentEmail.status == "sent").all()
    companies = {d.company_id for d in drafts}
    now = datetime.now(timezone.utc)

    total_drafted = len(drafts)
    total_sent = sum(1 for d in drafts if d.status in ("Sent", "Follow-up Due", "Replied", "Interview", "Closed"))
    draft_only = sum(1 for d in drafts if d.status in ("Draft", "Ready to Send"))
    replies = sum(1 for d in drafts if d.status in ("Replied", "Interview"))
    international = sum(1 for d in drafts if d.company_country and d.company_country.strip().lower() not in ("india", "in"))
    follow_ups_due = sum(
        1
        for d in drafts
        if d.status == "Follow-up Due"
        or (d.status == "Sent" and d.follow_up_date and d.follow_up_date.replace(tzinfo=timezone.utc) <= now)
    )

    country_cnt = Counter((d.company_country or "Unspecified") for d in drafts)
    role_cnt = Counter((d.target_role or "Unspecified") for d in drafts)
    status_cnt = Counter(d.status for d in drafts)

    # Emails sent over last 7 days
    today = now.date()
    timeline = {}
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        timeline[day.isoformat()] = {"day": day.strftime("%a"), "sent": 0, "drafted": 0}
    for d in drafts:
        if d.created_at and d.created_at.date().isoformat() in timeline:
            timeline[d.created_at.date().isoformat()]["drafted"] += 1
    for s in sent:
        if s.sent_at and s.sent_at.date().isoformat() in timeline:
            timeline[s.sent_at.date().isoformat()]["sent"] += 1

    comp_map = {c.id: c.name for c in db.query(Company).all()}
    recent = [
        {
            "id": d.id,
            "company_name": comp_map.get(d.company_id, "Company"),
            "company_country": d.company_country,
            "target_role": d.target_role,
            "recipient_email": d.recipient_email,
            "status": d.status,
            "relocation_enabled": d.relocation_enabled,
            "updated_at": d.updated_at.isoformat() if d.updated_at else None,
        }
        for d in drafts[:6]
    ]

    return {
        "metrics": {
            "total_companies_contacted": len(companies),
            "total_emails_drafted": total_drafted,
            "total_emails_sent": max(total_sent, len(sent)),
            "follow_ups_due": follow_ups_due,
            "replies_received": replies,
            "international_opportunities": international,
            "draft_emails": draft_only,
        },
        "charts": {
            "emails_over_time": list(timeline.values()),
            "outreach_by_country": [{"name": k, "value": v} for k, v in country_cnt.most_common(6)],
            "outreach_by_role": [{"name": k, "value": v} for k, v in role_cnt.most_common(6)],
            "status_distribution": [{"name": k, "value": v} for k, v in status_cnt.items()],
        },
        "recent_activity": recent,
    }


@router.get("/profile")
def get_master_email_profile(db: Session = Depends(get_db)):
    profile = db.query(MasterEmailProfile).order_by(MasterEmailProfile.id.desc()).first()
    if profile:
        return _serialize_profile(profile)
    master = _get_active_master(db)
    return _prefill_profile_from_master(master)


@router.put("/profile")
def save_master_email_profile(payload: MasterEmailProfilePayload, db: Session = Depends(get_db)):
    if not payload.is_approved:
        raise HTTPException(
            status_code=400,
            detail="Explicit user approval is required before saving the Master Cold Email Profile.",
        )
    if payload.professional_email and not validate_email_syntax(payload.professional_email):
        raise HTTPException(status_code=400, detail="Invalid professional email address syntax.")

    user = _get_or_create_user(db)
    profile = db.query(MasterEmailProfile).order_by(MasterEmailProfile.id.desc()).first()
    if not profile:
        profile = MasterEmailProfile(user_id=user.id)
        db.add(profile)

    for k, v in payload.model_dump().items():
        setattr(profile, k, v)
    db.commit()
    db.refresh(profile)
    return _serialize_profile(profile)


@router.post("/contacts/discover")
def find_company_contacts(payload: ContactFinderRequest, db: Session = Depends(get_db)):
    res = discover_company_contacts(
        company_name=payload.company_name,
        website_or_domain=payload.website_or_domain or "",
        country=payload.country or "",
        department=payload.department or "",
        use_web_search=payload.use_web_search,
    )
    comp = _get_or_create_company(db, payload.company_name, res["website"], payload.country or "")
    for c in res["contacts"]:
        exists = (
            db.query(CompanyContact)
            .filter(CompanyContact.company_id == comp.id, CompanyContact.email == c["email"])
            .first()
        )
        if not exists:
            db.add(
                CompanyContact(
                    company_id=comp.id,
                    email=c["email"],
                    department=payload.department or "",
                    category=c["category"],
                    source_url=c["source_url"],
                    verification_status=c["verification_status"],
                )
            )
    db.commit()
    saved_contacts = db.query(CompanyContact).filter(CompanyContact.company_id == comp.id).all()
    return {
        **res,
        "company_id": comp.id,
        "saved_contacts": [
            {
                "id": sc.id,
                "email": sc.email,
                "recipient_name": sc.recipient_name,
                "department": sc.department,
                "category": sc.category,
                "source_url": sc.source_url,
                "verification_status": sc.verification_status,
                "discovered_at": sc.discovered_at.isoformat() if sc.discovered_at else None,
            }
            for sc in saved_contacts
        ],
    }


@router.post("/contacts/manual")
def add_manual_company_contact(payload: ManualContactRequest, db: Session = Depends(get_db)):
    if not validate_email_syntax(payload.email):
        raise HTTPException(status_code=400, detail=f"Invalid email address '{payload.email}'.")

    comp = _get_or_create_company(db, payload.company_name, payload.website_or_domain or "", payload.country or "")
    status = verify_email_status(payload.email.strip(), publicly_listed=False)
    contact = CompanyContact(
        company_id=comp.id,
        email=payload.email.strip(),
        recipient_name=(payload.recipient_name or "").strip(),
        department=(payload.department or "").strip(),
        category=payload.category or "manual",
        source_url="manual://user-entry",
        verification_status=status,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return {
        "id": contact.id,
        "company_id": comp.id,
        "email": contact.email,
        "recipient_name": contact.recipient_name,
        "department": contact.department,
        "category": contact.category,
        "source_url": contact.source_url,
        "verification_status": contact.verification_status,
        "discovered_at": contact.discovered_at.isoformat() if contact.discovered_at else None,
    }


@router.post("/generate")
def generate_cold_email(payload: ColdEmailGenerateRequest, db: Session = Depends(get_db)):
    if payload.recipient_email and not validate_email_syntax(payload.recipient_email):
        raise HTTPException(status_code=400, detail="Recipient email address syntax is invalid.")

    master = (
        db.query(MasterResume).filter(MasterResume.id == payload.master_resume_id).first()
        if payload.master_resume_id
        else _get_active_master(db)
    )
    if not master:
        raise HTTPException(status_code=400, detail="No Master Resume found. Upload your Master Resume first.")

    profile_row = db.query(MasterEmailProfile).order_by(MasterEmailProfile.id.desc()).first()
    profile_data = _serialize_profile(profile_row) if profile_row else _prefill_profile_from_master(master)

    reloc = evaluate_relocation_intelligence(
        company_country=payload.company_country or "",
        profile_data=profile_data,
        user_override=payload.include_relocation,
    )
    if reloc["requires_country_confirmation"]:
        raise HTTPException(
            status_code=422,
            detail={"message": reloc["reason"], "code": "country_required"},
        )

    comp = _get_or_create_company(db, payload.company_name, payload.company_website or "", payload.company_country or "")
    camp = OutreachCampaign(
        company_id=comp.id,
        job_workspace_id=payload.job_id,
        title=f"{payload.company_name} — {payload.target_role}",
        target_role=payload.target_role,
        country=payload.company_country or "",
        status="Draft",
    )
    db.add(camp)
    db.flush()

    draft = ColdEmailDraft(
        campaign_id=camp.id,
        master_email_profile_id=profile_row.id if profile_row else None,
        master_resume_id=master.id,
        job_id=payload.job_id,
        company_id=comp.id,
        recipient_name=(payload.recipient_name or "").strip(),
        recipient_email=(payload.recipient_email or "").strip(),
        department=(payload.department or "").strip(),
        company_country=(payload.company_country or "").strip(),
        target_role=payload.target_role.strip(),
        job_description=payload.job_description or "",
        skills_to_highlight=payload.skills_to_highlight,
        experience_to_highlight=payload.experience_to_highlight or "",
        additional_context=payload.additional_context or "",
        tone=payload.tone,
        length=payload.length,
        language=payload.language,
        relocation_enabled=reloc["relocation_enabled"],
        relocation_reason=reloc["reason"],
        current_revision=1,
        selected_variation="A",
        status="Draft",
    )
    db.add(draft)
    db.flush()

    attachment_name = ""
    has_attachment = False
    if payload.attachment_type and payload.attachment_type != "none":
        att = _resolve_attachment(
            db,
            draft.id,
            payload.attachment_type,
            payload.master_resume_id or master.id,
            payload.resume_version_id,
            payload.attachment_format,
            payload.company_name,
            payload.target_role,
        )
        attachment_name = att.filename
        has_attachment = True

    ai_cfg = db.query(AISettings).first()
    variations = generate_cold_email_variations(
        profile_data=profile_data,
        master_resume_data=master.structured_data,
        company_name=payload.company_name,
        company_country=payload.company_country or "",
        recipient_name=payload.recipient_name or "",
        target_role=payload.target_role,
        job_description=payload.job_description or "",
        skills_to_highlight=payload.skills_to_highlight,
        experience_to_highlight=payload.experience_to_highlight or "",
        additional_context=payload.additional_context or "",
        tone=payload.tone,
        length=payload.length,
        language=payload.language,
        relocation_enabled=reloc["relocation_enabled"],
        has_attachment=has_attachment,
        attachment_name=attachment_name,
        ai_provider=get_ai_provider(ai_cfg),
    )

    var_a = variations["A"]
    draft.variations = variations
    draft.subject = var_a["subject"]
    draft.greeting = var_a["greeting"]
    draft.body = var_a["body"]
    draft.relocation_paragraph = var_a.get("relocation_paragraph", "")
    draft.closing = var_a["closing"]

    ver1 = ColdEmailVersion(
        draft_id=draft.id,
        version_number=1,
        version_label="V1: Initial AI-generated cold email",
        edit_source="initial_ai",
        variation_key="A",
        subject=draft.subject,
        greeting=draft.greeting,
        body=draft.body,
        relocation_paragraph=draft.relocation_paragraph,
        closing=draft.closing,
        change_summary="Generated 3 personalized variations (A/B/C).",
    )
    db.add(ver1)
    db.flush()
    draft.active_version_id = ver1.id

    conv = db.query(ColdEmailConversation).filter(ColdEmailConversation.draft_id == draft.id).first()
    if not conv:
        conv = ColdEmailConversation(draft_id=draft.id)
        db.add(conv)
        db.flush()
    db.add(
        ColdEmailMessage(
            conversation_id=conv.id,
            role="assistant",
            content=(
                f"I generated 3 cold email variations for **{payload.company_name}** ({payload.target_role}). "
                f"{reloc['reason']} Ask me to adjust tone, shorten, highlight specific skills, or refine the relocation note."
            ),
            target_sections=["subject", "body"],
            applied_version_id=ver1.id,
        )
    )

    db.commit()
    db.refresh(draft)
    return _serialize_draft_workspace(db, draft)


@router.get("/drafts")
def list_cold_email_drafts(
    status: Optional[str] = Query(None),
    country: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    drafts = db.query(ColdEmailDraft).order_by(ColdEmailDraft.updated_at.desc()).all()
    comp_map = {c.id: c.name for c in db.query(Company).all()}
    out = []
    for d in drafts:
        cname = comp_map.get(d.company_id, "")
        if status and status != "All" and d.status != status:
            continue
        if country and country != "All" and d.company_country.lower() != country.lower():
            continue
        if search:
            q = search.lower()
            if q not in cname.lower() and q not in d.target_role.lower() and q not in (d.recipient_email or "").lower():
                continue
        att = d.attachments[0] if d.attachments else None
        last_sent = d.sent_emails[-1] if d.sent_emails else None
        out.append(
            {
                "id": d.id,
                "campaign_id": d.campaign_id,
                "company_name": cname,
                "company_country": d.company_country,
                "recipient_name": d.recipient_name,
                "recipient_email": d.recipient_email,
                "target_role": d.target_role,
                "subject": d.subject,
                "status": d.status,
                "relocation_enabled": d.relocation_enabled,
                "attachment_filename": att.filename if att else None,
                "provider_status": last_sent.status if last_sent else None,
                "follow_up_date": d.follow_up_date.isoformat() if d.follow_up_date else None,
                "sent_at": d.sent_at.isoformat() if d.sent_at else None,
                "created_at": d.created_at.isoformat() if d.created_at else None,
                "updated_at": d.updated_at.isoformat() if d.updated_at else None,
            }
        )
    return out


@router.get("/drafts/{draft_id}")
def get_cold_email_draft(draft_id: int, db: Session = Depends(get_db)):
    draft = db.query(ColdEmailDraft).filter(ColdEmailDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Cold email draft not found")
    return _serialize_draft_workspace(db, draft)


@router.post("/drafts/{draft_id}/chat")
def conversational_edit_cold_email(draft_id: int, payload: ColdEmailChatRequest, db: Session = Depends(get_db)):
    draft = db.query(ColdEmailDraft).filter(ColdEmailDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Cold email draft not found")
    if payload.expected_revision is not None and payload.expected_revision != draft.current_revision:
        raise HTTPException(status_code=409, detail="Draft updated elsewhere. Refresh to load latest revision.")

    comp = db.query(Company).filter(Company.id == draft.company_id).first()
    profile_row = db.query(MasterEmailProfile).filter(MasterEmailProfile.id == draft.master_email_profile_id).first()
    master = db.query(MasterResume).filter(MasterResume.id == draft.master_resume_id).first()
    profile_data = _serialize_profile(profile_row) if profile_row else _prefill_profile_from_master(master)

    conv = db.query(ColdEmailConversation).filter(ColdEmailConversation.draft_id == draft.id).first()
    if not conv:
        conv = ColdEmailConversation(draft_id=draft.id)
        db.add(conv)
        db.flush()

    db.add(ColdEmailMessage(conversation_id=conv.id, role="user", content=payload.instruction, target_sections=[]))

    ai_cfg = db.query(AISettings).first()
    edit_res = run_cold_email_edit(
        instruction=payload.instruction,
        current_email={
            "subject": draft.subject,
            "greeting": draft.greeting,
            "body": draft.body,
            "relocation_paragraph": draft.relocation_paragraph,
            "closing": draft.closing,
        },
        profile_data=profile_data,
        company_name=comp.name if comp else "Company",
        company_country=draft.company_country,
        target_role=draft.target_role,
        relocation_enabled=draft.relocation_enabled,
        ai_provider=get_ai_provider(ai_cfg),
        explicit_section=payload.target_section,
    )

    revised = edit_res["revised_email"]
    draft.subject = revised["subject"]
    draft.greeting = revised["greeting"]
    draft.body = revised["body"]
    draft.relocation_paragraph = revised.get("relocation_paragraph", "")
    draft.closing = revised["closing"]
    draft.current_revision += 1

    max_v = max((v.version_number for v in draft.versions), default=1)
    new_v = ColdEmailVersion(
        draft_id=draft.id,
        version_number=max_v + 1,
        version_label=f"V{max_v + 1}: AI {', '.join(edit_res['target_sections'])} edit",
        edit_source="ai_chat",
        variation_key=draft.selected_variation,
        subject=draft.subject,
        greeting=draft.greeting,
        body=draft.body,
        relocation_paragraph=draft.relocation_paragraph,
        closing=draft.closing,
        change_summary=edit_res["change_summary"],
    )
    db.add(new_v)
    db.flush()
    draft.active_version_id = new_v.id

    db.add(
        ColdEmailMessage(
            conversation_id=conv.id,
            role="assistant",
            content=f"{edit_res['change_summary']} (Saved as V{max_v + 1}).",
            target_sections=edit_res["target_sections"],
            applied_version_id=new_v.id,
        )
    )
    db.commit()
    db.refresh(draft)
    return _serialize_draft_workspace(db, draft)


@router.post("/drafts/{draft_id}/save")
def save_cold_email_manual_edits(draft_id: int, payload: ColdEmailManualSaveRequest, db: Session = Depends(get_db)):
    draft = db.query(ColdEmailDraft).filter(ColdEmailDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Cold email draft not found")
    if payload.expected_revision is not None and payload.expected_revision != draft.current_revision:
        raise HTTPException(status_code=409, detail="Stale revision; refresh before overwriting.")
    if payload.recipient_email is not None and payload.recipient_email.strip() and not validate_email_syntax(payload.recipient_email):
        raise HTTPException(status_code=400, detail="Invalid recipient email syntax.")

    draft.subject = payload.subject
    draft.greeting = payload.greeting
    draft.body = payload.body
    draft.relocation_paragraph = payload.relocation_paragraph if draft.relocation_enabled else ""
    draft.closing = payload.closing
    if payload.recipient_name is not None:
        draft.recipient_name = payload.recipient_name
    if payload.recipient_email is not None:
        draft.recipient_email = payload.recipient_email.strip()
    if payload.selected_variation is not None:
        draft.selected_variation = payload.selected_variation
    draft.current_revision += 1

    if payload.create_version:
        max_v = max((v.version_number for v in draft.versions), default=1)
        new_v = ColdEmailVersion(
            draft_id=draft.id,
            version_number=max_v + 1,
            version_label=payload.version_label or f"V{max_v + 1}: Manual edit",
            edit_source="manual_edit",
            variation_key=draft.selected_variation,
            subject=draft.subject,
            greeting=draft.greeting,
            body=draft.body,
            relocation_paragraph=draft.relocation_paragraph,
            closing=draft.closing,
            change_summary="Saved manual edits.",
        )
        db.add(new_v)
        db.flush()
        draft.active_version_id = new_v.id

    db.commit()
    db.refresh(draft)
    return _serialize_draft_workspace(db, draft)


@router.post("/drafts/{draft_id}/restore/{version_id}")
def restore_cold_email_version(draft_id: int, version_id: int, db: Session = Depends(get_db)):
    draft = db.query(ColdEmailDraft).filter(ColdEmailDraft.id == draft_id).first()
    ver = db.query(ColdEmailVersion).filter(ColdEmailVersion.id == version_id, ColdEmailVersion.draft_id == draft_id).first()
    if not draft or not ver:
        raise HTTPException(status_code=404, detail="Draft or version not found")

    draft.subject = ver.subject
    draft.greeting = ver.greeting
    draft.body = ver.body
    draft.relocation_paragraph = ver.relocation_paragraph
    draft.closing = ver.closing
    draft.selected_variation = ver.variation_key
    draft.active_version_id = ver.id
    draft.current_revision += 1
    db.commit()
    db.refresh(draft)
    return _serialize_draft_workspace(db, draft)


@router.post("/drafts/{draft_id}/attachment")
def attach_resume_to_draft(draft_id: int, payload: ColdEmailAttachmentRequest, db: Session = Depends(get_db)):
    draft = db.query(ColdEmailDraft).filter(ColdEmailDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Cold email draft not found")
    comp = db.query(Company).filter(Company.id == draft.company_id).first()

    # Replace existing attachment
    db.query(EmailAttachment).filter(EmailAttachment.draft_id == draft.id).delete()
    _resolve_attachment(
        db,
        draft.id,
        payload.attachment_type,
        payload.master_resume_id or draft.master_resume_id,
        payload.resume_version_id,
        payload.format,
        comp.name if comp else "Company",
        draft.target_role,
    )
    db.commit()
    db.refresh(draft)
    return _serialize_draft_workspace(db, draft)


@router.delete("/drafts/{draft_id}/attachment/{att_id}")
def remove_draft_attachment(draft_id: int, att_id: int, db: Session = Depends(get_db)):
    att = db.query(EmailAttachment).filter(EmailAttachment.id == att_id, EmailAttachment.draft_id == draft_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Attachment not found")
    db.delete(att)
    db.commit()
    draft = db.query(ColdEmailDraft).filter(ColdEmailDraft.id == draft_id).first()
    return _serialize_draft_workspace(db, draft)


@router.post("/drafts/{draft_id}/send")
def send_cold_email(draft_id: int, payload: ColdEmailSendRequest, db: Session = Depends(get_db)):
    draft = db.query(ColdEmailDraft).filter(ColdEmailDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Cold email draft not found")

    if payload.is_approved_to_send is not None:
        draft.is_approved_to_send = payload.is_approved_to_send

    if not payload.confirm_send or not draft.is_approved_to_send:
        raise HTTPException(
            status_code=400,
            detail="Explicit user approval (confirm_send & approval) is required before sending.",
        )

    # Prevent duplicate sends
    already_sent = (
        db.query(SentEmail)
        .filter(SentEmail.draft_id == draft.id, SentEmail.status == "sent")
        .first()
    )
    if already_sent:
        raise HTTPException(
            status_code=409,
            detail="This email draft has already been sent. Create a follow-up or new draft to send again.",
        )

    if not validate_email_syntax(draft.recipient_email):
        raise HTTPException(status_code=400, detail="A valid recipient email address is required before sending.")
    if not draft.subject.strip() or not draft.body.strip():
        raise HTTPException(status_code=400, detail="Subject and body cannot be empty.")

    att = draft.attachments[0] if draft.attachments else None
    att_path: Optional[Path] = None
    att_name: Optional[str] = None
    if att:
        p = Path(att.file_path)
        if not p.exists():
            raise HTTPException(
                status_code=400,
                detail=f"Attached resume file '{att.filename}' is missing on disk. Please re-attach before sending.",
            )
        att_path = p
        att_name = att.filename

    provider_row = db.query(EmailProviderSettings).first()
    provider = get_email_provider(provider_row)
    if provider is None:
        raise HTTPException(
            status_code=400,
            detail="No SMTP email provider is configured. Configure SMTP settings or use Copy / Open Mail App.",
        )

    full_body = compose_full_email_text(draft)
    send_res = provider.send_email(
        to_email=draft.recipient_email,
        subject=draft.subject,
        body_text=full_body,
        attachment_path=att_path,
        attachment_filename=att_name,
    )

    now = datetime.now(timezone.utc)
    if not send_res["success"]:
        failed_log = SentEmail(
            draft_id=draft.id,
            campaign_id=draft.campaign_id,
            provider=provider.provider_name,
            recipient_email=draft.recipient_email,
            subject=draft.subject,
            body_snapshot=full_body,
            attachment_filename=att_name,
            status="failed",
            error_message=send_res["error"],
            sent_at=now,
        )
        db.add(failed_log)
        db.commit()
        raise HTTPException(status_code=502, detail=f"Email delivery failed: {send_res['error']}")

    sent_log = SentEmail(
        draft_id=draft.id,
        campaign_id=draft.campaign_id,
        provider=provider.provider_name,
        recipient_email=draft.recipient_email,
        subject=draft.subject,
        body_snapshot=full_body,
        attachment_filename=att_name,
        provider_message_id=send_res["message_id"],
        status="sent",
        sent_at=now,
    )
    db.add(sent_log)

    follow_days = payload.follow_up_days or (provider_row.default_follow_up_days if provider_row else 5)
    follow_dt = now + timedelta(days=follow_days)
    draft.status = "Sent"
    draft.sent_at = now
    draft.follow_up_date = follow_dt
    if draft.campaign:
        draft.campaign.status = "Sent"

    db.add(
        FollowUpReminder(
            draft_id=draft.id,
            campaign_id=draft.campaign_id,
            due_date=follow_dt,
            note=f"Suggested follow-up ({follow_days} days after sending)",
        )
    )
    db.commit()
    db.refresh(draft)
    return _serialize_draft_workspace(db, draft)


@router.patch("/drafts/{draft_id}/status")
def update_outreach_status(draft_id: int, payload: OutreachStatusUpdateRequest, db: Session = Depends(get_db)):
    draft = db.query(ColdEmailDraft).filter(ColdEmailDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Outreach record not found")
    draft.status = payload.status
    if draft.campaign:
        draft.campaign.status = payload.status
        if payload.notes is not None:
            draft.campaign.notes = payload.notes
    if payload.follow_up_date:
        try:
            draft.follow_up_date = datetime.fromisoformat(payload.follow_up_date.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid follow_up_date ISO format")
    db.commit()
    db.refresh(draft)
    return _serialize_draft_workspace(db, draft)


@router.delete("/drafts/{draft_id}")
def delete_outreach_draft(draft_id: int, db: Session = Depends(get_db)):
    draft = db.query(ColdEmailDraft).filter(ColdEmailDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Outreach draft not found")
    camp = draft.campaign
    db.delete(draft)
    db.flush()
    if camp and not camp.drafts:
        db.delete(camp)
    db.commit()
    return {"deleted": True, "id": draft_id}


@router.get("/provider-settings")
def get_email_provider_settings(db: Session = Depends(get_db)):
    row = db.query(EmailProviderSettings).first()
    cfg = get_settings()
    if not row:
        row = EmailProviderSettings(
            provider_type="smtp",
            smtp_host=cfg.SMTP_HOST,
            smtp_port=cfg.SMTP_PORT,
            smtp_username=cfg.SMTP_USERNAME,
            smtp_from_email=cfg.SMTP_FROM_EMAIL,
            smtp_from_name=cfg.SMTP_FROM_NAME,
            smtp_use_tls=cfg.SMTP_USE_TLS,
            default_follow_up_days=5,
        )
        db.add(row)
        db.commit()
        db.refresh(row)

    return {
        "provider_type": row.provider_type,
        "smtp_host": row.smtp_host or cfg.SMTP_HOST,
        "smtp_port": row.smtp_port or cfg.SMTP_PORT,
        "smtp_username": row.smtp_username or cfg.SMTP_USERNAME,
        "smtp_from_email": row.smtp_from_email or cfg.SMTP_FROM_EMAIL,
        "smtp_from_name": row.smtp_from_name or cfg.SMTP_FROM_NAME,
        "smtp_use_tls": row.smtp_use_tls,
        "smtp_password_configured": bool(cfg.SMTP_PASSWORD),
        "smtp_ready": get_email_provider(row) is not None,
        "default_follow_up_days": row.default_follow_up_days,
    }


@router.put("/provider-settings")
def update_email_provider_settings(payload: EmailProviderSettingsUpdate, db: Session = Depends(get_db)):
    row = db.query(EmailProviderSettings).first()
    if not row:
        row = EmailProviderSettings()
        db.add(row)
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(row, k, v)
    db.commit()
    return get_email_provider_settings(db)
