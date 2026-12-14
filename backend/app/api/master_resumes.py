import uuid
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.ai.provider import get_ai_provider
from app.config import get_settings
from app.db.database import get_db
from app.models.models import AISettings, MasterResume, ResumeSection, User
from app.schemas.schemas import MasterResumeCreate, MasterResumeFromTextRequest, MasterResumeUpdate
from app.services.document_parser import (
    PDFExtractionError,
    build_source_references,
    extract_document_text,
    extract_structured_resume,
    validate_upload_file,
)

router = APIRouter(prefix="/master-resumes", tags=["Master Resumes"])


def _sync_resume_sections(db: Session, master: MasterResume, structured_data: dict) -> None:
    db.query(ResumeSection).filter(ResumeSection.master_resume_id == master.id).delete()
    mapping = [
        ("personal_info", "Personal Information"),
        ("profile", "Professional Profile"),
        ("work_experience", "Work Experience"),
        ("education", "Education"),
        ("technical_skills", "Technical Skills"),
        ("projects", "Projects"),
        ("certifications", "Certifications"),
        ("awards", "Awards"),
        ("languages", "Languages"),
        ("relevant_achievements", "Relevant Achievements"),
    ]
    for idx, (key, title) in enumerate(mapping):
        db.add(
            ResumeSection(
                master_resume_id=master.id,
                section_key=key,
                title=title,
                order_index=idx,
                content={"data": structured_data.get(key)},
            )
        )


def _get_or_create_default_user(db: Session) -> User:
    user = db.query(User).first()
    if not user:
        user = User(name="Local User")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


@router.get("")
def list_master_resumes(db: Session = Depends(get_db)):
    items = db.query(MasterResume).order_by(MasterResume.is_active.desc(), MasterResume.updated_at.desc()).all()
    return [
        {
            "id": m.id,
            "user_id": m.user_id,
            "profile_name": m.profile_name,
            "is_active": m.is_active,
            "original_filename": m.original_filename,
            "file_type": m.file_type,
            "raw_text": m.raw_text,
            "structured_data": m.structured_data,
            "source_references": m.source_references or {},
            "version": m.version,
            "created_at": m.created_at.isoformat(),
            "updated_at": m.updated_at.isoformat(),
        }
        for m in items
    ]


