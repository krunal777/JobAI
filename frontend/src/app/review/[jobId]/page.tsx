"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  FileCheck2,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage, formatDate, scoreBg } from "@/lib/utils";
import { ATSReport, JobWorkspace } from "@/types/resume";
import { ResumePreview } from "@/components/resume/ResumePreview";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Skeleton, useToast } from "@/components/ui/primitives";

export default function FinalReviewPage() {
  const params = useParams<{ jobId: string }>();
  const jobId = Number(params.jobId);
  const { toast } = useToast();

  const [workspace, setWorkspace] = useState<JobWorkspace | null>(null);
  const [atsReport, setAtsReport] = useState<ATSReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [runningAts, setRunningAts] = useState(false);

  const loadReview = async () => {
    try {
      const ws: JobWorkspace = await api.getJobWorkspace(jobId);
      setWorkspace(ws);
      setAtsReport(ws.latest_ats_report);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!jobId) return;
    let cancelled = false;
    api
      .getJobWorkspace(jobId)
      .then((ws) => {
        if (cancelled) return;
        setWorkspace(ws);
        setAtsReport(ws.latest_ats_report);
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
  }, [jobId]);

  const handleRerunATS = async () => {
    if (!workspace?.active_version) return;
    setRunningAts(true);
    try {
      const report = await api.analyzeATS({
        job_id: workspace.job.id,
        resume_version_id: workspace.active_version.id,
      });
      setAtsReport(report);
      toast("Final ATS analysis updated on current resume");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setRunningAts(false);
    }
  };

  const handleApproveAndDownload = async (fmt: "pdf" | "docx") => {
    if (!workspace?.active_version) return;
    try {
      await api.updateResumeVersion(workspace.active_version.id, { is_approved: true });
      await api.exportResume(workspace.active_version.id, fmt);
      window.open(api.getDownloadUrl(workspace.active_version.id, fmt), "_blank");
      toast(`Downloaded ${fmt.toUpperCase()} resume`);
      await loadReview();
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  if (loading || !workspace || !workspace.active_version) {
    return <Skeleton className="h-[520px] w-full" />;
  }

  const ver = workspace.active_version;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-xl font-bold text-slate-900">
              Final Resume Review — {workspace.job.job_title}
            </h2>
            <Badge variant="navy">V{ver.version_number || 1}</Badge>
            {ver.is_approved && <Badge variant="success">Approved</Badge>}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {workspace.job.company_name && workspace.job.company_name !== "Target Company"
              ? `${workspace.job.company_name} • `
              : ""}
            Last Modified: {formatDate(ver.updated_at)} • Master Resume Unchanged
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link href={`/optimize?jobId=${workspace.job.id}`}>
            <Button variant="outline">
              <ArrowLeft className="h-4 w-4" /> Return to Editor
            </Button>
          </Link>
          <Button variant="outline" onClick={handleRerunATS} disabled={runningAts}>
            <RefreshCw className="h-4 w-4" />
            {runningAts ? "Analyzing..." : "Rerun ATS Check"}
          </Button>
          <Button onClick={() => handleApproveAndDownload("pdf")}>
            <Download className="h-4 w-4" /> Download PDF
          </Button>
          <Button variant="secondary" onClick={() => handleApproveAndDownload("docx")}>
            <Download className="h-4 w-4" /> Download DOCX
          </Button>
        </div>
      </div>

      {/* Main Split: ATS Report + Resume Preview */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="space-y-4">
          {atsReport && (
            <>
              <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                  <CardTitle className="flex items-center gap-2">
                    <FileCheck2 className="h-5 w-5 text-[#1e3a5f]" />
                    Final ATS Report
                  </CardTitle>
                  <span className={`rounded-full border px-3 py-1 text-sm font-bold ${scoreBg(atsReport.overall_score)}`}>
                    {atsReport.overall_score}/100
                  </span>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="grid grid-cols-2 gap-2">
                    {[
                      ["Keywords (30%)", atsReport.category_scores.required_keyword_coverage],
                      ["Tech Skills (20%)", atsReport.category_scores.technical_skill_relevance],
                      ["Experience (20%)", atsReport.category_scores.experience_relevance],
                      ["Responsibilities (15%)", atsReport.category_scores.job_responsibility_alignment],
                      ["Structure (10%)", atsReport.category_scores.resume_structure_readability],
                      ["Contact (5%)", atsReport.category_scores.contact_section_completeness],
                    ].map(([lbl, val]) => (
                      <div key={lbl as string} className="rounded-lg border border-slate-100 bg-slate-50 p-2">
                        <div className="text-slate-500">{lbl as string}</div>
                        <div className="font-bold text-slate-900">{val as number}%</div>
                      </div>
                    ))}
                  </div>

                  <div>
                    <div className="font-semibold text-emerald-800 mb-1">Matched Keywords</div>
                    <div className="flex flex-wrap gap-1">
                      {atsReport.matched_keywords.map((kw, i) => (
                        <Badge key={i} variant="success">
                          {kw}
                        </Badge>
                      ))}
                    </div>
                  </div>

                  <div>
                    <div className="font-semibold text-rose-800 mb-1">Missing Keywords</div>
                    <div className="flex flex-wrap gap-1">
                      {atsReport.missing_keywords.length === 0 ? (
                        <span className="text-slate-500">None</span>
                      ) : (
                        atsReport.missing_keywords.map((kw, i) => (
                          <Badge key={i} variant="danger">
                            {kw}
                          </Badge>
                        ))
                      )}
                    </div>
                  </div>

                  <div className="space-y-1.5 pt-2 border-t border-slate-100">
                    {Object.entries(atsReport.checks_detail || {}).map(([k, chk]) => (
                      <div key={k} className="flex items-start gap-2">
                        {chk.passed ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0 mt-0.5" />
                        ) : (
                          <XCircle className="h-3.5 w-3.5 text-rose-600 shrink-0 mt-0.5" />
                        )}
                        <span className="text-slate-700">{chk.detail}</span>
                      </div>
                    ))}
                  </div>

                  <div className="space-y-1 pt-2 border-t border-slate-100">
                    {atsReport.recommendations.map((r, i) => (
                      <div key={i} className="flex items-start gap-1.5 text-slate-700">
                        <AlertTriangle className="h-3.5 w-3.5 text-amber-600 shrink-0 mt-0.5" />
                        <span>{r}</span>
                      </div>
                    ))}
                  </div>

                  <p className="text-[11px] text-slate-400 pt-2 border-t border-slate-100">
                    {atsReport.disclaimer}
                  </p>
                </CardContent>
              </Card>
            </>
          )}
        </div>

        <div className="xl:col-span-2 rounded-xl border border-slate-200 bg-slate-100 p-4 sm:p-6">
          <ResumePreview
            data={ver.structured_content}
            templateName={ver.template_name}
            config={ver.template_config}
          />
        </div>
      </div>
    </div>
  );
}
