import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ResumePreview } from "@/components/resume/ResumePreview";
import MasterResumePage from "@/app/master-resume/page";
import OptimizePage from "@/app/optimize/page";
import FinalReviewPage from "@/app/review/[jobId]/page";
import MasterEmailProfilePage from "@/app/cold-email/profile/page";
import ColdEmailDashboardPage from "@/app/cold-email/page";
import { ToastProvider } from "@/components/ui/primitives";
import { api } from "@/lib/api";

const mockPush = vi.fn();
let mockJobIdParam: string | null = null;

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush }),
  useSearchParams: () => ({
    get: (key: string) => (key === "jobId" ? mockJobIdParam : null),
  }),
  useParams: () => ({ jobId: "1" }),
  usePathname: () => "/optimize",
}));

const SAMPLE_RESUME = {
  personal_info: {
    full_name: "Alex Morgan",
    email: "alex@example.com",
    phone: "555-0100",
    location: "San Francisco, CA",
    linkedin: "",
    portfolio: "",
    github: "",
  },
  profile: {
    headline: "Full Stack Engineer",
    summary: "Experienced engineer building React and Python systems.",
    years_of_experience: 5,
  },
  work_experience: [
    {
      id: "exp1",
      company: "Nimbus",
      job_title: "Senior Engineer",
      location: "SF",
      start_date: "2023",
      end_date: "Present",
      is_current: true,
      responsibilities: ["Built React apps"],
      achievements: ["Reduced latency by 40%"],
      technologies: ["React", "TypeScript"],
    },
  ],
  education: [
    {
      id: "edu1",
      institution: "UC Davis",
      degree: "B.S.",
      field_of_study: "CS",
      graduation_year: "2020",
      highlights: [],
    },
  ],
  technical_skills: {
    programming_languages: ["TypeScript", "Python"],
    frameworks: ["React", "Next.js"],
    libraries: [],
    tools: ["Git"],
    databases: ["PostgreSQL"],
    cloud_technologies: ["AWS"],
    other: [],
  },
  projects: [
    {
      id: "p1",
      name: "OpenMetrics",
      description: "Telemetry dashboard.",
      contributions: ["Built charts"],
      technologies: ["Next.js"],
      url: "",
    },
  ],
  certifications: [],
  awards: [],
  languages: [],
  relevant_achievements: [],
};