@router.post("/upload")
async def upload_master_resume(
    file: UploadFile = File(...),
    profile_name: str = Form("Primary Master Resume"),
    replace_id: Optional[int] = Form(None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    content = await file.read()
    try:
        file_type = validate_upload_file(file.filename or "", len(content), settings.max_upload_bytes, pdf_only=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"message": str(exc), "code": "unsupported_file_type"})

    safe_name = f"{uuid.uuid4().hex}_{Path(file.filename or 'resume').name}"
    dest_path = Path(settings.UPLOAD_DIR) / safe_name
    dest_path.write_bytes(content)

    try:
        raw_text, preview_meta = extract_document_text(dest_path, file_type)
    except PDFExtractionError as exc:
        try:
            dest_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise HTTPException(status_code=422, detail={"message": str(exc), "code": exc.code})
    except Exception as exc:
        try:
            dest_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise HTTPException(status_code=422, detail={"message": f"Failed to parse PDF: {exc}", "code": "corrupted_pdf"})

    ai_cfg = db.query(AISettings).first()
    ai_provider = get_ai_provider(ai_cfg)
    structured_data, extraction_engine = extract_structured_resume(raw_text, ai_provider)
    source_refs = build_source_references(raw_text, structured_data)

    user = _get_or_create_default_user(db)

    if replace_id:
        master = db.query(MasterResume).filter(MasterResume.id == replace_id).first()
        if not master:
            raise HTTPException(status_code=404, detail="Master resume profile not found")
        master.profile_name = profile_name or master.profile_name
        master.original_filename = file.filename
        master.file_type = file_type
        master.file_path = str(dest_path)
        master.raw_text = raw_text
        master.structured_data = structured_data
        master.source_references = source_refs
        master.version += 1
    else:
        db.query(MasterResume).update({"is_active": False})
        master = MasterResume(
            user_id=user.id,
            profile_name=profile_name,
            is_active=True,
            original_filename=file.filename,
            file_type=file_type,
            file_path=str(dest_path),
            raw_text=raw_text,
            structured_data=structured_data,
            source_references=source_refs,
            version=1,
        )
        db.add(master)

    db.commit()
    db.refresh(master)
    _sync_resume_sections(db, master, structured_data)
    db.commit()

    return {
        "id": master.id,
        "profile_name": master.profile_name,
        "is_active": master.is_active,
        "original_filename": master.original_filename,
        "file_type": master.file_type,
        "raw_text": master.raw_text,
        "structured_data": master.structured_data,
        "source_references": master.source_references,
        "version": master.version,
        "extraction_engine": extraction_engine,
        "preview_meta": preview_meta,
        "created_at": master.created_at.isoformat(),
        "updated_at": master.updated_at.isoformat(),
    }


@router.post("/from-text")
def create_master_resume_from_text(payload: MasterResumeFromTextRequest, db: Session = Depends(get_db)):
    """Alternative fallback when a PDF is image-only, password-protected, or corrupted."""
    ai_cfg = db.query(AISettings).first()
    ai_provider = get_ai_provider(ai_cfg)
    structured_data, extraction_engine = extract_structured_resume(payload.raw_text, ai_provider)
    source_refs = build_source_references(payload.raw_text, structured_data)
    user = _get_or_create_default_user(db)

    if payload.replace_id:
        master = db.query(MasterResume).filter(MasterResume.id == payload.replace_id).first()
        if not master:
            raise HTTPException(status_code=404, detail="Master resume profile not found")
        master.profile_name = payload.profile_name or master.profile_name
        master.original_filename = "pasted_resume.txt"
        master.file_type = "text"
        master.raw_text = payload.raw_text
        master.structured_data = structured_data
        master.source_references = source_refs
        master.version += 1
    else:
        db.query(MasterResume).update({"is_active": False})
        master = MasterResume(
            user_id=user.id,
            profile_name=payload.profile_name,
            is_active=True,
            original_filename="pasted_resume.txt",
            file_type="text",
            raw_text=payload.raw_text,
            structured_data=structured_data,
            source_references=source_refs,
            version=1,
        )
        db.add(master)

    db.commit()
    db.refresh(master)
    _sync_resume_sections(db, master, structured_data)
    db.commit()

    return {
        "id": master.id,
        "profile_name": master.profile_name,
        "is_active": master.is_active,
        "original_filename": master.original_filename,
        "file_type": master.file_type,
        "raw_text": master.raw_text,
        "structured_data": master.structured_data,
        "source_references": master.source_references,
        "version": master.version,
        "extraction_engine": extraction_engine,
        "created_at": master.created_at.isoformat(),
        "updated_at": master.updated_at.isoformat(),
    }


@router.post("")
def create_master_resume(payload: MasterResumeCreate, db: Session = Depends(get_db)):
    user = _get_or_create_default_user(db)
    if payload.is_active:
        db.query(MasterResume).update({"is_active": False})
    structured_dict = payload.structured_data.model_dump()
    master = MasterResume(
        user_id=user.id,
        profile_name=payload.profile_name,
        is_active=payload.is_active,
        file_type="manual",
        raw_text=payload.raw_text or "",
        structured_data=structured_dict,
        version=1,
    )
    db.add(master)
    db.commit()
    db.refresh(master)
    _sync_resume_sections(db, master, structured_dict)
    db.commit()
    return {
        "id": master.id,
        "profile_name": master.profile_name,
        "is_active": master.is_active,
        "structured_data": master.structured_data,
        "version": master.version,
    }


@router.get("/{resume_id}")
def get_master_resume(resume_id: int, db: Session = Depends(get_db)):
    master = db.query(MasterResume).filter(MasterResume.id == resume_id).first()
    if not master:
        raise HTTPException(status_code=404, detail="Master resume not found")
    return {
        "id": master.id,
        "profile_name": master.profile_name,
        "is_active": master.is_active,
        "original_filename": master.original_filename,
        "file_type": master.file_type,
        "raw_text": master.raw_text,
        "structured_data": master.structured_data,
        "source_references": master.source_references or {},
        "version": master.version,
        "created_at": master.created_at.isoformat(),
        "updated_at": master.updated_at.isoformat(),
    }


@router.put("/{resume_id}")
def update_master_resume(resume_id: int, payload: MasterResumeUpdate, db: Session = Depends(get_db)):
    master = db.query(MasterResume).filter(MasterResume.id == resume_id).first()
    if not master:
        raise HTTPException(status_code=404, detail="Master resume not found")
    if payload.profile_name is not None:
        master.profile_name = payload.profile_name
    if payload.is_active is True:
        db.query(MasterResume).filter(MasterResume.id != resume_id).update({"is_active": False})
        master.is_active = True
    if payload.structured_data is not None:
        master.structured_data = payload.structured_data.model_dump()
        master.version += 1
        _sync_resume_sections(db, master, master.structured_data)
    db.commit()
    db.refresh(master)
    return {
        "id": master.id,
        "profile_name": master.profile_name,
        "is_active": master.is_active,
        "structured_data": master.structured_data,
        "version": master.version,
        "updated_at": master.updated_at.isoformat(),
    }


@router.post("/{resume_id}/activate")
def activate_master_resume(resume_id: int, db: Session = Depends(get_db)):
    master = db.query(MasterResume).filter(MasterResume.id == resume_id).first()
    if not master:
        raise HTTPException(status_code=404, detail="Master resume not found")
    db.query(MasterResume).update({"is_active": False})
    master.is_active = True
    db.commit()
    return {"id": master.id, "is_active": True}


@router.delete("/{resume_id}")
def delete_master_resume(resume_id: int, db: Session = Depends(get_db)):
    master = db.query(MasterResume).filter(MasterResume.id == resume_id).first()
    if not master:
        raise HTTPException(status_code=404, detail="Master resume not found")
    was_active = master.is_active
    db.delete(master)
    db.flush()
    if was_active:
        next_m = db.query(MasterResume).order_by(MasterResume.updated_at.desc()).first()
        if next_m:
            next_m.is_active = True
    db.commit()
    return {"deleted": True, "id": resume_id}
