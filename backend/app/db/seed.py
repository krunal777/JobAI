from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy.orm import Session

from app.config import get_settings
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
    ResumeSection,
    ResumeVersion,
    SkillProfile,
    User,
)
from app.services.ats_analyzer import run_ats_analysis
from app.services.exporter import build_export_filename, generate_docx_resume, generate_pdf_resume
from app.services.job_analyzer import heuristic_analyze_job
from app.services.market_research import generate_market_insights
from app.services.matching_engine import heuristic_match_resume
from app.services.optimizer import optimize_resume_for_job
from app.ai.provider import LocalSmartProvider

SAMPLE_RESUME_DATA = {
    "personal_info": {
        "full_name": "Alex Morgan",
        "email": "alex.morgan@example.com",
        "phone": "+1 (555) 234-8910",
        "location": "San Francisco, CA",
        "linkedin": "https://linkedin.com/in/alexmorgan-dev",
        "portfolio": "https://alexmorgan.dev",
        "github": "https://github.com/alexmorgan-dev",
    },
    "profile": {
        "headline": "Full Stack Software Engineer",
        "summary": "Full Stack Software Engineer with 5+ years of experience building scalable web applications and cloud-backed APIs using TypeScript, React, Next.js, Python, and PostgreSQL.",
        "years_of_experience": 5.0,
    },
    "work_experience": [
        {
            "id": "exp_1",
            "company": "Nimbus Cloud Systems",
            "job_title": "Senior Software Engineer",
            "location": "San Francisco, CA",
            "start_date": "Jan 2023",
            "end_date": "Present",
            "is_current": True,
            "responsibilities": [
                "Architected customer analytics dashboards using React, TypeScript, and Next.js.",
                "Designed high-throughput REST APIs with Python, FastAPI, and PostgreSQL.",
                "Collaborated with DevOps to containerize microservices with Docker and deploy on AWS.",
            ],
            "achievements": [
                "Reduced dashboard initial load latency by 42% through server-side caching and query optimization.",
                "Improved CI/CD deployment reliability with automated Playwright and Pytest test suites.",
            ],
            "technologies": ["TypeScript", "React", "Next.js", "Python", "FastAPI", "PostgreSQL", "Docker", "AWS"],
        },
        {
            "id": "exp_2",
            "company": "BrightPath FinTech",
            "job_title": "Software Engineer",
            "location": "Austin, TX",
            "start_date": "Jun 2020",
            "end_date": "Dec 2022",
            "is_current": False,
            "responsibilities": [
                "Developed responsive financial workflow interfaces in React and Tailwind CSS.",
                "Maintained Node.js and PostgreSQL services handling daily transaction reconciliation.",
            ],
            "achievements": [
                "Automated reconciliation reporting, saving operations teams 12 hours per week.",
            ],
            "technologies": ["JavaScript", "TypeScript", "React", "Node.js", "PostgreSQL", "Tailwind CSS"],
        },
    ],
    "education": [
        {
            "id": "edu_1",
            "institution": "University of California, Davis",
            "degree": "Bachelor of Science",
            "field_of_study": "Computer Science",
            "graduation_year": "2020",
            "gpa": "3.8",
            "highlights": ["Graduated with Honors"],
        }
    ],
    "technical_skills": {
        "programming_languages": ["TypeScript", "JavaScript", "Python", "SQL"],
        "frameworks": ["React", "Next.js", "FastAPI", "Node.js", "Tailwind CSS"],
        "libraries": ["SQLAlchemy", "Pydantic", "REST APIs", "Redux"],
        "databases": ["PostgreSQL", "SQLite", "Redis"],
        "cloud_technologies": ["AWS", "Docker", "CI/CD", "GitHub Actions"],
        "tools": ["Git", "Pytest", "Playwright", "Jest"],
        "other": [],
    },
    "projects": [
        {
            "id": "proj_1",
            "name": "OpenMetrics Telemetry Portal",
            "description": "Real-time API observability dashboard built with Next.js, FastAPI, and PostgreSQL.",
            "contributions": [
                "Implemented streaming log filtering and role-based access control.",
                "Configured Docker Compose local stack with automated Pytest integration tests.",
            ],
            "technologies": ["Next.js", "TypeScript", "FastAPI", "PostgreSQL", "Docker"],
            "url": "https://github.com/alexmorgan-dev/openmetrics",
        }
    ],
    "certifications": [
        {"name": "AWS Certified Developer – Associate", "issuer": "Amazon Web Services", "date": "2023"}
    ],
    "awards": ["Nimbus Engineering Excellence Award 2024"],
    "languages": ["English (Native)"],
    "relevant_achievements": ["Speaker at Bay Area Python Meetup on FastAPI architecture"],
}

