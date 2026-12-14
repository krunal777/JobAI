from fastapi import APIRouter

from app.api import ats, cold_email, dashboard, jobs, market, master_resumes, resumes, settings

api_router = APIRouter(prefix="/api")
api_router.include_router(dashboard.router)
api_router.include_router(master_resumes.router)
api_router.include_router(jobs.router)
api_router.include_router(resumes.router)
api_router.include_router(ats.router)
api_router.include_router(market.router)
api_router.include_router(settings.router)
api_router.include_router(cold_email.router)
