"use client";

import React, { useEffect, useState } from "react";
import { BookOpen, CheckCircle2, ExternalLink, Globe, Lightbulb, Search, Sparkles, WifiOff } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage, formatDate } from "@/lib/utils";
import { CareerRecommendationsResponse, MarketInsight } from "@/types/resume";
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

export default function MarketInsightsPage() {
  const { toast } = useToast();
  const [insights, setInsights] = useState<MarketInsight[]>([]);
  const [career, setCareer] = useState<CareerRecommendationsResponse | null>(null);
  const [targetRole, setTargetRole] = useState("Senior Full Stack Engineer");
  const [industry, setIndustry] = useState("Software & SaaS");
  const [useWeb, setUseWeb] = useState(false);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([api.listMarketInsights(), api.getCareerRecommendations(), api.getSettings()])
      .then(([ins, car, cfg]) => {
        if (cancelled) return;
        setInsights(ins);
        setCareer(car);
        setUseWeb(Boolean(cfg.enable_market_research));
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

  const handleResearch = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    try {
      const res = await api.runMarketResearch({
        target_role: targetRole,
        industry,
        use_web_search: useWeb,
      });
      setInsights((prev) => [res, ...prev]);
      toast(`Market intelligence updated (${res.research_mode} mode)`);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setRunning(false);
    }
  };

  const active = insights[0];

  if (loading) {
    return <Skeleton className="h-96 w-full" />;
  }

  return (
    <div className="space-y-6">
      {/* Research Form */}
      <Card>
        <CardHeader>
          <CardTitle>Job Market Intelligence & Career Roadmap</CardTitle>
          <p className="text-xs text-slate-500 mt-0.5">
            Market insights never automatically add unverified skills to your resume. Offline benchmarks work without internet access.
          </p>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleResearch} className="flex flex-col gap-3 lg:flex-row lg:items-end">
            <div className="flex-1">
              <label className="text-xs font-medium text-slate-600">Target Role</label>
              <Input
                className="mt-1"
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                required
              />
            </div>
            <div className="flex-1">
              <label className="text-xs font-medium text-slate-600">Industry</label>
              <Input
                className="mt-1"
                value={industry}
                onChange={(e) => setIndustry(e.target.value)}
              />
            </div>
            <label className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={useWeb}
                onChange={(e) => setUseWeb(e.target.checked)}
              />
              {useWeb ? <Globe className="h-3.5 w-3.5 text-emerald-600" /> : <WifiOff className="h-3.5 w-3.5 text-slate-400" />}
              Enable Web Search
            </label>
            <Button type="submit" disabled={running}>
              <Search className="h-4 w-4" />
              {running ? "Researching..." : "Analyze Market"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {active && (
        <>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>
                  {active.target_role} — {active.industry}
                </CardTitle>
                <p className="text-xs text-slate-500 mt-0.5">
                  Research Date: {formatDate(active.research_date)} • Mode: {active.research_mode}
                </p>
              </div>
              <Badge variant={active.research_mode === "online" ? "success" : "navy"} className="capitalize">
                {active.research_mode} Mode
              </Badge>
            </CardHeader>
            <CardContent className="space-y-5">
              <p className="text-sm text-slate-700">{active.market_relevance_summary}</p>

              {/* Strict 3-way distinction */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4">
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-emerald-800 mb-2">
                    <CheckCircle2 className="h-4 w-4" /> Skills You Already Possess
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {active.possessed_skills.length === 0 ? (
                      <span className="text-xs text-slate-500">None matched directly</span>
                    ) : (
                      active.possessed_skills.map((s, i) => (
                        <Badge key={i} variant="success">
                          {s}
                        </Badge>
                      ))
                    )}
                  </div>
                </div>

                <div className="rounded-xl border border-amber-200 bg-amber-50/40 p-4">
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-amber-800 mb-2">
                    <Sparkles className="h-4 w-4" /> Possessed, Under-Described
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {active.under_described_skills.length === 0 ? (
                      <span className="text-xs text-slate-500">No under-described skills flagged</span>
                    ) : (
                      active.under_described_skills.map((s, i) => (
                        <Badge key={i} variant="warning">
                          {s}
                        </Badge>
                      ))
                    )}
                  </div>
                </div>

                <div className="rounded-xl border border-rose-200 bg-rose-50/40 p-4">
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-rose-800 mb-2">
                    <BookOpen className="h-4 w-4" /> Skills to Learn (Do Not Fabricate)
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {active.missing_from_master.length === 0 ? (
                      <span className="text-xs text-slate-500">No major gaps detected</span>
                    ) : (
                      active.missing_from_master.map((s, i) => (
                        <Badge key={i} variant="danger">
                          {s}
                        </Badge>
                      ))
                    )}
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Learning Priority & Career Progression */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Recommended Learning Priorities</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {active.recommended_learning.map((item, i) => (
                  <div key={i} className="flex items-start justify-between gap-3 rounded-lg border border-slate-100 p-3 text-xs">
                    <div>
                      <div className="font-semibold text-slate-900">{item.skill}</div>
                      <p className="text-slate-600 mt-0.5">{item.reason}</p>
                    </div>
                    <Badge
                      variant={
                        item.priority === "High Priority"
                          ? "danger"
                          : item.priority === "Medium Priority"
                            ? "warning"
                            : "default"
                      }
                      className="shrink-0"
                    >
                      {item.priority}
                    </Badge>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Portfolio Projects & Matching Job Titles</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div>
                  <div className="font-semibold text-slate-700 mb-1.5">Matching Job Titles</div>
                  <div className="flex flex-wrap gap-1.5">
                    {active.matching_job_titles.map((t, i) => (
                      <Badge key={i} variant="navy">
                        {t}
                      </Badge>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="font-semibold text-slate-700 mb-1.5 flex items-center gap-1.5">
                    <Lightbulb className="h-3.5 w-3.5 text-amber-600" /> Recommended Portfolio Projects
                  </div>
                  <ul className="list-disc pl-4 space-y-1.5 text-slate-600">
                    {active.portfolio_project_suggestions.map((p, i) => (
                      <li key={i}>{p}</li>
                    ))}
                  </ul>
                </div>

                <div>
                  <div className="font-semibold text-slate-700 mb-1.5">Career Progression Opportunities</div>
                  <ul className="list-disc pl-4 space-y-1 text-slate-600">
                    {active.career_progression.map((cp, i) => (
                      <li key={i}>{cp}</li>
                    ))}
                  </ul>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Sources */}
          <Card>
            <CardHeader>
              <CardTitle>Research Sources & Dates</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {active.sources.map((src, i) => (
                <div key={i} className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1 rounded-lg border border-slate-100 p-3">
                  <div>
                    <div className="font-semibold text-slate-900">{src.title}</div>
                    {src.snippet && <p className="text-slate-500 mt-0.5">{src.snippet}</p>}
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <span className="text-slate-400">{formatDate(src.retrieved_at)}</span>
                    {src.url && src.url.startsWith("http") && (
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-[#1e3a5f] hover:underline"
                      >
                        Source <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </>
      )}

      {career && career.skill_profiles?.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Skill Profile Matrix</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3 text-xs">
            {career.skill_profiles.slice(0, 9).map((sp, i: number) => (
              <div key={i} className="rounded-lg border border-slate-200 p-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900">{sp.skill_name}</span>
                  <Badge variant={sp.status === "possessed" ? "success" : sp.status === "under_described" ? "warning" : "info"}>
                    {sp.status.replace(/_/g, " ")}
                  </Badge>
                </div>
                <p className="mt-1 text-slate-600">{sp.recommendation}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
