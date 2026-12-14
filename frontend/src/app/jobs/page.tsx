"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Briefcase, ExternalLink, Plus, Search, Sparkles, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage, formatDate, scoreBg } from "@/lib/utils";
import { JobRecord } from "@/types/resume";
import {
  Badge,
  Button,
  Card,
  CardContent,
  ConfirmDialog,
  EmptyState,
  Input,
  Select,
  Skeleton,
  useToast,
} from "@/components/ui/primitives";

const STATUSES = [
  "Analyzed",
  "Resume Optimized",
  "Ready to Apply",
  "Applied",
  "Shortlisted",
  "Interview",
  "Rejected",
  "Offer",
];

export default function JobsPage() {
  const { toast } = useToast();
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [modeFilter, setModeFilter] = useState("All");
  const [sortBy, setSortBy] = useState("date_desc");
  const [deleteId, setDeleteId] = useState<number | null>(null);

  const loadJobs = async () => {
    setLoading(true);
    try {
      const list = await api.listJobs({
        search: search || undefined,
        status: statusFilter,
        work_mode: modeFilter,
        sort_by: sortBy,
      });
      setJobs(list);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    api
      .listJobs({
        search: search || undefined,
        status: statusFilter,
        work_mode: modeFilter,
        sort_by: sortBy,
      })
      .then((list) => {
        if (!cancelled) setJobs(list);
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
  }, [statusFilter, modeFilter, sortBy]);

  const handleStatusChange = async (jobId: number, status: string) => {
    try {
      await api.updateJobStatus(jobId, status);
      setJobs((prev) => prev.map((j) => (j.id === jobId ? { ...j, status } : j)));
      toast(`Updated status to ${status}`);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteId) return;
    try {
      await api.deleteJob(deleteId);
      setJobs((prev) => prev.filter((j) => j.id !== deleteId));
      setDeleteId(null);
      toast("Job application deleted");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  return (
    <div className="space-y-6">
      {/* Toolbar */}
      <Card>
        <CardContent className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-1 flex-wrap items-center gap-3">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <Input
                className="pl-9"
                placeholder="Search company, role, or location..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && loadJobs()}
              />
            </div>
            <Select className="w-44" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="All">All Statuses</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </Select>
            <Select className="w-36" value={modeFilter} onChange={(e) => setModeFilter(e.target.value)}>
              <option value="All">All Modes</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">Onsite</option>
            </Select>
            <Select className="w-44" value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
              <option value="date_desc">Newest First</option>
              <option value="ats_desc">Highest ATS Score</option>
              <option value="match_desc">Highest Match %</option>
            </Select>
            <Button variant="outline" onClick={loadJobs}>
              Filter
            </Button>
          </div>
          <Link href="/optimize">
            <Button>
              <Plus className="h-4 w-4" /> Analyze New Job
            </Button>
          </Link>
        </CardContent>
      </Card>

      {/* Jobs Table */}
      {loading ? (
        <Skeleton className="h-72 w-full" />
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={<Briefcase className="h-6 w-6" />}
          title="No job applications found"
          description="Paste a job description in Optimize Resume to analyze requirements, match against your master resume, and track your application."
          action={
            <Link href="/optimize">
              <Button>Analyze First Job</Button>
            </Link>
          }
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Company & Role</th>
                  <th className="px-4 py-3">Location</th>
                  <th className="px-4 py-3">Date Analyzed</th>
                  <th className="px-4 py-3">Match</th>
                  <th className="px-4 py-3">ATS Score</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.map((job) => (
                  <tr key={job.id} className="hover:bg-slate-50/60">
                    <td className="px-4 py-3.5">
                      <div className="font-semibold text-slate-900">{job.job_title}</div>
                      <div className="flex items-center gap-2 text-xs text-slate-500">
                        <span>{job.company_name}</span>
                        {job.job_url && (
                          <a
                            href={job.job_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-0.5 text-[#1e3a5f] hover:underline"
                          >
                            Posting <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-600">
                      <div>{job.location || "—"}</div>
                      <Badge variant="default" className="mt-1 capitalize">
                        {job.work_mode}
                      </Badge>
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-600">{formatDate(job.date_analyzed)}</td>
                    <td className="px-4 py-3.5">
                      <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${scoreBg(job.match_percentage)}`}>
                        {job.match_percentage != null ? `${job.match_percentage}%` : "—"}
                      </span>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${scoreBg(job.ats_score)}`}>
                        {job.ats_score != null ? `${job.ats_score}/100` : "Pending"}
                      </span>
                    </td>
                    <td className="px-4 py-3.5">
                      <Select
                        className="w-40 text-xs py-1.5"
                        value={job.status}
                        onChange={(e) => handleStatusChange(job.id, e.target.value)}
                      >
                        {STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </Select>
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Link href={`/optimize?jobId=${job.id}`}>
                          <Button size="sm" variant="outline">
                            <Sparkles className="h-3.5 w-3.5" />
                            {job.resume_versions?.length ? "Open Editor" : "Optimize"}
                          </Button>
                        </Link>
                        {job.resume_versions && job.resume_versions.length > 0 && (
                          <Link href={`/review/${job.id}`}>
                            <Button size="sm" variant="secondary">
                              Final Review
                            </Button>
                          </Link>
                        )}
                        <button
                          onClick={() => setDeleteId(job.id)}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                          title="Delete job"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <ConfirmDialog
        open={deleteId !== null}
        title="Delete Job Application?"
        description="This deletes the job description, match analysis, and linked tailored resume versions."
        confirmLabel="Delete Job"
        danger
        onConfirm={handleDelete}
        onCancel={() => setDeleteId(null)}
      />
    </div>
  );
}
