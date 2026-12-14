"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, FileCheck2, Play, XCircle } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/lib/api";
import { errorMessage, scoreBg } from "@/lib/utils";
import { ATSReport, JobRecord, ResumeVersion } from "@/types/resume";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Select,
  Skeleton,
  Textarea,
  useToast,
} from "@/components/ui/primitives";

export default function ATSAnalyzerPage() {
  const { toast } = useToast();
  const [versions, setVersions] = useState<ResumeVersion[]>([]);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [selectedVersionId, setSelectedVersionId] = useState<string>("master");
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [customJD, setCustomJD] = useState("");
  const [report, setReport] = useState<ATSReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    const load = async () => {
      try {
        const [vList, jList, rList] = await Promise.all([
          api.listResumeVersions(),
          api.listJobs(),
          api.listATSReports(),
        ]);
        setVersions(vList);
        setJobs(jList);
        if (vList.length > 0) setSelectedVersionId(String(vList[0].id));
        if (jList.length > 0) setSelectedJobId(String(jList[0].id));
        if (rList.length > 0) setReport(rList[0]);
      } catch (e: unknown) {
        toast(errorMessage(e), "error");
      } finally {
        setLoading(false);
      }
    };
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleAnalyze = async () => {
    setRunning(true);
    try {
      const payload: Record<string, unknown> = {
        job_id: selectedJobId ? Number(selectedJobId) : undefined,
        resume_version_id: selectedVersionId !== "master" ? Number(selectedVersionId) : undefined,
        custom_job_description: customJD.trim() || undefined,
      };
      const res = await api.analyzeATS(payload);
      setReport(res);
      toast("ATS compatibility report generated");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setRunning(false);
    }
  };

  if (loading) {
    return <Skeleton className="h-96 w-full" />;
  }

  const chartData = report
    ? [
        { category: "Keywords (30%)", score: report.category_scores.required_keyword_coverage },
        { category: "Tech Skills (20%)", score: report.category_scores.technical_skill_relevance },
        { category: "Experience (20%)", score: report.category_scores.experience_relevance },
        { category: "Responsibilities (15%)", score: report.category_scores.job_responsibility_alignment },
        { category: "Structure (10%)", score: report.category_scores.resume_structure_readability },
        { category: "Contact (5%)", score: report.category_scores.contact_section_completeness },
      ]
    : [];

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Run Transparent ATS Compatibility Check</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="text-xs font-medium text-slate-600">Select Resume to Analyze</label>
              <Select
                className="mt-1"
                value={selectedVersionId}
                onChange={(e) => setSelectedVersionId(e.target.value)}
              >
                <option value="master">Active Master Resume (Unoptimized Baseline)</option>
                {versions.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.version_name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600">Target Saved Job</label>
              <Select
                className="mt-1"
                value={selectedJobId}
                onChange={(e) => setSelectedJobId(e.target.value)}
              >
                <option value="">— Use Custom Job Description Below —</option>
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.company_name} — {j.job_title}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div>
            <label className="text-xs font-medium text-slate-600">Or Paste Custom Job Description (Optional Override)</label>
            <Textarea
              rows={3}
              className="mt-1"
              placeholder="Paste a job description here to score against..."
              value={customJD}
              onChange={(e) => setCustomJD(e.target.value)}
            />
          </div>

          <div className="flex justify-end">
            <Button onClick={handleAnalyze} disabled={running}>
              <Play className="h-4 w-4" />
              {running ? "Analyzing..." : "Calculate ATS Score"}
            </Button>
          </div>
        </CardContent>
      </Card>

      {report && (
        <>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <FileCheck2 className="h-5 w-5 text-[#1e3a5f]" />
                  Overall ATS Score
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-center py-4">
                  <div className={`rounded-2xl border-2 px-8 py-5 text-center ${scoreBg(report.overall_score)}`}>
                    <div className="text-4xl font-extrabold">{report.overall_score}</div>
                    <div className="text-xs font-semibold uppercase tracking-wide mt-1">out of 100</div>
                  </div>
                </div>
                <p className="text-[11px] leading-relaxed text-slate-500 rounded-lg bg-slate-50 p-3 border border-slate-100">
                  {report.disclaimer}
                </p>
              </CardContent>
            </Card>

            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Weighted Category Breakdown</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} layout="vertical" margin={{ left: 30, right: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <YAxis dataKey="category" type="category" width={135} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="score" fill="#1e3a5f" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Keyword Coverage</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div>
                  <div className="font-semibold text-emerald-800 mb-1.5">
                    Matched Keywords ({report.matched_keywords.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {report.matched_keywords.map((kw, i) => (
                      <Badge key={i} variant="success">
                        {kw}
                      </Badge>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="font-semibold text-rose-800 mb-1.5">
                    Missing Keywords ({report.missing_keywords.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {report.missing_keywords.length === 0 ? (
                      <span className="text-slate-500">All key requirements matched!</span>
                    ) : (
                      report.missing_keywords.map((kw, i) => (
                        <Badge key={i} variant="danger">
                          {kw}
                        </Badge>
                      ))
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Formatting, Structure & PDF Checks</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                {Object.entries(report.checks_detail || {}).map(([key, chk]) => (
                  <div key={key} className="flex items-start gap-2.5 rounded-lg border border-slate-100 p-2.5">
                    {chk.passed ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                    ) : (
                      <XCircle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <div className="font-semibold capitalize text-slate-900">{key.replace(/_/g, " ")}</div>
                      <div className="text-slate-600">{chk.detail}</div>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Improvement Recommendations</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {report.recommendations.map((rec, i) => (
                <div key={i} className="flex items-start gap-2 rounded-lg bg-slate-50 p-3 border border-slate-100">
                  <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
                  <span className="text-slate-800">{rec}</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
