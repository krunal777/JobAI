from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.db.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, default="Local User")
    email = Column(String(255), nullable=True)
    headline = Column(String(300), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    master_resumes = relationship("MasterResume", back_populates="user", cascade="all, delete-orphan")
    jobs = relationship("Job", back_populates="user", cascade="all, delete-orphan")
    skill_profiles = relationship("SkillProfile", back_populates="user", cascade="all, delete-orphan")


class MasterResume(Base):
    __tablename__ = "master_resumes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    profile_name = Column(String(200), nullable=False, default="Primary Master Resume")
    is_active = Column(Boolean, default=True, nullable=False)
    original_filename = Column(String(300), nullable=True)
    file_type = Column(String(20), nullable=True)  # pdf | docx | manual
    file_path = Column(String(500), nullable=True)
    raw_text = Column(Text, nullable=True)
    structured_data = Column(JSON, nullable=False, default=dict)
    source_references = Column(JSON, nullable=False, default=dict, server_default="{}")
    version = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="master_resumes")
    sections = relationship("ResumeSection", back_populates="master_resume", cascade="all, delete-orphan")
    resume_versions = relationship("ResumeVersion", back_populates="master_resume")


class ResumeSection(Base):
    __tablename__ = "resume_sections"

    id = Column(Integer, primary_key=True, index=True)
    master_resume_id = Column(Integer, ForeignKey("master_resumes.id", ondelete="CASCADE"), nullable=False)
    section_key = Column(String(100), nullable=False)  # personal_info, profile, experience, education, skills, projects, etc.
    title = Column(String(200), nullable=False)
    order_index = Column(Integer, default=0, nullable=False)
    content = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    master_resume = relationship("MasterResume", back_populates="sections")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    master_resume_id = Column(Integer, ForeignKey("master_resumes.id", ondelete="SET NULL"), nullable=True)
    company_name = Column(String(255), nullable=False)
    job_title = Column(String(255), nullable=False)
    job_url = Column(String(1000), nullable=True)
    location = Column(String(255), nullable=True)
    work_mode = Column(String(50), default="remote", nullable=False)  # remote | hybrid | onsite
    status = Column(String(50), default="Analyzed", nullable=False)
    match_percentage = Column(Float, nullable=True)
    ats_score = Column(Float, nullable=True)
    match_report = Column(JSON, nullable=True)
    active_version_id = Column(Integer, nullable=True)
    current_revision = Column(Integer, default=1, server_default="1", nullable=False)
    date_analyzed = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="jobs")
    job_description = relationship("JobDescription", back_populates="job", uselist=False, cascade="all, delete-orphan")
    requirements = relationship("JobRequirement", back_populates="job", uselist=False, cascade="all, delete-orphan")
    resume_versions = relationship("ResumeVersion", back_populates="job", cascade="all, delete-orphan")
    ats_reports = relationship("ATSReport", back_populates="job", cascade="all, delete-orphan")
    market_insights = relationship("MarketInsight", back_populates="job", cascade="all, delete-orphan")
    tracking_events = relationship("ApplicationTracking", back_populates="job", cascade="all, delete-orphan")
    conversation = relationship("AIConversation", back_populates="job", uselist=False, cascade="all, delete-orphan")
    exports = relationship("ExportedResume", back_populates="job", cascade="all, delete-orphan")


class JobDescription(Base):
    __tablename__ = "job_descriptions"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, unique=True)
    raw_text = Column(Text, nullable=False)
    sanitized_text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    job = relationship("Job", back_populates="job_description")


class JobRequirement(Base):
    __tablename__ = "job_requirements"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, unique=True)
    extracted_title = Column(String(255), nullable=True)
    extracted_company = Column(String(255), nullable=True)
    required_experience = Column(String(255), nullable=True)
    seniority_level = Column(String(100), nullable=True)
    industry_knowledge = Column(JSON, nullable=False, default=list)
    required_skills = Column(JSON, nullable=False, default=list)
    preferred_skills = Column(JSON, nullable=False, default=list)
    technical_stack = Column(JSON, nullable=False, default=list)
    responsibilities = Column(JSON, nullable=False, default=list)
    education_requirements = Column(JSON, nullable=False, default=list)
    soft_skills = Column(JSON, nullable=False, default=list)
    important_keywords = Column(JSON, nullable=False, default=list)
    ats_keywords = Column(JSON, nullable=False, default=list)
    expected_qualifications = Column(JSON, nullable=False, default=list)
    categorized_keywords = Column(JSON, nullable=False, default=dict)  # must_have, important, nice_to_have, optional
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    job = relationship("Job", back_populates="requirements")


