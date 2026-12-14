export interface PersonalInfo {
  full_name: string;
  email: string;
  phone: string;
  location: string;
  linkedin: string;
  portfolio: string;
  github: string;
}

export interface ProfessionalProfile {
  headline: string;
  summary: string;
  years_of_experience: number | null;
}

export interface WorkExperienceItem {
  id: string;
  company: string;
  job_title: string;
  location: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
  responsibilities: string[];
  achievements: string[];
  technologies: string[];
}

export interface EducationItem {
  id: string;
  institution: string;
  degree: string;
  field_of_study: string;
  graduation_year: string;
  gpa?: string | null;
  highlights: string[];
}

export interface TechnicalSkills {
  programming_languages: string[];
  frameworks: string[];
  libraries: string[];
  tools: string[];
  databases: string[];
  cloud_technologies: string[];
  other: string[];
}

export interface ProjectItem {
  id: string;
  name: string;
  description: string;
  contributions: string[];
  technologies: string[];
  url: string;
}

export interface CertificationItem {
  name: string;
  issuer: string;
  date: string;
}

export interface StructuredResumeData {
  personal_info: PersonalInfo;
  profile: ProfessionalProfile;
  work_experience: WorkExperienceItem[];
  education: EducationItem[];
  technical_skills: TechnicalSkills;
  projects: ProjectItem[];
  certifications: CertificationItem[];
  awards: string[];
  languages: string[];
  relevant_achievements: string[];
}

export interface MasterResume {
  id: number;
  profile_name: string;
  is_active: boolean;
  original_filename?: string | null;
  file_type?: string | null;
  raw_text?: string | null;
  structured_data: StructuredResumeData;
  source_references?: Record<string, unknown>;
  version: number;
  created_at?: string;
  updated_at?: string;
}

export interface CategorizedKeywords {
  must_have: string[];
  important: string[];
  nice_to_have: string[];
  optional: string[];
}

export interface JobRequirements {
  job_title: string;
  company: string;
  required_experience: string;
  seniority_level: string;
  required_skills: string[];
  preferred_skills: string[];
  technical_stack: string[];
  responsibilities: string[];
  education_requirements: string[];
  industry_knowledge: string[];
  soft_skills: string[];
  important_keywords: string[];
  ats_keywords: string[];
  expected_qualifications: string[];
  categorized_keywords: CategorizedKeywords;
}

export interface SkillComparison {
  skill: string;
  status: "Strong match" | "Partial match" | "Relevant experience found" | "Missing from resume";
  evidence: string;
  explanation: string;
}

export interface MatchReport {
  overall_compatibility: number;
  experience_relevance: number;
  technical_skills_match: number;
  keyword_match: number;
  project_relevance: number;
  education_match: number;
  score_explanations: Record<string, string>;
  skill_comparisons: SkillComparison[];
  matched_skills?: string[];
  partially_matched_skills?: string[];
  missing_skills?: string[];
  missing_requirements: string[];
  weak_sections: string[];
  transferable_skills: string[];
  relevant_projects?: string[];
  experience_gaps?: string[];
}

export interface JobRecord {
  id: number;
  master_resume_id?: number | null;
  active_version_id?: number | null;
  current_revision?: number;
  company_name: string;
  job_title: string;
  job_url?: string;
  location?: string;
  work_mode: "remote" | "hybrid" | "onsite";
  status: string;
  match_percentage?: number | null;
  ats_score?: number | null;
  match_report?: MatchReport | null;
  date_analyzed?: string | null;
  description_text?: string;
  requirements?: JobRequirements | null;
  resume_versions?: {
    id: number;
    version_name: string;
    optimization_mode: string;
    template_name: string;
    ats_score?: number | null;
    match_percentage?: number | null;
    is_approved: boolean;
    created_at?: string;
  }[];
  tracking_history?: {
    id: number;
    status: string;
    notes?: string;
    changed_at?: string;
  }[];
}

export interface TemplateConfig {
  font: string;
  font_size: number;
  line_spacing: number;
  margin_top: number;
  margin_bottom: number;
  margin_left: number;
  margin_right: number;
  accent_color: string;
  section_order: string[];
}

export interface ResumeChange {
  id: number;
  section: string;
  item_key?: string | null;
  change_type: string;
  original_text?: string | null;
  proposed_text?: string | null;
  final_text?: string | null;
  reason?: string | null;
  keywords_added: string[];
  status: "pending" | "accepted" | "rejected" | "edited" | "restored";
}

