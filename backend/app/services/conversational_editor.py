import copy
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from app.ai.prompts import PROMPTS, sanitize_untrusted_text
from app.ai.provider import AIProvider, LocalSmartProvider
from app.services.optimizer import _improve_bullet, validate_factual_integrity
from app.services.skills_taxonomy import (
    STRONG_ACTION_VERBS,
    categorize_skills,
    collect_all_resume_text,
    extract_known_skills_from_text,
    find_skill_in_resume,
    flatten_technical_skills,
    normalize_skill,
)


def identify_target_sections(instruction: str) -> List[str]:
    """Identify which resume section(s) the user's natural language instruction targets."""
    low = instruction.lower()
    targets: List[str] = []

    if any(k in low for k in ["headline", "title", "role title"]):
        targets.append("headline")
    if any(k in low for k in ["summary", "profile", "about me", "tone", "confident", "senior"]):
        targets.append("summary")
    if any(k in low for k in ["experience", "work", "bullet", "responsibility", "responsibilities", "achievement", "job description"]):
        targets.append("experience")
    if any(k in low for k in ["skill", "stack", "tech", "react", "next.js", "python", "typescript", "focus more on", "highlight"]):
        if "technical_skills" not in targets:
            targets.append("technical_skills")
        if ("frontend" in low or "focus more on" in low or "highlight" in low) and "summary" not in targets:
            targets.append("summary")
    if any(k in low for k in ["project", "portfolio"]):
        targets.append("projects")
    if any(k in low for k in ["concise", "shorten", "shorter", "reduce", "two pages", "2 pages", "one page", "1 page", "trim"]):
        for sec in ("summary", "experience", "projects"):
            if sec not in targets:
                targets.append(sec)
    if any(k in low for k in ["ats", "keyword", "readability"]):
        for sec in ("summary", "technical_skills", "experience"):
            if sec not in targets:
                targets.append(sec)

    return targets or ["summary"]


def detect_unverified_claim_request(
    instruction: str,
    master_data: Dict[str, Any],
) -> Tuple[bool, Optional[str]]:
    """
    Detect if a user instruction requests adding metrics, years, or skills not backed by the master resume.
    """
    low = instruction.lower()
    master_text = collect_all_resume_text(master_data)
    master_low = master_text.lower()

    # Check if user explicitly asks to add specific metrics/percentages/dollars not in master
    requested_metrics = re.findall(r"\d+%|\$\d+[KMBkmb]?|\d+x", instruction)
    orig_metrics = set(re.findall(r"\d+%|\$\d+[KMBkmb]?|\d+x", master_text))
    unverified_metrics = [m for m in requested_metrics if m not in orig_metrics]
    if unverified_metrics and any(w in low for w in ["add", "say", "include", "mention", "put", "claim", "invent"]):
        return True, (
            f"You asked to include metric(s) ({', '.join(unverified_metrics)}) that were not found in your Master Resume. "
            "Can you confirm these exact figures are factual before I add them?"
        )

    # Check if user asks to add a skill/technology not present in Master Resume
    if any(w in low for w in ["add ", "include ", "claim ", "put "]):
        mentioned_skills = extract_known_skills_from_text(instruction)
        missing = []
        for sk in mentioned_skills:
            st, _ = find_skill_in_resume(sk, master_data)
            if st == "Missing from resume" and sk.lower() not in master_low:
                missing.append(sk)
        if missing:
            return True, (
                f"'{', '.join(missing)}' is not currently verified in your Master Resume. "
                f"Do you have real experience with {', '.join(missing)} and want to confirm adding it to this job-specific resume?"
            )

    # Check years of experience claim
    yr_m = re.search(r"(\d+)\+?\s+years", low)
    if yr_m and any(w in low for w in ["add", "say", "change", "claim", "set"]):
        req_yrs = float(yr_m.group(1))
        master_yrs = master_data.get("profile", {}).get("years_of_experience")
        if master_yrs is None or req_yrs > float(master_yrs) + 0.5:
            return True, (
                f"Your Master Resume lists {master_yrs or 'unspecified'} years of experience, while your instruction mentions {int(req_yrs)} years. "
                "Please confirm if this reflects verified experience before updating."
            )

    return False, None