SAMPLE_JD = """Stripe is looking for a Senior Full Stack Engineer to join our Merchant Dashboard team.
Responsibilities:
- Build fast, accessible, resilient web interfaces in React, TypeScript, and Next.js.
- Design and maintain backend APIs using Python or Node.js backed by PostgreSQL and Redis.
- Partner with product managers and designers to deliver end-to-end payment insights features.
- Write comprehensive automated tests (Jest, Playwright, Pytest) and maintain CI/CD pipelines.

Requirements:
- 4+ years of full stack software engineering experience.
- Strong proficiency in TypeScript, React, Next.js, and modern CSS / Tailwind CSS.
- Experience designing REST APIs and relational schemas in PostgreSQL.
- Familiarity with Docker, AWS, and automated testing frameworks.

Preferred:
- Experience with GraphQL, Kubernetes, or Terraform.
- Prior FinTech or payments domain experience."""


def seed_initial_data(db: Session) -> None:
    """Seed initial user, AI settings, sample master resume, sample job, optimized version, and sample DOCX."""
    settings = get_settings()

    ai_cfg = db.query(AISettings).first()
    if not ai_cfg:
        ai_cfg = AISettings(
            provider=settings.DEFAULT_AI_PROVIDER,
            ollama_base_url=settings.OLLAMA_BASE_URL,
            ollama_model=settings.OLLAMA_MODEL,
            openai_model=settings.OPENAI_MODEL,
            enable_market_research=settings.ENABLE_MARKET_RESEARCH,
            default_optimization_mode="balanced",
            default_template="modern_professional",
        )
        db.add(ai_cfg)
        db.commit()

    user = db.query(User).first()
    if not user:
        user = User(
            name="Alex Morgan",
            email="alex.morgan@example.com",
            headline="Full Stack Software Engineer",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    # Create sample downloadable/uploadable resume file in sample_data/
    sample_dir = Path(settings.UPLOAD_DIR).parent.parent.parent / "sample_data"
    sample_dir.mkdir(parents=True, exist_ok=True)
    sample_docx = sample_dir / "sample_master_resume.docx"
    sample_pdf = sample_dir / "sample_master_resume.pdf"
    if not sample_docx.exists():
        generate_docx_resume(
            SAMPLE_RESUME_DATA,
            "modern_professional",
            {"font": "Inter", "font_size": 10, "accent_color": "#1e3a5f"},
            sample_docx,
        )
    if not sample_pdf.exists():
        generate_pdf_resume(
            SAMPLE_RESUME_DATA,
            "modern_professional",
            {"font": "Helvetica", "font_size": 10, "accent_color": "#1e3a5f"},
            sample_pdf,
        )

    existing_master = db.query(MasterResume).first()
    if existing_master:
        return

    raw_text_lines = [
        f"{SAMPLE_RESUME_DATA['personal_info']['full_name']}",
        f"{SAMPLE_RESUME_DATA['profile']['headline']}",
        f"{SAMPLE_RESUME_DATA['personal_info']['email']} | {SAMPLE_RESUME_DATA['personal_info']['phone']}",
        "Summary",
        SAMPLE_RESUME_DATA["profile"]["summary"],
    ]
    master = MasterResume(
        user_id=user.id,
        profile_name="Full Stack Engineering Master",
        is_active=True,
        original_filename="sample_master_resume.docx",
        file_type="docx",
        file_path=str(sample_docx),
        raw_text="\n".join(raw_text_lines),
        structured_data=SAMPLE_RESUME_DATA,
        version=1,
    )
    db.add(master)
    db.commit()
    db.refresh(master)

    for idx, (sec_key, title) in enumerate(
        [
            ("personal_info", "Personal Information"),
            ("profile", "Professional Profile"),
            ("work_experience", "Work Experience"),
            ("education", "Education"),
            ("technical_skills", "Technical Skills"),
            ("projects", "Projects"),
        ]
    ):
        db.add(
            ResumeSection(
                master_resume_id=master.id,
                section_key=sec_key,
                title=title,
                order_index=idx,
                content={"data": SAMPLE_RESUME_DATA.get(sec_key)},
            )
        )

    # Seed sample analyzed job + optimized version + ATS report
    req_data = heuristic_analyze_job(SAMPLE_JD, "Senior Full Stack Engineer", "Stripe")
    match_data = heuristic_match_resume(SAMPLE_RESUME_DATA, req_data)

    job = Job(
        user_id=user.id,
        company_name="Stripe",
        job_title="Senior Full Stack Engineer",
        job_url="https://stripe.com/jobs",
        location="San Francisco, CA",
        work_mode="hybrid",
        status="Shortlisted",
        match_percentage=match_data["overall_compatibility"],
        date_analyzed=datetime.now(timezone.utc) - timedelta(days=1),
        match_report=match_data,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    db.add(JobDescription(job_id=job.id, raw_text=SAMPLE_JD, sanitized_text=SAMPLE_JD))
    db.add(
        JobRequirement(
            job_id=job.id,
            extracted_title=req_data["job_title"],
            extracted_company=req_data["company"],
            required_experience=req_data["required_experience"],
            seniority_level=req_data["seniority_level"],
            industry_knowledge=req_data["industry_knowledge"],
            required_skills=req_data["required_skills"],
            preferred_skills=req_data["preferred_skills"],
            technical_stack=req_data["technical_stack"],
            responsibilities=req_data["responsibilities"],
            education_requirements=req_data["education_requirements"],
            soft_skills=req_data["soft_skills"],
            important_keywords=req_data["important_keywords"],
            ats_keywords=req_data["ats_keywords"],
            expected_qualifications=req_data["expected_qualifications"],
            categorized_keywords=req_data["categorized_keywords"],
        )
    )
    db.add(ApplicationTracking(job_id=job.id, status="Analyzed", notes="Initial JD analysis"))
    db.add(ApplicationTracking(job_id=job.id, status="Shortlisted", notes="Strong FinTech & Next.js alignment"))

    tmpl_cfg = {
        "font": "Helvetica",
        "font_size": 10,
        "line_spacing": 1.25,
        "margin_top": 0.6,
        "margin_bottom": 0.6,
        "margin_left": 0.65,
        "margin_right": 0.65,
        "accent_color": "#1e3a5f",
        "section_order": ["summary", "skills", "experience", "projects", "education", "certifications"],
    }
    opt_res = optimize_resume_for_job(SAMPLE_RESUME_DATA, req_data, "balanced", tmpl_cfg, LocalSmartProvider())

    export_dir = Path(settings.EXPORT_DIR)
    pdf_name = build_export_filename("Alex Morgan", "Stripe", "Senior Full Stack Engineer", "pdf")
    docx_name = build_export_filename("Alex Morgan", "Stripe", "Senior Full Stack Engineer", "docx")
    pdf_out = export_dir / pdf_name
    docx_out = export_dir / docx_name
    generate_pdf_resume(opt_res["structured_content"], "modern_professional", opt_res["template_config"], pdf_out)
    generate_docx_resume(opt_res["structured_content"], "modern_professional", opt_res["template_config"], docx_out)

    ats_res = run_ats_analysis(opt_res["structured_content"], req_data, str(pdf_out), opt_res["template_config"])
    job.ats_score = ats_res["overall_score"]

    ver = ResumeVersion(
        master_resume_id=master.id,
        master_resume_version=master.version,
        job_id=job.id,
        version_name="Stripe – Senior Full Stack Engineer (Balanced)",
        optimization_mode="balanced",
        template_name="modern_professional",
        template_config=opt_res["template_config"],
        structured_content=opt_res["structured_content"],
        missing_info_flags=opt_res["missing_info_flags"],
        ats_score=ats_res["overall_score"],
        match_percentage=match_data["overall_compatibility"],
        pdf_path=str(pdf_out),
        docx_path=str(docx_out),
        is_approved=True,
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

    insight_data = generate_market_insights(
        "Senior Full Stack Engineer",
        "FinTech & SaaS",
        SAMPLE_RESUME_DATA,
        False,
        LocalSmartProvider(),
    )
    db.add(
        MarketInsight(
            job_id=job.id,
            target_role=insight_data["target_role"],
            industry=insight_data["industry"],
            research_mode=insight_data["research_mode"],
            trending_skills=insight_data["trending_skills"],
            in_demand_technologies=insight_data["in_demand_technologies"],
            missing_from_master=insight_data["missing_from_master"],
            possessed_skills=insight_data["possessed_skills"],
            under_described_skills=insight_data["under_described_skills"],
            recommended_learning=insight_data["recommended_learning"],
            portfolio_project_suggestions=insight_data["portfolio_project_suggestions"],
            career_progression=insight_data["career_progression"],
            matching_job_titles=insight_data["matching_job_titles"],
            market_relevance_summary=insight_data["market_relevance_summary"],
            sources=insight_data["sources"],
        )
    )

    for sk_name, status, prio, ev, rec in [
        ("GraphQL", "recommended_to_learn", "High Priority", "Listed in preferred stack for Stripe", "Build a GraphQL gateway endpoint in a portfolio project."),
        ("Kubernetes", "recommended_to_learn", "Medium Priority", "Common for Senior Full Stack cloud roles", "Deploy a containerized FastAPI app to a local k3s/kind cluster."),
        ("Redis", "under_described", "Medium Priority", "Listed in Technical Skills", "Highlight caching metrics or session patterns in Nimbus experience bullets."),
    ]:
        db.add(
            SkillProfile(
                user_id=user.id,
                skill_name=sk_name,
                category="technical",
                status=status,
                priority=prio,
                evidence=ev,
                recommendation=rec,
            )
        )

    db.commit()