export interface ResumeVersion {
  id: number;
  master_resume_id?: number | null;
  master_resume_version: number;
  master_structured_data?: StructuredResumeData | null;
  job_id: number;
  company_name: string;
  job_title: string;
  version_number?: number;
  version_label?: string;
  edit_source?: string;
  parent_version_id?: number | null;
  change_summary?: string | null;
  version_name: string;
  optimization_mode: "conservative" | "balanced" | "aggressive";
  template_name: string;
  template_config: TemplateConfig;
  structured_content: StructuredResumeData;
  missing_info_flags: { skill: string; question: string }[];
  ats_score?: number | null;
  match_percentage?: number | null;
  pdf_ready: boolean;
  docx_ready: boolean;
  is_approved: boolean;
  created_at?: string;
  updated_at?: string;
  changes: ResumeChange[];
}

export interface ATSReport {
  id: number;
  job_id?: number | null;
  resume_version_id?: number | null;
  overall_score: number;
  category_scores: {
    required_keyword_coverage: number;
    technical_skill_relevance: number;
    experience_relevance: number;
    job_responsibility_alignment: number;
    resume_structure_readability: number;
    contact_section_completeness: number;
  };
  matched_keywords: string[];
  missing_keywords: string[];
  formatting_issues: string[];
  checks_detail: Record<string, { passed: boolean; detail: string }>;
  recommendations: string[];
  disclaimer: string;
  created_at?: string;
}

export interface AIMessageItem {
  id: number;
  role: "user" | "assistant" | "system";
  content: string;
  target_sections: string[];
  proposed_changes: {
    section: string;
    item_key?: string;
    original_text?: string;
    proposed_text?: string;
    reason?: string;
  }[];
  applied_version_id?: number | null;
  status: "applied" | "pending" | "rejected" | "needs_confirmation";
  needs_confirmation: boolean;
  confirmation_question?: string | null;
  created_at?: string;
}

export interface JobWorkspace {
  job: JobRecord;
  master_resume: MasterResume | null;
  active_version: ResumeVersion | null;
  versions: ResumeVersion[];
  messages: AIMessageItem[];
  latest_ats_report: ATSReport | null;
  exports: {
    id: number;
    resume_version_id: number;
    format: string;
    filename: string;
    created_at?: string;
  }[];
}

export interface ResumeTemplateItem {
  id: string;
  label: string;
  description: string;
  default_accent: string;
  default_font: string;
  header_align: string;
}

export interface DashboardResponse {
  metrics: {
    total_jobs_analyzed: number;
    total_resumes_generated: number;
    average_ats_score: number;
    shortlisted_jobs: number;
  };
  active_master_resume: {
    id: number;
    profile_name: string;
    version: number;
    updated_at: string;
  } | null;
  weekly_activity: { day: string; date: string; jobs_analyzed: number; resumes_generated: number }[];
  recent_jobs: {
    id: number;
    company_name: string;
    job_title: string;
    status: string;
    match_percentage?: number | null;
    ats_score?: number | null;
    work_mode: string;
    date_analyzed?: string | null;
  }[];
  latest_resumes: {
    id: number;
    job_id: number;
    version_name: string;
    optimization_mode: string;
    template_name: string;
    ats_score?: number | null;
    match_percentage?: number | null;
    is_approved: boolean;
    created_at?: string | null;
  }[];
  skills_needing_improvement: {
    skill_name: string;
    status: string;
    priority: string;
    evidence?: string;
    recommendation?: string;
  }[];
  recommended_career_skills: {
    skill_name: string;
    status: string;
    priority: string;
    evidence?: string;
    recommendation?: string;
  }[];
}

export interface AISettingsResponse {
  provider: "ollama" | "openai" | "local_smart";
  ollama_base_url: string;
  ollama_model: string;
  openai_model: string;
  openai_configured: boolean;
  enable_market_research: boolean;
  default_optimization_mode: "conservative" | "balanced" | "aggressive";
  default_template: string;
  prompt_version: string;
  ollama_status: { connected: boolean; models: string[]; error?: string | null };
}

export interface CareerRecommendationsResponse {
  skill_profiles: {
    skill_name: string;
    category: string;
    status: string;
    priority: string;
    evidence?: string;
    recommendation?: string;
  }[];
  matching_titles: string[];
  portfolio_projects: string[];
  career_progression: string[];
}

export interface MarketInsight {
  id: number;
  job_id?: number | null;
  target_role: string;
  industry: string;
  research_mode: string;
  trending_skills: string[];
  in_demand_technologies: string[];
  missing_from_master: string[];
  possessed_skills: string[];
  under_described_skills: string[];
  recommended_learning: { skill: string; priority: string; reason: string }[];
  portfolio_project_suggestions: string[];
  career_progression: string[];
  matching_job_titles: string[];
  market_relevance_summary: string;
  sources: { title: string; url: string; snippet?: string; retrieved_at?: string }[];
  research_date?: string;
}

// --- AI Cold Email Outreach Types ---