describe("AI Resume Studio Frontend Components", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    mockPush.mockReset();
    mockJobIdParam = null;
  });

  it("renders ResumePreview with structured sections and custom section order", () => {
    render(
      <ResumePreview
        data={SAMPLE_RESUME}
        templateName="modern_professional"
        config={{ section_order: ["summary", "experience", "projects"] }}
      />
    );
    expect(screen.getByText("Alex Morgan")).toBeInTheDocument();
    expect(screen.getByText("Full Stack Engineer")).toBeInTheDocument();
    expect(screen.getByText("Professional Summary")).toBeInTheDocument();
    expect(screen.getByText("Work Experience")).toBeInTheDocument();
    expect(screen.getByText("OpenMetrics")).toBeInTheDocument();
    expect(screen.queryByText("Education")).not.toBeInTheDocument();
  });

  it("loads MasterResumePage and shows uploaded filename, version, and source references tab", async () => {
    vi.spyOn(api, "listMasterResumes").mockResolvedValue([
      {
        id: 1,
        profile_name: "Primary Master PDF",
        is_active: true,
        original_filename: "alex_morgan.pdf",
        file_type: "pdf",
        raw_text: "Alex Morgan\nFull Stack Engineer",
        structured_data: SAMPLE_RESUME,
        source_references: { profile_summary: { verified: true, line: 4 } },
        version: 1,
        created_at: "2026-12-14T10:00:00Z",
      },
    ]);

    render(
      <ToastProvider>
        <MasterResumePage />
      </ToastProvider>
    );

    await waitFor(() => expect(screen.getAllByText(/alex_morgan\.pdf/i).length).toBeGreaterThanOrEqual(2));
    fireEvent.click(screen.getByText("Source References"));
    expect(screen.getByText(/profile_summary/i)).toBeInTheDocument();
  });

  it("shows clear error and plain-text fallback when corrupted PDF upload fails", async () => {
    const { ApiError } = await import("@/lib/api");
    vi.spyOn(api, "listMasterResumes").mockResolvedValue([]);
    vi.spyOn(api, "uploadMasterResume").mockRejectedValue(
      new ApiError("The uploaded PDF file appears corrupted or invalid.", "corrupted_pdf")
    );

    const { container } = render(
      <ToastProvider>
        <MasterResumePage />
      </ToastProvider>
    );

    await waitFor(() => expect(screen.getByText("Master Resume PDF")).toBeInTheDocument());
    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;
    const badFile = new File(["broken"], "broken.pdf", { type: "application/pdf" });
    fireEvent.change(fileInput, { target: { files: [badFile] } });

    expect(await screen.findByText(/PDF Upload Error/i)).toBeInTheDocument();
    expect(screen.getByText(/Paste Plain-Text Resume Content/i)).toBeInTheDocument();
  });

  it("validates short JD and submits valid JD on OptimizePage", async () => {
    vi.spyOn(api, "listMasterResumes").mockResolvedValue([
      {
        id: 1,
        profile_name: "Primary Master",
        is_active: true,
        original_filename: "master.pdf",
        structured_data: SAMPLE_RESUME,
        version: 1,
      },
    ]);
    vi.spyOn(api, "listTemplates").mockResolvedValue([
      {
        id: "modern_professional",
        label: "Modern Professional",
        description: "",
        default_accent: "#1e3a5f",
        default_font: "Helvetica",
        header_align: "left",
      },
    ]);
    const optSpy = vi.spyOn(api, "analyzeAndOptimizeJob").mockResolvedValue({
      job: {
        id: 10,
        company_name: "Google",
        job_title: "Frontend Developer",
        work_mode: "remote",
        status: "Resume Optimized",
        match_percentage: 88,
        ats_score: 85,
        current_revision: 1,
        match_report: {
          overall_compatibility: 88,
          experience_relevance: 85,
          technical_skills_match: 90,
          keyword_match: 85,
          project_relevance: 80,
          education_match: 92,
          score_explanations: {},
          skill_comparisons: [],
          matched_skills: ["React", "TypeScript"],
          partially_matched_skills: [],
          missing_skills: ["GraphQL"],
          missing_requirements: ["GraphQL"],
          weak_sections: [],
          transferable_skills: ["Python"],
          relevant_projects: ["OpenMetrics"],
          experience_gaps: [],
        },
      },
      master_resume: null,
      active_version: {
        id: 100,
        master_resume_version: 1,
        job_id: 10,
        company_name: "Google",
        job_title: "Frontend Developer",
        version_number: 1,
        version_label: "V1: Initial AI-generated resume",
        version_name: "Google – Frontend Developer (V1)",
        optimization_mode: "balanced",
        template_name: "modern_professional",
        template_config: {
          font: "Helvetica",
          font_size: 10,
          line_spacing: 1.25,
          margin_top: 0.6,
          margin_bottom: 0.6,
          margin_left: 0.65,
          margin_right: 0.65,
          accent_color: "#1e3a5f",
          section_order: ["summary", "skills", "experience", "projects", "education", "certifications"],
        },
        structured_content: SAMPLE_RESUME,
        missing_info_flags: [],
        ats_score: 85,
        pdf_ready: false,
        docx_ready: false,
        is_approved: false,
        changes: [],
      },
      versions: [],
      messages: [
        {
          id: 1,
          role: "assistant",
          content: "Generated V1!",
          target_sections: ["summary"],
          proposed_changes: [],
          status: "applied",
          needs_confirmation: false,
        },
      ],
      latest_ats_report: null,
      exports: [],
    });

    render(
      <ToastProvider>
        <OptimizePage />
      </ToastProvider>
    );

    await waitFor(() => expect(screen.getByText("Optimize Your Resume")).toBeInTheDocument());

    // Short JD shows validation error
    fireEvent.click(screen.getByRole("button", { name: /Analyze & Optimize Resume/i }));
    expect(await screen.findByText(/at least 30 characters/i)).toBeInTheDocument();

    // Valid JD submits
    const textarea = screen.getByPlaceholderText(/Paste the full plain-text job description/i);
    fireEvent.change(textarea, {
      target: {
        value:
          "Google is hiring a Frontend Developer skilled in React, TypeScript, Next.js, and automated testing.",
      },
    });
    fireEvent.click(screen.getByRole("button", { name: /Analyze & Optimize Resume/i }));

    await waitFor(() => expect(optSpy).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("Conversational AI Resume Editor")).toBeInTheDocument();
    expect(screen.getByText("Generated V1!")).toBeInTheDocument();
  });

  it("renders FinalReviewPage with ATS score, disclaimer, and export buttons", async () => {
    vi.spyOn(api, "getJobWorkspace").mockResolvedValue({
      job: {
        id: 1,
        company_name: "Google",
        job_title: "Frontend Developer",
        work_mode: "hybrid",
        status: "Resume Optimized",
      },
      master_resume: null,
      active_version: {
        id: 11,
        master_resume_version: 1,
        job_id: 1,
        company_name: "Google",
        job_title: "Frontend Developer",
        version_number: 3,
        version_name: "Google – Frontend Developer (V3)",
        optimization_mode: "balanced",
        template_name: "modern_professional",
        template_config: {
          font: "Helvetica",
          font_size: 10,
          line_spacing: 1.25,
          margin_top: 0.6,
          margin_bottom: 0.6,
          margin_left: 0.65,
          margin_right: 0.65,
          accent_color: "#1e3a5f",
          section_order: ["summary", "skills", "experience", "projects", "education"],
        },
        structured_content: SAMPLE_RESUME,
        missing_info_flags: [],
        ats_score: 89.5,
        pdf_ready: true,
        docx_ready: true,
        is_approved: false,
        changes: [],
        updated_at: "2026-12-14T11:00:00Z",
      },
      versions: [],
      messages: [],
      latest_ats_report: {
        id: 1,
        overall_score: 89.5,
        category_scores: {
          required_keyword_coverage: 90,
          technical_skill_relevance: 92,
          experience_relevance: 88,
          job_responsibility_alignment: 85,
          resume_structure_readability: 100,
          contact_section_completeness: 100,
        },
        matched_keywords: ["React", "TypeScript"],
        missing_keywords: ["GraphQL"],
        formatting_issues: [],
        checks_detail: { pdf_compatibility: { passed: true, detail: "Selectable PDF text." } },
        recommendations: ["Add GraphQL only if verified."],
        disclaimer: "Does not guarantee ATS acceptance or an interview.",
      },
      exports: [],
    });

    render(
      <ToastProvider>
        <FinalReviewPage />
      </ToastProvider>
    );

    await waitFor(() => expect(screen.getByText(/Final Resume Review — Frontend Developer/i)).toBeInTheDocument());
    expect(screen.getByText("89.5/100")).toBeInTheDocument();
    expect(screen.getByText(/Does not guarantee ATS acceptance/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Download PDF/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Download DOCX/i })).toBeInTheDocument();
  });

  it("renders ColdEmailDashboardPage with metrics and Find Company Email toggle", async () => {
    vi.spyOn(api, "getColdEmailDashboard").mockResolvedValue({
      metrics: {
        total_companies_contacted: 3,
        total_emails_drafted: 4,
        total_emails_sent: 2,
        follow_ups_due: 1,
        replies_received: 1,
        international_opportunities: 2,
        draft_emails: 2,
      },
      charts: {
        emails_over_time: [{ day: "Mon", sent: 1, drafted: 2 }],
        outreach_by_country: [{ name: "Netherlands", value: 2 }],
        outreach_by_role: [{ name: "Frontend Developer", value: 3 }],
        status_distribution: [{ name: "Sent", value: 2 }],
      },
      recent_activity: [],
    });

    render(
      <ToastProvider>
        <ColdEmailDashboardPage />
      </ToastProvider>
    );

    await waitFor(() => expect(screen.getByText("AI Cold Email Outreach")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Find Company Email/i }));
    expect(screen.getByText("Company Contact Finder")).toBeInTheDocument();
  });

  it("loads MasterEmailProfilePage prefilled and enforces approval before saving", async () => {
    vi.spyOn(api, "getMasterEmailProfile").mockResolvedValue({
      id: null,
      is_approved: false,
      full_name: "Alex Morgan",
      professional_email: "alex@example.com",
      phone_number: "555-0100",
      current_location: "Bengaluru",
      country: "India",
      linkedin_url: "",
      portfolio_url: "",
      github_url: "",
      current_title: "Senior Frontend Developer",
      years_of_experience: 5,
      professional_summary: "Frontend engineer.",
      main_technical_skills: ["React", "Next.js"],
      additional_skills: [],
      key_achievements: ["Improved speed"],
      relevant_projects: [],
      preferred_job_titles: ["Frontend Developer"],
      preferred_countries: ["Netherlands"],
      remote_opportunities: true,
      relocation_opportunities: true,
      full_time_opportunities: true,
      contract_opportunities: false,
      preferred_industries: ["SaaS"],
      currently_based_in_india: true,
      open_to_international_relocation: true,
      open_to_employer_sponsored_visa: true,
      open_to_relocation_assistance: true,
      willing_to_relocate: true,
      preferred_destination_countries: ["Netherlands"],
    });

    render(
      <ToastProvider>
        <MasterEmailProfilePage />
      </ToastProvider>
    );

    await waitFor(() => expect(screen.getByText("Master Cold Email Profile")).toBeInTheDocument());
    expect(screen.getByDisplayValue("Alex Morgan")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Save Approved Profile/i })).toBeDisabled();
  });
});
