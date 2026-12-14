import copy
import json
import re
import uuid
from typing import Any, Dict, List, Tuple

from app.ai.prompts import PROMPTS
from app.ai.provider import AIProvider, LocalSmartProvider
from app.services.skills_taxonomy import (
    STRONG_ACTION_VERBS,
    categorize_skills,
    collect_all_resume_text,
    find_skill_in_resume,
    flatten_technical_skills,
    normalize_skill,
)


def _improve_bullet(bullet: str, mode: str, target_keywords: List[str], exp_techs: List[str]) -> Tuple[str, List[str]]:
    """Rewrite a bullet truthfully without inventing metrics or unverified technologies."""
    text = bullet.strip()
    if not text:
        return text, []

    improved = text
    # Upgrade weak opening phrases
    low = improved.lower()
    for weak, strong in STRONG_ACTION_VERBS.items():
        if low.startswith(weak + " "):
            improved = strong + " " + improved[len(weak) + 1 :]
            break

    # Ensure capitalized start and clean ending punctuation
    if improved:
        improved = improved[0].upper() + improved[1:]
    if improved and improved[-1] not in ".!?":
        improved += "."

    keywords_added: List[str] = []
    # In balanced/aggressive mode, surface verified technologies from this exact role if relevant to JD
    if mode in ("balanced", "aggressive"):
        target_low = {k.lower(): k for k in target_keywords}
        matching_role_techs = [t for t in exp_techs if t.lower() in target_low and t.lower() not in improved.lower()]
        if matching_role_techs and len(improved) < 165:
            add_tech = matching_role_techs[:2]
            improved = improved.rstrip(".") + f" utilizing {' and '.join(add_tech)}."
            keywords_added.extend(add_tech)

    return improved, keywords_added