class ResumeVersion(Base):
    __tablename__ = "resume_versions"

    id = Column(Integer, primary_key=True, index=True)
    master_resume_id = Column(Integer, ForeignKey("master_resumes.id", ondelete="SET NULL"), nullable=True)
    master_resume_version = Column(Integer, default=1, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    version_number = Column(Integer, default=1, server_default="1", nullable=False)
    version_label = Column(String(200), default="V1: Initial AI-generated resume", server_default="V1: Initial AI-generated resume", nullable=False)
    edit_source = Column(String(50), default="initial_ai", server_default="initial_ai", nullable=False)
    parent_version_id = Column(Integer, nullable=True)
    change_summary = Column(Text, nullable=True)
    version_name = Column(String(300), nullable=False)
    optimization_mode = Column(String(50), default="balanced", nullable=False)  # conservative | balanced | aggressive
    template_name = Column(String(100), default="modern_professional", nullable=False)
    template_config = Column(JSON, nullable=False, default=dict)
    structured_content = Column(JSON, nullable=False, default=dict)
    missing_info_flags = Column(JSON, nullable=False, default=list)
    ats_score = Column(Float, nullable=True)
    match_percentage = Column(Float, nullable=True)
    pdf_path = Column(String(500), nullable=True)
    docx_path = Column(String(500), nullable=True)
    is_approved = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    master_resume = relationship("MasterResume", back_populates="resume_versions")
    job = relationship("Job", back_populates="resume_versions")
    changes = relationship("ResumeChange", back_populates="resume_version", cascade="all, delete-orphan")
    ats_reports = relationship("ATSReport", back_populates="resume_version", cascade="all, delete-orphan")


class ResumeChange(Base):
    __tablename__ = "resume_changes"

    id = Column(Integer, primary_key=True, index=True)
    resume_version_id = Column(Integer, ForeignKey("resume_versions.id", ondelete="CASCADE"), nullable=False)
    section = Column(String(100), nullable=False)
    item_key = Column(String(150), nullable=True)  # e.g. experience_0_bullet_1
    change_type = Column(String(50), nullable=False)  # added | rewritten | removed | keyword_improved | reordered
    original_text = Column(Text, nullable=True)
    proposed_text = Column(Text, nullable=True)
    final_text = Column(Text, nullable=True)
    reason = Column(Text, nullable=True)
    keywords_added = Column(JSON, nullable=False, default=list)
    status = Column(String(50), default="pending", nullable=False)  # pending | accepted | rejected | edited | restored
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    resume_version = relationship("ResumeVersion", back_populates="changes")


class ATSReport(Base):
    __tablename__ = "ats_reports"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=True)
    resume_version_id = Column(Integer, ForeignKey("resume_versions.id", ondelete="CASCADE"), nullable=True)
    overall_score = Column(Float, nullable=False)
    category_scores = Column(JSON, nullable=False, default=dict)
    matched_keywords = Column(JSON, nullable=False, default=list)
    missing_keywords = Column(JSON, nullable=False, default=list)
    formatting_issues = Column(JSON, nullable=False, default=list)
    checks_detail = Column(JSON, nullable=False, default=dict)
    recommendations = Column(JSON, nullable=False, default=list)
    disclaimer = Column(
        Text,
        nullable=False,
        default="This ATS score is an automated compatibility estimate based on keyword alignment, relevance, and document structure. It does not guarantee ATS acceptance or interview selection.",
    )
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    job = relationship("Job", back_populates="ats_reports")
    resume_version = relationship("ResumeVersion", back_populates="ats_reports")


class SkillProfile(Base):
    __tablename__ = "skill_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    skill_name = Column(String(150), nullable=False)
    category = Column(String(100), nullable=False, default="technical")
    status = Column(String(50), nullable=False, default="possessed")  # possessed | needs_improvement | recommended_to_learn | under_described
    priority = Column(String(50), nullable=False, default="Medium Priority")  # High Priority | Medium Priority | Low Priority
    evidence = Column(Text, nullable=True)
    recommendation = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="skill_profiles")


