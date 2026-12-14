import {
  AISettingsResponse,
  ATSReport,
  CareerRecommendationsResponse,
  ColdEmailDashboardResponse,
  ColdEmailListItem,
  ColdEmailWorkspace,
  DashboardResponse,
  DiscoveredContact,
  EmailProviderSettingsResponse,
  JobRecord,
  JobWorkspace,
  MarketInsight,
  MasterEmailProfile,
  MasterResume,
  ResumeTemplateItem,
  ResumeVersion,
  StructuredResumeData,
  TemplateConfig,
} from "@/types/resume";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api";

export class ApiError extends Error {
  code?: string;
  constructor(message: string, code?: string) {
    super(message);
    this.code = code;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    let code = "";
    try {
      const err = (await res.json()) as { detail?: string | { message?: string; code?: string }; message?: string };
      if (err.detail && typeof err.detail === "object") {
        msg = err.detail.message || JSON.stringify(err.detail);
        code = err.detail.code || "";
      } else {
        msg = err.detail || err.message || msg;
      }
    } catch {
      // ignore
    }
    throw new ApiError(msg, code);
  }
  return res.json() as Promise<T>;
}

export const api = {
  API_BASE,
  getDashboard: () => request<DashboardResponse>("/dashboard"),

  // Master Resumes
  listMasterResumes: () => request<MasterResume[]>("/master-resumes"),
  uploadMasterResume: (formData: FormData) =>
    request<MasterResume & { extraction_engine?: string }>("/master-resumes/upload", {
      method: "POST",
      body: formData,
    }),
  createMasterResumeFromText: (data: { profile_name?: string; raw_text: string; replace_id?: number }) =>
    request<MasterResume>("/master-resumes/from-text", { method: "POST", body: JSON.stringify(data) }),
  createMasterResume: (data: { profile_name: string; structured_data: StructuredResumeData; raw_text?: string }) =>
    request<MasterResume>("/master-resumes", { method: "POST", body: JSON.stringify(data) }),
  updateMasterResume: (
    id: number,
    data: { profile_name?: string; structured_data?: StructuredResumeData; is_active?: boolean }
  ) => request<MasterResume>(`/master-resumes/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  activateMasterResume: (id: number) =>
    request<{ id: number; is_active: boolean }>(`/master-resumes/${id}/activate`, { method: "POST" }),
  deleteMasterResume: (id: number) =>
    request<{ deleted: boolean; id: number }>(`/master-resumes/${id}`, { method: "DELETE" }),

  // Jobs & Workspaces
  listJobs: (params?: { status?: string; work_mode?: string; search?: string; sort_by?: string }) => {
    const sp = new URLSearchParams();
    if (params?.status) sp.set("status", params.status);
    if (params?.work_mode) sp.set("work_mode", params.work_mode);
    if (params?.search) sp.set("search", params.search);
    if (params?.sort_by) sp.set("sort_by", params.sort_by);
    const qs = sp.toString();
    return request<JobRecord[]>(`/jobs${qs ? `?${qs}` : ""}`);
  },
  getJob: (id: number) => request<JobRecord>(`/jobs/${id}`),
  getJobWorkspace: (id: number) => request<JobWorkspace>(`/jobs/${id}/workspace`),
  analyzeJob: (data: Record<string, unknown>) =>
    request<JobRecord>("/jobs/analyze", { method: "POST", body: JSON.stringify(data) }),
  analyzeAndOptimizeJob: (data: Record<string, unknown>) =>
    request<JobWorkspace>("/jobs/analyze-and-optimize", { method: "POST", body: JSON.stringify(data) }),
  sendChatInstruction: (
    jobId: number,
    data: { instruction: string; auto_apply?: boolean; confirm_claim?: boolean; expected_revision?: number }
  ) => request<JobWorkspace>(`/jobs/${jobId}/chat`, { method: "POST", body: JSON.stringify(data) }),
  actOnChatMessage: (jobId: number, messageId: number, action: "accept" | "reject") =>
    request<JobWorkspace>(`/jobs/${jobId}/chat/${messageId}/action`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),
  saveManualEdits: (jobId: number, data: Record<string, unknown>) =>
    request<JobWorkspace>(`/jobs/${jobId}/versions/save`, { method: "POST", body: JSON.stringify(data) }),
  restoreWorkspaceVersion: (jobId: number, versionId: number) =>
    request<JobWorkspace>(`/jobs/${jobId}/versions/restore`, {
      method: "POST",
      body: JSON.stringify({ version_id: versionId }),
    }),
  rematchJob: (id: number, masterResumeId?: number) =>
    request<JobRecord>(`/jobs/${id}/rematch${masterResumeId ? `?master_resume_id=${masterResumeId}` : ""}`, {
      method: "POST",
    }),
  updateJobStatus: (id: number, status: string, notes?: string) =>
    request<JobRecord>(`/jobs/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, notes }),
    }),
  deleteJob: (id: number) => request<{ deleted: boolean; id: number }>(`/jobs/${id}`, { method: "DELETE" }),

  // Resume Versions & Optimization
  listTemplates: () => request<ResumeTemplateItem[]>("/resumes/templates"),
  listResumeVersions: () => request<ResumeVersion[]>("/resumes"),
  getResumeVersion: (id: number) => request<ResumeVersion>(`/resumes/${id}`),
  optimizeResume: (data: Record<string, unknown>) =>
    request<ResumeVersion>("/resumes/optimize", { method: "POST", body: JSON.stringify(data) }),
  updateResumeVersion: (
    id: number,
    data: {
      template_name?: string;
      template_config?: TemplateConfig;
      structured_content?: StructuredResumeData;
      is_approved?: boolean;
    }
  ) => request<ResumeVersion>(`/resumes/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  reviewChange: (versionId: number, changeId: number, status: string, finalText?: string) =>
    request<ResumeVersion>(`/resumes/${versionId}/changes/${changeId}`, {
      method: "POST",
      body: JSON.stringify({ status, final_text: finalText }),
    }),
  regenerateChange: (versionId: number, changeId: number, section: string, instruction?: string) =>
    request<ResumeVersion>(`/resumes/${versionId}/changes/${changeId}/regenerate`, {
      method: "POST",
      body: JSON.stringify({ section, instruction }),
    }),
  exportResume: (versionId: number, fmt: "pdf" | "docx") =>
    request<{ version_id: number; format: string; filename: string; download_url: string }>(
      `/resumes/${versionId}/export/${fmt}`,
      { method: "POST" }
    ),
  getDownloadUrl: (versionId: number, fmt: "pdf" | "docx") =>
    `${API_BASE}/resumes/${versionId}/download/${fmt}`,
  deleteResumeVersion: (id: number) =>
    request<{ deleted: boolean; id: number }>(`/resumes/${id}`, { method: "DELETE" }),

  // ATS
  listATSReports: () => request<ATSReport[]>("/ats/reports"),
  analyzeATS: (data: Record<string, unknown>) =>
    request<ATSReport>("/ats/analyze", { method: "POST", body: JSON.stringify(data) }),

  // Market & Career
  listMarketInsights: () => request<MarketInsight[]>("/market/insights"),
  runMarketResearch: (data: Record<string, unknown>) =>
    request<MarketInsight>("/market/insights", { method: "POST", body: JSON.stringify(data) }),
  getCareerRecommendations: () => request<CareerRecommendationsResponse>("/market/career-recommendations"),

  // Settings & Backup
  getSettings: () => request<AISettingsResponse>("/settings"),
  updateSettings: (data: Record<string, unknown>) =>
    request<AISettingsResponse>("/settings", { method: "PUT", body: JSON.stringify(data) }),
  testOllama: (baseUrl?: string) =>
    request<{ connected: boolean; models: string[]; error?: string | null }>(
      `/settings/test-ollama${baseUrl ? `?base_url=${encodeURIComponent(baseUrl)}` : ""}`,
      { method: "POST" }
    ),
  downloadBackup: () => request<Record<string, unknown>>("/settings/backup"),
  restoreBackup: (payload: Record<string, unknown>) =>
    request<{ restored: boolean; summary: { master_resumes: number; jobs: number; resume_versions: number } }>(
      "/settings/restore",
      { method: "POST", body: JSON.stringify(payload) }
    ),

  // Cold Email Outreach
  getColdEmailDashboard: () => request<ColdEmailDashboardResponse>("/cold-email/dashboard"),
  getMasterEmailProfile: () => request<MasterEmailProfile>("/cold-email/profile"),
  saveMasterEmailProfile: (data: MasterEmailProfile) =>
    request<MasterEmailProfile>("/cold-email/profile", { method: "PUT", body: JSON.stringify(data) }),
  discoverCompanyContacts: (data: {
    company_name: string;
    website_or_domain?: string;
    country?: string;
    department?: string;
    use_web_search?: boolean;
  }) =>
    request<{
      company_id: number;
      company_name: string;
      domain: string;
      website: string;
      contacts: DiscoveredContact[];
      saved_contacts: DiscoveredContact[];
      note: string;
    }>("/cold-email/contacts/discover", { method: "POST", body: JSON.stringify(data) }),
  addManualCompanyContact: (data: {
    company_name: string;
    website_or_domain?: string;
    country?: string;
    email: string;
    recipient_name?: string;
    department?: string;
  }) => request<DiscoveredContact>("/cold-email/contacts/manual", { method: "POST", body: JSON.stringify(data) }),
  generateColdEmail: (data: Record<string, unknown>) =>
    request<ColdEmailWorkspace>("/cold-email/generate", { method: "POST", body: JSON.stringify(data) }),
  listColdEmailDrafts: (params?: { status?: string; country?: string; search?: string }) => {
    const sp = new URLSearchParams();
    if (params?.status) sp.set("status", params.status);
    if (params?.country) sp.set("country", params.country);
    if (params?.search) sp.set("search", params.search);
    const qs = sp.toString();
    return request<ColdEmailListItem[]>(`/cold-email/drafts${qs ? `?${qs}` : ""}`);
  },
  getColdEmailDraft: (draftId: number) => request<ColdEmailWorkspace>(`/cold-email/drafts/${draftId}`),
  sendColdEmailChat: (
    draftId: number,
    data: { instruction: string; target_section?: string; expected_revision?: number }
  ) => request<ColdEmailWorkspace>(`/cold-email/drafts/${draftId}/chat`, { method: "POST", body: JSON.stringify(data) }),
  saveColdEmailDraft: (draftId: number, data: Record<string, unknown>) =>
    request<ColdEmailWorkspace>(`/cold-email/drafts/${draftId}/save`, { method: "POST", body: JSON.stringify(data) }),
  restoreColdEmailVersion: (draftId: number, versionId: number) =>
    request<ColdEmailWorkspace>(`/cold-email/drafts/${draftId}/restore/${versionId}`, { method: "POST" }),
  attachResumeToColdEmail: (
    draftId: number,
    data: {
      attachment_type: "master_resume" | "optimized_resume" | "resume_version";
      master_resume_id?: number;
      resume_version_id?: number;
      format?: "pdf" | "docx";
    }
  ) =>
    request<ColdEmailWorkspace>(`/cold-email/drafts/${draftId}/attachment`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  removeColdEmailAttachment: (draftId: number, attId: number) =>
    request<ColdEmailWorkspace>(`/cold-email/drafts/${draftId}/attachment/${attId}`, { method: "DELETE" }),
  sendColdEmail: (
    draftId: number,
    data: { confirm_send: boolean; is_approved_to_send?: boolean; follow_up_days?: number }
  ) => request<ColdEmailWorkspace>(`/cold-email/drafts/${draftId}/send`, { method: "POST", body: JSON.stringify(data) }),
  updateColdEmailStatus: (draftId: number, data: { status: string; follow_up_date?: string; notes?: string }) =>
    request<ColdEmailWorkspace>(`/cold-email/drafts/${draftId}/status`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  deleteColdEmailDraft: (draftId: number) =>
    request<{ deleted: boolean; id: number }>(`/cold-email/drafts/${draftId}`, { method: "DELETE" }),
  getEmailProviderSettings: () => request<EmailProviderSettingsResponse>("/cold-email/provider-settings"),
  updateEmailProviderSettings: (data: Record<string, unknown>) =>
    request<EmailProviderSettingsResponse>("/cold-email/provider-settings", {
      method: "PUT",
      body: JSON.stringify(data),
    }),
};
