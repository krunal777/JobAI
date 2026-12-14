from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


# --- Structured Resume Data ---

class PersonalInfo(BaseModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    portfolio: str = ""
    github: str = ""


class ProfessionalProfile(BaseModel):
    headline: str = ""
    summary: str = ""
    years_of_experience: Optional[float] = None


class WorkExperienceItem(BaseModel):
    id: str = ""
    company: str = ""
    job_title: str = ""
    location: str = ""
    start_date: str = ""
    end_date: str = ""
    is_current: bool = False
    responsibilities: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)


class EducationItem(BaseModel):
    id: str = ""
    institution: str = ""
    degree: str = ""
    field_of_study: str = ""
    graduation_year: str = ""
    gpa: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)


class TechnicalSkills(BaseModel):
    programming_languages: List[str] = Field(default_factory=list)
    frameworks: List[str] = Field(default_factory=list)
    libraries: List[str] = Field(default_factory=list)
    tools: List[str] = Field(default_factory=list)
    databases: List[str] = Field(default_factory=list)
    cloud_technologies: List[str] = Field(default_factory=list)
    other: List[str] = Field(default_factory=list)


class ProjectItem(BaseModel):
    id: str = ""
    name: str = ""
    description: str = ""
    contributions: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    url: str = ""


class CertificationItem(BaseModel):
    name: str = ""
    issuer: str = ""
    date: str = ""


class StructuredResumeData(BaseModel):
    personal_info: PersonalInfo = Field(default_factory=PersonalInfo)
    profile: ProfessionalProfile = Field(default_factory=ProfessionalProfile)
    work_experience: List[WorkExperienceItem] = Field(default_factory=list)
    education: List[EducationItem] = Field(default_factory=list)
    technical_skills: TechnicalSkills = Field(default_factory=TechnicalSkills)
    projects: List[ProjectItem] = Field(default_factory=list)
    certifications: List[CertificationItem] = Field(default_factory=list)
    awards: List[str] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    relevant_achievements: List[str] = Field(default_factory=list)


class MasterResumeCreate(BaseModel):
    profile_name: str = "Primary Master Resume"
    structured_data: StructuredResumeData
    raw_text: Optional[str] = None
    is_active: bool = True


class MasterResumeFromTextRequest(BaseModel):
    profile_name: str = "Primary Master Resume"
    raw_text: str = Field(..., min_length=30)
    replace_id: Optional[int] = None


class MasterResumeUpdate(BaseModel):
    profile_name: Optional[str] = None
    structured_data: Optional[StructuredResumeData] = None
    is_active: Optional[bool] = None


class MasterResumeOut(BaseModel):
    id: int
    user_id: int
    profile_name: str
    is_active: bool
    original_filename: Optional[str] = None
    file_type: Optional[str] = None
    raw_text: Optional[str] = None
    structured_data: Dict[str, Any]
    version: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# --- Job Description & Requirements ---

class CategorizedKeywords(BaseModel):
    must_have: List[str] = Field(default_factory=list)
    important: List[str] = Field(default_factory=list)
    nice_to_have: List[str] = Field(default_factory=list)
    optional: List[str] = Field(default_factory=list)


class ExtractedJobRequirements(BaseModel):
    job_title: str = ""
    company: str = ""
    required_experience: str = ""
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    technical_stack: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    education_requirements: List[str] = Field(default_factory=list)
    industry_knowledge: List[str] = Field(default_factory=list)
    seniority_level: str = ""
    soft_skills: List[str] = Field(default_factory=list)
    important_keywords: List[str] = Field(default_factory=list)
    ats_keywords: List[str] = Field(default_factory=list)
    expected_qualifications: List[str] = Field(default_factory=list)
    categorized_keywords: CategorizedKeywords = Field(default_factory=CategorizedKeywords)


class JobAnalyzeRequest(BaseModel):
    company_name: Optional[str] = ""
    job_title: Optional[str] = ""
    job_url: Optional[str] = ""
    location: Optional[str] = ""
    work_mode: Literal["remote", "hybrid", "onsite"] = "remote"
    description_text: str = Field(..., min_length=30)
    master_resume_id: Optional[int] = None
    optimization_mode: Literal["conservative", "balanced", "aggressive"] = "balanced"
    template_name: Literal[
        "modern_professional",
        "minimal_ats",
        "software_engineer",
        "senior_developer",
        "executive_professional",
    ] = "modern_professional"


class JobStatusUpdate(BaseModel):
    status: Literal[
        "Analyzed",
        "Resume Optimized",
        "Ready to Apply",
        "Applied",
        "Shortlisted",
        "Interview",
        "Rejected",
        "Offer",
    ]
    notes: Optional[str] = None


# --- Matching Engine ---

class SkillMatchDetail(BaseModel):
    skill: str
    status: Literal["Strong match", "Partial match", "Relevant experience found", "Missing from resume"]
    evidence: str = ""
    explanation: str = ""