class MarketInsight(Base):
    __tablename__ = "market_insights"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    target_role = Column(String(255), nullable=False)
    industry = Column(String(255), nullable=True)
    research_mode = Column(String(50), default="offline", nullable=False)  # online | offline
    trending_skills = Column(JSON, nullable=False, default=list)
    in_demand_technologies = Column(JSON, nullable=False, default=list)
    missing_from_master = Column(JSON, nullable=False, default=list)
    possessed_skills = Column(JSON, nullable=False, default=list)
    under_described_skills = Column(JSON, nullable=False, default=list)
    recommended_learning = Column(JSON, nullable=False, default=list)
    portfolio_project_suggestions = Column(JSON, nullable=False, default=list)
    career_progression = Column(JSON, nullable=False, default=list)
    matching_job_titles = Column(JSON, nullable=False, default=list)
    market_relevance_summary = Column(Text, nullable=True)
    sources = Column(JSON, nullable=False, default=list)  # [{title, url, retrieved_at}]
    research_date = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    job = relationship("Job", back_populates="market_insights")


class ApplicationTracking(Base):
    __tablename__ = "application_tracking"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(50), nullable=False)
    notes = Column(Text, nullable=True)
    changed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    job = relationship("Job", back_populates="tracking_events")


class AISettings(Base):
    __tablename__ = "ai_settings"

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(50), default="ollama", nullable=False)  # ollama | openai | local_smart
    ollama_base_url = Column(String(500), default="http://127.0.0.1:11434", nullable=False)
    ollama_model = Column(String(150), default="llama3.1:8b", nullable=False)
    openai_model = Column(String(150), default="gpt-4o-mini", nullable=False)
    enable_market_research = Column(Boolean, default=False, nullable=False)
    default_optimization_mode = Column(String(50), default="balanced", nullable=False)
    default_template = Column(String(100), default="modern_professional", nullable=False)
    prompt_version = Column(String(50), default="1.0.0", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AIConversation(Base):
    __tablename__ = "ai_conversations"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, unique=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    job = relationship("Job", back_populates="conversation")
    messages = relationship("AIMessage", back_populates="conversation", cascade="all, delete-orphan", order_by="AIMessage.id")


class AIMessage(Base):
    __tablename__ = "ai_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(30), nullable=False)  # user | assistant | system
    content = Column(Text, nullable=False)
    target_sections = Column(JSON, nullable=False, default=list)
    proposed_changes = Column(JSON, nullable=False, default=list)
    applied_version_id = Column(Integer, nullable=True)
    status = Column(String(40), default="applied", nullable=False)  # applied | pending | rejected | needs_confirmation
    needs_confirmation = Column(Boolean, default=False, nullable=False)
    confirmation_question = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    conversation = relationship("AIConversation", back_populates="messages")


class ExportedResume(Base):
    __tablename__ = "exported_resumes"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    resume_version_id = Column(Integer, ForeignKey("resume_versions.id", ondelete="CASCADE"), nullable=False)
    format = Column(String(20), nullable=False)  # pdf | docx
    filename = Column(String(350), nullable=False)
    file_path = Column(String(500), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    job = relationship("Job", back_populates="exports")


# ==============================================================================
# AI COLD EMAIL OUTREACH & INTERNATIONAL JOB INQUIRIES
# ==============================================================================


class MasterEmailProfile(Base):
    __tablename__ = "master_email_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    master_resume_id = Column(Integer, ForeignKey("master_resumes.id", ondelete="SET NULL"), nullable=True)
    is_approved = Column(Boolean, default=False, nullable=False)

    # Personal information
    full_name = Column(String(200), nullable=False, default="")
    professional_email = Column(String(255), nullable=False, default="")
    phone_number = Column(String(100), nullable=False, default="")
    current_location = Column(String(200), nullable=False, default="")
    country = Column(String(120), nullable=False, default="India")
    linkedin_url = Column(String(500), nullable=False, default="")
    portfolio_url = Column(String(500), nullable=False, default="")
    github_url = Column(String(500), nullable=False, default="")

    # Professional information
    current_title = Column(String(255), nullable=False, default="")
    years_of_experience = Column(Float, nullable=True)
    professional_summary = Column(Text, nullable=False, default="")
    main_technical_skills = Column(JSON, nullable=False, default=list)
    additional_skills = Column(JSON, nullable=False, default=list)
    key_achievements = Column(JSON, nullable=False, default=list)
    relevant_projects = Column(JSON, nullable=False, default=list)
    preferred_job_titles = Column(JSON, nullable=False, default=list)

    # Job preferences
    preferred_countries = Column(JSON, nullable=False, default=list)
    remote_opportunities = Column(Boolean, default=True, nullable=False)
    relocation_opportunities = Column(Boolean, default=True, nullable=False)
    full_time_opportunities = Column(Boolean, default=True, nullable=False)
    contract_opportunities = Column(Boolean, default=False, nullable=False)
    preferred_industries = Column(JSON, nullable=False, default=list)

    # Relocation preferences
    currently_based_in_india = Column(Boolean, default=True, nullable=False)
    open_to_international_relocation = Column(Boolean, default=True, nullable=False)
    open_to_employer_sponsored_visa = Column(Boolean, default=True, nullable=False)
    open_to_relocation_assistance = Column(Boolean, default=True, nullable=False)
    willing_to_relocate = Column(Boolean, default=True, nullable=False)
    preferred_destination_countries = Column(JSON, nullable=False, default=list)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    website = Column(String(500), nullable=True)
    domain = Column(String(255), nullable=True)
    country = Column(String(120), nullable=True)
    industry = Column(String(200), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    contacts = relationship("CompanyContact", back_populates="company", cascade="all, delete-orphan")
    campaigns = relationship("OutreachCampaign", back_populates="company", cascade="all, delete-orphan")


class CompanyContact(Base):
    __tablename__ = "company_contacts"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    email = Column(String(255), nullable=False)
    recipient_name = Column(String(200), nullable=True)
    department = Column(String(150), nullable=True)
    category = Column(String(100), nullable=False, default="careers")
    source_url = Column(String(1000), nullable=True)
    verification_status = Column(String(80), nullable=False, default="Unverified")
    discovered_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    company = relationship("Company", back_populates="contacts")


class OutreachCampaign(Base):
    __tablename__ = "outreach_campaigns"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    job_workspace_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(300), nullable=False)
    target_role = Column(String(255), nullable=False)
    country = Column(String(120), nullable=True)
    status = Column(String(60), nullable=False, default="Draft")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    company = relationship("Company", back_populates="campaigns")
    drafts = relationship("ColdEmailDraft", back_populates="campaign", cascade="all, delete-orphan")


class ColdEmailDraft(Base):
    __tablename__ = "cold_email_drafts"

    id = Column(Integer, primary_key=True, index=True)
    campaign_id = Column(Integer, ForeignKey("outreach_campaigns.id", ondelete="CASCADE"), nullable=False)
    master_email_profile_id = Column(Integer, ForeignKey("master_email_profiles.id", ondelete="SET NULL"), nullable=True)
    master_resume_id = Column(Integer, ForeignKey("master_resumes.id", ondelete="SET NULL"), nullable=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)

    recipient_name = Column(String(200), nullable=True)
    recipient_email = Column(String(255), nullable=False, default="")
    department = Column(String(150), nullable=True)
    company_country = Column(String(120), nullable=False, default="")
    target_role = Column(String(255), nullable=False, default="")
    job_description = Column(Text, nullable=True)
    skills_to_highlight = Column(JSON, nullable=False, default=list)
    experience_to_highlight = Column(Text, nullable=True)
    additional_context = Column(Text, nullable=True)

    tone = Column(String(80), nullable=False, default="Professional")
    length = Column(String(50), nullable=False, default="Standard")
    language = Column(String(50), nullable=False, default="English")
    relocation_enabled = Column(Boolean, default=False, nullable=False)
    relocation_reason = Column(Text, nullable=True)

    active_version_id = Column(Integer, nullable=True)
    current_revision = Column(Integer, default=1, nullable=False)
    selected_variation = Column(String(10), default="A", nullable=False)
    variations = Column(JSON, nullable=False, default=dict)

    subject = Column(String(400), nullable=False, default="")
    greeting = Column(String(255), nullable=False, default="")
    body = Column(Text, nullable=False, default="")
    relocation_paragraph = Column(Text, nullable=False, default="")
    closing = Column(Text, nullable=False, default="")

    is_approved_to_send = Column(Boolean, default=False, nullable=False)
    status = Column(String(60), nullable=False, default="Draft")
    follow_up_date = Column(DateTime(timezone=True), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    campaign = relationship("OutreachCampaign", back_populates="drafts")
    versions = relationship("ColdEmailVersion", back_populates="draft", cascade="all, delete-orphan", order_by="ColdEmailVersion.version_number")
    conversation = relationship("ColdEmailConversation", back_populates="draft", uselist=False, cascade="all, delete-orphan")
    attachments = relationship("EmailAttachment", back_populates="draft", cascade="all, delete-orphan")
    sent_emails = relationship("SentEmail", back_populates="draft", cascade="all, delete-orphan")
    follow_ups = relationship("FollowUpReminder", back_populates="draft", cascade="all, delete-orphan")


class ColdEmailVersion(Base):
    __tablename__ = "cold_email_versions"

    id = Column(Integer, primary_key=True, index=True)
    draft_id = Column(Integer, ForeignKey("cold_email_drafts.id", ondelete="CASCADE"), nullable=False)
    version_number = Column(Integer, default=1, nullable=False)
    version_label = Column(String(200), nullable=False, default="V1: Initial AI draft")
    edit_source = Column(String(50), nullable=False, default="initial_ai")
    variation_key = Column(String(10), nullable=False, default="A")
    subject = Column(String(400), nullable=False, default="")
    greeting = Column(String(255), nullable=False, default="")
    body = Column(Text, nullable=False, default="")
    relocation_paragraph = Column(Text, nullable=False, default="")
    closing = Column(Text, nullable=False, default="")
    change_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    draft = relationship("ColdEmailDraft", back_populates="versions")


class ColdEmailConversation(Base):
    __tablename__ = "cold_email_conversations"

    id = Column(Integer, primary_key=True, index=True)
    draft_id = Column(Integer, ForeignKey("cold_email_drafts.id", ondelete="CASCADE"), nullable=False, unique=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    draft = relationship("ColdEmailDraft", back_populates="conversation")
    messages = relationship("ColdEmailMessage", back_populates="conversation", cascade="all, delete-orphan", order_by="ColdEmailMessage.id")


class ColdEmailMessage(Base):
    __tablename__ = "cold_email_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("cold_email_conversations.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(30), nullable=False)
    content = Column(Text, nullable=False)
    target_sections = Column(JSON, nullable=False, default=list)
    applied_version_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    conversation = relationship("ColdEmailConversation", back_populates="messages")


class EmailAttachment(Base):
    __tablename__ = "email_attachments"

    id = Column(Integer, primary_key=True, index=True)
    draft_id = Column(Integer, ForeignKey("cold_email_drafts.id", ondelete="CASCADE"), nullable=False)
    attachment_type = Column(String(50), nullable=False)  # master_resume | optimized_resume | resume_version
    master_resume_id = Column(Integer, ForeignKey("master_resumes.id", ondelete="SET NULL"), nullable=True)
    resume_version_id = Column(Integer, ForeignKey("resume_versions.id", ondelete="SET NULL"), nullable=True)
    filename = Column(String(350), nullable=False)
    file_path = Column(String(500), nullable=False)
    format = Column(String(20), nullable=False, default="pdf")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    draft = relationship("ColdEmailDraft", back_populates="attachments")


class SentEmail(Base):
    __tablename__ = "sent_emails"

    id = Column(Integer, primary_key=True, index=True)
    draft_id = Column(Integer, ForeignKey("cold_email_drafts.id", ondelete="CASCADE"), nullable=False)
    campaign_id = Column(Integer, ForeignKey("outreach_campaigns.id", ondelete="CASCADE"), nullable=False)
    provider = Column(String(50), nullable=False, default="smtp")
    recipient_email = Column(String(255), nullable=False)
    subject = Column(String(400), nullable=False)
    body_snapshot = Column(Text, nullable=False)
    attachment_filename = Column(String(350), nullable=True)
    provider_message_id = Column(String(300), nullable=True)
    status = Column(String(40), nullable=False, default="sent")  # sent | failed
    error_message = Column(Text, nullable=True)
    sent_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    draft = relationship("ColdEmailDraft", back_populates="sent_emails")


class EmailProviderSettings(Base):
    __tablename__ = "email_provider_settings"

    id = Column(Integer, primary_key=True, index=True)
    provider_type = Column(String(50), nullable=False, default="smtp")  # smtp | disabled
    smtp_host = Column(String(255), nullable=False, default="")
    smtp_port = Column(Integer, nullable=False, default=587)
    smtp_username = Column(String(255), nullable=False, default="")
    smtp_from_email = Column(String(255), nullable=False, default="")
    smtp_from_name = Column(String(255), nullable=False, default="")
    smtp_use_tls = Column(Boolean, default=True, nullable=False)
    default_follow_up_days = Column(Integer, default=5, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class FollowUpReminder(Base):
    __tablename__ = "follow_up_reminders"

    id = Column(Integer, primary_key=True, index=True)
    draft_id = Column(Integer, ForeignKey("cold_email_drafts.id", ondelete="CASCADE"), nullable=False)
    campaign_id = Column(Integer, ForeignKey("outreach_campaigns.id", ondelete="CASCADE"), nullable=False)
    due_date = Column(DateTime(timezone=True), nullable=False)
    note = Column(Text, nullable=True)
    is_completed = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    draft = relationship("ColdEmailDraft", back_populates="follow_ups")