def _apply_deterministic_instruction(
    instruction: str,
    target_sections: List[str],
    current_content: Dict[str, Any],
    master_data: Dict[str, Any],
    requirements: Dict[str, Any],
    job_description: str,
    confirm_claim: bool = False,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]], str]:
    """
    Modify ONLY target_sections in a copy of current_content; unrelated sections remain untouched.
    """
    updated = copy.deepcopy(current_content)
    low = instruction.lower()
    proposed_changes: List[Dict[str, Any]] = []
    summaries: List[str] = []

    target_keywords = list(
        dict.fromkeys(
            (requirements.get("required_skills", []) or [])
            + (requirements.get("technical_stack", []) or [])
            + (requirements.get("important_keywords", []) or [])
        )
    )
    focus_skills = [normalize_skill(s) for s in extract_known_skills_from_text(instruction)]
    verified_focus = [
        sk
        for sk in focus_skills
        if confirm_claim or find_skill_in_resume(sk, master_data)[0] != "Missing from resume"
    ]

    # 1. Headline
    if "headline" in target_sections:
        orig_hl = updated.get("profile", {}).get("headline", "")
        new_hl = orig_hl
        m_to = re.search(r"(?:headline|title)\s+(?:to|as)\s+['\"]?([A-Za-z0-9 /&+\-]+)['\"]?", instruction, re.I)
        if m_to:
            new_hl = m_to.group(1).strip().rstrip(".")
        elif "senior" in low and "senior" not in orig_hl.lower():
            new_hl = f"Senior {orig_hl}".strip()
        elif "frontend" in low:
            new_hl = "Frontend Engineer" if "engineer" in orig_hl.lower() else "Frontend Developer"
        elif requirements.get("job_title"):
            new_hl = requirements["job_title"]

        if new_hl != orig_hl:
            updated.setdefault("profile", {})["headline"] = new_hl
            proposed_changes.append(
                {
                    "section": "headline",
                    "item_key": "profile_headline",
                    "original_text": orig_hl,
                    "proposed_text": new_hl,
                    "reason": "Updated professional headline per user instruction.",
                }
            )
            summaries.append(f"Updated professional headline to '{new_hl}'.")

    # 2. Summary
    if "summary" in target_sections:
        orig_sum = updated.get("profile", {}).get("summary", "")
        new_sum = orig_sum
        years = master_data.get("profile", {}).get("years_of_experience")
        years_txt = f"{int(years) if years and float(years).is_integer() else years}+ years of experience" if years else "proven engineering experience"
        role = updated.get("profile", {}).get("headline") or requirements.get("job_title") or "Software Engineer"

        verified_jd_skills = [
            sk
            for sk in target_keywords
            if find_skill_in_resume(sk, master_data)[0] in ("Strong match", "Partial match", "Relevant experience found")
        ]
        highlight_list = list(dict.fromkeys(verified_focus + verified_jd_skills))[:5]
        skills_phrase = ", ".join(highlight_list) if highlight_list else "modern full-stack engineering"

        if any(k in low for k in ["concise", "shorten", "shorter", "reduce", "two pages", "2 pages", "trim"]):
            first_two = ". ".join(s.strip() for s in orig_sum.split(".") if s.strip())[:220]
            new_sum = first_two.rstrip(".") + "." if first_two else orig_sum
            summaries.append("Condensed professional summary for tighter page density.")
        elif any(k in low for k in ["confident", "stronger", "senior", "impact"]):
            new_sum = (
                f"Accomplished {role} with {years_txt} architecting and delivering high-reliability production software. "
                f"Deep verified expertise in {skills_phrase}, driving measurable performance, code quality, and cross-functional execution."
            )
            summaries.append("Strengthened professional summary with a confident, senior-oriented tone using verified skills.")
        elif verified_focus or "frontend" in low or "ats" in low:
            domain_phrase = "frontend architecture and interactive web applications" if "frontend" in low else "production systems"
            new_sum = (
                f"{role} with {years_txt} specializing in {skills_phrase} and {domain_phrase}. "
                f"Track record of building maintainable, tested, high-performing solutions aligned with {requirements.get('company') or 'target engineering'} requirements."
            )
            summaries.append(f"Refocused professional summary around {skills_phrase}.")
        else:
            new_sum = (
                f"Results-focused {role} with {years_txt} delivering scalable applications using {skills_phrase}."
            )
            summaries.append("Refined professional summary for clarity and target role alignment.")

        if new_sum != orig_sum:
            updated.setdefault("profile", {})["summary"] = new_sum
            proposed_changes.append(
                {
                    "section": "summary",
                    "item_key": "profile_summary",
                    "original_text": orig_sum,
                    "proposed_text": new_sum,
                    "reason": summaries[-1],
                }
            )

    # 3. Technical Skills
    if "technical_skills" in target_sections:
        orig_skills = flatten_technical_skills(updated.get("technical_skills", {}))
        new_skills = list(orig_skills)
        # If confirm_claim is True, allow adding confirmed focus_skills
        if confirm_claim:
            for sk in focus_skills:
                if sk not in new_skills:
                    new_skills.insert(0, sk)

        priority_set = {s.lower() for s in (verified_focus + target_keywords)}
        frontend_set = {"react", "next.js", "typescript", "javascript", "tailwind css", "html", "css", "redux", "playwright", "jest"}
        if "frontend" in low:
            priority_set |= frontend_set

        new_skills.sort(key=lambda s: (s.lower() in [x.lower() for x in verified_focus], s.lower() in priority_set), reverse=True)
        if new_skills != orig_skills:
            updated["technical_skills"] = categorize_skills(new_skills)
            proposed_changes.append(
                {
                    "section": "technical_skills",
                    "item_key": "technical_skills_order",
                    "original_text": ", ".join(orig_skills),
                    "proposed_text": ", ".join(new_skills),
                    "reason": "Reordered technical skills to foreground requested and JD-aligned technologies.",
                }
            )
            summaries.append("Prioritized relevant technologies in Technical Skills.")

    # 4. Work Experience
    if "experience" in target_sections:
        exps = updated.get("work_experience", [])
        changed_bullets = 0
        priority_terms = {s.lower() for s in (verified_focus + target_keywords)}
        if "frontend" in low:
            priority_terms |= {"react", "next.js", "typescript", "javascript", "ui", "frontend", "css", "tailwind"}

        for e_idx, exp in enumerate(exps):
            exp_techs = exp.get("technologies", []) or []
            ach = list(exp.get("achievements", []) or [])
            resp = list(exp.get("responsibilities", []) or [])

            if any(k in low for k in ["concise", "reduce", "two pages", "2 pages", "trim"]) and len(resp) > 2:
                removed = resp[2:]
                resp = resp[:2]
                exp["responsibilities"] = resp
                changed_bullets += len(removed)
                proposed_changes.append(
                    {
                        "section": "experience",
                        "item_key": f"exp_{e_idx}_trimmed",
                        "original_text": " | ".join(removed),
                        "proposed_text": "(Trimmed less relevant bullets for conciseness)",
                        "reason": "Reduced secondary bullets to keep resume concise.",
                    }
                )
            else:
                # Reorder bullets to surface requested focus first and polish verbs
                combined = ach + resp
                combined.sort(key=lambda b: sum(1 for t in priority_terms if t in b.lower()), reverse=True)
                new_ach: List[str] = []
                new_resp: List[str] = []
                for b_idx, b in enumerate(combined):
                    improved_b, _ = _improve_bullet(b, "aggressive", target_keywords + verified_focus, exp_techs)
                    # Upgrade mid-sentence weak verbs
                    for weak, strong in STRONG_ACTION_VERBS.items():
                        if improved_b.lower().startswith(weak + " "):
                            improved_b = strong + " " + improved_b[len(weak) + 1 :]
                    # If user explicitly asked to elevate tone/professionalism and bullet is unchanged, upgrade standard opener truthfully
                    if improved_b == b and any(k in low for k in ["professional", "stronger", "improve", "senior", "frontend"]):
                        polite_upgrades = {
                            "Developed ": "Engineered ",
                            "Designed ": "Architected ",
                            "Maintained ": "Maintained and scaled ",
                            "Collaborated with ": "Partnered cross-functionally with ",
                            "Implemented ": "Delivered ",
                        }
                        for src_prefix, dst_prefix in polite_upgrades.items():
                            if improved_b.startswith(src_prefix):
                                improved_b = dst_prefix + improved_b[len(src_prefix) :]
                                break
                    if improved_b != b:
                        changed_bullets += 1
                        proposed_changes.append(
                            {
                                "section": "experience",
                                "item_key": f"exp_{e_idx}_bullet_{b_idx}",
                                "original_text": b,
                                "proposed_text": improved_b,
                                "reason": "Enhanced professional tone, action verbs, and role relevance.",
                            }
                        )
                    if b_idx < len(ach):
                        new_ach.append(improved_b)
                    else:
                        new_resp.append(improved_b)
                exp["achievements"] = new_ach
                exp["responsibilities"] = new_resp

        if changed_bullets > 0:
            summaries.append(f"Refined and prioritized {changed_bullets} bullet(s) in Work Experience.")

    # 5. Projects
    if "projects" in target_sections:
        projs = updated.get("projects", [])
        changed_proj = 0
        for p_idx, proj in enumerate(projs):
            orig_desc = proj.get("description", "")
            techs = proj.get("technologies", []) or []
            if any(k in low for k in ["concise", "reduce", "two pages", "2 pages", "trim"]) and len(proj.get("contributions", [])) > 1:
                proj["contributions"] = proj["contributions"][:1]
                changed_proj += 1
            elif orig_desc:
                tech_str = f" Built with {', '.join(techs[:4])}." if techs and techs[0].lower() not in orig_desc.lower() else ""
                new_desc = orig_desc.strip().rstrip(".")
                if not new_desc.lower().startswith(("engineered", "architected", "developed", "built", "designed")):
                    new_desc = f"Engineered {new_desc[0].lower() + new_desc[1:]}" if len(new_desc) > 1 else new_desc
                new_desc = new_desc + "." + tech_str
                if new_desc != orig_desc:
                    proj["description"] = new_desc
                    changed_proj += 1
                    proposed_changes.append(
                        {
                            "section": "projects",
                            "item_key": f"project_{p_idx}_desc",
                            "original_text": orig_desc,
                            "proposed_text": new_desc,
                            "reason": "Improved project description clarity and technical impact.",
                        }
                    )
        if changed_proj > 0:
            summaries.append(f"Improved {changed_proj} project description(s).")

    if not summaries:
        summaries.append(f"Reviewed {', '.join(target_sections)}; current content already aligns with your instruction.")

    return updated, proposed_changes, " ".join(summaries)


