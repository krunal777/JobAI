"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Globe, Save, ShieldAlert } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/utils";
import { MasterEmailProfile } from "@/types/resume";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Skeleton,
  Textarea,
  useToast,
} from "@/components/ui/primitives";

export default function MasterEmailProfilePage() {
  const { toast } = useToast();
  const [profile, setProfile] = useState<MasterEmailProfile | null>(null);
  const [approvedCheck, setApprovedCheck] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .getMasterEmailProfile()
      .then((res) => {
        if (cancelled) return;
        setProfile(res);
        setApprovedCheck(Boolean(res.is_approved));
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

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    if (!approvedCheck) {
      toast("Please confirm and approve your profile details before saving.", "error");
      return;
    }
    setSaving(true);
    try {
      const saved = await api.saveMasterEmailProfile({ ...profile, is_approved: true });
      setProfile(saved);
      toast("Master Cold Email Profile saved and approved!");
    } catch (err: unknown) {
      toast(errorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  };

  if (loading || !profile) {
    return <Skeleton className="h-96 w-full" />;
  }

  return (
    <form onSubmit={handleSave} className="space-y-6 max-w-5xl">
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-xl font-bold text-slate-900">Master Cold Email Profile</h2>
            <Badge variant={profile.is_approved ? "success" : "warning"}>
              {profile.is_approved ? "Approved & Saved" : "Prefilled from Master Resume — Review Required"}
            </Badge>
          </div>
          <p className="mt-1 text-xs text-slate-600">
            Reusable across all outreach campaigns. AI never claims work authorization, visa eligibility, or sponsorship approval automatically.
          </p>
        </div>
        <Button type="submit" disabled={saving}>
          <Save className="h-4 w-4" />
          {saving ? "Saving..." : "Approve & Save Profile"}
        </Button>
      </div>

      {/* Personal Information */}
      <Card>
        <CardHeader>
          <CardTitle>Personal Information</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
          {(
            [
              ["full_name", "Full Name"],
              ["professional_email", "Professional Email"],
              ["phone_number", "Phone Number"],
              ["current_location", "Current City / Location"],
              ["country", "Current Country"],
              ["linkedin_url", "LinkedIn URL"],
              ["portfolio_url", "Portfolio URL"],
              ["github_url", "GitHub URL"],
            ] as const
          ).map(([field, label]) => (
            <div key={field}>
              <label className="font-medium text-slate-600">{label}</label>
              <Input
                className="mt-1"
                value={profile[field] || ""}
                onChange={(e) => setProfile({ ...profile, [field]: e.target.value })}
              />
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Professional Information */}
      <Card>
        <CardHeader>
          <CardTitle>Professional Information</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4 text-xs">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label className="font-medium text-slate-600">Current Professional Title</label>
              <Input
                className="mt-1"
                value={profile.current_title}
                onChange={(e) => setProfile({ ...profile, current_title: e.target.value })}
              />
            </div>
            <div>
              <label className="font-medium text-slate-600">Years of Experience</label>
              <Input
                type="number"
                step="0.5"
                className="mt-1"
                value={profile.years_of_experience ?? ""}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    years_of_experience: e.target.value ? Number(e.target.value) : null,
                  })
                }
              />
            </div>
          </div>

          <div>
            <label className="font-medium text-slate-600">Professional Summary</label>
            <Textarea
              rows={3}
              className="mt-1"
              value={profile.professional_summary}
              onChange={(e) => setProfile({ ...profile, professional_summary: e.target.value })}
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="font-medium text-slate-600">Main Technical Skills (comma-separated)</label>
              <Input
                className="mt-1"
                value={profile.main_technical_skills.join(", ")}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    main_technical_skills: e.target.value.split(",").map((s) => s.trim()).filter(Boolean),
                  })
                }
              />
            </div>
            <div>
              <label className="font-medium text-slate-600">Preferred Job Titles (comma-separated)</label>
              <Input
                className="mt-1"
                value={profile.preferred_job_titles.join(", ")}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    preferred_job_titles: e.target.value.split(",").map((s) => s.trim()).filter(Boolean),
                  })
                }
              />
            </div>
          </div>

          <div>
            <label className="font-medium text-slate-600">Key Achievements (one per line)</label>
            <Textarea
              rows={3}
              className="mt-1"
              value={profile.key_achievements.join("\n")}
              onChange={(e) =>
                setProfile({
                  ...profile,
                  key_achievements: e.target.value.split("\n").filter((l) => l.trim() !== ""),
                })
              }
            />
          </div>
        </CardContent>
      </Card>

      {/* Job & International Relocation Preferences */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Job Preferences</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2.5">
              {(
                [
                  ["remote_opportunities", "Remote opportunities"],
                  ["relocation_opportunities", "Relocation opportunities"],
                  ["full_time_opportunities", "Full-time opportunities"],
                  ["contract_opportunities", "Contract opportunities"],
                ] as const
              ).map(([field, label]) => (
                <label key={field} className="flex items-center gap-2 rounded-lg border border-slate-200 p-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(profile[field])}
                    onChange={(e) => setProfile({ ...profile, [field]: e.target.checked })}
                  />
                  <span>{label}</span>
                </label>
              ))}
            </div>
            <div>
              <label className="font-medium text-slate-600">Preferred Industries (comma-separated)</label>
              <Input
                className="mt-1"
                value={profile.preferred_industries.join(", ")}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    preferred_industries: e.target.value.split(",").map((s) => s.trim()).filter(Boolean),
                  })
                }
              />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Globe className="h-4 w-4 text-[#1e3a5f]" />
              Relocation Preferences
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="space-y-2">
              {(
                [
                  ["currently_based_in_india", "Currently based in India"],
                  ["open_to_international_relocation", "Open to international relocation"],
                  ["open_to_employer_sponsored_visa", "Open to employer-sponsored visa opportunities"],
                  ["open_to_relocation_assistance", "Open to relocation assistance"],
                  ["willing_to_relocate", "Willing to relocate for suitable opportunities"],
                ] as const
              ).map(([field, label]) => (
                <label key={field} className="flex items-center gap-2 rounded-lg border border-slate-200 p-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(profile[field])}
                    onChange={(e) => setProfile({ ...profile, [field]: e.target.checked })}
                  />
                  <span>{label}</span>
                </label>
              ))}
            </div>

            <div>
              <label className="font-medium text-slate-600">Preferred Destination Countries (comma-separated)</label>
              <Input
                className="mt-1"
                value={profile.preferred_destination_countries.join(", ")}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    preferred_destination_countries: e.target.value.split(",").map((s) => s.trim()).filter(Boolean),
                  })
                }
              />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Explicit Approval Bar */}
      <Card className="border-amber-200 bg-amber-50/40">
        <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <label className="flex items-start gap-2.5 text-xs text-slate-800 cursor-pointer">
            <input
              type="checkbox"
              className="mt-0.5 h-4 w-4 accent-[#1e3a5f]"
              checked={approvedCheck}
              onChange={(e) => setApprovedCheck(e.target.checked)}
            />
            <span>
              <strong className="inline-flex items-center gap-1">
                <ShieldAlert className="h-3.5 w-3.5 text-amber-600" /> I confirm these details and relocation preferences are accurate.
              </strong>{" "}
              AI will never claim work authorization or visa sponsorship eligibility beyond what is confirmed here.
            </span>
          </label>
          <Button type="submit" disabled={saving || !approvedCheck}>
            <CheckCircle2 className="h-4 w-4" />
            Save Approved Profile
          </Button>
        </CardContent>
      </Card>
    </form>
  );
}
