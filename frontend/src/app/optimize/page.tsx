"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  Bot,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  Edit3,
  Eye,
  FileCheck2,
  History,
  Plus,
  Redo2,
  RefreshCw,
  RotateCcw,
  Save,
  Send,
  Sparkles,
  Trash2,
  Undo2,
  User,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage, formatDate, scoreBg } from "@/lib/utils";
import {
  AIMessageItem,
  JobWorkspace,
  MasterResume,
  ResumeTemplateItem,
  StructuredResumeData,
  TemplateConfig,
} from "@/types/resume";
import { ResumePreview } from "@/components/resume/ResumePreview";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Select,
  Skeleton,
  Textarea,
  useToast,
} from "@/components/ui/primitives";

const QUICK_PROMPTS = [
  { label: "Improve summary", prompt: "Make my professional summary stronger and tailored to this job." },
  { label: "Improve experience", prompt: "Make my experience descriptions more professional with stronger action verbs." },
  { label: "Optimize keywords", prompt: "Optimize keywords across my summary, skills, and experience for ATS." },
  { label: "Improve technical skills", prompt: "Prioritize the most relevant technical skills for this role." },
  { label: "Improve projects", prompt: "Improve my project descriptions to highlight relevant technical contributions." },
  { label: "Make it more concise", prompt: "Reduce unnecessary content and keep the resume concise within two pages." },
  { label: "Improve ATS readability", prompt: "Make the language more ATS friendly and clear." },
];

const DEFAULT_CFG: TemplateConfig = {
  font: "Helvetica",
  font_size: 10,
  line_spacing: 1.25,
  margin_top: 0.6,
  margin_bottom: 0.6,
  margin_left: 0.65,
  margin_right: 0.65,
  accent_color: "#1e3a5f",
  section_order: ["summary", "skills", "experience", "projects", "education", "certifications"],
};

function OptimizeWorkspaceInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { toast } = useToast();
  const jobIdParam = searchParams.get("jobId");

  // Master resume & templates
  const [masterResumes, setMasterResumes] = useState<MasterResume[]>([]);
  const [templates, setTemplates] = useState<ResumeTemplateItem[]>([]);
  const [initLoading, setInitLoading] = useState(true);

  // JD Input state
  const [jdText, setJdText] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [jdError, setJdError] = useState<string | null>(null);
  const [submittingJD, setSubmittingJD] = useState(false);

  // Active Workspace state
  const [workspace, setWorkspace] = useState<JobWorkspace | null>(null);
  const [draftContent, setDraftContent] = useState<StructuredResumeData | null>(null);
  const [templateName, setTemplateName] = useState("modern_professional");
  const [templateConfig, setTemplateConfig] = useState<TemplateConfig>(DEFAULT_CFG);

  // Undo / Redo stacks for manual + live edits
  const [undoStack, setUndoStack] = useState<StructuredResumeData[]>([]);
  const [redoStack, setRedoStack] = useState<StructuredResumeData[]>([]);
  const [dirty, setDirty] = useState(false);
  const [savingStatus, setSavingStatus] = useState<"saved" | "saving" | "unsaved">("saved");

  // UI toggles
  const [rightMode, setRightMode] = useState<"preview" | "manual">("preview");
  const [showAnalysis, setShowAnalysis] = useState(true);
  const [showVersions, setShowVersions] = useState(false);

  // Chat state
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [regenSection, setRegenSection] = useState("summary");
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const autosaveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latestRevisionRef = useRef<number | undefined>(undefined);
  const chatBusyRef = useRef(false);

  useEffect(() => {
    latestRevisionRef.current = workspace?.job?.current_revision;
  }, [workspace?.job?.current_revision]);

  useEffect(() => {
    chatBusyRef.current = chatBusy;
  }, [chatBusy]);

  useEffect(() => {
    return () => {
      if (autosaveTimer.current) clearTimeout(autosaveTimer.current);
    };
  }, [jobIdParam]);

  const loadWorkspace = useCallback(
    async (id: number) => {
      try {
        const ws: JobWorkspace = await api.getJobWorkspace(id);
        setWorkspace(ws);
        if (ws.active_version) {
          setDraftContent(ws.active_version.structured_content);
          setTemplateName(ws.active_version.template_name || "modern_professional");
          setTemplateConfig(ws.active_version.template_config || DEFAULT_CFG);
        }
        setUndoStack([]);
        setRedoStack([]);
        setDirty(false);
        setSavingStatus("saved");
      } catch (e: unknown) {
        toast(errorMessage(e), "error");
      }
    },
    [toast]
  );

  useEffect(() => {
    const boot = async () => {
      setInitLoading(true);
      try {
        const [mrList, tmplList] = await Promise.all([api.listMasterResumes(), api.listTemplates()]);
        setMasterResumes(mrList);
        setTemplates(tmplList);
        if (jobIdParam) {
          await loadWorkspace(Number(jobIdParam));
        } else {
          setWorkspace(null);
          setDraftContent(null);
        }
      } catch (e: unknown) {
        toast(errorMessage(e), "error");
      } finally {
        setInitLoading(false);
      }
    };
    boot();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobIdParam]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [workspace?.messages?.length]);

  const activeMaster = masterResumes.find((m) => m.is_active) || masterResumes[0];

  const handleAnalyzeAndOptimize = async (e: React.FormEvent) => {
    e.preventDefault();
    setJdError(null);
    if (jdText.trim().length < 30) {
      setJdError("Please paste a complete job description (at least 30 characters).");
      return;
    }
    setSubmittingJD(true);
    try {
      const ws: JobWorkspace = await api.analyzeAndOptimizeJob({
        description_text: jdText.trim(),
        company_name: companyName.trim(),
        job_title: jobTitle.trim(),
        optimization_mode: "balanced",
        template_name: "modern_professional",
        master_resume_id: activeMaster?.id,
      });
      setWorkspace(ws);
      if (ws.active_version) {
        setDraftContent(ws.active_version.structured_content);
        setTemplateName(ws.active_version.template_name);
        setTemplateConfig(ws.active_version.template_config || DEFAULT_CFG);
      }
      setDirty(false);
      setSavingStatus("saved");
      toast("Job analyzed and V1 tailored resume generated!");
      router.push(`/optimize?jobId=${ws.job.id}`);
    } catch (err: unknown) {
      const msg = errorMessage(err);
      setJdError(msg);
      toast(msg, "error");
    } finally {
      setSubmittingJD(false);
    }
  };

  // Update draft content with undo stack & debounced autosave
  const updateDraft = (next: StructuredResumeData, nextTmplName?: string, nextCfg?: TemplateConfig) => {
    if (draftContent) {
      setUndoStack((prev) => [...prev.slice(-19), draftContent]);
      setRedoStack([]);
    }
    setDraftContent(next);
    if (nextTmplName) setTemplateName(nextTmplName);
    if (nextCfg) setTemplateConfig(nextCfg);
    setDirty(true);
    setSavingStatus("unsaved");

    if (autosaveTimer.current) clearTimeout(autosaveTimer.current);
    autosaveTimer.current = setTimeout(() => {
      if (!chatBusyRef.current) {
        persistManualEdits(next, nextTmplName ?? templateName, nextCfg ?? templateConfig, false);
      }
    }, 1800);
  };

  const persistManualEdits = async (
    content: StructuredResumeData,
    tName: string,
    tCfg: TemplateConfig,
    createSnapshot: boolean
  ) => {
    if (!workspace) return;
    if (autosaveTimer.current) {
      clearTimeout(autosaveTimer.current);
      autosaveTimer.current = null;
    }
    setSavingStatus("saving");
    try {
      const ws: JobWorkspace = await api.saveManualEdits(workspace.job.id, {
        structured_content: content,
        template_name: tName,
        template_config: tCfg,
        create_version: createSnapshot,
        expected_revision: latestRevisionRef.current,
      });
      latestRevisionRef.current = ws.job.current_revision;
      setWorkspace(ws);
      setDirty(false);
      setSavingStatus("saved");
      if (createSnapshot) toast("Saved new resume version snapshot");
      return ws;
    } catch (e: unknown) {
      setSavingStatus("unsaved");
      toast(errorMessage(e), "error");
      return null;
    }
  };

  const handleUndo = () => {
    if (undoStack.length === 0 || !draftContent) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    setRedoStack((r) => [...r, draftContent]);
    setDraftContent(prev);
    setDirty(true);
    setSavingStatus("unsaved");
    if (autosaveTimer.current) clearTimeout(autosaveTimer.current);
    autosaveTimer.current = setTimeout(() => {
      if (!chatBusyRef.current) persistManualEdits(prev, templateName, templateConfig, false);
    }, 1800);
  };

  const handleRedo = () => {
    if (redoStack.length === 0 || !draftContent) return;
    const next = redoStack[redoStack.length - 1];
    setRedoStack((r) => r.slice(0, -1));
    setUndoStack((u) => [...u, draftContent]);
    setDraftContent(next);
    setDirty(true);
    setSavingStatus("unsaved");
    if (autosaveTimer.current) clearTimeout(autosaveTimer.current);
    autosaveTimer.current = setTimeout(() => {
      if (!chatBusyRef.current) persistManualEdits(next, templateName, templateConfig, false);
    }, 1800);
  };

  const handleSendChat = async (instructionText?: string, confirmClaim = false) => {
    if (!workspace) return;
    const text = (instructionText ?? chatInput).trim();
    if (!text) return;
    if (!instructionText) setChatInput("");
    if (autosaveTimer.current) {
      clearTimeout(autosaveTimer.current);
      autosaveTimer.current = null;
    }
    setChatBusy(true);
    try {
      // Flush pending manual edits first so AI sees current resume state!
      if (dirty && draftContent) {
        await persistManualEdits(draftContent, templateName, templateConfig, false);
      }
      const ws: JobWorkspace = await api.sendChatInstruction(workspace.job.id, {
        instruction: text,
        auto_apply: true,
        confirm_claim: confirmClaim,
        expected_revision: latestRevisionRef.current,
      });
      latestRevisionRef.current = ws.job.current_revision;
      setWorkspace(ws);
      if (ws.active_version) {
        if (draftContent) setUndoStack((u) => [...u.slice(-19), draftContent]);
        setDraftContent(ws.active_version.structured_content);
      }
      setDirty(false);
      setSavingStatus("saved");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setChatBusy(false);
    }
  };

  const handleChatAction = async (msg: AIMessageItem, action: "accept" | "reject") => {
    if (!workspace) return;
    setChatBusy(true);
    try {
      const ws = await api.actOnChatMessage(workspace.job.id, msg.id, action);
      setWorkspace(ws);
      if (ws.active_version) {
        setDraftContent(ws.active_version.structured_content);
      }
      toast(action === "accept" ? "Change accepted" : "Reverted to previous version");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setChatBusy(false);
    }
  };

  const handleRestoreVersion = async (versionId: number) => {
    if (!workspace) return;
    try {
      const ws: JobWorkspace = await api.restoreWorkspaceVersion(workspace.job.id, versionId);
      setWorkspace(ws);
      if (ws.active_version) {
        setDraftContent(ws.active_version.structured_content);
      }
      setShowVersions(false);
      setDirty(false);
      setSavingStatus("saved");
      toast(`Restored ${ws.active_version?.version_label}`);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const moveSection = (idx: number, dir: -1 | 1) => {
    if (!draftContent) return;
    const order = [...templateConfig.section_order];
    const target = idx + dir;
    if (target < 0 || target >= order.length) return;
    [order[idx], order[target]] = [order[target], order[idx]];
    const nextCfg = { ...templateConfig, section_order: order };
    updateDraft(draftContent, templateName, nextCfg);
  };

  const removeSectionFromOrder = (sec: string) => {
    if (!draftContent) return;
    const nextCfg = {
      ...templateConfig,
      section_order: templateConfig.section_order.filter((s) => s !== sec),
    };
    updateDraft(draftContent, templateName, nextCfg);
  };

  const addSectionToOrder = (sec: string) => {
    if (!draftContent || templateConfig.section_order.includes(sec)) return;
    const nextCfg = {
      ...templateConfig,
      section_order: [...templateConfig.section_order, sec],
    };
    updateDraft(draftContent, templateName, nextCfg);
  };

  if (initLoading) {
    return <Skeleton className="h-[520px] w-full" />;
  }

  // =========================================================================
  // ENTRY VIEW: Clean JD Input ("Optimize Your Resume")
  // =========================================================================
  if (!workspace || !draftContent) {
    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="text-center space-y-1.5">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">Optimize Your Resume</h2>
          <p className="text-sm text-slate-600">
            Paste a job description and let AI tailor your resume for that opportunity.
          </p>
        </div>

        {!activeMaster ? (
          <Card className="border-amber-200 bg-amber-50/50">
            <CardContent className="flex flex-col items-center gap-3 py-8 text-center">
              <AlertCircle className="h-7 w-7 text-amber-600" />
              <div className="text-sm font-semibold text-amber-900">Upload Your Master Resume PDF First</div>
              <p className="max-w-md text-xs text-amber-800">
                Upload your master resume once, and then paste any number of job descriptions here without re-uploading.
              </p>
              <Link href="/master-resume">
                <Button>Upload Master Resume PDF</Button>
              </Link>
            </CardContent>
          </Card>
        ) : (
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div className="text-xs text-slate-600">
                Using Master Resume:{" "}
                <span className="font-semibold text-[#1e3a5f]">
                  {activeMaster.profile_name} ({activeMaster.original_filename || `v${activeMaster.version}`})
                </span>
              </div>
              <Link href="/master-resume" className="text-xs font-medium text-[#1e3a5f] hover:underline">
                Change Master PDF
              </Link>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleAnalyzeAndOptimize} className="space-y-4">
                <div>
                  <label className="text-xs font-semibold text-slate-700">Job Description *</label>
                  <Textarea
                    rows={12}
                    className="mt-1.5"
                    placeholder="Paste the full plain-text job description here..."
                    value={jdText}
                    onChange={(e) => {
                      setJdText(e.target.value);
                      if (jdError) setJdError(null);
                    }}
                  />
                  {jdError && <p className="mt-1.5 text-xs font-medium text-rose-600">{jdError}</p>}
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="text-xs font-medium text-slate-600">Company Name (Optional)</label>
                    <Input
                      className="mt-1"
                      placeholder="e.g. Google"
                      value={companyName}
                      onChange={(e) => setCompanyName(e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-slate-600">Job Title (Optional)</label>
                    <Input
                      className="mt-1"
                      placeholder="e.g. Frontend Developer"
                      value={jobTitle}
                      onChange={(e) => setJobTitle(e.target.value)}
                    />
                  </div>
                </div>

                <div className="flex justify-end pt-2">
                  <Button type="submit" size="lg" disabled={submittingJD}>
                    <Sparkles className="h-4 w-4" />
                    {submittingJD ? "Analyzing & Generating V1..." : "Analyze & Optimize Resume"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        )}
      </div>
    );
  }

  // =========================================================================
  // WORKSPACE VIEW: Job Analysis + Split-Pane Conversational & Manual Editor
  // =========================================================================
  const match = workspace.job.match_report;
  const activeVer = workspace.active_version;

  return (
    <div className="space-y-4">
      {/* Workspace Header Bar */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-bold text-slate-900">
              {workspace.job.job_title}
              {workspace.job.company_name && workspace.job.company_name !== "Target Company"
                ? ` — ${workspace.job.company_name}`
                : ""}
            </h2>
            <Badge variant="navy">V{activeVer?.version_number || 1}</Badge>
            <Badge variant={savingStatus === "saved" ? "success" : savingStatus === "saving" ? "info" : "warning"}>
              {savingStatus === "saved" ? "Saved" : savingStatus === "saving" ? "Saving..." : "Unsaved Changes"}
            </Badge>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Master Resume: {workspace.master_resume?.original_filename || workspace.master_resume?.profile_name} (Locked) •{" "}
            <button
              onClick={() => router.push("/optimize")}
              className="text-[#1e3a5f] font-medium hover:underline"
            >
              + New Job Description
            </button>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${scoreBg(workspace.job.match_percentage)}`}>
            Match: {workspace.job.match_percentage ?? 0}%
          </span>
          <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${scoreBg(activeVer?.ats_score)}`}>
            ATS: {activeVer?.ats_score ?? 0}/100
          </span>

          <Button size="sm" variant="outline" onClick={() => setShowAnalysis((v) => !v)}>
            {showAnalysis ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            Job Analysis
          </Button>

          <Button
            size="sm"
            onClick={async () => {
              if (dirty && draftContent) {
                await persistManualEdits(draftContent, templateName, templateConfig, false);
              }
              router.push(`/review/${workspace.job.id}`);
            }}
          >
            <FileCheck2 className="h-3.5 w-3.5" />
            Final ATS & Download
          </Button>
        </div>
      </div>

      {/* Collapsible Job Analysis Panel */}
      {showAnalysis && match && (
        <Card>
          <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-3 lg:grid-cols-6 text-xs">
            <div>
              <div className="font-bold text-emerald-800 mb-1">Matched Skills</div>
              <div className="flex flex-wrap gap-1">
                {(match.matched_skills || []).length === 0 ? (
                  <span className="text-slate-400">None</span>
                ) : (
                  (match.matched_skills || []).map((s, i) => (
                    <Badge key={i} variant="success">
                      {s}
                    </Badge>
                  ))
                )}
              </div>
            </div>
            <div>
              <div className="font-bold text-amber-800 mb-1">Partially Matched</div>
              <div className="flex flex-wrap gap-1">
                {(match.partially_matched_skills || []).length === 0 ? (
                  <span className="text-slate-400">None</span>
                ) : (
                  (match.partially_matched_skills || []).map((s, i) => (
                    <Badge key={i} variant="warning">
                      {s}
                    </Badge>
                  ))
                )}
              </div>
            </div>
            <div>
              <div className="font-bold text-rose-800 mb-1">Missing Skills (Not Added)</div>
              <div className="flex flex-wrap gap-1">
                {(match.missing_skills || match.missing_requirements || []).length === 0 ? (
                  <span className="text-slate-400">None</span>
                ) : (
                  (match.missing_skills || match.missing_requirements).map((s, i) => (
                    <Badge key={i} variant="danger">
                      {s}
                    </Badge>
                  ))
                )}
              </div>
            </div>
            <div>
              <div className="font-bold text-sky-800 mb-1">Transferable Skills</div>
              <div className="flex flex-wrap gap-1">
                {(match.transferable_skills || []).slice(0, 6).map((s, i) => (
                  <Badge key={i} variant="info">
                    {s}
                  </Badge>
                ))}
              </div>
            </div>
            <div>
              <div className="font-bold text-slate-800 mb-1">Relevant Projects</div>
              <div className="text-slate-600">
                {(match.relevant_projects || []).length > 0 ? match.relevant_projects!.join(", ") : "None flagged"}
              </div>
            </div>
            <div>
              <div className="font-bold text-slate-800 mb-1">Experience Gaps</div>
              <div className="text-slate-600">
                {(match.experience_gaps || []).length > 0 ? match.experience_gaps![0] : "Aligned"}
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Split Pane: LEFT = Conversational AI Editor | RIGHT = Live Preview & Manual Editor */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12 items-start">
        {/* LEFT PANEL: Conversational AI Assistant */}
        <Card className="lg:col-span-5 flex flex-col lg:sticky lg:top-20 max-h-[820px]">
          <CardHeader className="flex flex-row items-center justify-between py-3">
            <CardTitle className="flex items-center gap-2 text-sm">
              <Bot className="h-4 w-4 text-[#1e3a5f]" />
              Conversational AI Resume Editor
            </CardTitle>
            <div className="flex items-center gap-1.5">
              <Select
                className="h-7 py-0 px-2 text-xs w-32"
                value={regenSection}
                onChange={(e) => setRegenSection(e.target.value)}
              >
                <option value="summary">Summary</option>
                <option value="experience">Experience</option>
                <option value="technical_skills">Skills</option>
                <option value="projects">Projects</option>
              </Select>
              <Button
                size="sm"
                variant="outline"
                disabled={chatBusy}
                onClick={() =>
                  handleSendChat(`Regenerate and improve my ${regenSection.replace("_", " ")} section for this job.`)
                }
              >
                <RefreshCw className="h-3 w-3" /> Regenerate
              </Button>
            </div>
          </CardHeader>

          {/* Chat History */}
          <div className="flex-1 overflow-y-auto p-4 space-y-3 min-h-[280px] max-h-[430px] bg-slate-50/60">
            {workspace.messages.map((m) => (
              <div
                key={m.id}
                className={`flex gap-2.5 ${m.role === "user" ? "justify-end" : "justify-start"}`}
              >
                {m.role !== "user" && (
                  <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#1e3a5f] text-white">
                    <Bot className="h-3.5 w-3.5" />
                  </div>
                )}
                <div
                  className={`max-w-[88%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed ${
                    m.role === "user"
                      ? "bg-[#1e3a5f] text-white"
                      : "border border-slate-200 bg-white text-slate-800 shadow-2xs"
                  }`}
                >
                  <p className="whitespace-pre-wrap">{m.content}</p>

                  {m.target_sections?.length > 0 && m.role === "assistant" && (
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {m.target_sections.map((sec, idx) => (
                        <Badge key={idx} variant="navy" className="text-[10px]">
                          {sec.replace("_", " ")}
                        </Badge>
                      ))}
                    </div>
                  )}

                  {/* Unverified claim confirmation action */}
                  {m.needs_confirmation && m.status === "needs_confirmation" && (
                    <div className="mt-2.5 flex flex-wrap gap-2 border-t border-slate-100 pt-2">
                      <Button
                        size="sm"
                        onClick={() => {
                          const lastUserMsg = [...workspace.messages]
                            .reverse()
                            .find((um) => um.role === "user");
                          if (lastUserMsg) handleSendChat(lastUserMsg.content, true);
                        }}
                        disabled={chatBusy}
                      >
                        <Check className="h-3 w-3" /> Confirm & Apply
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => handleChatAction(m, "reject")} disabled={chatBusy}>
                        Keep Verified Only
                      </Button>
                    </div>
                  )}

                  {/* Accept / Reject / Undo on applied AI edit */}
                  {m.role === "assistant" && m.applied_version_id && m.status === "applied" && m.proposed_changes?.length > 0 && (
                    <div className="mt-2 flex items-center gap-2 border-t border-slate-100 pt-1.5 text-[11px] text-slate-500">
                      <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                        <CheckCircle2 className="h-3 w-3" /> Applied
                      </span>
                      <button
                        onClick={() => handleChatAction(m, "reject")}
                        className="text-rose-600 hover:underline ml-auto"
                        disabled={chatBusy}
                      >
                        Reject / Revert
                      </button>
                    </div>
                  )}
                </div>
                {m.role === "user" && (
                  <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-700">
                    <User className="h-3.5 w-3.5" />
                  </div>
                )}
              </div>
            ))}
            <div ref={chatEndRef} />
          </div>

          {/* Quick Actions & Chat Input */}
          <div className="border-t border-slate-200 bg-white p-3 space-y-2.5">
            <div className="flex flex-wrap gap-1.5">
              {QUICK_PROMPTS.map((qp) => (
                <button
                  key={qp.label}
                  type="button"
                  disabled={chatBusy}
                  onClick={() => handleSendChat(qp.prompt)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:border-[#1e3a5f] hover:bg-[#1e3a5f]/5 hover:text-[#1e3a5f] transition-colors cursor-pointer"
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
                placeholder="Ask AI to refine any section (e.g., 'Focus more on React and Next.js')..."
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                disabled={chatBusy}
              />
              <Button type="submit" disabled={chatBusy || !chatInput.trim()}>
                <Send className="h-4 w-4" />
              </Button>
            </form>
          </div>
        </Card>

        {/* RIGHT PANEL: Live Preview & Manual Resume Editor */}
        <div className="lg:col-span-7 space-y-3">
          {/* Toolbar */}
          <Card>
            <CardContent className="flex flex-wrap items-center justify-between gap-2 py-2.5 px-4">
              <div className="flex items-center gap-1.5">
                <button
                  onClick={() => setRightMode("preview")}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                    rightMode === "preview" ? "bg-[#1e3a5f] text-white" : "text-slate-600 hover:bg-slate-100"
                  }`}
                >
                  <Eye className="h-3.5 w-3.5" /> Live Preview
                </button>
                <button
                  onClick={() => setRightMode("manual")}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                    rightMode === "manual" ? "bg-[#1e3a5f] text-white" : "text-slate-600 hover:bg-slate-100"
                  }`}
                >
                  <Edit3 className="h-3.5 w-3.5" /> Manual Editor
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <Button size="sm" variant="outline" onClick={handleUndo} disabled={undoStack.length === 0} title="Undo">
                  <Undo2 className="h-3.5 w-3.5" />
                </Button>
                <Button size="sm" variant="outline" onClick={handleRedo} disabled={redoStack.length === 0} title="Redo">
                  <Redo2 className="h-3.5 w-3.5" />
                </Button>

                <div className="relative">
                  <Button size="sm" variant="outline" onClick={() => setShowVersions((v) => !v)}>
                    <History className="h-3.5 w-3.5" />
                    Versions ({workspace.versions.length})
                  </Button>
                  {showVersions && (
                    <div className="absolute right-0 mt-1.5 w-72 rounded-xl border border-slate-200 bg-white p-2 shadow-xl z-40 space-y-1 max-h-72 overflow-y-auto">
                      {workspace.versions.map((v) => (
                        <div
                          key={v.id}
                          className={`flex items-center justify-between gap-2 rounded-lg p-2 text-xs ${
                            v.id === activeVer?.id ? "bg-[#1e3a5f]/10 font-semibold" : "hover:bg-slate-50"
                          }`}
                        >
                          <div className="min-w-0">
                            <div className="truncate text-slate-900">{v.version_label || `V${v.version_number}`}</div>
                            <div className="text-[10px] text-slate-500">
                              ATS {v.ats_score ?? "—"} • {formatDate(v.created_at)}
                            </div>
                          </div>
                          {v.id !== activeVer?.id ? (
                            <Button size="sm" variant="ghost" onClick={() => handleRestoreVersion(v.id)}>
                              <RotateCcw className="h-3 w-3" /> Restore
                            </Button>
                          ) : (
                            <Badge variant="navy">Active</Badge>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <Button
                  size="sm"
                  onClick={() => persistManualEdits(draftContent, templateName, templateConfig, true)}
                  disabled={savingStatus === "saving"}
                >
                  <Save className="h-3.5 w-3.5" />
                  Save Version
                </Button>

                {activeVer && (
                  <a href={api.getDownloadUrl(activeVer.id, "pdf")} target="_blank" rel="noreferrer">
                    <Button size="sm" variant="secondary">
                      <Download className="h-3.5 w-3.5" /> PDF
                    </Button>
                  </a>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Preview Mode (with quick click-to-edit prompt) */}
          {rightMode === "preview" && (
            <div className="rounded-xl border border-slate-200 bg-slate-100 p-4 sm:p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="text-slate-500">
                  Tip: Click <strong>Manual Editor</strong> anytime to directly edit any text, bullet, section, or spacing.
                </span>
                <div className="flex items-center gap-2">
                  <Select
                    className="h-8 py-1 text-xs w-44 bg-white"
                    value={templateName}
                    onChange={(e) => updateDraft(draftContent, e.target.value, templateConfig)}
                  >
                    {templates.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.label}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>
              <div
                onClick={() => {}}
                className="cursor-text"
                title="Switch to Manual Editor to edit fields inline"
              >
                <ResumePreview data={draftContent} templateName={templateName} config={templateConfig} />
              </div>
            </div>
          )}

          {/* Manual Resume Editor Mode */}
          {rightMode === "manual" && (
            <Card>
              <CardContent className="space-y-6 text-xs">
                {/* Typography & Section Order Controls */}
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-3">
                  <div className="font-bold text-slate-800">Template, Typography & Section Ordering</div>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    <Select
                      value={templateName}
                      onChange={(e) => updateDraft(draftContent, e.target.value, templateConfig)}
                    >
                      {templates.map((t) => (
                        <option key={t.id} value={t.id}>
                          {t.label}
                        </option>
                      ))}
                    </Select>
                    <Select
                      value={templateConfig.font}
                      onChange={(e) =>
                        updateDraft(draftContent, templateName, { ...templateConfig, font: e.target.value })
                      }
                    >
                      <option value="Helvetica">Sans-Serif</option>
                      <option value="Times-Roman">Serif</option>
                    </Select>
                    <Select
                      value={templateConfig.font_size}
                      onChange={(e) =>
                        updateDraft(draftContent, templateName, {
                          ...templateConfig,
                          font_size: Number(e.target.value),
                        })
                      }
                    >
                      {[9, 10, 11, 12].map((sz) => (
                        <option key={sz} value={sz}>
                          {sz} pt
                        </option>
                      ))}
                    </Select>
                    <Select
                      value={templateConfig.line_spacing}
                      onChange={(e) =>
                        updateDraft(draftContent, templateName, {
                          ...templateConfig,
                          line_spacing: Number(e.target.value),
                        })
                      }
                    >
                      {[1.1, 1.25, 1.4].map((sp) => (
                        <option key={sp} value={sp}>
                          {sp}x spacing
                        </option>
                      ))}
                    </Select>
                  </div>

                  {/* Section Reorder / Add / Delete */}
                  <div className="flex flex-wrap gap-1.5">
                    {templateConfig.section_order.map((sec, idx) => (
                      <div
                        key={sec}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1"
                      >
                        <span className="capitalize font-medium">{sec}</span>
                        <button type="button" onClick={() => moveSection(idx, -1)} className="text-slate-500 hover:text-slate-900">
                          <ArrowUp className="h-3 w-3" />
                        </button>
                        <button type="button" onClick={() => moveSection(idx, 1)} className="text-slate-500 hover:text-slate-900">
                          <ArrowDown className="h-3 w-3" />
                        </button>
                        <button type="button" onClick={() => removeSectionFromOrder(sec)} className="text-rose-500 hover:text-rose-700">
                          <X className="h-3 w-3" />
                        </button>
                      </div>
                    ))}
                    {["summary", "skills", "experience", "projects", "education", "certifications"]
                      .filter((s) => !templateConfig.section_order.includes(s))
                      .map((missingSec) => (
                        <button
                          key={missingSec}
                          type="button"
                          onClick={() => addSectionToOrder(missingSec)}
                          className="inline-flex items-center gap-1 rounded-lg border border-dashed border-slate-300 px-2.5 py-1 text-slate-600 hover:border-[#1e3a5f] hover:text-[#1e3a5f]"
                        >
                          <Plus className="h-3 w-3" /> {missingSec}
                        </button>
                      ))}
                  </div>
                </div>

                {/* Contact Info */}
                <div className="space-y-2">
                  <div className="font-bold text-slate-900">Contact Information</div>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                    <Input
                      placeholder="Full Name"
                      value={draftContent.personal_info.full_name}
                      onChange={(e) =>
                        updateDraft({
                          ...draftContent,
                          personal_info: { ...draftContent.personal_info, full_name: e.target.value },
                        })
                      }
                    />
                    <Input
                      placeholder="Email"
                      value={draftContent.personal_info.email}
                      onChange={(e) =>
                        updateDraft({
                          ...draftContent,
                          personal_info: { ...draftContent.personal_info, email: e.target.value },
                        })
                      }
                    />
                    <Input
                      placeholder="Phone"
                      value={draftContent.personal_info.phone}
                      onChange={(e) =>
                        updateDraft({
                          ...draftContent,
                          personal_info: { ...draftContent.personal_info, phone: e.target.value },
                        })
                      }
                    />
                  </div>
                </div>

                {/* Headline & Summary */}
                <div className="space-y-2">
                  <div className="font-bold text-slate-900">Headline & Professional Summary</div>
                  <Input
                    placeholder="Professional Headline"
                    value={draftContent.profile.headline}
                    onChange={(e) =>
                      updateDraft({
                        ...draftContent,
                        profile: { ...draftContent.profile, headline: e.target.value },
                      })
                    }
                  />
                  <Textarea
                    rows={3}
                    value={draftContent.profile.summary}
                    onChange={(e) =>
                      updateDraft({
                        ...draftContent,
                        profile: { ...draftContent.profile, summary: e.target.value },
                      })
                    }
                  />
                </div>

                {/* Technical Skills */}
                <div className="space-y-2">
                  <div className="font-bold text-slate-900">Technical Skills (comma-separated)</div>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {(
                      [
                        ["programming_languages", "Languages"],
                        ["frameworks", "Frameworks"],
                        ["databases", "Databases"],
                        ["cloud_technologies", "Cloud & DevOps"],
                        ["tools", "Tools"],
                        ["libraries", "Libraries"],
                      ] as const
                    ).map(([key, lbl]) => (
                      <div key={key}>
                        <label className="text-[11px] text-slate-500">{lbl}</label>
                        <Input
                          className="mt-0.5"
                          value={(draftContent.technical_skills[key] || []).join(", ")}
                          onChange={(e) =>
                            updateDraft({
                              ...draftContent,
                              technical_skills: {
                                ...draftContent.technical_skills,
                                [key]: e.target.value
                                  .split(",")
                                  .map((s) => s.trim())
                                  .filter(Boolean),
                              },
                            })
                          }
                        />
                      </div>
                    ))}
                  </div>
                </div>

                {/* Work Experience */}
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-900">Work Experience</span>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        updateDraft({
                          ...draftContent,
                          work_experience: [
                            ...draftContent.work_experience,
                            {
                              id: `exp_${Date.now()}`,
                              company: "",
                              job_title: "",
                              location: "",
                              start_date: "",
                              end_date: "",
                              is_current: false,
                              responsibilities: [],
                              achievements: [],
                              technologies: [],
                            },
                          ],
                        })
                      }
                    >
                      <Plus className="h-3.5 w-3.5" /> Add Experience
                    </Button>
                  </div>
                  {draftContent.work_experience.map((exp, idx) => (
                    <div key={exp.id || idx} className="rounded-lg border border-slate-200 p-3 space-y-2 bg-slate-50/40">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-700">Role #{idx + 1}</span>
                        <button
                          type="button"
                          onClick={() =>
                            updateDraft({
                              ...draftContent,
                              work_experience: draftContent.work_experience.filter((_, i) => i !== idx),
                            })
                          }
                          className="text-rose-600 hover:underline inline-flex items-center gap-1"
                        >
                          <Trash2 className="h-3 w-3" /> Remove
                        </button>
                      </div>
                      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                        <Input
                          placeholder="Job Title"
                          value={exp.job_title}
                          onChange={(e) => {
                            const next = [...draftContent.work_experience];
                            next[idx] = { ...exp, job_title: e.target.value };
                            updateDraft({ ...draftContent, work_experience: next });
                          }}
                        />
                        <Input
                          placeholder="Company"
                          value={exp.company}
                          onChange={(e) => {
                            const next = [...draftContent.work_experience];
                            next[idx] = { ...exp, company: e.target.value };
                            updateDraft({ ...draftContent, work_experience: next });
                          }}
                        />
                        <Input
                          placeholder="Start"
                          value={exp.start_date}
                          onChange={(e) => {
                            const next = [...draftContent.work_experience];
                            next[idx] = { ...exp, start_date: e.target.value };
                            updateDraft({ ...draftContent, work_experience: next });
                          }}
                        />
                        <Input
                          placeholder="End"
                          value={exp.end_date}
                          onChange={(e) => {
                            const next = [...draftContent.work_experience];
                            next[idx] = { ...exp, end_date: e.target.value };
                            updateDraft({ ...draftContent, work_experience: next });
                          }}
                        />
                      </div>
                      <Textarea
                        rows={4}
                        placeholder="Achievements & responsibilities (one bullet per line)"
                        value={[...(exp.achievements || []), ...(exp.responsibilities || [])].join("\n")}
                        onChange={(e) => {
                          const lines = e.target.value.split("\n").filter((l) => l.trim() !== "");
                          const next = [...draftContent.work_experience];
                          next[idx] = { ...exp, achievements: lines, responsibilities: [] };
                          updateDraft({ ...draftContent, work_experience: next });
                        }}
                      />
                    </div>
                  ))}
                </div>

                {/* Projects */}
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-900">Projects</span>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        updateDraft({
                          ...draftContent,
                          projects: [
                            ...draftContent.projects,
                            { id: `proj_${Date.now()}`, name: "", description: "", contributions: [], technologies: [], url: "" },
                          ],
                        })
                      }
                    >
                      <Plus className="h-3.5 w-3.5" /> Add Project
                    </Button>
                  </div>
                  {draftContent.projects.map((proj, idx) => (
                    <div key={proj.id || idx} className="rounded-lg border border-slate-200 p-3 space-y-2 bg-slate-50/40">
                      <div className="flex items-center justify-between gap-2">
                        <Input
                          placeholder="Project Name"
                          value={proj.name}
                          onChange={(e) => {
                            const next = [...draftContent.projects];
                            next[idx] = { ...proj, name: e.target.value };
                            updateDraft({ ...draftContent, projects: next });
                          }}
                        />
                        <button
                          type="button"
                          onClick={() =>
                            updateDraft({
                              ...draftContent,
                              projects: draftContent.projects.filter((_, i) => i !== idx),
                            })
                          }
                          className="text-rose-600 hover:underline shrink-0"
                        >
                          Remove
                        </button>
                      </div>
                      <Textarea
                        rows={2}
                        placeholder="Project description"
                        value={proj.description}
                        onChange={(e) => {
                          const next = [...draftContent.projects];
                          next[idx] = { ...proj, description: e.target.value };
                          updateDraft({ ...draftContent, projects: next });
                        }}
                      />
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}

export default function OptimizePage() {
  return (
    <Suspense fallback={<Skeleton className="h-[520px] w-full" />}>
      <OptimizeWorkspaceInner />
    </Suspense>
  );
}
