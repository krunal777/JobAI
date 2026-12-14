"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Clock,
  Globe,
  Mail,
  MailCheck,
  Plus,
  Search,
  Send,
  UserCheck,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import { errorMessage, formatDate } from "@/lib/utils";
import { ColdEmailDashboardResponse, DiscoveredContact } from "@/types/resume";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Skeleton,
  useToast,
} from "@/components/ui/primitives";

const CHART_COLORS = ["#1e3a5f", "#0ea5e9", "#10b981", "#f59e0b", "#6366f1", "#64748b"];

export default function ColdEmailDashboardPage() {
  const { toast } = useToast();
  const [data, setData] = useState<ColdEmailDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);

  // Quick Contact Finder state
  const [finderOpen, setFinderOpen] = useState(false);
  const [finderCompany, setFinderCompany] = useState("");
  const [finderWebsite, setFinderWebsite] = useState("");
  const [finderCountry, setFinderCountry] = useState("");
  const [finderWeb, setFinderWeb] = useState(false);
  const [finderBusy, setFinderBusy] = useState(false);
  const [finderResults, setFinderResults] = useState<{ contacts: DiscoveredContact[]; note: string } | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .getColdEmailDashboard()
      .then((res) => {
        if (!cancelled) setData(res);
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

  const handleFindContacts = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!finderCompany.trim()) return;
    setFinderBusy(true);
    try {
      const res = await api.discoverCompanyContacts({
        company_name: finderCompany.trim(),
        website_or_domain: finderWebsite.trim(),
        country: finderCountry.trim(),
        use_web_search: finderWeb,
      });
      setFinderResults({ contacts: res.contacts, note: res.note });
      toast(res.contacts.length > 0 ? `Found ${res.contacts.length} public contact(s)` : "Contact lookup completed");
    } catch (err: unknown) {
      toast(errorMessage(err), "error");
    } finally {
      setFinderBusy(false);
    }
  };

  if (loading || !data) {
    return <Skeleton className="h-96 w-full" />;
  }

  const m = data.metrics;

  return (
    <div className="space-y-6">
      {/* Header & Quick Actions */}
      <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-5 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900">AI Cold Email Outreach</h2>
          <p className="mt-1 text-sm text-slate-600">
            Contact domestic and international companies directly using verified resume facts and explicit approval before sending.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link href="/cold-email/compose">
            <Button>
              <Plus className="h-4 w-4" /> Create New Cold Email
            </Button>
          </Link>
          <Link href="/cold-email/compose?intl=1">
            <Button variant="outline">
              <Globe className="h-4 w-4" /> Generate International Inquiry
            </Button>
          </Link>
          <Button variant="outline" onClick={() => setFinderOpen((v) => !v)}>
            <Search className="h-4 w-4" /> Find Company Email
          </Button>
          <Link href="/cold-email/profile">
            <Button variant="outline">
              <UserCheck className="h-4 w-4" /> Edit Master Email Profile
            </Button>
          </Link>
          <Link href="/cold-email/history">
            <Button variant="ghost">
              <MailCheck className="h-4 w-4" /> View Email History
            </Button>
          </Link>
        </div>
      </div>

      {/* Inline Company Contact Finder */}
      {finderOpen && (
        <Card>
          <CardHeader>
            <CardTitle>Company Contact Finder</CardTitle>
            <p className="text-xs text-slate-500 mt-0.5">
              Discovers publicly listed careers/HR/recruitment emails from official company pages. Never fabricates unverified emails.
            </p>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={handleFindContacts} className="grid grid-cols-1 gap-3 md:grid-cols-5 items-end">
              <div>
                <label className="text-xs font-medium text-slate-600">Company Name *</label>
                <Input
                  className="mt-1"
                  placeholder="e.g. Adyen"
                  value={finderCompany}
                  onChange={(e) => setFinderCompany(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Website / Domain</label>
                <Input
                  className="mt-1"
                  placeholder="e.g. adyen.com"
                  value={finderWebsite}
                  onChange={(e) => setFinderWebsite(e.target.value)}
                />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-600">Country</label>
                <Input
                  className="mt-1"
                  placeholder="e.g. Netherlands"
                  value={finderCountry}
                  onChange={(e) => setFinderCountry(e.target.value)}
                />
              </div>
              <label className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700 cursor-pointer">
                <input type="checkbox" checked={finderWeb} onChange={(e) => setFinderWeb(e.target.checked)} />
                Scan Official Pages
              </label>
              <Button type="submit" disabled={finderBusy}>
                <Search className="h-4 w-4" />
                {finderBusy ? "Searching..." : "Search Contacts"}
              </Button>
            </form>

            {finderResults && (
              <div className="space-y-2 text-xs">
                {finderResults.note && <p className="text-slate-600">{finderResults.note}</p>}
                {finderResults.contacts.map((c, idx) => (
                  <div
                    key={idx}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3"
                  >
                    <div>
                      <span className="font-semibold text-slate-900">{c.email}</span>
                      <span className="ml-2 text-slate-500">({c.category})</span>
                      <div className="text-[11px] text-slate-500">Source: {c.source_url}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="info">{c.verification_status}</Badge>
                      <Link
                        href={`/cold-email/compose?company=${encodeURIComponent(finderCompany)}&website=${encodeURIComponent(finderWebsite)}&country=${encodeURIComponent(finderCountry)}&email=${encodeURIComponent(c.email)}`}
                      >
                        <Button size="sm">Use in Cold Email</Button>
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* KPI Metrics */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4 lg:grid-cols-7">
        {[
          { label: "Companies", val: m.total_companies_contacted, icon: Globe },
          { label: "Drafted", val: m.total_emails_drafted, icon: Mail },
          { label: "Emails Sent", val: m.total_emails_sent, icon: Send },
          { label: "Follow-Ups Due", val: m.follow_ups_due, icon: Clock },
          { label: "Replies", val: m.replies_received, icon: CheckCircle2 },
          { label: "International", val: m.international_opportunities, icon: Globe },
          { label: "Open Drafts", val: m.draft_emails, icon: Mail },
        ].map((kpi) => {
          const Icon = kpi.icon;
          return (
            <Card key={kpi.label}>
              <CardContent className="p-4">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>{kpi.label}</span>
                  <Icon className="h-3.5 w-3.5 text-[#1e3a5f]" />
                </div>
                <div className="mt-1.5 text-2xl font-bold text-slate-900">{kpi.val}</div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Emails Drafted & Sent Over Time</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.emails_over_time}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="drafted" name="Drafted" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="sent" name="Sent" fill="#1e3a5f" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Outreach by Country & Status</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-4 h-64">
            <div className="h-full">
              <div className="text-xs font-semibold text-slate-600 mb-1 text-center">By Country</div>
              <ResponsiveContainer width="100%" height="90%">
                <PieChart>
                  <Pie data={data.charts.outreach_by_country} dataKey="value" nameKey="name" outerRadius={68}>
                    {data.charts.outreach_by_country.map((_, idx) => (
                      <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div className="h-full">
              <div className="text-xs font-semibold text-slate-600 mb-1 text-center">By Role</div>
              <ResponsiveContainer width="100%" height="90%">
                <PieChart>
                  <Pie data={data.charts.outreach_by_role} dataKey="value" nameKey="name" outerRadius={68}>
                    {data.charts.outreach_by_role.map((_, idx) => (
                      <Cell key={idx} fill={CHART_COLORS[(idx + 2) % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Recent Outreach Activity */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Recent Outreach Activity</CardTitle>
          <Link href="/cold-email/history" className="text-xs font-medium text-[#1e3a5f] hover:underline">
            View full tracker
          </Link>
        </CardHeader>
        <CardContent className="divide-y divide-slate-100">
          {data.recent_activity.length === 0 ? (
            <p className="text-xs text-slate-500 py-4 text-center">
              No cold email drafts yet. Click &ldquo;Create New Cold Email&rdquo; to generate personalized outreach.
            </p>
          ) : (
            data.recent_activity.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-3 first:pt-0 last:pb-0">
                <div>
                  <Link href={`/cold-email/compose?draftId=${item.id}`} className="text-sm font-semibold text-slate-900 hover:text-[#1e3a5f]">
                    {item.company_name} — {item.target_role}
                  </Link>
                  <p className="text-xs text-slate-500">
                    {item.recipient_email || "No recipient yet"} • {item.company_country || "Unspecified"} • {formatDate(item.updated_at)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {item.relocation_enabled && <Badge variant="info">International Relocation</Badge>}
                  <Badge variant={item.status === "Sent" ? "success" : "default"}>{item.status}</Badge>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
