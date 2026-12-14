"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Download, Edit3, Eye, FolderKanban, Trash2, X } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage, formatDate, scoreBg } from "@/lib/utils";
import { ResumeVersion } from "@/types/resume";
import { ResumePreview } from "@/components/resume/ResumePreview";
import {
  Badge,
  Button,
  Card,
  CardContent,
  ConfirmDialog,
  EmptyState,
  Skeleton,
  useToast,
} from "@/components/ui/primitives";

export default function ResumeLibraryPage() {
  const { toast } = useToast();
  const [versions, setVersions] = useState<ResumeVersion[]>([]);
  const [loading, setLoading] = useState(true);
  const [previewVer, setPreviewVer] = useState<ResumeVersion | null>(null);
  const [deleteId, setDeleteId] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .listResumeVersions()
      .then((list) => {
        if (!cancelled) setVersions(list);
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

  const handleDelete = async () => {
    if (!deleteId) return;
    try {
      await api.deleteResumeVersion(deleteId);
      setVersions((prev) => prev.filter((v) => v.id !== deleteId));
      setDeleteId(null);
      toast("Resume version deleted");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  if (loading) {
    return <Skeleton className="h-72 w-full" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Saved Job-Specific Resumes</h2>
          <p className="text-xs text-slate-500">
            Every tailored resume references its source Master Resume version and target job opportunity.
          </p>
        </div>
        <Link href="/optimize">
          <Button>Create Tailored Resume</Button>
        </Link>
      </div>

      {versions.length === 0 ? (
        <EmptyState
          icon={<FolderKanban className="h-6 w-6" />}
          title="No tailored resumes yet"
          description="Optimize your Master Resume for a job description to generate downloadable PDF and DOCX versions here."
          action={
            <Link href="/optimize">
              <Button>Optimize Resume</Button>
            </Link>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {versions.map((v) => (
            <Card key={v.id} className="flex flex-col justify-between">
              <CardContent className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-slate-900">{v.version_name}</h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {v.company_name} • {v.job_title}
                    </p>
                  </div>
                  <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${scoreBg(v.ats_score)}`}>
                    ATS {v.ats_score ?? "—"}
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5 text-xs">
                  <Badge variant="navy" className="capitalize">
                    {v.optimization_mode}
                  </Badge>
                  <Badge variant="default" className="capitalize">
                    {v.template_name.replace(/_/g, " ")}
                  </Badge>
                  <Badge variant={v.is_approved ? "success" : "warning"}>
                    {v.is_approved ? "Approved" : "Draft Review"}
                  </Badge>
                </div>

                <div className="text-[11px] text-slate-500">
                  Master v{v.master_resume_version} • Updated {formatDate(v.updated_at)}
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
                  <Button size="sm" variant="outline" onClick={() => setPreviewVer(v)}>
                    <Eye className="h-3.5 w-3.5" /> Preview
                  </Button>
                  <Link href={`/optimize?jobId=${v.job_id}&versionId=${v.id}`}>
                    <Button size="sm" variant="outline">
                      <Edit3 className="h-3.5 w-3.5" /> Edit
                    </Button>
                  </Link>
                  <a href={api.getDownloadUrl(v.id, "pdf")} target="_blank" rel="noreferrer">
                    <Button size="sm" variant="secondary">
                      <Download className="h-3.5 w-3.5" /> PDF
                    </Button>
                  </a>
                  <a href={api.getDownloadUrl(v.id, "docx")} target="_blank" rel="noreferrer">
                    <Button size="sm" variant="secondary">
                      <Download className="h-3.5 w-3.5" /> DOCX
                    </Button>
                  </a>
                  <button
                    onClick={() => setDeleteId(v.id)}
                    className="ml-auto p-1.5 text-slate-400 hover:text-rose-600"
                    title="Delete resume version"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Preview Modal */}
      {previewVer && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-[1px]">
          <div className="flex max-h-[90vh] w-full max-w-4xl flex-col rounded-xl border border-slate-200 bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
              <div>
                <h3 className="font-semibold text-slate-900">{previewVer.version_name}</h3>
                <p className="text-xs text-slate-500">ATS Score: {previewVer.ats_score ?? "—"}%</p>
              </div>
              <div className="flex items-center gap-2">
                <a href={api.getDownloadUrl(previewVer.id, "pdf")} target="_blank" rel="noreferrer">
                  <Button size="sm">Download PDF</Button>
                </a>
                <a href={api.getDownloadUrl(previewVer.id, "docx")} target="_blank" rel="noreferrer">
                  <Button size="sm" variant="outline">
                    Download DOCX
                  </Button>
                </a>
                <button onClick={() => setPreviewVer(null)} className="p-1.5 text-slate-500 hover:text-slate-900">
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>
            <div className="overflow-y-auto bg-slate-100 p-6">
              <ResumePreview
                data={previewVer.structured_content}
                templateName={previewVer.template_name}
                config={previewVer.template_config}
              />
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={deleteId !== null}
        title="Delete Resume Version?"
        description="This removes this job-specific resume version from your Resume Library."
        confirmLabel="Delete"
        danger
        onConfirm={handleDelete}
        onCancel={() => setDeleteId(null)}
      />
    </div>
  );
}