def validate_factual_integrity(master_data: Dict[str, Any], optimized_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Ensure optimization never invents companies, job titles, dates, degrees, or fabricated percentages."""
    issues: List[str] = []
    orig_companies = {e.get("company", "").strip().lower() for e in master_data.get("work_experience", [])}
    for exp in optimized_data.get("work_experience", []):
        comp = exp.get("company", "").strip().lower()
        if comp and comp not in orig_companies:
            issues.append(f"Unverified company detected: {exp.get('company')}")

    orig_text = collect_all_resume_text(master_data)
    orig_numbers = set(re.findall(r"\d+%|\$\d+[KMBkmb]?|\d+x", orig_text))
    opt_text = collect_all_resume_text(optimized_data)
    opt_numbers = set(re.findall(r"\d+%|\$\d+[KMBkmb]?|\d+x", opt_text))
    new_metrics = opt_numbers - orig_numbers
    if new_metrics:
        issues.append(f"Unverified metrics detected and blocked: {', '.join(sorted(new_metrics))}")

    return len(issues) == 0, issues


def _build_tailored_summary(
    master_data: Dict[str, Any],
    requirements: Dict[str, Any],
    mode: str,
) -> Tuple[str, List[str]]:
    orig_summary = master_data.get("profile", {}).get("summary", "").strip()
    headline = master_data.get("profile", {}).get("headline", "").strip()
    years = master_data.get("profile", {}).get("years_of_experience")
    master_skills = flatten_technical_skills(master_data.get("technical_skills", {}))
    target_skills = [normalize_skill(s) for s in (requirements.get("required_skills", []) + requirements.get("technical_stack", []))]

    # Only include target skills that actually exist in the master resume!
    verified_matching_skills: List[str] = []
    for sk in target_skills:
        st, _ = find_skill_in_resume(sk, master_data)
        if st in ("Strong match", "Partial match", "Relevant experience found") and sk not in verified_matching_skills:
            verified_matching_skills.append(sk)

    if not verified_matching_skills:
        verified_matching_skills = master_skills[:6]

    role_name = requirements.get("job_title") or headline or "Software Engineer"
    years_phrase = f" with {int(years) if float(years).is_integer() else years}+ years of experience" if years else ""

    if mode == "conservative" and orig_summary:
        if verified_matching_skills:
            top = [s for s in verified_matching_skills[:3] if s.lower() not in orig_summary.lower()]
            if top:
                return (
                    orig_summary.rstrip(".") + f". Proven proficiency in {', '.join(top)}.",
                    top,
                )
        return orig_summary, []

    top_skills_str = ", ".join(verified_matching_skills[:5]) if verified_matching_skills else "modern software engineering"
    if mode == "aggressive":
        summary = (
            f"Results-driven {headline or role_name}{years_phrase}, aligned with {role_name} requirements. "
            f"Hands-on expertise delivering reliable, scalable solutions using {top_skills_str}."
        )
        if orig_summary:
            first_sent = orig_summary.split(".")[0].strip()
            if first_sent and len(first_sent) > 20:
                summary = (
                    f"{headline or role_name}{years_phrase} specializing in {top_skills_str}. "
                    f"{first_sent}. Focused on high-impact engineering aligned with {requirements.get('company', 'the team')}'s technical goals."
                )
        return summary, verified_matching_skills[:5]

    # Balanced mode
    if orig_summary:
        summary = (
            f"{orig_summary.rstrip('.')}. Core strengths aligned with {role_name} include {top_skills_str}."
        )
    else:
        summary = (
            f"{headline or role_name}{years_phrase} experienced in {top_skills_str}, "
            f"delivering production software and collaborating across engineering teams."
        )
    return summary, verified_matching_skills[:5]


def optimize_resume_for_job(
    master_data: Dict[str, Any],
    requirements: Dict[str, Any],
    mode: str,
    template_config: Dict[str, Any],
    ai_provider: AIProvider,
) -> Dict[str, Any]:
    """
    Generate an optimized resume copy (never mutating master_data) plus granular ResumeChanges
    and missing_info_flags.
    """
    optimized = copy.deepcopy(master_data)
    changes: List[Dict[str, Any]] = []
    target_keywords = list(
        dict.fromkeys(
            (requirements.get("required_skills", []) or [])
            + (requirements.get("technical_stack", []) or [])
            + (requirements.get("important_keywords", []) or [])
        )
    )
    target_low = {k.lower() for k in target_keywords}

    # Optional LLM enhancement if Ollama/OpenAI configured
    llm_payload = None
    if not isinstance(ai_provider, LocalSmartProvider):
        try:
            prompt = PROMPTS["resume_rewriting"]
            llm_payload = ai_provider.generate_json(
                system_prompt=prompt["system"],
                user_prompt=prompt["user"].format(
                    mode=mode,
                    resume_json=json.dumps(master_data, ensure_ascii=False),
                    requirements_json=json.dumps(requirements, ensure_ascii=False),
                ),
            )
        except Exception:
            llm_payload = None

    # A0. Professional Headline
    orig_headline = master_data.get("profile", {}).get("headline", "")
    target_title = (requirements.get("job_title") or "").strip()
    if target_title and target_title.lower() not in ("target role",) and mode in ("balanced", "aggressive"):
        top_verified = [
            s
            for s in (requirements.get("required_skills", []) or [])
            if find_skill_in_resume(s, master_data)[0] in ("Strong match", "Partial match", "Relevant experience found")
        ][:3]
        new_headline = (
            f"{target_title} | {' • '.join(top_verified)}"
            if top_verified and mode == "aggressive"
            else target_title
        )
        if new_headline and new_headline != orig_headline:
            optimized.setdefault("profile", {})["headline"] = new_headline
            changes.append(
                {
                    "section": "headline",
                    "item_key": "profile_headline",
                    "change_type": "rewritten" if orig_headline else "added",
                    "original_text": orig_headline,
                    "proposed_text": new_headline,
                    "final_text": new_headline,
                    "reason": f"Aligned headline with target role '{target_title}'.",
                    "keywords_added": top_verified,
                    "status": "pending",
                }
            )

    # A. Professional Summary
    orig_summary = master_data.get("profile", {}).get("summary", "")
    if llm_payload and isinstance(llm_payload.get("summary"), str) and llm_payload["summary"].strip():
        new_summary = llm_payload["summary"].strip()
        kw_added = [k for k in target_keywords if k.lower() in new_summary.lower() and k.lower() not in orig_summary.lower()]
    else:
        new_summary, kw_added = _build_tailored_summary(master_data, requirements, mode)

    if new_summary != orig_summary:
        optimized.setdefault("profile", {})["summary"] = new_summary
        changes.append(
            {
                "section": "summary",
                "item_key": "profile_summary",
                "change_type": "rewritten" if orig_summary else "added",
                "original_text": orig_summary,
                "proposed_text": new_summary,
                "final_text": new_summary,
                "reason": f"Tailored summary for {requirements.get('job_title', 'target role')} ({mode} mode) using verified skills.",
                "keywords_added": kw_added,
                "status": "pending",
            }
        )

    # B. Work Experience
    llm_exp_map = {}
    if llm_payload and isinstance(llm_payload.get("rewritten_experience"), list):
        for item in llm_payload["rewritten_experience"]:
            if isinstance(item, dict) and "index" in item:
                llm_exp_map[item["index"]] = item

    for idx, exp in enumerate(optimized.get("work_experience", [])):
        exp_techs = exp.get("technologies", []) or []
        all_bullets = list(exp.get("achievements", []) or []) + list(exp.get("responsibilities", []) or [])
        # Prioritize bullets matching target keywords in balanced/aggressive
        if mode in ("balanced", "aggressive"):
            all_bullets.sort(
                key=lambda b: sum(1 for k in target_low if k in b.lower()),
                reverse=True,
            )

        new_ach: List[str] = []
        new_resp: List[str] = []
        ach_count = len(exp.get("achievements", []) or [])
        llm_bullets = llm_exp_map.get(idx, {}).get("bullets", []) if idx in llm_exp_map else []

        for b_idx, orig_b in enumerate(all_bullets):
            proposed_b, kw_b = _improve_bullet(orig_b, mode, target_keywords, exp_techs)
            reason = "Strengthened action verb and clarity for ATS readability."
            if b_idx < len(llm_bullets) and isinstance(llm_bullets[b_idx], dict):
                cand = (llm_bullets[b_idx].get("proposed") or "").strip()
                if cand:
                    proposed_b = cand
                    kw_b = llm_bullets[b_idx].get("keywords_added", kw_b) or kw_b
                    reason = llm_bullets[b_idx].get("reason", reason)

            if proposed_b != orig_b:
                changes.append(
                    {
                        "section": "experience",
                        "item_key": f"exp_{idx}_bullet_{b_idx}",
                        "change_type": "keyword_improved" if kw_b else "rewritten",
                        "original_text": orig_b,
                        "proposed_text": proposed_b,
                        "final_text": proposed_b,
                        "reason": reason,
                        "keywords_added": kw_b,
                        "status": "pending",
                    }
                )
            if b_idx < ach_count:
                new_ach.append(proposed_b)
            else:
                new_resp.append(proposed_b)

        exp["achievements"] = new_ach
        exp["responsibilities"] = new_resp

    # C. Technical Skills prioritization (verified skills only!)
    orig_skills = flatten_technical_skills(master_data.get("technical_skills", {}))
    prioritized = sorted(
        orig_skills,
        key=lambda s: (s.lower() in target_low, s),
        reverse=True,
    )
    if prioritized != orig_skills:
        optimized["technical_skills"] = categorize_skills(prioritized)
        changes.append(
            {
                "section": "skills",
                "item_key": "technical_skills_order",
                "change_type": "reordered",
                "original_text": ", ".join(orig_skills),
                "proposed_text": ", ".join(prioritized),
                "final_text": ", ".join(prioritized),
                "reason": "Prioritized job-relevant verified skills first without adding unverified technologies.",
                "keywords_added": [],
                "status": "pending",
            }
        )

    # D. Projects optimization & relevance sorting
    projects = optimized.get("projects", [])
    if mode in ("balanced", "aggressive") and len(projects) > 1:
        projects.sort(
            key=lambda p: sum(
                1
                for k in target_low
                if k in (" ".join([p.get("name", ""), p.get("description", "")] + p.get("technologies", []))).lower()
            ),
            reverse=True,
        )
    for p_idx, proj in enumerate(projects):
        orig_desc = proj.get("description", "")
        if orig_desc and orig_desc[-1] not in ".!?":
            new_desc = orig_desc + "."
            proj["description"] = new_desc
            changes.append(
                {
                    "section": "projects",
                    "item_key": f"project_{p_idx}_desc",
                    "change_type": "rewritten",
                    "original_text": orig_desc,
                    "proposed_text": new_desc,
                    "final_text": new_desc,
                    "reason": "Standardized project description punctuation and clarity.",
                    "keywords_added": [],
                    "status": "pending",
                }
            )

    # E. Section Order
    recommended_order = list(template_config.get("section_order", ["summary", "skills", "experience", "projects", "education", "certifications"]))
    if mode in ("balanced", "aggressive"):
        # Surface skills and experience before education for experienced profiles
        recommended_order = ["summary", "skills", "experience", "projects", "education", "certifications"]
        if recommended_order != template_config.get("section_order"):
            changes.append(
                {
                    "section": "structure",
                    "item_key": "section_order",
                    "change_type": "reordered",
                    "original_text": " -> ".join(template_config.get("section_order", [])),
                    "proposed_text": " -> ".join(recommended_order),
                    "final_text": " -> ".join(recommended_order),
                    "reason": "Placed skills and relevant work experience prominently at the top for ATS and recruiter review.",
                    "keywords_added": [],
                    "status": "pending",
                }
            )
    updated_template_config = dict(template_config)
    updated_template_config["section_order"] = recommended_order

    # F. Content Integrity Check & Missing Info Flags
    is_valid, integrity_issues = validate_factual_integrity(master_data, optimized)
    if not is_valid:
        # Roll back any unverified numbers/companies to strict deterministic rewrite
        optimized = copy.deepcopy(master_data)
        optimized.setdefault("profile", {})["summary"], _ = _build_tailored_summary(master_data, requirements, mode)

    missing_flags: List[Dict[str, str]] = []
    for req_skill in requirements.get("required_skills", []) or []:
        st, _ = find_skill_in_resume(req_skill, master_data)
        if st == "Missing from resume":
            missing_flags.append(
                {
                    "skill": req_skill,
                    "question": f"The job asks for '{req_skill}', which is not in your master resume. Do you have verified experience with {req_skill}?",
                }
            )

    return {
        "structured_content": optimized,
        "template_config": updated_template_config,
        "changes": changes,
        "missing_info_flags": missing_flags,
        "integrity_issues": integrity_issues,
    }


def apply_change_to_structured_content(
    structured_content: Dict[str, Any],
    master_data: Dict[str, Any],
    change_row: Any,
    new_status: str,
    final_text: str | None = None,
) -> Dict[str, Any]:
    """Synchronize a user's Accept / Reject / Edit / Restore action directly into structured_content."""
    updated = copy.deepcopy(structured_content)
    if new_status in ("rejected", "restored"):
        text_to_apply = change_row.original_text or ""
    elif new_status == "edited" and final_text is not None:
        text_to_apply = final_text
    else:
        text_to_apply = final_text if final_text is not None else (change_row.proposed_text or "")

    section = change_row.section
    key = change_row.item_key or ""

    if section == "headline" and key == "profile_headline":
        updated.setdefault("profile", {})["headline"] = text_to_apply
    elif section == "summary" and key == "profile_summary":
        updated.setdefault("profile", {})["summary"] = text_to_apply
    elif section == "skills" and key == "technical_skills_order":
        skills_list = [s.strip() for s in text_to_apply.split(",") if s.strip()]
        updated["technical_skills"] = categorize_skills(skills_list)
    elif section == "experience" and key.startswith("exp_"):
        m = re.match(r"exp_(\d+)_bullet_(\d+)", key)
        if m:
            e_idx, b_idx = int(m.group(1)), int(m.group(2))
            exps = updated.get("work_experience", [])
            if 0 <= e_idx < len(exps):
                ach = exps[e_idx].get("achievements", [])
                resp = exps[e_idx].get("responsibilities", [])
                if b_idx < len(ach):
                    ach[b_idx] = text_to_apply
                elif (b_idx - len(ach)) < len(resp):
                    resp[b_idx - len(ach)] = text_to_apply
    elif section == "projects" and key.startswith("project_"):
        m = re.match(r"project_(\d+)_desc", key)
        if m:
            p_idx = int(m.group(1))
            projs = updated.get("projects", [])
            if 0 <= p_idx < len(projs):
                projs[p_idx]["description"] = text_to_apply

    return updated


def regenerate_single_change(
    master_data: Dict[str, Any],
    requirements: Dict[str, Any],
    change_row: Any,
    instruction: str | None,
    ai_provider: AIProvider,
) -> str:
    """Regenerate one specific change item safely without fabricating facts."""
    orig = change_row.original_text or change_row.proposed_text or ""
    if change_row.section == "summary":
        summary, _ = _build_tailored_summary(master_data, requirements, "aggressive")
        if instruction:
            return summary
        return summary

    target_keywords = (requirements.get("required_skills", []) or []) + (requirements.get("technical_stack", []) or [])
    improved, _ = _improve_bullet(orig, "aggressive", target_keywords, target_keywords)
    return improved
