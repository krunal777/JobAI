"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Award,
  Briefcase,
  CheckCircle2,
  FileCheck2,
  FileText,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import { DashboardResponse } from "@/types/resume";
import { formatDate, scoreBg } from "@/lib/utils";
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Skeleton } from "@/components/ui/primitives";

export default function DashboardPage() {
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getDashboard()
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
        <Skeleton className="h-80 w-full" />
      </div>
    );
  }

  if (error) {
    return (
      <Card>
        <CardContent className="py-10 text-center">
          <p className="text-sm text-rose-600 font-medium">Could not load dashboard: {error}</p>
          <p className="mt-1 text-xs text-slate-500">Ensure the FastAPI backend is running on localhost:8000.</p>
        </CardContent>
      </Card>
    );
  }

  if (!data) return null;
  const m = data.metrics;

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Welcome back to AI Resume Studio</h2>
          <p className="mt-1 text-sm text-slate-600">
            Active Master Resume:{" "}
            <span className="font-semibold text-[#1e3a5f]">
              {data.active_master_resume
                ? `${data.active_master_resume.profile_name} (v${data.active_master_resume.version})`
                : "None uploaded yet"}
            </span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link href="/master-resume">
            <Button variant="outline">
              <FileText className="h-4 w-4" />
              Manage Master Resume
            </Button>
          </Link>
          <Link href="/optimize">
            <Button>
              <Sparkles className="h-4 w-4" />
              Optimize for New Job
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-slate-500">Total Jobs Analyzed</p>
              <p className="mt-1.5 text-2xl font-bold text-slate-900">{m.total_jobs_analyzed ?? 0}</p>
            </div>
            <div className="rounded-lg bg-slate-100 p-2.5 text-[#1e3a5f]">
              <Briefcase className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-slate-500">Total Resumes Generated</p>
              <p className="mt-1.5 text-2xl font-bold text-slate-900">{m.total_resumes_generated ?? 0}</p>
            </div>
            <div className="rounded-lg bg-slate-100 p-2.5 text-[#1e3a5f]">
              <FileText className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-slate-500">Average ATS Score</p>
              <p className="mt-1.5 text-2xl font-bold text-slate-900">{m.average_ats_score ?? 0}%</p>
            </div>
            <div className="rounded-lg bg-emerald-50 p-2.5 text-emerald-700">
              <FileCheck2 className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-slate-500">Shortlisted Opportunities</p>
              <p className="mt-1.5 text-2xl font-bold text-slate-900">{m.shortlisted_jobs ?? 0}</p>
            </div>
            <div className="rounded-lg bg-amber-50 p-2.5 text-amber-700">
              <Award className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Charts + Latest Resumes */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Weekly Optimization Activity</CardTitle>
            <Badge variant="navy">Last 7 Days</Badge>
          </CardHeader>
          <CardContent>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.weekly_activity || []}>
                  <defs>
                    <linearGradient id="colorJobs" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#1e3a5f" stopOpacity={0.25} />
                      <stop offset="95%" stopColor="#1e3a5f" stopOpacity={0.02} />
                    </linearGradient>
                    <linearGradient id="colorResumes" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#0ea5e9" stopOpacity={0.25} />
                      <stop offset="95%" stopColor="#0ea5e9" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="day" tick={{ fontSize: 12, fill: "#64748b" }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "#64748b" }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="jobs_analyzed"
                    name="Jobs Analyzed"
                    stroke="#1e3a5f"
                    fillOpacity={1}
                    fill="url(#colorJobs)"
                    strokeWidth={2}
                  />
                  <Area
                    type="monotone"
                    dataKey="resumes_generated"
                    name="Resumes Generated"
                    stroke="#0ea5e9"
                    fillOpacity={1}
                    fill="url(#colorResumes)"
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Latest Optimized Resumes</CardTitle>
            <Link href="/resumes" className="text-xs font-medium text-[#1e3a5f] hover:underline">
              View all
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {(data.latest_resumes || []).length === 0 ? (
              <p className="text-xs text-slate-500">No tailored resumes generated yet.</p>
            ) : (
              data.latest_resumes.map((rv) => (
                <Link
                  key={rv.id}
                  href={`/optimize?jobId=${rv.job_id}&versionId=${rv.id}`}
                  className="block rounded-lg border border-slate-100 p-3 hover:border-slate-300 hover:bg-slate-50 transition-colors"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-900">{rv.version_name}</p>
                      <p className="mt-0.5 text-xs text-slate-500 capitalize">
                        {rv.optimization_mode} • {rv.template_name.replace(/_/g, " ")}
                      </p>
                    </div>
                    <span className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${scoreBg(rv.ats_score)}`}>
                      ATS {rv.ats_score ?? "—"}
                    </span>
                  </div>
                </Link>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Bottom Grid: Recent Jobs & Skills Insights */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Recent Job Optimization History</CardTitle>
            <Link href="/jobs" className="inline-flex items-center gap-1 text-xs font-medium text-[#1e3a5f] hover:underline">
              Tracker <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </CardHeader>
          <CardContent className="divide-y divide-slate-100">
            {(data.recent_jobs || []).length === 0 ? (
              <p className="text-xs text-slate-500">No jobs analyzed yet.</p>
            ) : (
              data.recent_jobs.map((job) => (
                <div key={job.id} className="flex items-center justify-between py-3 first:pt-0 last:pb-0">
                  <div>
                    <Link
                      href={`/optimize?jobId=${job.id}`}
                      className="text-sm font-semibold text-slate-900 hover:text-[#1e3a5f]"
                    >
                      {job.job_title}
                    </Link>
                    <p className="text-xs text-slate-500">
                      {job.company_name} • {formatDate(job.date_analyzed)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="default">{job.status}</Badge>
                    {job.match_percentage != null && (
                      <Badge variant="navy">{Math.round(job.match_percentage)}% Match</Badge>
                    )}
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Skill Gaps & Career Recommendations</CardTitle>
            <Link href="/market-insights" className="text-xs font-medium text-[#1e3a5f] hover:underline">
              Market Insights
            </Link>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
                Skills Needing Stronger Evidence
              </div>
              {(data.skills_needing_improvement || []).length === 0 ? (
                <p className="text-xs text-slate-500 flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                  All listed skills have supporting evidence.
                </p>
              ) : (
                <div className="space-y-2">
                  {data.skills_needing_improvement.map((sk, i: number) => (
                    <div key={i} className="rounded-lg bg-amber-50/70 border border-amber-200/70 p-2.5 text-xs">
                      <div className="font-semibold text-amber-900">{sk.skill_name}</div>
                      <div className="text-amber-800 mt-0.5">{sk.recommendation}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
                Recommended Career Skills to Learn
              </div>
              {(data.recommended_career_skills || []).length === 0 ? (
                <p className="text-xs text-slate-500">Analyze jobs to discover skill learning priorities.</p>
              ) : (
                <div className="space-y-2">
                  {data.recommended_career_skills.slice(0, 4).map((sk, i: number) => (
                    <div key={i} className="flex items-start justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs">
                      <div>
                        <div className="font-semibold text-slate-900 flex items-center gap-1.5">
                          <TrendingUp className="h-3.5 w-3.5 text-[#1e3a5f]" />
                          {sk.skill_name}
                        </div>
                        <div className="text-slate-600 mt-0.5">{sk.recommendation}</div>
                      </div>
                      <Badge variant={sk.priority === "High Priority" ? "danger" : "warning"}>
                        {sk.priority}
                      </Badge>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