def run_conversational_edit(
    instruction: str,
    current_content: Dict[str, Any],
    master_data: Dict[str, Any],
    requirements: Dict[str, Any],
    job_description: str,
    ai_provider: AIProvider,
    confirm_claim: bool = False,
) -> Dict[str, Any]:
    """
    Controlled Conversational Editing Pipeline:
    1. Sanitize user instruction
    2. Identify target sections
    3. Verify against factual accuracy / unverified claims
    4. Modify ONLY targeted sections (preserving unrelated sections)
    5. Validate factual integrity against master resume
    6. Return revised structured_content + change summary
    """
    clean_instruction = sanitize_untrusted_text(instruction, max_length=2000)
    target_sections = identify_target_sections(clean_instruction)

    if not confirm_claim:
        needs_confirm, question = detect_unverified_claim_request(clean_instruction, master_data)
        if needs_confirm:
            return {
                "needs_confirmation": True,
                "confirmation_question": question,
                "target_sections": target_sections,
                "revised_content": current_content,
                "proposed_changes": [],
                "change_summary": question,
            }

    # Try LLM provider if configured (non-local_smart), strictly merging ONLY target_sections
    if not isinstance(ai_provider, LocalSmartProvider):
        try:
            prompt = PROMPTS["conversational_edit"]
            llm_out = ai_provider.generate_json(
                system_prompt=prompt["system"],
                user_prompt=prompt["user"].format(
                    target_sections=", ".join(target_sections),
                    instruction=clean_instruction,
                    job_description=sanitize_untrusted_text(job_description, 5000),
                    master_json=json.dumps(master_data, ensure_ascii=False),
                    current_json=json.dumps(current_content, ensure_ascii=False),
                ),
            )
            if isinstance(llm_out, dict):
                if llm_out.get("needs_confirmation") and not confirm_claim:
                    return {
                        "needs_confirmation": True,
                        "confirmation_question": llm_out.get("confirmation_question")
                        or "Please confirm this modification is supported by your real experience.",
                        "target_sections": target_sections,
                        "revised_content": current_content,
                        "proposed_changes": [],
                        "change_summary": llm_out.get("confirmation_question") or "Confirmation required.",
                    }
                upd_secs = llm_out.get("updated_sections") or {}
                if isinstance(upd_secs, dict) and upd_secs:
                    candidate = copy.deepcopy(current_content)
                    if "headline" in target_sections and isinstance(upd_secs.get("headline"), str):
                        candidate.setdefault("profile", {})["headline"] = upd_secs["headline"]
                    if "summary" in target_sections and isinstance(upd_secs.get("summary"), str):
                        candidate.setdefault("profile", {})["summary"] = upd_secs["summary"]
                    if "technical_skills" in target_sections and isinstance(upd_secs.get("technical_skills"), dict):
                        candidate["technical_skills"] = upd_secs["technical_skills"]
                    if "experience" in target_sections and isinstance(upd_secs.get("work_experience"), list):
                        candidate["work_experience"] = upd_secs["work_experience"]
                    if "projects" in target_sections and isinstance(upd_secs.get("projects"), list):
                        candidate["projects"] = upd_secs["projects"]

                    is_valid, issues = validate_factual_integrity(master_data, candidate)
                    if is_valid:
                        return {
                            "needs_confirmation": False,
                            "confirmation_question": None,
                            "target_sections": target_sections,
                            "revised_content": candidate,
                            "proposed_changes": llm_out.get("proposed_changes", []),
                            "change_summary": llm_out.get("change_summary") or f"Updated {', '.join(target_sections)}.",
                        }
        except Exception:
            pass

    # Deterministic Local Engine
    revised, proposed_changes, summary = _apply_deterministic_instruction(
        clean_instruction,
        target_sections,
        current_content,
        master_data,
        requirements,
        job_description,
        confirm_claim=confirm_claim,
    )

    if not confirm_claim:
        is_valid, issues = validate_factual_integrity(master_data, revised)
        if not is_valid:
            return {
                "needs_confirmation": True,
                "confirmation_question": f"Blocked unverified factual change: {'; '.join(issues)}. Confirm if this is accurate.",
                "target_sections": target_sections,
                "revised_content": current_content,
                "proposed_changes": [],
                "change_summary": "; ".join(issues),
            }

    return {
        "needs_confirmation": False,
        "confirmation_question": None,
        "target_sections": target_sections,
        "revised_content": revised,
        "proposed_changes": proposed_changes,
        "change_summary": summary,
    }
