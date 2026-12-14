import copy
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from app.ai.prompts import PROMPTS, sanitize_untrusted_text
from app.ai.provider import AIProvider, LocalSmartProvider
from app.services.skills_taxonomy import flatten_technical_skills

DOMESTIC_COUNTRY_ALIASES = {"india", "in", "bharat"}


def evaluate_relocation_intelligence(
    company_country: str,
    profile_data: Dict[str, Any],
    user_override: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    Determine whether international relocation messaging should be included:
    - Unknown country -> requires confirmation before generating relocation messaging.
    - India -> domestic inquiry, relocation_enabled = False.
    - Outside India -> relocation_enabled = True if supported by user profile (and not disabled by user_override).
    """
    country_clean = (company_country or "").strip()
    if not country_clean:
        return {
            "status": "unknown_country",
            "requires_country_confirmation": True,
            "relocation_enabled": False,
            "is_international": False,
            "reason": "Company country is unknown. Please confirm the company's country before generating relocation-specific messaging.",
        }

    is_domestic = country_clean.lower() in DOMESTIC_COUNTRY_ALIASES
    if is_domestic:
        return {
            "status": "domestic",
            "requires_country_confirmation": False,
            "relocation_enabled": False,
            "is_international": False,
            "reason": f"Company is in {country_clean} (domestic); international relocation messaging excluded.",
        }

    if user_override is False:
        return {
            "status": "disabled_by_user",
            "requires_country_confirmation": False,
            "relocation_enabled": False,
            "is_international": True,
            "reason": f"Company is international ({country_clean}), but relocation messaging was disabled for this email.",
        }

    open_reloc = bool(
        profile_data.get("open_to_international_relocation", True)
        and profile_data.get("willing_to_relocate", True)
    )
    if not open_reloc:
        return {
            "status": "not_open_in_profile",
            "requires_country_confirmation": False,
            "relocation_enabled": False,
            "is_international": True,
            "reason": "Relocation messaging omitted because Master Email Profile indicates not currently open to international relocation.",
        }

    return {
        "status": "international_relocation",
        "requires_country_confirmation": False,
        "relocation_enabled": True,
        "is_international": True,
        "reason": f"Company is located in {country_clean} (outside India); international relocation messaging enabled based on confirmed profile preferences.",
    }


def _build_relocation_paragraph(
    company_country: str,
    profile_data: Dict[str, Any],
    tone: str,
) -> str:
    based_in_india = profile_data.get("currently_based_in_india", True)
    loc_label = "India" if based_in_india else (profile_data.get("current_location") or profile_data.get("country") or "my current location")
    open_visa = bool(profile_data.get("open_to_employer_sponsored_visa", True))
    open_assist = bool(profile_data.get("open_to_relocation_assistance", True))

    if tone == "Short and direct":
        visa_clause = " and open to discussing employer-sponsored visa options if needed" if open_visa else ""
        return f"I am currently based in {loc_label} and open to relocating to {company_country}{visa_clause}."

    extra_parts: List[str] = []
    if open_visa:
        extra_parts.append("discussing employer-sponsored visa options")
    if open_assist:
        extra_parts.append("relocation support")
    extra_str = f" and am open to {' and '.join(extra_parts)}" if extra_parts else ""

    if tone == "Formal international business style":
        return (
            f"While I am currently based in {loc_label}, I am genuinely interested in relocating to {company_country} "
            f"for the right long-term engineering opportunity{extra_str} where appropriate."
        )

    return (
        f"I am currently based in {loc_label} and would be glad to relocate to {company_country} "
        f"for a strong fit with your team{extra_str}."
    )


def _trim_to_length(text: str, length: str) -> str:
    if length == "Short":
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
        return " ".join(sentences[:3])
    return text


def _build_deterministic_variations(
    profile_data: Dict[str, Any],
    master_resume_data: Dict[str, Any],
    company_name: str,
    company_country: str,
    recipient_name: str,
    target_role: str,
    skills_to_highlight: List[str],
    experience_to_highlight: str,
    additional_context: str,
    tone: str,
    length: str,
    relocation_enabled: bool,
    has_attachment: bool,
    attachment_name: str,
) -> Dict[str, Dict[str, str]]:
    sender_name = profile_data.get("full_name") or master_resume_data.get("personal_info", {}).get("full_name") or "Candidate"
    sender_title = profile_data.get("current_title") or master_resume_data.get("profile", {}).get("headline") or target_role
    years = profile_data.get("years_of_experience") or master_resume_data.get("profile", {}).get("years_of_experience")
    years_txt = f"{int(years) if years and float(years).is_integer() else years}+ years of experience" if years else "hands-on experience"

    profile_skills = profile_data.get("main_technical_skills") or flatten_technical_skills(
        master_resume_data.get("technical_skills", {})
    )
    verified_skills = list(dict.fromkeys((skills_to_highlight or []) + profile_skills))[:6]
    skills_str = ", ".join(verified_skills) if verified_skills else "modern software development"

    achievements = profile_data.get("key_achievements") or []
    if not achievements:
        for exp in master_resume_data.get("work_experience", []):
            achievements.extend(exp.get("achievements", []) or [])
    lead_ach = (experience_to_highlight or "").strip() or (achievements[0] if achievements else "")

    greeting = f"Dear {recipient_name.strip()}," if recipient_name and recipient_name.strip() else f"Dear {company_name} Hiring Team,"
    reloc_para = _build_relocation_paragraph(company_country, profile_data, tone) if relocation_enabled else ""
    attach_line = (
        f"I have attached my tailored resume ({attachment_name}) for your review."
        if has_attachment and attachment_name
        else "I would be happy to share my resume upon request."
    )
    context_line = f" {additional_context.strip().rstrip('.')}." if additional_context and additional_context.strip() else ""

    contact_links = [
        x
        for x in [
            profile_data.get("professional_email"),
            profile_data.get("phone_number"),
            profile_data.get("linkedin_url"),
            profile_data.get("github_url"),
            profile_data.get("portfolio_url"),
        ]
        if x
    ]
    signature = f"Best regards,\n{sender_name}\n{sender_title}" + (f"\n{' | '.join(contact_links[:3])}" if contact_links else "")

    # Variation A: Professional and concise
    body_a = (
        f"I am reaching out to express my interest in {target_role} opportunities at {company_name}. "
        f"I am a {sender_title} with {years_txt} building production software with {skills_str}."
    )
    if lead_ach and length != "Short":
        body_a += f" In my recent work, I {lead_ach[0].lower() + lead_ach[1:] if len(lead_ach) > 1 else lead_ach}".rstrip(".") + "."
    if length == "Detailed" and profile_data.get("professional_summary"):
        body_a += f" {profile_data['professional_summary'].split('.')[0].strip()}."
    body_a += f"{context_line} {attach_line}"

    # Variation B: Friendly and conversational
    body_b = (
        f"I hope your week is going well. I have been following {company_name}'s work and wanted to introduce myself "
        f"in case you have upcoming needs for a {target_role}. Over the past {years_txt}, I have focused on {skills_str}."
    )
    if lead_ach:
        body_b += f" One highlight from my recent work: {lead_ach.rstrip('.')}."
    body_b += f"{context_line} {attach_line}"

    # Variation C: Confident and opportunity-focused
    body_c = (
        f"I am writing to explore how I can contribute to {company_name}'s engineering team as a {target_role}. "
        f"Bringing {years_txt} across {skills_str}, I specialize in shipping reliable, user-focused products."
    )
    if lead_ach:
        body_c += f" Notably, I {lead_ach[0].lower() + lead_ach[1:] if len(lead_ach) > 1 else lead_ach}".rstrip(".") + "."
    body_c += f"{context_line} {attach_line}"

    # Apply requested tone adjustments
    if tone == "Short and direct":
        body_a = _trim_to_length(body_a, "Short")
        body_b = _trim_to_length(body_b, "Short")
        body_c = _trim_to_length(body_c, "Short")
    elif tone == "Formal international business style":
        greeting = f"Dear {recipient_name.strip()}," if recipient_name and recipient_name.strip() else f"Dear Hiring Manager at {company_name},"
        signature = signature.replace("Best regards,", "Sincerely,")

    return {
        "A": {
            "label": "Version A: Professional & Concise",
            "subject": f"{target_role} Inquiry — {sender_name} ({verified_skills[0] if verified_skills else sender_title})",
            "greeting": greeting,
            "body": body_a.strip(),
            "relocation_paragraph": reloc_para,
            "closing": f"Would you be open to a brief conversation regarding any current or upcoming {target_role} openings?\n\n{signature}",
        },
        "B": {
            "label": "Version B: Friendly & Conversational",
            "subject": f"Exploring {target_role} opportunities at {company_name} — {sender_name}",
            "greeting": greeting.replace("Dear", "Hello"),
            "body": body_b.strip(),
            "relocation_paragraph": reloc_para,
            "closing": f"I would welcome the chance to connect if my background fits what your team is building.\n\n{signature}",
        },
        "C": {
            "label": "Version C: Confident & Opportunity-Focused",
            "subject": f"Experienced {target_role} ({', '.join(verified_skills[:2]) or sender_title}) — Interest in {company_name}",
            "greeting": greeting,
            "body": body_c.strip(),
            "relocation_paragraph": reloc_para,
            "closing": f"I would appreciate a quick call to discuss how my experience can support {company_name}'s roadmap.\n\n{signature}",
        },
    }


def generate_cold_email_variations(
    profile_data: Dict[str, Any],
    master_resume_data: Dict[str, Any],
    company_name: str,
    company_country: str,
    recipient_name: str,
    target_role: str,
    job_description: str,
    skills_to_highlight: List[str],
    experience_to_highlight: str,
    additional_context: str,
    tone: str,
    length: str,
    language: str,
    relocation_enabled: bool,
    has_attachment: bool,
    attachment_name: str,
    ai_provider: AIProvider,
) -> Dict[str, Dict[str, str]]:
    if not isinstance(ai_provider, LocalSmartProvider):
        try:
            prompt = PROMPTS["cold_email_generation"]
            company_payload = {
                "company_name": company_name,
                "company_country": company_country,
                "recipient_name": recipient_name or "",
                "target_role": target_role,
                "job_description": sanitize_untrusted_text(job_description or "", 4000),
                "skills_to_highlight": skills_to_highlight,
                "experience_to_highlight": experience_to_highlight,
                "additional_context": additional_context,
                "relocation_enabled": relocation_enabled,
                "has_attachment": has_attachment,
                "attachment_name": attachment_name,
            }
            profile_payload = {
                "email_profile": profile_data,
                "resume_summary": master_resume_data.get("profile", {}),
                "work_experience": master_resume_data.get("work_experience", [])[:3],
            }
            out = ai_provider.generate_json(
                system_prompt=prompt["system"],
                user_prompt=prompt["user"].format(
                    tone=tone,
                    length=length,
                    language=language,
                    company_json=json.dumps(company_payload, ensure_ascii=False),
                    profile_json=json.dumps(profile_payload, ensure_ascii=False),
                ),
            )
            vars_dict = out.get("variations")
            if isinstance(vars_dict, dict) and all(k in vars_dict for k in ("A", "B", "C")):
                for k, v in vars_dict.items():
                    if not relocation_enabled:
                        v["relocation_paragraph"] = ""
                    v.setdefault("label", f"Version {k}")
                return vars_dict
        except Exception:
            pass

    return _build_deterministic_variations(
        profile_data=profile_data,
        master_resume_data=master_resume_data,
        company_name=company_name,
        company_country=company_country,
        recipient_name=recipient_name,
        target_role=target_role,
        skills_to_highlight=skills_to_highlight,
        experience_to_highlight=experience_to_highlight,
        additional_context=additional_context,
        tone=tone,
        length=length,
        relocation_enabled=relocation_enabled,
        has_attachment=has_attachment,
        attachment_name=attachment_name,
    )


def identify_email_target_sections(instruction: str, explicit_section: Optional[str] = None) -> List[str]:
    if explicit_section:
        return [explicit_section]
    low = instruction.lower()
    targets: List[str] = []
    if any(k in low for k in ["subject", "headline", "title"]):
        targets.append("subject")
    if any(k in low for k in ["greeting", "salutation", "hiring manager"]):
        targets.append("greeting")
    if any(k in low for k in ["relocation", "relocate", "visa", "international candidate", "international candidates"]):
        targets.append("relocation_paragraph")
    if any(k in low for k in ["closing", "sign off", "call to action", "cta"]):
        targets.append("closing")
    if any(
        k in low
        for k in [
            "shorter",
            "shorten",
            "expand",
            "longer",
            "professional",
            "confident",
            "tone",
            "focus",
            "highlight",
            "unnecessary",
            "body",
            "react",
            "next.js",
            "international projects",
            "paragraph",
        ]
    ):
        targets.append("body")
    return targets or ["body"]


def run_cold_email_edit(
    instruction: str,
    current_email: Dict[str, str],
    profile_data: Dict[str, Any],
    company_name: str,
    company_country: str,
    target_role: str,
    relocation_enabled: bool,
    ai_provider: AIProvider,
    explicit_section: Optional[str] = None,
) -> Dict[str, Any]:
    clean_inst = sanitize_untrusted_text(instruction, 2000)
    targets = identify_email_target_sections(clean_inst, explicit_section)
    revised = copy.deepcopy(current_email)
    low = clean_inst.lower()
    notes: List[str] = []

    if not isinstance(ai_provider, LocalSmartProvider):
        try:
            prompt = PROMPTS["cold_email_edit"]
            out = ai_provider.generate_json(
                system_prompt=prompt["system"],
                user_prompt=prompt["user"].format(
                    target_sections=", ".join(targets),
                    instruction=clean_inst,
                    current_email_json=json.dumps(current_email, ensure_ascii=False),
                    profile_json=json.dumps(profile_data, ensure_ascii=False),
                ),
            )
            if isinstance(out, dict) and out.get("body"):
                for sec in targets:
                    if sec in out and isinstance(out[sec], str):
                        revised[sec] = out[sec]
                if not relocation_enabled:
                    revised["relocation_paragraph"] = ""
                return {
                    "target_sections": targets,
                    "revised_email": revised,
                    "change_summary": out.get("change_summary") or f"Updated {', '.join(targets)}.",
                }
        except Exception:
            pass

    # Deterministic editing preserving unrelated sections
    sender_name = profile_data.get("full_name") or "Candidate"
    if "subject" in targets:
        if "stronger" in low or "confident" in low:
            revised["subject"] = f"{target_role} Candidate ({sender_name}) — Delivering Scalable Frontend Systems at {company_name}"
        elif "short" in low:
            revised["subject"] = f"{target_role} Inquiry — {sender_name}"
        else:
            revised["subject"] = f"{target_role} Opportunity Inquiry — {sender_name} | {company_name}"
        notes.append("Updated subject line.")

    if "greeting" in targets:
        if "hiring manager" in low:
            revised["greeting"] = f"Dear Hiring Manager at {company_name},"
            notes.append("Addressed greeting directly to the hiring manager.")

    if "relocation_paragraph" in targets:
        if relocation_enabled:
            if "open to international" in low or "ask" in low:
                revised["relocation_paragraph"] = (
                    f"I am currently based in India and am open to relocating to {company_country}. "
                    f"I would appreciate knowing if your team is open to considering international candidates."
                )
            else:
                revised["relocation_paragraph"] = (
                    f"Currently based in India, I am genuinely enthusiastic about relocating to {company_country} "
                    f"to collaborate closely with your team and am happy to discuss practical transition options."
                )
            notes.append("Refined relocation paragraph.")
        else:
            notes.append("Relocation paragraph omitted because domestic outreach is active.")

    if "closing" in targets:
        if "confident" in low or "hiring manager" in low:
            revised["closing"] = (
                f"I welcome the opportunity to speak briefly about how my background aligns with {company_name}'s goals.\n\n"
                + (revised.get("closing", "").split("\n\n", 1)[-1] if "\n\n" in revised.get("closing", "") else f"Sincerely,\n{sender_name}")
            )
            notes.append("Strengthened call-to-action closing.")

    if "body" in targets:
        body = revised.get("body", "")
        if any(k in low for k in ["shorter", "shorten", "concise", "remove unnecessary", "trim"]):
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if s.strip()]
            body = " ".join(sentences[:2]) if len(sentences) > 2 else body
            notes.append("Shortened email body to keep it crisp and scannable.")
        elif "expand" in low or "longer" in low:
            summary_extra = (profile_data.get("professional_summary") or "").split(".")[0].strip()
            if summary_extra and summary_extra not in body:
                body = body.rstrip() + f" Additionally, {summary_extra[0].lower() + summary_extra[1:]}."
                notes.append("Expanded email body with verified background context.")
        elif "international projects" in low:
            body = body.rstrip() + " I have collaborated across international teams delivering production web applications for global clients."
            notes.append("Highlighted experience working on international projects.")
        elif "react" in low or "next.js" in low or "focus on" in low:
            focus_terms = [t for t in ["React", "Next.js", "TypeScript", "Python", "FastAPI"] if t.lower() in low]
            terms_str = " and ".join(focus_terms) if focus_terms else "core frontend technologies"
            body = (
                f"I am reaching out regarding {target_role} opportunities at {company_name}, "
                f"with a strong focus on {terms_str} and building reliable, maintainable production interfaces. "
                + (" ".join(re.split(r"(?<=[.!?])\s+", body)[1:]) if len(re.split(r"(?<=[.!?])\s+", body)) > 1 else "")
            ).strip()
            notes.append(f"Refocused email body around {terms_str}.")
        elif "confident" in low:
            body = body.replace("wanted to introduce myself", "am writing to share how I can add immediate value").replace(
                "I am reaching out to express my interest in", "I bring proven experience ready to support"
            )
            notes.append("Elevated email tone to be more confident.")
        elif "professional" in low or "hiring manager" in low or "tone" in low:
            body = body.replace("hope your week is going well.", "hope you are doing well.").replace(
                "wanted to introduce myself", "am writing to introduce my background"
            )
            if "I am writing" not in body and "I bring" not in body:
                body = body.replace("I am reaching out", "I am writing")
            notes.append("Polished email body for a professional hiring-manager tone.")
        else:
            body = body.strip()
            notes.append("Refined email body per your instructions.")
        revised["body"] = body

    return {
        "target_sections": targets,
        "revised_email": revised,
        "change_summary": " ".join(notes) or f"Updated {', '.join(targets)}.",
    }
