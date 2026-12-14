"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Bot,
  CheckCircle2,
  Copy,
  ExternalLink,
  Eye,
  Globe,
  History,
  Mail,
  Paperclip,
  Redo2,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  Send,
  Sparkles,
  Trash2,
  Undo2,
  User,
} from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage, formatDate } from "@/lib/utils";
import {
  ColdEmailWorkspace,
  DiscoveredContact,
  JobRecord,
  MasterResume,
  ResumeVersion,
} from "@/types/resume";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ConfirmDialog,
  Input,
  Select,
  Skeleton,
  Textarea,
  useToast,
} from "@/components/ui/primitives";

const COUNTRIES = [
  "",
  "India",
  "United States",
  "United Kingdom",
  "Canada",
  "Australia",
  "Germany",
  "Netherlands",
  "Singapore",
  "UAE",
  "Other",
];

const QUICK_EMAIL_PROMPTS = [
  { label: "Make it shorter", text: "Make it shorter." },
  { label: "More professional", text: "Make it sound more professional." },
  { label: "Focus on React & Next.js", text: "Focus on my React and Next.js experience." },
  { label: "International projects", text: "Highlight my experience working on international projects." },
  { label: "Natural relocation", text: "Make the relocation paragraph more natural." },
  { label: "Ask open to intl?", text: "Ask whether they are open to international candidates." },
  { label: "Stronger subject", text: "Write a stronger subject line." },
  { label: "Hiring manager fit", text: "Make it suitable for a hiring manager." },
];

interface DraftFields {
  subject: string;
  greeting: string;
  body: string;
  relocation_paragraph: string;
  closing: string;
}

function ComposeWorkspaceInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { toast } = useToast();

  const draftIdParam = searchParams.get("draftId");
  const initCompany = searchParams.get("company") || "";
  const initWebsite = searchParams.get("website") || "";
  const initCountry = searchParams.get("country") || (searchParams.get("intl") ? "Netherlands" : "");
  const initEmail = searchParams.get("email") || "";

  const [masters, setMasters] = useState<MasterResume[]>([]);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [resumeVersions, setResumeVersions] = useState<ResumeVersion[]>([]);
  const [loading, setLoading] = useState(true);

  // Left panel form state
  const [companyName, setCompanyName] = useState(initCompany);
  const [companyWebsite, setCompanyWebsite] = useState(initWebsite);
  const [companyCountry, setCompanyCountry] = useState(initCountry);
  const [customCountry, setCustomCountry] = useState("");
  const [recipientName, setRecipientName] = useState("");
  const [recipientEmail, setRecipientEmail] = useState(initEmail);
  const [department, setDepartment] = useState("");
  const [targetRole, setTargetRole] = useState("");
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [jobDescription, setJobDescription] = useState("");
  const [skillsInput, setSkillsInput] = useState("");
  const [experienceHighlight, setExperienceHighlight] = useState("");
  const [additionalContext, setAdditionalContext] = useState("");
  const [tone, setTone] = useState("Professional");
  const [length, setLength] = useState<"Short" | "Standard" | "Detailed">("Standard");
  const [language, setLanguage] = useState("English");
  const [includeRelocation, setIncludeRelocation] = useState<boolean>(true);
  const [attachmentType, setAttachmentType] = useState<"none" | "master_resume" | "optimized_resume">("master_resume");
  const [selectedResumeVersionId, setSelectedResumeVersionId] = useState<string>("");
  const [attachmentFormat, setAttachmentFormat] = useState<"pdf" | "docx">("pdf");

  // Contact finder state
  const [scanWeb, setScanWeb] = useState(false);
  const [findingContacts, setFindingContacts] = useState(false);
  const [foundContacts, setFoundContacts] = useState<DiscoveredContact[]>([]);
  const [contactNote, setContactNote] = useState("");

  // Active draft workspace
  const [workspace, setWorkspace] = useState<ColdEmailWorkspace | null>(null);
  const [fields, setFields] = useState<DraftFields>({
    subject: "",
    greeting: "",
    body: "",
    relocation_paragraph: "",
    closing: "",
  });
  const [undoStack, setUndoStack] = useState<DraftFields[]>([]);
  const [redoStack, setRedoStack] = useState<DraftFields[]>([]);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [sending, setSending] = useState(false);
  const [countryPrompt, setCountryPrompt] = useState<string | null>(null);

  // Chat & History
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [showVersions, setShowVersions] = useState(false);
  const [approvedToSend, setApprovedToSend] = useState(false);
  const [confirmSendOpen, setConfirmSendOpen] = useState(false);
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const loadedDraftIdRef = useRef<number | null>(null);

  const applyWorkspace = useCallback((ws: ColdEmailWorkspace) => {
    loadedDraftIdRef.current = ws.draft.id;
    setWorkspace(ws);
    const d = ws.draft;
    setCompanyName(d.company_name);
    setCompanyWebsite(d.company_website || "");
    if (COUNTRIES.includes(d.company_country)) {
      setCompanyCountry(d.company_country);
      setCustomCountry("");
    } else if (d.company_country) {
      setCompanyCountry("Other");
      setCustomCountry(d.company_country);
    }
    setRecipientName(d.recipient_name || "");
    setRecipientEmail(d.recipient_email || "");
    setDepartment(d.department || "");
    setTargetRole(d.target_role || "");
    setSelectedJobId(d.job_id ? String(d.job_id) : "");
    setJobDescription(d.job_description || "");
    setTone(d.tone || "Professional");
    setLength((d.length as "Short" | "Standard" | "Detailed") || "Standard");
    setLanguage(d.language || "English");
    setIncludeRelocation(d.relocation_enabled);
    setApprovedToSend(d.is_approved_to_send);
    setFields({
      subject: d.subject,
      greeting: d.greeting,
      body: d.body,
      relocation_paragraph: d.relocation_paragraph || "",
      closing: d.closing,
    });
    setUndoStack([]);
    setRedoStack([]);
  }, []);

  useEffect(() => {
    let cancelled = false;
    const needFetch = draftIdParam && loadedDraftIdRef.current !== Number(draftIdParam);
    Promise.all([
      api.listMasterResumes(),
      api.listJobs(),
      api.listResumeVersions(),
      needFetch ? api.getColdEmailDraft(Number(draftIdParam)) : Promise.resolve(null),
    ])
      .then(([mr, jb, rv, ws]) => {
        if (cancelled) return;
        setMasters(mr);
        setJobs(jb);
        setResumeVersions(rv);
        if (ws) {
          applyWorkspace(ws);
        } else if (rv.length > 0) {
          setSelectedResumeVersionId(String(rv[0].id));
        }
      })
      .catch((e: unknown) => {
        if (!cancelled) toast(errorMessage(e), "error");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draftIdParam]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [workspace?.messages?.length]);

  const effectiveCountry = companyCountry === "Other" ? customCountry.trim() : companyCountry.trim();
  const isDomesticIndia = effectiveCountry.toLowerCase() === "india";

  const handleJobSelection = (jid: string) => {
    setSelectedJobId(jid);
    const foundJob = jobs.find((j) => String(j.id) === jid);
    if (foundJob) {
      if (!companyName) setCompanyName(foundJob.company_name);
      if (!targetRole) setTargetRole(foundJob.job_title);
      if (!jobDescription && foundJob.description_text) setJobDescription(foundJob.description_text);
      const bestVer = resumeVersions.find((v) => v.job_id === foundJob.id);
      if (bestVer) {
        setAttachmentType("optimized_resume");
        setSelectedResumeVersionId(String(bestVer.id));
        toast(`Recommended optimized resume selected: ${bestVer.version_name}`, "info");
      }
    }
  };

  const handleFindContacts = async () => {
    if (!companyName.trim()) {
      toast("Enter company name first.", "error");
      return;
    }
    setFindingContacts(true);
    try {
      const res = await api.discoverCompanyContacts({
        company_name: companyName.trim(),
        website_or_domain: companyWebsite.trim(),
        country: effectiveCountry,
        department: department.trim(),
        use_web_search: scanWeb,
      });
      setFoundContacts(res.contacts);
      setContactNote(res.note);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setFindingContacts(false);
    }
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCountryPrompt(null);
    if (!companyName.trim() || !targetRole.trim()) {
      toast("Company name and target role are required.", "error");
      return;
    }
    setGenerating(true);
    try {
      const activeMaster = masters.find((m) => m.is_active) || masters[0];
      const ws = await api.generateColdEmail({
        company_name: companyName.trim(),
        company_website: companyWebsite.trim(),
        company_country: effectiveCountry,
        recipient_name: recipientName.trim(),
        recipient_email: recipientEmail.trim(),
        department: department.trim(),
        target_role: targetRole.trim(),
        job_id: selectedJobId ? Number(selectedJobId) : undefined,
        job_description: jobDescription.trim(),
        skills_to_highlight: skillsInput.split(",").map((s) => s.trim()).filter(Boolean),
        experience_to_highlight: experienceHighlight.trim(),
        additional_context: additionalContext.trim(),
        tone,
        length,
        language,
        include_relocation: isDomesticIndia ? false : includeRelocation,
        attachment_type: attachmentType,
        master_resume_id: activeMaster?.id,
        resume_version_id:
          attachmentType === "optimized_resume" && selectedResumeVersionId
            ? Number(selectedResumeVersionId)
            : undefined,
        attachment_format: attachmentFormat,
      });
      applyWorkspace(ws);
      toast("Generated 3 personalized cold email variations!");
      router.push(`/cold-email/compose?draftId=${ws.draft.id}`);
    } catch (err: unknown) {
      const msg = errorMessage(err);
      if (msg.toLowerCase().includes("country")) {
        setCountryPrompt(msg);
      }
      toast(msg, "error");
    } finally {
      setGenerating(false);
    }
  };

  const updateField = (patch: Partial<DraftFields>) => {
    setUndoStack((prev) => [...prev.slice(-19), fields]);
    setRedoStack([]);
    setFields({ ...fields, ...patch });
  };

  const handleUndo = () => {
    if (undoStack.length === 0) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    setRedoStack((r) => [...r, fields]);
    setFields(prev);
  };

  const handleRedo = () => {
    if (redoStack.length === 0) return;
    const next = redoStack[redoStack.length - 1];
    setRedoStack((r) => r.slice(0, -1));
    setUndoStack((u) => [...u, fields]);
    setFields(next);
  };

  const handleSelectVariation = async (key: "A" | "B" | "C") => {
    if (!workspace) return;
    const v = workspace.draft.variations[key];
    if (!v) return;
    const nextFields: DraftFields = {
      subject: v.subject,
      greeting: v.greeting,
      body: v.body,
      relocation_paragraph: workspace.draft.relocation_enabled ? v.relocation_paragraph || "" : "",
      closing: v.closing,
    };
    setFields(nextFields);
    try {
      const ws = await api.saveColdEmailDraft(workspace.draft.id, {
        ...nextFields,
        selected_variation: key,
        create_version: false,
      });
      setWorkspace(ws);
      toast(`Switched to ${v.label}`);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const handleSaveDraft = async (createVersion = true) => {
    if (!workspace) return;
    setSaving(true);
    try {
      const ws = await api.saveColdEmailDraft(workspace.draft.id, {
        ...fields,
        recipient_name: recipientName,
        recipient_email: recipientEmail,
        create_version: createVersion,
        expected_revision: workspace.draft.current_revision,
      });
      applyWorkspace(ws);
      toast(createVersion ? "Saved new draft version" : "Draft saved");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setSaving(false);
    }
  };

  const handleSendChat = async (instructionText?: string, targetSection?: string) => {
    if (!workspace) return;
    const text = (instructionText ?? chatInput).trim();
    if (!text) return;
    if (!instructionText) setChatInput("");
    setChatBusy(true);
    try {
      // Save manual edits first so AI never loses prior edits
      await api.saveColdEmailDraft(workspace.draft.id, {
        ...fields,
        recipient_name: recipientName,
        recipient_email: recipientEmail,
        create_version: false,
      });
      const ws = await api.sendColdEmailChat(workspace.draft.id, {
        instruction: text,
        target_section: targetSection,
      });
      applyWorkspace(ws);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setChatBusy(false);
    }
  };

  const handleRestoreVersion = async (verId: number) => {
    if (!workspace) return;
    try {
      const ws = await api.restoreColdEmailVersion(workspace.draft.id, verId);
      applyWorkspace(ws);
      setShowVersions(false);
      toast("Restored previous draft version");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const handleUpdateAttachment = async () => {
    if (!workspace) return;
    if (attachmentType === "none") return;
    try {
      const activeMaster = masters.find((m) => m.is_active) || masters[0];
      const ws = await api.attachResumeToColdEmail(workspace.draft.id, {
        attachment_type: attachmentType,
        master_resume_id: activeMaster?.id,
        resume_version_id:
          attachmentType === "optimized_resume" && selectedResumeVersionId
            ? Number(selectedResumeVersionId)
            : undefined,
        format: attachmentFormat,
      });
      applyWorkspace(ws);
      toast("Resume attachment updated");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const handleRemoveAttachment = async (attId: number) => {
    if (!workspace) return;
    try {
      const ws = await api.removeColdEmailAttachment(workspace.draft.id, attId);
      applyWorkspace(ws);
      toast("Attachment removed");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const handleConfirmSend = async () => {
    if (!workspace) return;
    setConfirmSendOpen(false);
    setSending(true);
    try {
      await api.saveColdEmailDraft(workspace.draft.id, {
        ...fields,
        recipient_name: recipientName,
        recipient_email: recipientEmail,
        create_version: false,
      });
      const ws = await api.sendColdEmail(workspace.draft.id, {
        confirm_send: true,
        is_approved_to_send: approvedToSend,
        follow_up_days: 5,
      });
      applyWorkspace(ws);
      toast("Email sent successfully and logged in Email History!");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setSending(false);
    }
  };

  if (loading) {
    return <Skeleton className="h-[540px] w-full" />;
  }

  return (
    <div className="space-y-5">
      {/* Recommended Optimized Resume Banner */}
      {workspace?.recommended_resume && workspace.attachments.length === 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-900">
          <span>
            <strong>Recommended Attachment:</strong> You have a job-specific optimized resume{" "}
            <strong>{workspace.recommended_resume.version_name}</strong> (ATS {workspace.recommended_resume.ats_score ?? "—"}%).
          </span>
          <Button
            size="sm"
            onClick={async () => {
              const ws = await api.attachResumeToColdEmail(workspace.draft.id, {
                attachment_type: "optimized_resume",
                resume_version_id: workspace.recommended_resume!.id,
                format: "pdf",
              });
              applyWorkspace(ws);
              toast("Attached recommended optimized resume!");
            }}
          >
            Attach Recommended Resume
          </Button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 items-start">
        {/* LEFT PANEL: Company, Recipient, Relocation, Job Details, Attachment */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Mail className="h-4 w-4 text-[#1e3a5f]" />
              Outreach Details & Attachment
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleGenerate} className="space-y-4 text-xs">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="font-semibold text-slate-700">Company Name *</label>
                  <Input
                    className="mt-1"
                    placeholder="e.g. Adyen"
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                    required
                  />
                </div>
                <div>
                  <label className="font-semibold text-slate-700">Company Website</label>
                  <Input
                    className="mt-1"
                    placeholder="e.g. https://adyen.com"
                    value={companyWebsite}
                    onChange={(e) => setCompanyWebsite(e.target.value)}
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="font-semibold text-slate-700">Company Country *</label>
                  <Select
                    className="mt-1"
                    value={companyCountry}
                    onChange={(e) => {
                      setCompanyCountry(e.target.value);
                      setCountryPrompt(null);
                    }}
                  >
                    <option value="">-- Select Country --</option>
                    {COUNTRIES.filter(Boolean).map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </Select>
                  {companyCountry === "Other" && (
                    <Input
                      className="mt-1.5"
                      placeholder="Enter country name..."
                      value={customCountry}
                      onChange={(e) => setCustomCountry(e.target.value)}
                    />
                  )}
                </div>

                <div>
                  <label className="font-semibold text-slate-700">Target Job Title *</label>
                  <Input
                    className="mt-1"
                    placeholder="e.g. Senior Frontend Developer"
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value)}
                    required
                  />
                </div>
              </div>

              {countryPrompt && (
                <div className="rounded-lg border border-amber-300 bg-amber-50 p-2.5 text-amber-900">
                  {countryPrompt}
                </div>
              )}

              {/* Relocation Intelligence Pill */}
              {effectiveCountry && (
                <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                  <div className="flex items-center gap-2">
                    <Globe className="h-4 w-4 text-[#1e3a5f]" />
                    <span>
                      {isDomesticIndia
                        ? "India (Domestic) — Relocation messaging disabled"
                        : `International (${effectiveCountry}) — Relocation paragraph`}
                    </span>
                  </div>
                  {!isDomesticIndia && (
                    <label className="flex items-center gap-1.5 font-semibold cursor-pointer">
                      <input
                        type="checkbox"
                        checked={includeRelocation}
                        onChange={(e) => setIncludeRelocation(e.target.checked)}
                      />
                      Include
                    </label>
                  )}
                </div>
              )}

              {/* Contact Finder & Recipient */}
              <div className="rounded-lg border border-slate-200 p-3 space-y-2.5 bg-slate-50/50">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-800">Recipient & Contact Finder</span>
                  <div className="flex items-center gap-2">
                    <label className="flex items-center gap-1 text-[11px] text-slate-600 cursor-pointer">
                      <input type="checkbox" checked={scanWeb} onChange={(e) => setScanWeb(e.target.checked)} />
                      Scan web
                    </label>
                    <Button type="button" size="sm" variant="outline" onClick={handleFindContacts} disabled={findingContacts}>
                      <Search className="h-3 w-3" />
                      {findingContacts ? "Finding..." : "Find Contact"}
                    </Button>
                  </div>
                </div>
                {contactNote && <p className="text-[11px] text-slate-500">{contactNote}</p>}
                {foundContacts.length > 0 && (
                  <div className="space-y-1">
                    {foundContacts.map((fc, idx) => (
                      <button
                        key={idx}
                        type="button"
                        onClick={() => setRecipientEmail(fc.email)}
                        className="w-full flex items-center justify-between rounded border border-slate-200 bg-white px-2.5 py-1.5 text-left hover:border-[#1e3a5f]"
                      >
                        <span className="font-medium text-slate-900">{fc.email}</span>
                        <Badge variant="info">{fc.verification_status}</Badge>
                      </button>
                    ))}
                  </div>
                )}

                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <Input
                    placeholder="Recipient Email (e.g. careers@company.com)"
                    value={recipientEmail}
                    onChange={(e) => setRecipientEmail(e.target.value)}
                  />
                  <Input
                    placeholder="Recipient Name (Optional)"
                    value={recipientName}
                    onChange={(e) => setRecipientName(e.target.value)}
                  />
                </div>
              </div>

              {/* Link Existing Job Workspace / JD */}
              <div>
                <label className="font-semibold text-slate-700">Link Existing Job Workspace (Optional)</label>
                <Select className="mt-1" value={selectedJobId} onChange={(e) => handleJobSelection(e.target.value)}>
                  <option value="">— Unlisted / General Opportunity Inquiry —</option>
                  {jobs.map((j) => (
                    <option key={j.id} value={j.id}>
                      {j.company_name} — {j.job_title}
                    </option>
                  ))}
                </Select>
              </div>

              <div>
                <label className="font-semibold text-slate-700">Skills to Highlight (comma-separated)</label>
                <Input
                  className="mt-1"
                  placeholder="e.g. React, Next.js, TypeScript"
                  value={skillsInput}
                  onChange={(e) => setSkillsInput(e.target.value)}
                />
              </div>

              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <div>
                  <label className="font-semibold text-slate-700">Experience to Highlight</label>
                  <Input
                    className="mt-1"
                    placeholder="e.g. Delivered 70+ RTL/LTR web apps"
                    value={experienceHighlight}
                    onChange={(e) => setExperienceHighlight(e.target.value)}
                  />
                </div>
                <div>
                  <label className="font-semibold text-slate-700">Additional Context</label>
                  <Input
                    className="mt-1"
                    placeholder="e.g. Available for notice period discussion"
                    value={additionalContext}
                    onChange={(e) => setAdditionalContext(e.target.value)}
                  />
                </div>
              </div>

              <div>
                <label className="font-semibold text-slate-700">Job Description / Context (Optional)</label>
                <Textarea
                  rows={3}
                  className="mt-1"
                  placeholder="Paste role notes or why you are reaching out..."
                  value={jobDescription}
                  onChange={(e) => setJobDescription(e.target.value)}
                />
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="font-semibold text-slate-700">Tone</label>
                  <Select className="mt-1" value={tone} onChange={(e) => setTone(e.target.value)}>
                    <option value="Professional">Professional</option>
                    <option value="Friendly and professional">Friendly & Professional</option>
                    <option value="Confident">Confident</option>
                    <option value="Short and direct">Short & Direct</option>
                    <option value="Formal international business style">Formal International</option>
                  </Select>
                </div>
                <div>
                  <label className="font-semibold text-slate-700">Length</label>
                  <Select
                    className="mt-1"
                    value={length}
                    onChange={(e) => setLength(e.target.value as "Short" | "Standard" | "Detailed")}
                  >
                    <option value="Short">Short (80-120w)</option>
                    <option value="Standard">Standard (120-180w)</option>
                    <option value="Detailed">Detailed (180-250w)</option>
                  </Select>
                </div>
                <div>
                  <label className="font-semibold text-slate-700">Language</label>
                  <Input className="mt-1" value={language} onChange={(e) => setLanguage(e.target.value)} />
                </div>
              </div>

              {/* Resume Attachment Selection */}
              <div className="rounded-lg border border-slate-200 p-3 space-y-2">
                <div className="font-semibold text-slate-800 flex items-center gap-1.5">
                  <Paperclip className="h-3.5 w-3.5" /> Resume Attachment
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <Select
                    value={attachmentType}
                    onChange={(e) =>
                      setAttachmentType(e.target.value as "none" | "master_resume" | "optimized_resume")
                    }
                  >
                    <option value="master_resume">Master Resume</option>
                    <option value="optimized_resume">Optimized Resume Version</option>
                    <option value="none">No Attachment</option>
                  </Select>
                  <Select
                    value={attachmentFormat}
                    onChange={(e) => setAttachmentFormat(e.target.value as "pdf" | "docx")}
                  >
                    <option value="pdf">PDF (.pdf)</option>
                    <option value="docx">DOCX (.docx)</option>
                  </Select>
                </div>

                {attachmentType === "optimized_resume" && (
                  <Select
                    value={selectedResumeVersionId}
                    onChange={(e) => setSelectedResumeVersionId(e.target.value)}
                  >
                    <option value="">-- Select Resume Version --</option>
                    {resumeVersions.map((rv) => (
                      <option key={rv.id} value={rv.id}>
                        {rv.version_name} (ATS {rv.ats_score ?? "—"}%)
                      </option>
                    ))}
                  </Select>
                )}

                {workspace && (
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    {workspace.attachments.map((a) => (
                      <div key={a.id} className="flex items-center gap-2 text-[11px] bg-slate-100 px-2.5 py-1 rounded">
                        <span className="font-medium text-slate-800">{a.filename}</span>
                        {a.resume_version_id && (
                          <a
                            href={api.getDownloadUrl(a.resume_version_id, a.format as "pdf" | "docx")}
                            target="_blank"
                            rel="noreferrer"
                            className="text-[#1e3a5f] hover:underline inline-flex items-center gap-0.5"
                          >
                            <Eye className="h-3 w-3" /> Preview
                          </a>
                        )}
                        <button type="button" onClick={() => handleRemoveAttachment(a.id)} className="text-rose-600">
                          <Trash2 className="h-3 w-3" />
                        </button>
                      </div>
                    ))}
                    {attachmentType !== "none" && (
                      <Button type="button" size="sm" variant="outline" onClick={handleUpdateAttachment}>
                        Update Attachment
                      </Button>
                    )}
                  </div>
                )}
              </div>

              <Button type="submit" className="w-full" size="lg" disabled={generating}>
                <Sparkles className="h-4 w-4" />
                {generating ? "Generating 3 Variations..." : "GENERATE COLD EMAIL WITH AI"}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* RIGHT PANEL: Variations, Live Editable Email, Conversational Editor & Sending */}
        <div className="lg:col-span-7 space-y-4">
          {!workspace ? (
            <Card>
              <CardContent className="py-16 text-center space-y-2">
                <Mail className="h-8 w-8 text-slate-400 mx-auto" />
                <h3 className="text-base font-semibold text-slate-900">Ready to Draft Your Cold Email</h3>
                <p className="text-xs text-slate-500 max-w-md mx-auto">
                  Enter company details, select the company&apos;s country (India or international), attach your master or optimized resume, and click <strong>GENERATE COLD EMAIL WITH AI</strong>.
                </p>
              </CardContent>
            </Card>
          ) : (
            <>
              {/* Variations & Version Bar */}
              <Card>
                <CardContent className="flex flex-wrap items-center justify-between gap-2 py-3 px-4">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {(["A", "B", "C"] as const).map((k) => {
                      const v = workspace.draft.variations[k];
                      if (!v) return null;
                      return (
                        <button
                          key={k}
                          type="button"
                          onClick={() => handleSelectVariation(k)}
                          className={`rounded-lg px-3 py-1.5 text-xs font-semibold border transition-colors ${
                            workspace.draft.selected_variation === k
                              ? "border-[#1e3a5f] bg-[#1e3a5f] text-white"
                              : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                          }`}
                        >
                          Version {k}
                        </button>
                      );
                    })}
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant={workspace.draft.status === "Sent" ? "success" : "navy"}>
                      {workspace.draft.status}
                    </Badge>
                    <Button size="sm" variant="outline" onClick={handleUndo} disabled={undoStack.length === 0}>
                      <Undo2 className="h-3.5 w-3.5" />
                    </Button>
                    <Button size="sm" variant="outline" onClick={handleRedo} disabled={redoStack.length === 0}>
                      <Redo2 className="h-3.5 w-3.5" />
                    </Button>

                    <div className="relative">
                      <Button size="sm" variant="outline" onClick={() => setShowVersions((s) => !s)}>
                        <History className="h-3.5 w-3.5" /> Versions ({workspace.versions.length})
                      </Button>
                      {showVersions && (
                        <div className="absolute right-0 mt-1.5 w-72 rounded-xl border border-slate-200 bg-white p-2 shadow-xl z-40 space-y-1 max-h-64 overflow-y-auto">
                          {workspace.versions.map((ver) => (
                            <div
                              key={ver.id}
                              className="flex items-center justify-between gap-2 rounded-lg p-2 text-xs hover:bg-slate-50"
                            >
                              <div className="min-w-0">
                                <div className="font-semibold truncate">{ver.version_label}</div>
                                <div className="text-[10px] text-slate-500">{formatDate(ver.created_at)}</div>
                              </div>
                              <Button size="sm" variant="ghost" onClick={() => handleRestoreVersion(ver.id)}>
                                <RotateCcw className="h-3 w-3" /> Restore
                              </Button>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <Button size="sm" variant="outline" onClick={() => handleSaveDraft(true)} disabled={saving}>
                      <Save className="h-3.5 w-3.5" /> {saving ? "Saving..." : "Save Draft"}
                    </Button>
                  </div>
                </CardContent>
              </Card>

              {/* Editable Email Preview */}
              <Card>
                <CardHeader className="py-3 flex flex-row items-center justify-between">
                  <CardTitle className="text-sm">Email Editor & Live Preview</CardTitle>
                  <div className="flex gap-1.5">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        navigator.clipboard.writeText(fields.subject);
                        toast("Subject copied to clipboard");
                      }}
                    >
                      <Copy className="h-3.5 w-3.5" /> Copy Subject
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        const bodyFull = [fields.greeting, fields.body, fields.relocation_paragraph, fields.closing]
                          .filter(Boolean)
                          .join("\n\n");
                        navigator.clipboard.writeText(bodyFull);
                        toast("Email body copied to clipboard");
                      }}
                    >
                      <Copy className="h-3.5 w-3.5" /> Copy Body
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div>
                    <label className="font-semibold text-slate-600">Subject Line</label>
                    <Input
                      className="mt-1 font-medium"
                      value={fields.subject}
                      onChange={(e) => updateField({ subject: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-slate-600">Greeting</label>
                    <Input
                      className="mt-1"
                      value={fields.greeting}
                      onChange={(e) => updateField({ greeting: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-slate-600">Email Body</label>
                    <Textarea
                      rows={5}
                      className="mt-1 leading-relaxed"
                      value={fields.body}
                      onChange={(e) => updateField({ body: e.target.value })}
                    />
                  </div>
                  {workspace.draft.relocation_enabled && (
                    <div>
                      <label className="font-semibold text-slate-600">International Relocation Paragraph</label>
                      <Textarea
                        rows={2}
                        className="mt-1 leading-relaxed"
                        value={fields.relocation_paragraph}
                        onChange={(e) => updateField({ relocation_paragraph: e.target.value })}
                      />
                    </div>
                  )}
                  <div>
                    <label className="font-semibold text-slate-600">Call to Action & Closing</label>
                    <Textarea
                      rows={4}
                      className="mt-1"
                      value={fields.closing}
                      onChange={(e) => updateField({ closing: e.target.value })}
                    />
                  </div>
                </CardContent>
              </Card>

              {/* Conversational AI Email Editor */}
              <Card>
                <CardHeader className="py-3 flex flex-row items-center justify-between">
                  <CardTitle className="flex items-center gap-2 text-sm">
                    <Bot className="h-4 w-4 text-[#1e3a5f]" />
                    Conversational AI Email Editor
                  </CardTitle>
                  <div className="flex gap-1.5">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={chatBusy}
                      onClick={() => handleSendChat("Improve tone and make it more professional.")}
                    >
                      <RefreshCw className="h-3 w-3" /> Improve Tone
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={chatBusy}
                      onClick={() => handleSendChat("Expand email slightly with relevant verified experience.", "body")}
                    >
                      Expand
                    </Button>
                  </div>
                </CardHeader>
                <div className="max-h-56 overflow-y-auto bg-slate-50/70 p-3 space-y-2.5">
                  {workspace.messages.map((m) => (
                    <div key={m.id} className={`flex gap-2 ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                      {m.role !== "user" && (
                        <div className="h-6 w-6 rounded-full bg-[#1e3a5f] text-white flex items-center justify-center shrink-0">
                          <Bot className="h-3 w-3" />
                        </div>
                      )}
                      <div
                        className={`max-w-[85%] rounded-xl px-3 py-2 text-xs ${
                          m.role === "user"
                            ? "bg-[#1e3a5f] text-white"
                            : "border border-slate-200 bg-white text-slate-800"
                        }`}
                      >
                        {m.content}
                      </div>
                      {m.role === "user" && (
                        <div className="h-6 w-6 rounded-full bg-slate-200 text-slate-700 flex items-center justify-center shrink-0">
                          <User className="h-3 w-3" />
                        </div>
                      )}
                    </div>
                  ))}
                  <div ref={chatEndRef} />
                </div>
                <CardContent className="p-3 space-y-2 border-t border-slate-100">
                  <div className="flex flex-wrap gap-1.5">
                    {QUICK_EMAIL_PROMPTS.map((qp) => (
                      <button
                        key={qp.label}
                        type="button"
                        disabled={chatBusy}
                        onClick={() => handleSendChat(qp.text)}
                        className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:border-[#1e3a5f] hover:text-[#1e3a5f] cursor-pointer"
                      >
                        {qp.label}
                      </button>
                    ))}
                  </div>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      handleSendChat();
                    }}
                    className="flex gap-2"
                  >
                    <Input
                      placeholder="Ask AI to adjust this email (e.g., 'Make it shorter' or 'Focus on React')..."
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      disabled={chatBusy}
                    />
                    <Button type="submit" disabled={chatBusy || !chatInput.trim()}>
                      <Send className="h-4 w-4" />
                    </Button>
                  </form>
                </CardContent>
              </Card>

              {/* Approval & Send Bar */}
              <Card className="border-slate-300">
                <CardContent className="space-y-3 text-xs">
                  <label className="flex items-start gap-2.5 text-slate-800 cursor-pointer">
                    <input
                      type="checkbox"
                      className="mt-0.5 h-4 w-4 accent-[#1e3a5f]"
                      checked={approvedToSend}
                      onChange={(e) => setApprovedToSend(e.target.checked)}
                    />
                    <span>
                      <strong>Explicit Send Approval:</strong> I have reviewed the recipient email (
                      <span className="font-mono">{recipientEmail || "not set"}</span>), subject, body, and attachment (
                      <span className="font-mono">{workspace.attachments[0]?.filename || "none"}</span>) and approve sending.
                    </span>
                  </label>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <div className="flex flex-wrap gap-2">
                      <a href={workspace.mailto_url}>
                        <Button type="button" variant="outline" size="sm">
                          <ExternalLink className="h-3.5 w-3.5" /> Open Default Mail App
                        </Button>
                      </a>
                      {!workspace.smtp_configured && (
                        <Link href="/settings">
                          <Button type="button" variant="ghost" size="sm">
                            Configure SMTP in Settings
                          </Button>
                        </Link>
                      )}
                    </div>

                    {workspace.draft.status === "Sent" ? (
                      <Badge variant="success" className="py-1.5 px-3">
                        <CheckCircle2 className="h-4 w-4" /> Sent {formatDate(workspace.draft.sent_at)}
                      </Badge>
                    ) : (
                      <Button
                        type="button"
                        disabled={!approvedToSend || sending || !workspace.smtp_configured || !recipientEmail.trim()}
                        onClick={() => setConfirmSendOpen(true)}
                      >
                        <Send className="h-4 w-4" />
                        {sending ? "Sending..." : workspace.smtp_configured ? "Send Email via SMTP" : "SMTP Not Configured"}
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            </>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={confirmSendOpen}
        title="Confirm Sending Cold Email"
        description={`Send this email to ${recipientEmail} with subject "${fields.subject}"${
          workspace?.attachments[0] ? ` and attachment ${workspace.attachments[0].filename}` : ""
        }?`}
        confirmLabel="Confirm & Send Email"
        onConfirm={handleConfirmSend}
        onCancel={() => setConfirmSendOpen(false)}
      />
    </div>
  );
}

export default function ColdEmailComposePage() {
  return (
    <Suspense fallback={<Skeleton className="h-[540px] w-full" />}>
      <ComposeWorkspaceInner />
    </Suspense>
  );
}
