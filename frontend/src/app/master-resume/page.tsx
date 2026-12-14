"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  Eye,
  FileText,
  Lock,
  Plus,
  Save,
  Trash2,
  Upload,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { errorMessage } from "@/lib/utils";
import { MasterResume, StructuredResumeData } from "@/types/resume";
import { ResumePreview } from "@/components/resume/ResumePreview";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ConfirmDialog,
  Input,
  Skeleton,
  Textarea,
  useToast,
} from "@/components/ui/primitives";

const EMPTY_RESUME: StructuredResumeData = {
  personal_info: { full_name: "", email: "", phone: "", location: "", linkedin: "", portfolio: "", github: "" },
  profile: { headline: "", summary: "", years_of_experience: null },
  work_experience: [],
  education: [],
  technical_skills: {
    programming_languages: [],
    frameworks: [],
    libraries: [],
    tools: [],
    databases: [],
    cloud_technologies: [],
    other: [],
  },
  projects: [],
  certifications: [],
  awards: [],
  languages: [],
  relevant_achievements: [],
};

export default function MasterResumePage() {
  const { toast } = useToast();
  const [profiles, setProfiles] = useState<MasterResume[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [formData, setFormData] = useState<StructuredResumeData>(EMPTY_RESUME);
  const [profileName, setProfileName] = useState("");
  const [rawText, setRawText] = useState("");
  const [activeTab, setActiveTab] = useState<"editor" | "raw" | "sources" | "preview">("editor");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<{ message: string; code?: string } | null>(null);
  const [showTextFallback, setShowTextFallback] = useState(false);
  const [fallbackText, setFallbackText] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<number | null>(null);

  const loadProfiles = async (focusId?: number) => {
    setLoading(true);
    try {
      const list = await api.listMasterResumes();
      setProfiles(list);
      const target =
        (focusId && list.find((p) => p.id === focusId)) ||
        list.find((p) => p.is_active) ||
        list[0];
      if (target) {
        setSelectedId(target.id);
        setFormData(target.structured_data || EMPTY_RESUME);
        setProfileName(target.profile_name);
        setRawText(target.raw_text || "");
      }
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    api
      .listMasterResumes()
      .then((list) => {
        if (cancelled) return;
        setProfiles(list);
        const target = list.find((p) => p.is_active) || list[0];
        if (target) {
          setSelectedId(target.id);
          setFormData(target.structured_data || EMPTY_RESUME);
          setProfileName(target.profile_name);
          setRawText(target.raw_text || "");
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
  }, []);

  const handleSelectProfile = (p: MasterResume) => {
    setSelectedId(p.id);
    setFormData(p.structured_data || EMPTY_RESUME);
    setProfileName(p.profile_name);
    setRawText(p.raw_text || "");
  };

  const handleFileUpload = async (file: File, replaceCurrent: boolean) => {
    setUploading(true);
    setUploadError(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("profile_name", replaceCurrent ? profileName : file.name.replace(/\.[^.]+$/, ""));
      if (replaceCurrent && selectedId) {
        fd.append("replace_id", String(selectedId));
      }
      const res = await api.uploadMasterResume(fd);
      toast(`Master PDF parsed and saved (${res.extraction_engine || "local"})`);
      setShowTextFallback(false);
      await loadProfiles(res.id);
    } catch (e: unknown) {
      const msg = errorMessage(e);
      const code = e instanceof ApiError ? e.code : undefined;
      setUploadError({ message: msg, code });
      if (code && ["corrupted_pdf", "password_protected", "empty_text"].includes(code)) {
        setShowTextFallback(true);
      }
      toast(msg, "error");
    } finally {
      setUploading(false);
    }
  };

  const handleTextFallbackSubmit = async () => {
    if (fallbackText.trim().length < 30) {
      toast("Please paste at least 30 characters of resume text.", "error");
      return;
    }
    setUploading(true);
    try {
      const res = await api.createMasterResumeFromText({
        profile_name: profileName || "Primary Master Resume",
        raw_text: fallbackText,
        replace_id: selectedId ?? undefined,
      });
      setUploadError(null);
      setShowTextFallback(false);
      setFallbackText("");
      toast("Master Resume created from text");
      await loadProfiles(res.id);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setUploading(false);
    }
  };

  const handleSave = async () => {
    if (!selectedId) return;
    setSaving(true);
    try {
      await api.updateMasterResume(selectedId, {
        profile_name: profileName,
        structured_data: formData,
      });
      toast("Master Resume saved as Source of Truth");
      await loadProfiles(selectedId);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setSaving(false);
    }
  };

  const handleActivate = async (id: number) => {
    try {
      await api.activateMasterResume(id);
      toast("Active Master Resume updated");
      await loadProfiles(id);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteMasterResume(deleteTarget);
      toast("Master Resume profile deleted");
      setDeleteTarget(null);
      await loadProfiles();
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const activeProfile = profiles.find((p) => p.id === selectedId);

  if (loading) {
    return <Skeleton className="h-96 w-full" />;
  }

  return (
    <div className="space-y-6">
      {/* Source of truth notice + Upload bar */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Master Resume PDF</CardTitle>
              <p className="text-xs text-slate-500 mt-0.5">
                Upload one original PDF resume. Stored intact locally and never overwritten by job optimizations.
              </p>
            </div>
            <Badge variant="navy">
              <Lock className="h-3 w-3" /> Source of Truth
            </Badge>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-[#1e3a5f] px-4 py-2 text-sm font-medium text-white hover:bg-[#172e4d]">
                <Upload className="h-4 w-4" />
                {uploading ? "Extracting PDF..." : activeProfile ? "Upload New Master PDF" : "Upload Master Resume PDF"}
                <input
                  type="file"
                  accept=".pdf,application/pdf"
                  className="hidden"
                  disabled={uploading}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleFileUpload(f, false);
                    e.target.value = "";
                  }}
                />
              </label>

              {selectedId && (
                <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
                  <FileText className="h-4 w-4" />
                  Replace Master PDF
                  <input
                    type="file"
                    accept=".pdf,application/pdf"
                    className="hidden"
                    disabled={uploading}
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) handleFileUpload(f, true);
                      e.target.value = "";
                    }}
                  />
                </label>
              )}

              <Button variant="ghost" size="sm" onClick={() => setShowTextFallback((v) => !v)}>
                {showTextFallback ? "Hide Text Alternative" : "Paste Resume Text Instead"}
              </Button>
            </div>

            {activeProfile && (
              <div className="flex flex-wrap gap-4 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs text-slate-600">
                <span>
                  <strong className="text-slate-800">File:</strong> {activeProfile.original_filename || "Manual"}
                </span>
                <span>
                  <strong className="text-slate-800">Uploaded:</strong>{" "}
                  {activeProfile.created_at ? new Date(activeProfile.created_at).toLocaleString() : "—"}
                </span>
                <span>
                  <strong className="text-slate-800">Version:</strong> v{activeProfile.version}
                </span>
              </div>
            )}

            {uploadError && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                <div className="font-semibold">PDF Upload Error</div>
                <p className="mt-0.5">{uploadError.message}</p>
              </div>
            )}

            {showTextFallback && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-2">
                <div className="text-xs font-semibold text-slate-800">
                  Alternative: Paste Plain-Text Resume Content
                </div>
                <Textarea
                  rows={6}
                  placeholder="Paste your resume text here if your PDF is scanned, password-protected, or unreadable..."
                  value={fallbackText}
                  onChange={(e) => setFallbackText(e.target.value)}
                />
                <div className="flex justify-end">
                  <Button size="sm" onClick={handleTextFallbackSubmit} disabled={uploading}>
                    Extract & Save Master Resume
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Resume Profiles ({profiles.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 max-h-44 overflow-y-auto">
            {profiles.map((p) => (
              <div
                key={p.id}
                onClick={() => handleSelectProfile(p)}
                className={`flex items-center justify-between rounded-lg border p-2.5 cursor-pointer text-xs ${
                  p.id === selectedId
                    ? "border-[#1e3a5f] bg-[#1e3a5f]/5"
                    : "border-slate-200 hover:bg-slate-50"
                }`}
              >
                <div className="min-w-0">
                  <div className="font-semibold text-slate-900 truncate">{p.profile_name}</div>
                  <div className="text-slate-500">v{p.version} • {p.original_filename || "Manual"}</div>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  {p.is_active ? (
                    <Badge variant="success">
                      <CheckCircle2 className="h-3 w-3" /> Active
                    </Badge>
                  ) : (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleActivate(p.id);
                      }}
                    >
                      Set Active
                    </Button>
                  )}
                  {profiles.length > 1 && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setDeleteTarget(p.id);
                      }}
                      className="p-1 text-slate-400 hover:text-rose-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Tabs & Save */}
      {activeProfile && (
        <Card>
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2">
              <button
                onClick={() => setActiveTab("editor")}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                  activeTab === "editor" ? "bg-[#1e3a5f] text-white" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                Structured Editor
              </button>
              <button
                onClick={() => setActiveTab("raw")}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                  activeTab === "raw" ? "bg-[#1e3a5f] text-white" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                Extracted Document Text
              </button>
              <button
                onClick={() => setActiveTab("sources")}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                  activeTab === "sources" ? "bg-[#1e3a5f] text-white" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                Source References
              </button>
              <button
                onClick={() => setActiveTab("preview")}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
                  activeTab === "preview" ? "bg-[#1e3a5f] text-white" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Eye className="h-3.5 w-3.5" /> Live Resume Preview
              </button>
            </div>
            <Button onClick={handleSave} disabled={saving}>
              <Save className="h-4 w-4" />
              {saving ? "Saving..." : "Save Master Resume"}
            </Button>
          </CardHeader>

          <CardContent>
            {activeTab === "raw" && (
              <div className="space-y-2">
                <p className="text-xs text-slate-500">
                  Original extracted text from {activeProfile.original_filename || "manual entry"}:
                </p>
                <pre className="max-h-[550px] overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs leading-relaxed text-slate-800 whitespace-pre-wrap">
                  {rawText || "No raw document text available."}
                </pre>
              </div>
            )}

            {activeTab === "sources" && (
              <div className="space-y-2">
                <p className="text-xs text-slate-500">
                  Every extracted fact is linked back to its source in your Master Resume so AI edits can verify factual accuracy:
                </p>
                <pre className="max-h-[550px] overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs leading-relaxed text-slate-800 whitespace-pre-wrap">
                  {JSON.stringify(activeProfile.source_references || {}, null, 2)}
                </pre>
              </div>
            )}

            {activeTab === "preview" && (
              <div className="bg-slate-100 p-4 rounded-lg">
                <ResumePreview data={formData} templateName="modern_professional" />
              </div>
            )}

            {activeTab === "editor" && (
              <div className="space-y-8">
                {/* Profile Name */}
                <div>
                  <label className="text-xs font-semibold uppercase text-slate-500">Profile Title</label>
                  <Input
                    className="mt-1 max-w-md"
                    value={profileName}
                    onChange={(e) => setProfileName(e.target.value)}
                  />
                </div>

                {/* Personal Information */}
                <section className="space-y-3">
                  <h4 className="text-sm font-bold text-slate-900 border-b border-slate-100 pb-2">
                    Personal Information
                  </h4>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {(
                      [
                        ["full_name", "Full Name"],
                        ["email", "Email"],
                        ["phone", "Phone"],
                        ["location", "Location"],
                        ["linkedin", "LinkedIn URL"],
                        ["github", "GitHub URL"],
                        ["portfolio", "Portfolio URL"],
                      ] as const
                    ).map(([field, label]) => (
                      <div key={field}>
                        <label className="text-xs font-medium text-slate-600">{label}</label>
                        <Input
                          className="mt-1"
                          value={formData.personal_info[field] || ""}
                          onChange={(e) =>
                            setFormData({
                              ...formData,
                              personal_info: { ...formData.personal_info, [field]: e.target.value },
                            })
                          }
                        />
                      </div>
                    ))}
                  </div>
                </section>

                {/* Professional Profile */}
                <section className="space-y-3">
                  <h4 className="text-sm font-bold text-slate-900 border-b border-slate-100 pb-2">
                    Professional Profile
                  </h4>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    <div className="sm:col-span-2">
                      <label className="text-xs font-medium text-slate-600">Professional Headline</label>
                      <Input
                        className="mt-1"
                        value={formData.profile.headline || ""}
                        onChange={(e) =>
                          setFormData({ ...formData, profile: { ...formData.profile, headline: e.target.value } })
                        }
                      />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-slate-600">Years of Experience</label>
                      <Input
                        type="number"
                        step="0.5"
                        className="mt-1"
                        value={formData.profile.years_of_experience ?? ""}
                        onChange={(e) =>
                          setFormData({
                            ...formData,
                            profile: {
                              ...formData.profile,
                              years_of_experience: e.target.value ? Number(e.target.value) : null,
                            },
                          })
                        }
                      />
                    </div>
                  </div>
                  <div>
                    <label className="text-xs font-medium text-slate-600">Professional Summary</label>
                    <Textarea
                      rows={3}
                      className="mt-1"
                      value={formData.profile.summary || ""}
                      onChange={(e) =>
                        setFormData({ ...formData, profile: { ...formData.profile, summary: e.target.value } })
                      }
                    />
                  </div>
                </section>

                {/* Technical Skills */}
                <section className="space-y-3">
                  <h4 className="text-sm font-bold text-slate-900 border-b border-slate-100 pb-2">
                    Technical Skills (comma-separated)
                  </h4>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {(
                      [
                        ["programming_languages", "Programming Languages"],
                        ["frameworks", "Frameworks"],
                        ["libraries", "Libraries"],
                        ["databases", "Databases"],
                        ["cloud_technologies", "Cloud Technologies"],
                        ["tools", "Tools"],
                      ] as const
                    ).map(([key, label]) => (
                      <div key={key}>
                        <label className="text-xs font-medium text-slate-600">{label}</label>
                        <Input
                          className="mt-1"
                          value={(formData.technical_skills[key] || []).join(", ")}
                          onChange={(e) =>
                            setFormData({
                              ...formData,
                              technical_skills: {
                                ...formData.technical_skills,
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
                </section>

                {/* Work Experience */}
                <section className="space-y-3">
                  <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                    <h4 className="text-sm font-bold text-slate-900">Work Experience</h4>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        setFormData({
                          ...formData,
                          work_experience: [
                            ...formData.work_experience,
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
                  <div className="space-y-4">
                    {formData.work_experience.map((exp, idx) => (
                      <div key={exp.id || idx} className="rounded-lg border border-slate-200 bg-slate-50/50 p-4 space-y-3">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-semibold text-slate-700">Role #{idx + 1}</span>
                          <button
                            onClick={() =>
                              setFormData({
                                ...formData,
                                work_experience: formData.work_experience.filter((_, i) => i !== idx),
                              })
                            }
                            className="text-xs text-rose-600 hover:underline"
                          >
                            Remove
                          </button>
                        </div>
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
                          <Input
                            placeholder="Job Title"
                            value={exp.job_title}
                            onChange={(e) => {
                              const next = [...formData.work_experience];
                              next[idx] = { ...exp, job_title: e.target.value };
                              setFormData({ ...formData, work_experience: next });
                            }}
                          />
                          <Input
                            placeholder="Company"
                            value={exp.company}
                            onChange={(e) => {
                              const next = [...formData.work_experience];
                              next[idx] = { ...exp, company: e.target.value };
                              setFormData({ ...formData, work_experience: next });
                            }}
                          />
                          <Input
                            placeholder="Start Date (e.g. Jan 2023)"
                            value={exp.start_date}
                            onChange={(e) => {
                              const next = [...formData.work_experience];
                              next[idx] = { ...exp, start_date: e.target.value };
                              setFormData({ ...formData, work_experience: next });
                            }}
                          />
                          <Input
                            placeholder="End Date (or Present)"
                            value={exp.end_date}
                            onChange={(e) => {
                              const next = [...formData.work_experience];
                              next[idx] = { ...exp, end_date: e.target.value };
                              setFormData({ ...formData, work_experience: next });
                            }}
                          />
                        </div>
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                          <div>
                            <label className="text-xs text-slate-600">Achievements (one per line)</label>
                            <Textarea
                              rows={3}
                              className="mt-1"
                              value={(exp.achievements || []).join("\n")}
                              onChange={(e) => {
                                const next = [...formData.work_experience];
                                next[idx] = {
                                  ...exp,
                                  achievements: e.target.value.split("\n").filter((l) => l.trim() !== ""),
                                };
                                setFormData({ ...formData, work_experience: next });
                              }}
                            />
                          </div>
                          <div>
                            <label className="text-xs text-slate-600">Responsibilities (one per line)</label>
                            <Textarea
                              rows={3}
                              className="mt-1"
                              value={(exp.responsibilities || []).join("\n")}
                              onChange={(e) => {
                                const next = [...formData.work_experience];
                                next[idx] = {
                                  ...exp,
                                  responsibilities: e.target.value.split("\n").filter((l) => l.trim() !== ""),
                                };
                                setFormData({ ...formData, work_experience: next });
                              }}
                            />
                          </div>
                        </div>
                        <div>
                          <label className="text-xs text-slate-600">Technologies Used (comma-separated)</label>
                          <Input
                            className="mt-1"
                            value={(exp.technologies || []).join(", ")}
                            onChange={(e) => {
                              const next = [...formData.work_experience];
                              next[idx] = {
                                ...exp,
                                technologies: e.target.value.split(",").map((s) => s.trim()).filter(Boolean),
                              };
                              setFormData({ ...formData, work_experience: next });
                            }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </section>

                {/* Projects */}
                <section className="space-y-3">
                  <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                    <h4 className="text-sm font-bold text-slate-900">Projects</h4>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        setFormData({
                          ...formData,
                          projects: [
                            ...formData.projects,
                            { id: `proj_${Date.now()}`, name: "", description: "", contributions: [], technologies: [], url: "" },
                          ],
                        })
                      }
                    >
                      <Plus className="h-3.5 w-3.5" /> Add Project
                    </Button>
                  </div>
                  {formData.projects.map((proj, idx) => (
                    <div key={proj.id || idx} className="rounded-lg border border-slate-200 bg-slate-50/50 p-4 space-y-2">
                      <div className="flex justify-between">
                        <Input
                          className="max-w-sm"
                          placeholder="Project Name"
                          value={proj.name}
                          onChange={(e) => {
                            const next = [...formData.projects];
                            next[idx] = { ...proj, name: e.target.value };
                            setFormData({ ...formData, projects: next });
                          }}
                        />
                        <button
                          onClick={() =>
                            setFormData({
                              ...formData,
                              projects: formData.projects.filter((_, i) => i !== idx),
                            })
                          }
                          className="text-xs text-rose-600 hover:underline"
                        >
                          Remove
                        </button>
                      </div>
                      <Textarea
                        rows={2}
                        placeholder="Project description"
                        value={proj.description}
                        onChange={(e) => {
                          const next = [...formData.projects];
                          next[idx] = { ...proj, description: e.target.value };
                          setFormData({ ...formData, projects: next });
                        }}
                      />
                      <Input
                        placeholder="Technologies (comma-separated)"
                        value={(proj.technologies || []).join(", ")}
                        onChange={(e) => {
                          const next = [...formData.projects];
                          next[idx] = {
                            ...proj,
                            technologies: e.target.value.split(",").map((s) => s.trim()).filter(Boolean),
                          };
                          setFormData({ ...formData, projects: next });
                        }}
                      />
                    </div>
                  ))}
                </section>

                {/* Education & Certifications */}
                <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                  <section className="space-y-3">
                    <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                      <h4 className="text-sm font-bold text-slate-900">Education</h4>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          setFormData({
                            ...formData,
                            education: [
                              ...formData.education,
                              { id: `edu_${Date.now()}`, institution: "", degree: "", field_of_study: "", graduation_year: "", highlights: [] },
                            ],
                          })
                        }
                      >
                        <Plus className="h-3.5 w-3.5" /> Add Education
                      </Button>
                    </div>
                    {formData.education.map((edu, idx) => (
                      <div key={edu.id || idx} className="rounded-lg border border-slate-200 p-3 space-y-2">
                        <Input
                          placeholder="Institution"
                          value={edu.institution}
                          onChange={(e) => {
                            const next = [...formData.education];
                            next[idx] = { ...edu, institution: e.target.value };
                            setFormData({ ...formData, education: next });
                          }}
                        />
                        <div className="grid grid-cols-3 gap-2">
                          <Input
                            placeholder="Degree"
                            value={edu.degree}
                            onChange={(e) => {
                              const next = [...formData.education];
                              next[idx] = { ...edu, degree: e.target.value };
                              setFormData({ ...formData, education: next });
                            }}
                          />
                          <Input
                            placeholder="Field"
                            value={edu.field_of_study}
                            onChange={(e) => {
                              const next = [...formData.education];
                              next[idx] = { ...edu, field_of_study: e.target.value };
                              setFormData({ ...formData, education: next });
                            }}
                          />
                          <Input
                            placeholder="Year"
                            value={edu.graduation_year}
                            onChange={(e) => {
                              const next = [...formData.education];
                              next[idx] = { ...edu, graduation_year: e.target.value };
                              setFormData({ ...formData, education: next });
                            }}
                          />
                        </div>
                      </div>
                    ))}
                  </section>

                  <section className="space-y-3">
                    <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                      <h4 className="text-sm font-bold text-slate-900">Certifications, Awards & Languages</h4>
                    </div>
                    <div>
                      <label className="text-xs text-slate-600">Certifications (one per line)</label>
                      <Textarea
                        rows={2}
                        className="mt-1"
                        value={formData.certifications.map((c) => c.name).join("\n")}
                        onChange={(e) =>
                          setFormData({
                            ...formData,
                            certifications: e.target.value
                              .split("\n")
                              .filter((s) => s.trim())
                              .map((name) => ({ name: name.trim(), issuer: "", date: "" })),
                          })
                        }
                      />
                    </div>
                    <div>
                      <label className="text-xs text-slate-600">Awards (comma-separated)</label>
                      <Input
                        className="mt-1"
                        value={(formData.awards || []).join(", ")}
                        onChange={(e) =>
                          setFormData({
                            ...formData,
                            awards: e.target.value.split(",").map((s) => s.trim()).filter(Boolean),
                          })
                        }
                      />
                    </div>
                    <div>
                      <label className="text-xs text-slate-600">Languages (comma-separated)</label>
                      <Input
                        className="mt-1"
                        value={(formData.languages || []).join(", ")}
                        onChange={(e) =>
                          setFormData({
                            ...formData,
                            languages: e.target.value.split(",").map((s) => s.trim()).filter(Boolean),
                          })
                        }
                      />
                    </div>
                  </section>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete Master Resume Profile?"
        description="This will remove this master resume profile from local storage."
        confirmLabel="Delete"
        danger
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
