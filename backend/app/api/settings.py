from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.provider import test_ollama_connection
from app.config import get_settings
from app.db.database import get_db
from app.models.models import AISettings
from app.schemas.schemas import AISettingsUpdate
from app.services.backup import export_full_backup, restore_full_backup

router = APIRouter(prefix="/settings", tags=["Settings & Backup"])


def _get_or_create_settings(db: Session) -> AISettings:
    row = db.query(AISettings).first()
    if not row:
        cfg = get_settings()
        row = AISettings(
            provider=cfg.DEFAULT_AI_PROVIDER,
            ollama_base_url=cfg.OLLAMA_BASE_URL,
            ollama_model=cfg.OLLAMA_MODEL,
            openai_model=cfg.OPENAI_MODEL,
            enable_market_research=cfg.ENABLE_MARKET_RESEARCH,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


@router.get("")
def get_ai_settings(db: Session = Depends(get_db)):
    row = _get_or_create_settings(db)
    app_cfg = get_settings()
    ollama_status = test_ollama_connection(row.ollama_base_url)
    return {
        "provider": row.provider,
        "ollama_base_url": row.ollama_base_url,
        "ollama_model": row.ollama_model,
        "openai_model": row.openai_model,
        "openai_configured": bool(app_cfg.OPENAI_API_KEY),
        "enable_market_research": row.enable_market_research,
        "default_optimization_mode": row.default_optimization_mode,
        "default_template": row.default_template,
        "prompt_version": row.prompt_version,
        "ollama_status": ollama_status,
    }


@router.put("")
def update_ai_settings(payload: AISettingsUpdate, db: Session = Depends(get_db)):
    row = _get_or_create_settings(db)
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(row, field, val)
    db.commit()
    db.refresh(row)
    return get_ai_settings(db)


@router.post("/test-ollama")
def check_ollama(base_url: str | None = None, db: Session = Depends(get_db)):
    row = _get_or_create_settings(db)
    url = base_url or row.ollama_base_url
    return test_ollama_connection(url)


@router.get("/backup")
def download_backup(db: Session = Depends(get_db)):
    return export_full_backup(db)


@router.post("/restore")
def upload_restore(payload: Dict[str, Any], db: Session = Depends(get_db)):
    if "backup_version" not in payload:
        raise HTTPException(status_code=400, detail="Invalid backup JSON payload.")
    summary = restore_full_backup(db, payload)
    return {"restored": True, "summary": summary}
