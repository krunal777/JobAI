"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, Download, Mail, RefreshCw, Save, Upload, XCircle } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/utils";
import { AISettingsResponse, EmailProviderSettingsResponse } from "@/types/resume";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Select,
  Skeleton,
  useToast,
} from "@/components/ui/primitives";

export default function SettingsPage() {
  const { toast } = useToast();
  const [settings, setSettings] = useState<AISettingsResponse | null>(null);
  const [emailSettings, setEmailSettings] = useState<EmailProviderSettingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savingEmail, setSavingEmail] = useState(false);
  const [testingOllama, setTestingOllama] = useState(false);

  const loadSettings = async () => {
    try {
      const [s, es] = await Promise.all([api.getSettings(), api.getEmailProviderSettings()]);
      setSettings(s);
      setEmailSettings(es);
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    Promise.all([api.getSettings(), api.getEmailProviderSettings()])
      .then(([s, es]) => {
        if (!cancelled) {
          setSettings(s);
          setEmailSettings(es);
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

  const handleSave = async () => {
    if (!settings) return;
    setSaving(true);
    try {
      const updated = await api.updateSettings({
        provider: settings.provider,
        ollama_base_url: settings.ollama_base_url,
        ollama_model: settings.ollama_model,
        openai_model: settings.openai_model,
        enable_market_research: settings.enable_market_research,
        default_optimization_mode: settings.default_optimization_mode,
        default_template: settings.default_template,
      });
      setSettings(updated);
      toast("Settings saved locally");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setSaving(false);
    }
  };

  const handleTestOllama = async () => {
    if (!settings) return;
    setTestingOllama(true);
    try {
      const status = await api.testOllama(settings.ollama_base_url);
      setSettings({ ...settings, ollama_status: status });
      if (status.connected) {
        toast(`Ollama connected (${status.models.length} model(s) found)`);
      } else {
        toast("Ollama not reachable — Local Smart Engine fallback remains active", "info");
      }
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    } finally {
      setTestingOllama(false);
    }
  };

  const handleExportBackup = async () => {
    try {
      const backup = await api.downloadBackup();
      const blob = new Blob([JSON.stringify(backup, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `ai_resume_studio_backup_${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast("Local backup downloaded");
    } catch (e: unknown) {
      toast(errorMessage(e), "error");
    }
  };

  const handleRestoreBackup = async (file: File) => {
    try {
      const text = await file.text();
      const json = JSON.parse(text) as Record<string, unknown>;
      const res = await api.restoreBackup(json);
      toast(`Restored ${res.summary.master_resumes} master resume(s) and ${res.summary.jobs} job(s)`);
      await loadSettings();
    } catch (e: unknown) {
      toast(`Restore failed: ${errorMessage(e)}`, "error");
    }
  };

  if (loading || !settings) {
    return <Skeleton className="h-96 w-full" />;
  }

  return (
    <div className="space-y-6 max-w-4xl">
      {/* AI Provider Configuration */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Cpu className="h-5 w-5 text-[#1e3a5f]" />
              AI Provider Architecture
            </CardTitle>
            <p className="text-xs text-slate-500 mt-0.5">
              Prompt Version: {settings.prompt_version} • Switch providers without changing application logic.
            </p>
          </div>
          <Button onClick={handleSave} disabled={saving}>
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Save Settings"}
          </Button>
        </CardHeader>
        <CardContent className="space-y-5 text-sm">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="text-xs font-medium text-slate-600">Active AI Provider</label>
              <Select
                className="mt-1"
                value={settings.provider}
                onChange={(e) =>
                  setSettings({ ...settings, provider: e.target.value as "ollama" | "openai" | "local_smart" })
                }
              >
                <option value="ollama">Ollama (Local LLM + Automatic Safe Fallback)</option>
                <option value="local_smart">Local Smart Engine (100% Offline Deterministic)</option>
                <option value="openai">OpenAI API (Optional External Cloud)</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600">Default Optimization Mode</label>
              <Select
                className="mt-1"
                value={settings.default_optimization_mode}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    default_optimization_mode: e.target.value as "conservative" | "balanced" | "aggressive",
                  })
                }
              >
                <option value="conservative">Conservative</option>
                <option value="balanced">Balanced</option>
                <option value="aggressive">Aggressive</option>
              </Select>
            </div>
          </div>

          {/* Ollama Config */}
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase text-slate-700">Local Ollama Configuration</span>
              {settings.ollama_status?.connected ? (
                <Badge variant="success">
                  <CheckCircle2 className="h-3 w-3" /> Connected
                </Badge>
              ) : (
                <Badge variant="warning">
                  <XCircle className="h-3 w-3" /> Offline (Fallback Ready)
                </Badge>
              )}
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-slate-600">Ollama Base URL</label>
                <Input
                  className="mt-1 bg-white"
                  value={settings.ollama_base_url}
                  onChange={(e) => setSettings({ ...settings, ollama_base_url: e.target.value })}
                />
              </div>
              <div className="flex items-end">
                <Button variant="outline" className="w-full" onClick={handleTestOllama} disabled={testingOllama}>
                  <RefreshCw className="h-3.5 w-3.5" />
                  {testingOllama ? "Testing..." : "Test Connection"}
                </Button>
              </div>
            </div>

            <div>
              <label className="text-xs font-medium text-slate-600">Ollama Model</label>
              {settings.ollama_status?.models?.length > 0 ? (
                <Select
                  className="mt-1 bg-white"
                  value={settings.ollama_model}
                  onChange={(e) => setSettings({ ...settings, ollama_model: e.target.value })}
                >
                  {settings.ollama_status.models.map((m: string) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </Select>
              ) : (
                <Input
                  className="mt-1 bg-white"
                  value={settings.ollama_model}
                  onChange={(e) => setSettings({ ...settings, ollama_model: e.target.value })}
                  placeholder="e.g. llama3.1:8b"
                />
              )}
            </div>
          </div>

          {/* OpenAI Status */}
          <div className="rounded-xl border border-slate-200 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase text-slate-700">Optional OpenAI Integration</span>
              <Badge variant={settings.openai_configured ? "success" : "default"}>
                {settings.openai_configured ? "OPENAI_API_KEY Set in .env" : "Not Configured (Offline Safe)"}
              </Badge>
            </div>
            <p className="text-xs text-slate-500">
              API keys are never exposed in frontend code and must be configured in your server-side `.env` file.
            </p>
          </div>

          {/* Market Research Privacy Toggle */}
          <div className="flex items-center justify-between rounded-xl border border-slate-200 p-4">
            <div>
              <div className="text-sm font-semibold text-slate-900">Enable Online Market Research</div>
              <p className="text-xs text-slate-500">
                Disable this to keep the entire application 100% offline with zero external requests.
              </p>
            </div>
            <input
              type="checkbox"
              className="h-4 w-4 accent-[#1e3a5f]"
              checked={settings.enable_market_research}
              onChange={(e) => setSettings({ ...settings, enable_market_research: e.target.checked })}
            />
          </div>
        </CardContent>
      </Card>

      {/* SMTP Email Provider Configuration */}
      {emailSettings && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Mail className="h-5 w-5 text-[#1e3a5f]" />
                Email Sending Provider (SMTP)
              </CardTitle>
              <p className="text-xs text-slate-500 mt-0.5">
                SMTP_PASSWORD is read strictly from server environment variables (.env) and never exposed in frontend code.
              </p>
            </div>
            <Button
              disabled={savingEmail}
              onClick={async () => {
                setSavingEmail(true);
                try {
                  const updated = await api.updateEmailProviderSettings({
                    provider_type: emailSettings.provider_type,
                    smtp_host: emailSettings.smtp_host,
                    smtp_port: Number(emailSettings.smtp_port),
                    smtp_username: emailSettings.smtp_username,
                    smtp_from_email: emailSettings.smtp_from_email,
                    smtp_from_name: emailSettings.smtp_from_name,
                    smtp_use_tls: emailSettings.smtp_use_tls,
                    default_follow_up_days: Number(emailSettings.default_follow_up_days),
                  });
                  setEmailSettings(updated);
                  toast("Email provider settings saved");
                } catch (e: unknown) {
                  toast(errorMessage(e), "error");
                } finally {
                  setSavingEmail(false);
                }
              }}
            >
              <Save className="h-4 w-4" />
              {savingEmail ? "Saving..." : "Save SMTP Settings"}
            </Button>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="flex flex-wrap gap-2">
              <Badge variant={emailSettings.smtp_ready ? "success" : "warning"}>
                {emailSettings.smtp_ready ? "SMTP Provider Ready" : "SMTP Not Configured (Draft / Mailto Mode Active)"}
              </Badge>
              <Badge variant={emailSettings.smtp_password_configured ? "success" : "default"}>
                {emailSettings.smtp_password_configured ? "SMTP_PASSWORD Set in .env" : "SMTP_PASSWORD Not Set"}
              </Badge>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label className="font-medium text-slate-600">SMTP Host</label>
                <Input
                  className="mt-1"
                  placeholder="smtp.gmail.com"
                  value={emailSettings.smtp_host}
                  onChange={(e) => setEmailSettings({ ...emailSettings, smtp_host: e.target.value })}
                />
              </div>
              <div>
                <label className="font-medium text-slate-600">SMTP Port</label>
                <Input
                  type="number"
                  className="mt-1"
                  value={emailSettings.smtp_port}
                  onChange={(e) => setEmailSettings({ ...emailSettings, smtp_port: Number(e.target.value) })}
                />
              </div>
              <div>
                <label className="font-medium text-slate-600">SMTP Username</label>
                <Input
                  className="mt-1"
                  value={emailSettings.smtp_username}
                  onChange={(e) => setEmailSettings({ ...emailSettings, smtp_username: e.target.value })}
                />
              </div>
              <div>
                <label className="font-medium text-slate-600">From Email</label>
                <Input
                  className="mt-1"
                  value={emailSettings.smtp_from_email}
                  onChange={(e) => setEmailSettings({ ...emailSettings, smtp_from_email: e.target.value })}
                />
              </div>
              <div>
                <label className="font-medium text-slate-600">From Name</label>
                <Input
                  className="mt-1"
                  value={emailSettings.smtp_from_name}
                  onChange={(e) => setEmailSettings({ ...emailSettings, smtp_from_name: e.target.value })}
                />
              </div>
              <div>
                <label className="font-medium text-slate-600">Default Follow-Up (days)</label>
                <Input
                  type="number"
                  className="mt-1"
                  value={emailSettings.default_follow_up_days}
                  onChange={(e) =>
                    setEmailSettings({ ...emailSettings, default_follow_up_days: Number(e.target.value) })
                  }
                />
              </div>
            </div>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={emailSettings.smtp_use_tls}
                onChange={(e) => setEmailSettings({ ...emailSettings, smtp_use_tls: e.target.checked })}
              />
              <span>Use STARTTLS (Recommended for port 587)</span>
            </label>
          </CardContent>
        </Card>
      )}

      {/* Local Data Backup & Restore */}
      <Card>
        <CardHeader>
          <CardTitle>Local Data Backup & Restore</CardTitle>
          <p className="text-xs text-slate-500 mt-0.5">
            Export your SQLite master resumes, jobs, ATS reports, and tailored versions into a portable JSON file.
          </p>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button variant="outline" onClick={handleExportBackup}>
            <Download className="h-4 w-4" /> Export Full Local Backup (.json)
          </Button>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50">
            <Upload className="h-4 w-4" />
            Restore from Backup (.json)
            <input
              type="file"
              accept=".json"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleRestoreBackup(f);
                e.target.value = "";
              }}
            />
          </label>
        </CardContent>
      </Card>
    </div>
  );
}
