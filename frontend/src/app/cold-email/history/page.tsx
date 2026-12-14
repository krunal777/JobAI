"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { MailCheck, Plus, Search, Sparkles, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage, formatDate } from "@/lib/utils";
import { ColdEmailListItem } from "@/types/resume";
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

const OUTREACH_STATUSES = [
  "Draft",
  "Ready to Send",
  "Sent",
  "Follow-up Due",
  "Replied",
  "Interview",
  "Not Interested",
  "Closed",
];

export default function ColdEmailHistoryPage() {
  const { toast } = useToast();
  const [items, setItems] = useState<ColdEmailListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [deleteId, setDeleteId] = useState<number | null>(null);

  const loadList = async () => {
    try {
      const list = await api.listColdEmailDrafts({
        status: statusFilter,
        search: search || undefined,
      });
      setItems(list);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    api
      .listColdEmailDrafts({
        status: statusFilter,
        search: search || undefined,
      })
      .then((list) => {
        if (!cancelled) setItems(list);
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
  }, [statusFilter]);

  const handleStatusChange = async (draftId: number, status: string) => {
    try {
      await api.updateColdEmailStatus(draftId, { status });
      setItems((prev) => prev.map((it) => (it.id === draftId ? { ...it, status } : it)));
      toast(`Status updated to ${status}`);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const handleFollowUpChange = async (draftId: number, dateStr: string) => {
    try {
      const iso = dateStr ? new Date(dateStr).toISOString() : undefined;
      const cur = items.find((i) => i.id === draftId);
      await api.updateColdEmailStatus(draftId, { status: cur?.status || "Sent", follow_up_date: iso });
      setItems((prev) => prev.map((it) => (it.id === draftId ? { ...it, follow_up_date: iso || null } : it)));
      toast("Follow-up reminder date updated");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteId) return;
    try {
      await api.deleteColdEmailDraft(deleteId);
      setItems((prev) => prev.filter((it) => it.id !== deleteId));
      setDeleteId(null);
      toast("Outreach record deleted");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  return (
    <div className="space-y-6">
      <Card>
        <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-1 flex-wrap items-center gap-3">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <Input
                className="pl-9"
                placeholder="Search company, role, or recipient email..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && loadList()}
              />
            </div>
            <Select className="w-44" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="All">All Statuses</option>
              {OUTREACH_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </Select>
            <Button variant="outline" onClick={loadList}>
              Filter
            </Button>
          </div>
          <Link href="/cold-email/compose">
            <Button>
              <Plus className="h-4 w-4" /> New Cold Email
            </Button>
          </Link>
        </CardContent>
      </Card>

      {loading ? (
        <Skeleton className="h-72 w-full" />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<MailCheck className="h-6 w-6" />}
          title="No cold email outreach records"
          description="Generate personalized cold emails for domestic or international companies to track drafts, sends, and follow-ups here."
          action={
            <Link href="/cold-email/compose">
              <Button>Create First Cold Email</Button>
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
                  <th className="px-4 py-3">Recipient</th>
                  <th className="px-4 py-3">Country / Scope</th>
                  <th className="px-4 py-3">Attachment</th>
                  <th className="px-4 py-3">Sent / Follow-Up</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/60">
                    <td className="px-4 py-3.5">
                      <div className="font-semibold text-slate-900">{item.company_name}</div>
                      <div className="text-xs text-slate-500">{item.target_role}</div>
                    </td>
                    <td className="px-4 py-3.5 text-xs">
                      <div className="font-medium text-slate-800">{item.recipient_email || "—"}</div>
                      {item.recipient_name && <div className="text-slate-500">{item.recipient_name}</div>}
                    </td>
                    <td className="px-4 py-3.5 text-xs">
                      <div>{item.company_country || "—"}</div>
                      {item.relocation_enabled && (
                        <Badge variant="info" className="mt-1">
                          Relocation
                        </Badge>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-600">
                      {item.attachment_filename || "None"}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-600 space-y-1">
                      <div>Sent: {formatDate(item.sent_at)}</div>
                      <Input
                        type="date"
                        className="h-7 text-xs w-36"
                        value={item.follow_up_date ? item.follow_up_date.slice(0, 10) : ""}
                        onChange={(e) => handleFollowUpChange(item.id, e.target.value)}
                      />
                    </td>
                    <td className="px-4 py-3.5">
                      <Select
                        className="w-36 text-xs py-1"
                        value={item.status}
                        onChange={(e) => handleStatusChange(item.id, e.target.value)}
                      >
                        {OUTREACH_STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </Select>
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Link href={`/cold-email/compose?draftId=${item.id}`}>
                          <Button size="sm" variant="outline">
                            <Sparkles className="h-3.5 w-3.5" /> Open
                          </Button>
                        </Link>
                        <button
                          onClick={() => setDeleteId(item.id)}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                          title="Delete outreach record"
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
        title="Delete Cold Email Outreach Record?"
        description="This permanently deletes this draft, its conversation history, and delivery logs."
        confirmLabel="Delete"
        danger
        onConfirm={handleDelete}
        onCancel={() => setDeleteId(null)}
      />
    </div>
  );
}