export interface MasterEmailProfile {
  id?: number | null;
  master_resume_id?: number | null;
  is_approved: boolean;
  full_name: string;
  professional_email: string;
  phone_number: string;
  current_location: string;
  country: string;
  linkedin_url: string;
  portfolio_url: string;
  github_url: string;
  current_title: string;
  years_of_experience: number | null;
  professional_summary: string;
  main_technical_skills: string[];
  additional_skills: string[];
  key_achievements: string[];
  relevant_projects: { name: string; description: string; technologies?: string[] }[];
  preferred_job_titles: string[];
  preferred_countries: string[];
  remote_opportunities: boolean;
  relocation_opportunities: boolean;
  full_time_opportunities: boolean;
  contract_opportunities: boolean;
  preferred_industries: string[];
  currently_based_in_india: boolean;
  open_to_international_relocation: boolean;
  open_to_employer_sponsored_visa: boolean;
  open_to_relocation_assistance: boolean;
  willing_to_relocate: boolean;
  preferred_destination_countries: string[];
  updated_at?: string | null;
}

export interface DiscoveredContact {
  id?: number;
  email: string;
  recipient_name?: string;
  department?: string;
  category: string;
  source_url: string;
  verification_status: string;
  discovered_at?: string;
}

export interface EmailVariation {
  label: string;
  subject: string;
  greeting: string;
  body: string;
  relocation_paragraph: string;
  closing: string;
}

export interface ColdEmailVersionItem {
  id: number;
  version_number: number;
  version_label: string;
  edit_source: string;
  variation_key: string;
  subject: string;
  greeting: string;
  body: string;
  relocation_paragraph: string;
  closing: string;
  change_summary?: string | null;
  created_at?: string;
}

export interface ColdEmailMessageItem {
  id: number;
  role: "user" | "assistant";
  content: string;
  target_sections: string[];
  applied_version_id?: number | null;
  created_at?: string;
}

export interface EmailAttachmentItem {
  id: number;
  attachment_type: string;
  master_resume_id?: number | null;
  resume_version_id?: number | null;
  filename: string;
  format: string;
  exists: boolean;
}

export interface ColdEmailWorkspace {
  draft: {
    id: number;
    campaign_id: number;
    company_id: number;
    company_name: string;
    company_website: string;
    company_country: string;
    recipient_name?: string;
    recipient_email: string;
    department?: string;
    target_role: string;
    job_id?: number | null;
    job_description?: string;
    skills_to_highlight: string[];
    experience_to_highlight?: string;
    additional_context?: string;
    tone: string;
    length: string;
    language: string;
    relocation_enabled: boolean;
    relocation_reason?: string;
    active_version_id?: number | null;
    current_revision: number;
    selected_variation: "A" | "B" | "C";
    variations: Record<string, EmailVariation>;
    subject: string;
    greeting: string;
    body: string;
    relocation_paragraph: string;
    closing: string;
    full_body: string;
    is_approved_to_send: boolean;
    status: string;
    notes?: string;
    follow_up_date?: string | null;
    sent_at?: string | null;
    created_at?: string | null;
    updated_at?: string | null;
  };
  versions: ColdEmailVersionItem[];
  messages: ColdEmailMessageItem[];
  attachments: EmailAttachmentItem[];
  sent_emails: {
    id: number;
    provider: string;
    recipient_email: string;
    subject: string;
    attachment_filename?: string | null;
    provider_message_id?: string | null;
    status: string;
    error_message?: string | null;
    sent_at?: string | null;
  }[];
  smtp_configured: boolean;
  mailto_url: string;
  recommended_resume: { id: number; version_name: string; ats_score?: number | null } | null;
}

export interface ColdEmailListItem {
  id: number;
  campaign_id: number;
  company_name: string;
  company_country: string;
  recipient_name?: string;
  recipient_email: string;
  target_role: string;
  subject: string;
  status: string;
  relocation_enabled: boolean;
  attachment_filename?: string | null;
  provider_status?: string | null;
  follow_up_date?: string | null;
  sent_at?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface ColdEmailDashboardResponse {
  metrics: {
    total_companies_contacted: number;
    total_emails_drafted: number;
    total_emails_sent: number;
    follow_ups_due: number;
    replies_received: number;
    international_opportunities: number;
    draft_emails: number;
  };
  charts: {
    emails_over_time: { day: string; sent: number; drafted: number }[];
    outreach_by_country: { name: string; value: number }[];
    outreach_by_role: { name: string; value: number }[];
    status_distribution: { name: string; value: number }[];
  };
  recent_activity: {
    id: number;
    company_name: string;
    company_country: string;
    target_role: string;
    recipient_email: string;
    status: string;
    relocation_enabled: boolean;
    updated_at?: string | null;
  }[];
}

export interface EmailProviderSettingsResponse {
  provider_type: "smtp" | "disabled";
  smtp_host: string;
  smtp_port: number;
  smtp_username: string;
  smtp_from_email: string;
  smtp_from_name: string;
  smtp_use_tls: boolean;
  smtp_password_configured: boolean;
  smtp_ready: boolean;
  default_follow_up_days: number;
}