class MatchScoreBreakdown(BaseModel):
    overall_compatibility: float
    experience_relevance: float
    technical_skills_match: float
    keyword_match: float
    project_relevance: float
    education_match: float
    score_explanations: Dict[str, str] = Field(default_factory=dict)
    skill_comparisons: List[SkillMatchDetail] = Field(default_factory=list)
    matched_skills: List[str] = Field(default_factory=list)
    partially_matched_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    missing_requirements: List[str] = Field(default_factory=list)
    weak_sections: List[str] = Field(default_factory=list)
    transferable_skills: List[str] = Field(default_factory=list)
    relevant_projects: List[str] = Field(default_factory=list)
    experience_gaps: List[str] = Field(default_factory=list)


# --- Optimization Engine ---

class TemplateConfig(BaseModel):
    font: str = "Inter"
    font_size: int = 10
    line_spacing: float = 1.25
    margin_top: float = 0.6
    margin_bottom: float = 0.6
    margin_left: float = 0.65
    margin_right: float = 0.65
    accent_color: str = "#1e3a5f"
    section_order: List[str] = Field(
        default_factory=lambda: [
            "summary",
            "skills",
            "experience",
            "projects",
            "education",
            "certifications",
        ]
    )


class OptimizeResumeRequest(BaseModel):
    job_id: int
    master_resume_id: Optional[int] = None
    optimization_mode: Literal["conservative", "balanced", "aggressive"] = "balanced"
    template_name: Literal[
        "modern_professional",
        "minimal_ats",
        "software_engineer",
        "senior_developer",
        "executive_professional",
    ] = "modern_professional"
    template_config: Optional[TemplateConfig] = None


class ChangeActionRequest(BaseModel):
    status: Literal["accepted", "rejected", "edited", "restored"]
    final_text: Optional[str] = None


class RegenerateSectionRequest(BaseModel):
    section: str
    item_key: Optional[str] = None
    instruction: Optional[str] = None


class ResumeVersionUpdateRequest(BaseModel):
    template_name: Optional[str] = None
    template_config: Optional[TemplateConfig] = None
    structured_content: Optional[Dict[str, Any]] = None
    is_approved: Optional[bool] = None
    version_label: Optional[str] = None
    create_version: bool = False
    edit_source: Optional[str] = None
    change_summary: Optional[str] = None
    expected_revision: Optional[int] = None


class ManualEditSaveRequest(BaseModel):
    structured_content: Dict[str, Any]
    template_name: Optional[str] = None
    template_config: Optional[TemplateConfig] = None
    version_label: Optional[str] = None
    create_version: bool = False
    edit_source: Optional[str] = None
    change_summary: Optional[str] = None
    expected_revision: Optional[int] = None


class ChatInstructionRequest(BaseModel):
    instruction: str = Field(..., min_length=2, max_length=2000)
    auto_apply: bool = True
    confirm_claim: bool = False
    expected_revision: Optional[int] = None


class ChatActionRequest(BaseModel):
    action: Literal["accept", "reject"]
    expected_revision: Optional[int] = None


class RestoreVersionRequest(BaseModel):
    version_id: int
    expected_revision: Optional[int] = None


# --- ATS Analyzer ---

class ATSAnalyzeRequest(BaseModel):
    job_id: Optional[int] = None
    resume_version_id: Optional[int] = None
    master_resume_id: Optional[int] = None
    custom_job_description: Optional[str] = None


class ATSCategoryScores(BaseModel):
    required_keyword_coverage: float  # weight 30%
    technical_skill_relevance: float  # weight 20%
    experience_relevance: float       # weight 20%
    job_responsibility_alignment: float  # weight 15%
    resume_structure_readability: float  # weight 10%
    contact_section_completeness: float  # weight 5%


class ATSCheckItem(BaseModel):
    name: str
    passed: bool
    detail: str


class ATSReportOut(BaseModel):
    id: int
    job_id: Optional[int] = None
    resume_version_id: Optional[int] = None
    overall_score: float
    category_scores: Dict[str, Any]
    matched_keywords: List[str]
    missing_keywords: List[str]
    formatting_issues: List[str]
    checks_detail: Dict[str, Any]
    recommendations: List[str]
    disclaimer: str
    created_at: datetime

    class Config:
        from_attributes = True


# --- Market Insights & Career Recommendations ---

class MarketResearchRequest(BaseModel):
    target_role: str = Field(..., min_length=2)
    industry: Optional[str] = "Software & Technology"
    job_id: Optional[int] = None
    master_resume_id: Optional[int] = None
    use_web_search: Optional[bool] = None


# --- Settings ---

class AISettingsUpdate(BaseModel):
    provider: Optional[Literal["ollama", "openai", "local_smart"]] = None
    ollama_base_url: Optional[str] = None
    ollama_model: Optional[str] = None
    openai_model: Optional[str] = None
    enable_market_research: Optional[bool] = None
    default_optimization_mode: Optional[Literal["conservative", "balanced", "aggressive"]] = None
    default_template: Optional[str] = None


