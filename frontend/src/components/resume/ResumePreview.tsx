"use client";

import React from "react";
import { StructuredResumeData, TemplateConfig } from "@/types/resume";

export function ResumePreview({
  data,
  templateName = "modern_professional",
  config,
}: {
  data: StructuredResumeData;
  templateName?: string;
  config?: Partial<TemplateConfig>;
}) {
  const accent = config?.accent_color || "#1e3a5f";
  const fontSize = config?.font_size || 10;
  const lineSpacing = config?.line_spacing || 1.25;
  const isCentered = templateName === "executive_professional";
  const isMinimal = templateName === "minimal_ats";
  const fontFamily =
    config?.font?.toLowerCase().includes("times") ||
    config?.font?.toLowerCase().includes("georgia") ||
    templateName === "senior_developer" ||
    templateName === "executive_professional"
      ? "Georgia, 'Times New Roman', serif"
      : "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";

  const order = config?.section_order || [
    "summary",
    "skills",
    "experience",
    "projects",
    "education",
    "certifications",
  ];

  const pi = data.personal_info || {
    full_name: "",
    email: "",
    phone: "",
    location: "",
    linkedin: "",
    portfolio: "",
    github: "",
  };
  const prof = data.profile || { headline: "", summary: "", years_of_experience: null };
  const ts = data.technical_skills || {
    programming_languages: [],
    frameworks: [],
    libraries: [],
    tools: [],
    databases: [],
    cloud_technologies: [],
    other: [],
  };

  const contactItems = [pi.email, pi.phone, pi.location, pi.linkedin, pi.github, pi.portfolio].filter(Boolean);

  const sectionHeadingStyle: React.CSSProperties = {
    color: isMinimal ? "#111827" : accent,
    borderBottom: `1px solid ${isMinimal ? "#d1d5db" : "#cbd5e1"}`,
    fontSize: `${fontSize + 1}px`,
  };

  return (
    <div
      className="mx-auto w-full max-w-[790px] rounded-lg border border-slate-200 bg-white shadow-sm text-slate-900"
      style={{
        fontFamily,
        fontSize: `${fontSize + 1.5}px`,
        lineHeight: lineSpacing,
        paddingTop: `${(config?.margin_top ?? 0.6) * 36}px`,
        paddingBottom: `${(config?.margin_bottom ?? 0.6) * 36}px`,
        paddingLeft: `${(config?.margin_left ?? 0.65) * 40}px`,
        paddingRight: `${(config?.margin_right ?? 0.65) * 40}px`,
      }}
    >
      {/* Header */}
      <div
        className={isCentered ? "text-center pb-3 mb-3" : "pb-3 mb-3"}
        style={{ borderBottom: `2px solid ${isMinimal ? "#111827" : accent}` }}
      >
        <div
          className="font-bold tracking-tight"
          style={{
            fontSize: `${fontSize + 10}px`,
            color: isMinimal ? "#111827" : accent,
          }}
        >
          {pi.full_name || "Candidate Name"}
        </div>
        {prof.headline && (
          <div className="text-slate-700 font-medium mt-0.5" style={{ fontSize: `${fontSize + 2}px` }}>
            {prof.headline}
          </div>
        )}
        {contactItems.length > 0 && (
          <div className="mt-1 flex flex-wrap gap-x-2 gap-y-0.5 text-slate-600 justify-start"
               style={{ justifyContent: isCentered ? "center" : "flex-start", fontSize: `${fontSize}px` }}>
            {contactItems.join("  |  ")}
          </div>
        )}
      </div>

      {/* Dynamic Sections */}
      <div className="space-y-4">
        {order.map((sec) => {
          if (sec === "summary" && prof.summary) {
            return (
              <section key={sec}>
                <h4 className="font-bold uppercase tracking-wider pb-1 mb-1.5" style={sectionHeadingStyle}>
                  Professional Summary
                </h4>
                <p className="text-slate-800">{prof.summary}</p>
              </section>
            );
          }

          if (sec === "skills") {
            const groups = [
              ["Languages", ts.programming_languages],
              ["Frameworks", ts.frameworks],
              ["Libraries", ts.libraries],
              ["Databases", ts.databases],
              ["Cloud & DevOps", ts.cloud_technologies],
              ["Tools", ts.tools],
              ["Other", ts.other],
            ].filter(([, arr]) => Array.isArray(arr) && arr.length > 0);
            if (groups.length === 0) return null;
            return (
              <section key={sec}>
                <h4 className="font-bold uppercase tracking-wider pb-1 mb-1.5" style={sectionHeadingStyle}>
                  Technical Skills
                </h4>
                <div className="space-y-1">
                    {groups.map(([lbl, arr]) => {
                      const cleanArr = (arr as string[]).filter(
                        (item) => !/^(?:page\s+\d+(?:\s+of\s+\d+)?|\d+\s*\/\s*\d+)$/i.test(item.trim())
                      );
                      if (cleanArr.length === 0) return null;
                      return (
                        <div key={lbl as string}>
                          <span className="font-semibold text-slate-900">{lbl as string}: </span>
                          <span className="text-slate-800">{cleanArr.join(", ")}</span>
                        </div>
                      );
                    })}
                </div>
              </section>
            );
          }

          if (sec === "experience" && data.work_experience?.length > 0) {
            return (
              <section key={sec}>
                <h4 className="font-bold uppercase tracking-wider pb-1 mb-2" style={sectionHeadingStyle}>
                  Work Experience
                </h4>
                <div className="space-y-3">
                  {data.work_experience.map((exp, idx) => (
                    <div key={exp.id || idx}>
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <div className="font-semibold text-slate-900">
                          {exp.job_title} <span className="font-normal text-slate-600">— {exp.company}</span>
                          {exp.location ? <span className="font-normal text-slate-500"> ({exp.location})</span> : null}
                        </div>
                        <div className="text-xs text-slate-500">
                          {[exp.start_date, exp.end_date].filter(Boolean).join(" – ")}
                        </div>
                      </div>
                      <ul className="mt-1 list-disc pl-5 space-y-0.5 text-slate-800">
                        {[...(exp.achievements || []), ...(exp.responsibilities || [])].map((b, bi) => (
                          <li key={bi}>{b}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </section>
            );
          }

          if (sec === "projects" && data.projects?.length > 0) {
            return (
              <section key={sec}>
                <h4 className="font-bold uppercase tracking-wider pb-1 mb-2" style={sectionHeadingStyle}>
                  Projects
                </h4>
                <div className="space-y-2.5">
                  {data.projects.map((p, idx) => (
                    <div key={p.id || idx}>
                      <div className="font-semibold text-slate-900">
                        {p.name}
                        {p.technologies?.length ? (
                          <span className="font-normal text-slate-500"> ({p.technologies.join(", ")})</span>
                        ) : null}
                      </div>
                      {p.description && <p className="text-slate-800 mt-0.5">{p.description}</p>}
                      {p.contributions?.length > 0 && (
                        <ul className="mt-0.5 list-disc pl-5 space-y-0.5 text-slate-800">
                          {p.contributions.map((c, ci) => (
                            <li key={ci}>{c}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            );
          }

          if (sec === "education" && data.education?.length > 0) {
            return (
              <section key={sec}>
                <h4 className="font-bold uppercase tracking-wider pb-1 mb-1.5" style={sectionHeadingStyle}>
                  Education
                </h4>
                <div className="space-y-1">
                  {data.education
                    .filter(
                      (edu) =>
                        !/^(?:page\s+\d+(?:\s+of\s+\d+)?|\d+\s*\/\s*\d+)$/i.test((edu.degree || "").trim())
                    )
                    .map((edu, idx) => (
                      <div key={edu.id || idx} className="flex justify-between gap-2">
                        <span>
                          <span className="font-semibold">{edu.degree}</span>
                          {edu.field_of_study ? ` in ${edu.field_of_study}` : ""}
                          {edu.institution ? ` — ${edu.institution}` : ""}
                        </span>
                        <span className="text-slate-500 text-xs">{edu.graduation_year}</span>
                      </div>
                    ))}
                </div>
              </section>
            );
          }

          if (sec === "certifications" && data.certifications?.length > 0) {
            return (
              <section key={sec}>
                <h4 className="font-bold uppercase tracking-wider pb-1 mb-1.5" style={sectionHeadingStyle}>
                  Certifications
                </h4>
                <ul className="list-disc pl-5 space-y-0.5">
                  {data.certifications.map((c, idx) => (
                    <li key={idx}>
                      {[c.name, c.issuer, c.date].filter(Boolean).join(" — ")}
                    </li>
                  ))}
                </ul>
              </section>
            );
          }

          return null;
        })}
      </div>
    </div>
  );
}
