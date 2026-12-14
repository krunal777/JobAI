import json
import re
from typing import Any, Dict, List, Tuple

from app.ai.prompts import PROMPTS
from app.ai.provider import AIProvider, LocalSmartProvider
from app.schemas.schemas import MatchScoreBreakdown
from app.services.skills_taxonomy import (
    collect_all_resume_text,
    find_skill_in_resume,
    flatten_technical_skills,
    normalize_skill,
)


def _tokenize(text: str) -> set:
    return set(re.findall(r"[a-z0-9+#.]{2,}", text.lower()))


def heuristic_match_resume(resume_data: Dict[str, Any], requirements: Dict[str, Any]) -> Dict[str, Any]:
    req_skills = requirements.get("required_skills", []) or []
    pref_skills = requirements.get("preferred_skills", []) or []
    stack = requirements.get("technical_stack", []) or []
    all_target_skills = list(dict.fromkeys([normalize_skill(s) for s in (req_skills + stack + pref_skills)]))

    comparisons: List[Dict[str, str]] = []
    matched_weight = 0.0
    total_weight = 0.0
    missing_reqs: List[str] = []

    matched_skills: List[str] = []
    partially_matched_skills: List[str] = []
    missing_skills: List[str] = []

    req_set = {normalize_skill(s).lower() for s in req_skills}
    for skill in all_target_skills:
        weight = 2.0 if skill.lower() in req_set else 1.0
        total_weight += weight
        status, evidence = find_skill_in_resume(skill, resume_data)
        comparisons.append(
            {
                "skill": skill,
                "status": status,
                "evidence": evidence,
                "explanation": f"{status}: {evidence}",
            }
        )
        if status == "Strong match":
            matched_weight += weight * 1.0
            matched_skills.append(skill)
        elif status == "Partial match":
            matched_weight += weight * 0.72
            partially_matched_skills.append(skill)
        elif status == "Relevant experience found":
            matched_weight += weight * 0.65
            partially_matched_skills.append(skill)
        else:
            missing_skills.append(skill)
            if skill.lower() in req_set:
                missing_reqs.append(skill)

    tech_score = round((matched_weight / total_weight) * 100, 1) if total_weight > 0 else 75.0

    # Keyword match
    ats_kw = requirements.get("ats_keywords", []) or all_target_skills
    resume_text = collect_all_resume_text(resume_data).lower()
    kw_hits = 0
    for kw in ats_kw:
        st, _ = find_skill_in_resume(kw, resume_data)
        if st != "Missing from resume" or kw.lower() in resume_text:
            kw_hits += 1
    keyword_score = round((kw_hits / len(ats_kw)) * 100, 1) if ats_kw else 75.0

    # Experience relevance
    work_exp = resume_data.get("work_experience", [])
    resp_tokens = _tokenize(" ".join(requirements.get("responsibilities", [])))
    exp_tokens = _tokenize(
        " ".join(
            [
                " ".join([e.get("job_title", "")] + e.get("responsibilities", []) + e.get("achievements", []))
                for e in work_exp
            ]
        )
    )
    overlap_ratio = len(resp_tokens & exp_tokens) / max(1, len(resp_tokens)) if resp_tokens else 0.5
    years = resume_data.get("profile", {}).get("years_of_experience") or len(work_exp) * 1.8
    req_years_m = re.search(r"(\d+)", str(requirements.get("required_experience", "")))
    req_years = int(req_years_m.group(1)) if req_years_m else 3
    years_factor = min(1.0, years / max(1, req_years))
    exp_score = round(min(100.0, (overlap_ratio * 0.6 + years_factor * 0.4) * 115), 1)
    if not work_exp:
        exp_score = 20.0

    # Project relevance
    projects = resume_data.get("projects", [])
    proj_tokens = _tokenize(
        " ".join(
            [
                " ".join([p.get("name", ""), p.get("description", "")] + p.get("technologies", []) + p.get("contributions", []))
                for p in projects
            ]
        )
    )
    target_tokens = _tokenize(" ".join(all_target_skills + requirements.get("responsibilities", [])))
    proj_score = round(min(100.0, (len(proj_tokens & target_tokens) / max(1, min(12, len(target_tokens)))) * 100), 1) if projects else 45.0

    # Education match
    edu = resume_data.get("education", [])
    edu_reqs = " ".join(requirements.get("education_requirements", [])).lower()
    if edu:
        edu_score = 92.0 if any(k in edu_reqs for k in ["bachelor", "master", "degree", "computer", ""]) else 85.0
    else:
        edu_score = 50.0

    overall = round(
        tech_score * 0.32
        + exp_score * 0.28
        + keyword_score * 0.20
        + proj_score * 0.12
        + edu_score * 0.08,
        1,
    )

    weak_sections: List[str] = []
    if not resume_data.get("profile", {}).get("summary"):
        weak_sections.append("Professional Summary is empty or needs tailoring to the target role.")
    if tech_score < 65:
        weak_sections.append("Technical Skills alignment can be strengthened by surfacing verified relevant tools.")
    if exp_score < 65:
        weak_sections.append("Work Experience bullets need stronger alignment with the job's core responsibilities.")
    if not projects:
        weak_sections.append("Projects section is missing; relevant projects improve technical credibility.")

    # Transferable skills from master resume not directly named in JD
    master_skills = flatten_technical_skills(resume_data.get("technical_skills", {}))
    target_low = {s.lower() for s in all_target_skills}
    transferable = [s for s in master_skills if s.lower() not in target_low][:8]

    explanations = {
        "overall_compatibility": f"Weighted composite of technical skills ({tech_score}%), experience ({exp_score}%), keywords ({keyword_score}%), projects ({proj_score}%), and education ({edu_score}%).",
        "technical_skills_match": f"Evaluated {len(all_target_skills)} target skills against your skills, work history, and projects (including equivalent names).",
        "experience_relevance": f"Compared {len(work_exp)} experience entries and ~{round(years, 1)} years against '{requirements.get('required_experience', 'role expectations')}'.",
        "keyword_match": f"Matched {kw_hits} of {len(ats_kw)} extracted ATS & industry keywords.",
        "project_relevance": f"Evaluated {len(projects)} project(s) for overlap with the target technical stack.",
        "education_match": "Checked degree and academic background against stated education requirements.",
    }

    # Relevant projects & experience gaps
    relevant_projects: List[str] = []
    for p in projects:
        p_blob = " ".join([p.get("name", ""), p.get("description", "")] + p.get("technologies", [])).lower()
        if any(sk.lower() in p_blob for sk in all_target_skills):
            relevant_projects.append(p.get("name", "Project"))

    experience_gaps: List[str] = []
    if years < req_years:
        experience_gaps.append(
            f"Role requests {requirements.get('required_experience', f'{req_years}+ years')}; master resume shows ~{round(years, 1)} years."
        )
    if missing_reqs:
        experience_gaps.append(f"No direct evidence found for required skills: {', '.join(missing_reqs[:6])}.")

    breakdown = MatchScoreBreakdown(
        overall_compatibility=overall,
        experience_relevance=exp_score,
        technical_skills_match=tech_score,
        keyword_match=keyword_score,
        project_relevance=proj_score,
        education_match=edu_score,
        score_explanations=explanations,
        skill_comparisons=comparisons,
        matched_skills=matched_skills,
        partially_matched_skills=partially_matched_skills,
        missing_skills=missing_skills,
        missing_requirements=missing_reqs,
        weak_sections=weak_sections,
        transferable_skills=transferable,
        relevant_projects=relevant_projects,
        experience_gaps=experience_gaps,
    )
    return breakdown.model_dump()


def match_resume_to_job(
    resume_data: Dict[str, Any],
    requirements: Dict[str, Any],
    ai_provider: AIProvider,
) -> Tuple[Dict[str, Any], str]:
    if not isinstance(ai_provider, LocalSmartProvider):
        try:
            prompt = PROMPTS["resume_matching"]
            result = ai_provider.generate_json(
                system_prompt=prompt["system"],
                user_prompt=prompt["user"].format(
                    resume_json=json.dumps(resume_data, ensure_ascii=False),
                    requirements_json=json.dumps(requirements, ensure_ascii=False),
                ),
                schema=MatchScoreBreakdown,
            )
            return result, ai_provider.provider_name
        except Exception:
            pass
    return heuristic_match_resume(resume_data, requirements), "local_smart"