# --- Cold Email Outreach & International Job Inquiries ---


class MasterEmailProfilePayload(BaseModel):
    master_resume_id: Optional[int] = None
    is_approved: bool = True
    full_name: str = ""
    professional_email: str = ""
    phone_number: str = ""
    current_location: str = ""
    country: str = "India"
    linkedin_url: str = ""
    portfolio_url: str = ""
    github_url: str = ""
    current_title: str = ""
    years_of_experience: Optional[float] = None
    professional_summary: str = ""
    main_technical_skills: List[str] = Field(default_factory=list)
    additional_skills: List[str] = Field(default_factory=list)
    key_achievements: List[str] = Field(default_factory=list)
    relevant_projects: List[Dict[str, Any]] = Field(default_factory=list)
    preferred_job_titles: List[str] = Field(default_factory=list)
    preferred_countries: List[str] = Field(default_factory=list)
    remote_opportunities: bool = True
    relocation_opportunities: bool = True
    full_time_opportunities: bool = True
    contract_opportunities: bool = False
    preferred_industries: List[str] = Field(default_factory=list)
    currently_based_in_india: bool = True
    open_to_international_relocation: bool = True
    open_to_employer_sponsored_visa: bool = True
    open_to_relocation_assistance: bool = True
    willing_to_relocate: bool = True
    preferred_destination_countries: List[str] = Field(default_factory=list)


class ContactFinderRequest(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    website_or_domain: Optional[str] = ""
    country: Optional[str] = ""
    department: Optional[str] = ""
    use_web_search: bool = False


class ManualContactRequest(BaseModel):
    company_name: str = Field(..., min_length=1)
    website_or_domain: Optional[str] = ""
    country: Optional[str] = ""
    email: str = Field(..., min_length=3)
    recipient_name: Optional[str] = ""
    department: Optional[str] = ""
    category: str = "manual"


class ColdEmailGenerateRequest(BaseModel):
    company_name: str = Field(..., min_length=1, max_length=255)
    company_website: Optional[str] = ""
    company_country: Optional[str] = ""
    recipient_name: Optional[str] = ""
    recipient_email: Optional[str] = ""
    department: Optional[str] = ""
    target_role: str = Field(..., min_length=2, max_length=255)
    job_id: Optional[int] = None
    job_description: Optional[str] = ""
    skills_to_highlight: List[str] = Field(default_factory=list)
    experience_to_highlight: Optional[str] = ""
    additional_context: Optional[str] = ""
    tone: Literal[
        "Professional",
        "Friendly and professional",
        "Confident",
        "Short and direct",
        "Formal international business style",
    ] = "Professional"
    length: Literal["Short", "Standard", "Detailed"] = "Standard"
    language: str = "English"
    include_relocation: Optional[bool] = None
    attachment_type: Optional[Literal["none", "master_resume", "optimized_resume", "resume_version"]] = "none"
    master_resume_id: Optional[int] = None
    resume_version_id: Optional[int] = None
    attachment_format: Literal["pdf", "docx"] = "pdf"


class ColdEmailChatRequest(BaseModel):
    instruction: str = Field(..., min_length=2, max_length=2000)
    target_section: Optional[str] = None
    expected_revision: Optional[int] = None


class ColdEmailManualSaveRequest(BaseModel):
    subject: str
    greeting: str = ""
    body: str
    relocation_paragraph: str = ""
    closing: str = ""
    recipient_name: Optional[str] = None
    recipient_email: Optional[str] = None
    selected_variation: Optional[Literal["A", "B", "C"]] = None
    create_version: bool = False
    version_label: Optional[str] = None
    expected_revision: Optional[int] = None


class ColdEmailAttachmentRequest(BaseModel):
    attachment_type: Literal["master_resume", "optimized_resume", "resume_version"]
    master_resume_id: Optional[int] = None
    resume_version_id: Optional[int] = None
    format: Literal["pdf", "docx"] = "pdf"


class ColdEmailSendRequest(BaseModel):
    confirm_send: bool = False
    is_approved_to_send: Optional[bool] = None
    follow_up_days: Optional[int] = 5


class OutreachStatusUpdateRequest(BaseModel):
    status: Literal[
        "Draft",
        "Ready to Send",
        "Sent",
        "Follow-up Due",
        "Replied",
        "Interview",
        "Not Interested",
        "Closed",
    ]
    follow_up_date: Optional[str] = None
    notes: Optional[str] = None


class EmailProviderSettingsUpdate(BaseModel):
    provider_type: Optional[Literal["smtp", "disabled"]] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_username: Optional[str] = None
    smtp_from_email: Optional[str] = None
    smtp_from_name: Optional[str] = None
    smtp_use_tls: Optional[bool] = None
    default_follow_up_days: Optional[int] = None
