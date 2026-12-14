import re
from typing import Any, Dict, List, Tuple

from app.ai.prompts import PROMPTS, sanitize_untrusted_text
from app.ai.provider import AIProvider, LocalSmartProvider
from app.schemas.schemas import ExtractedJobRequirements
from app.services.skills_taxonomy import extract_known_skills_from_text, normalize_skill

SOFT_SKILLS_LIST = [
    "communication",
    "leadership",
    "collaboration",
    "problem solving",
    "problem-solving",
    "mentoring",
    "agile",
    "scrum",
    "ownership",
    "cross-functional",
    "stakeholder management",
    "analytical thinking",
    "adaptability",
    "teamwork",
]


def infer_job_metadata(description_text: str, job_title: str = "", company_name: str = "") -> Tuple[str, str]:
    """Infer job title and company name from plain-text JD if omitted by the user."""
    title = (job_title or "").strip()
    company = (company_name or "").strip()
    lines = [ln.strip() for ln in (description_text or "").splitlines() if ln.strip()]

    if not company:
        m = re.search(r"(?:^|\n)([A-Z][A-Za-z0-9&.\- ]{1,40})\s+is\s+(?:looking\s+for|hiring|seeking)", description_text)
        if m:
            company = m.group(1).strip()
        else:
            m2 = re.search(r"(?:Company|Organization)\s*:\s*([^\n]+)", description_text, re.I)
            if m2:
                company = m2.group(1).strip()[:80]

    if not title:
        m = re.search(
            r"(?:looking\s+for|hiring|seeking)\s+(?:a|an)\s+([A-Z][A-Za-z0-9/+\- ]{2,60}?)(?:\s+to\s+|\s+with\s+|\.|,|\n)",
            description_text,
        )
        if m:
            title = m.group(1).strip()
        else:
            m2 = re.search(r"(?:Job\s+Title|Role|Position)\s*:\s*([^\n]+)", description_text, re.I)
            if m2:
                title = m2.group(1).strip()[:80]
            elif lines and len(lines[0]) <= 70:
                title = lines[0]

    return (title or "Target Role", company or "")


def heuristic_analyze_job(
    description_text: str,
    job_title: str,
    company_name: str,
) -> Dict[str, Any]:
    job_title, company_name = infer_job_metadata(description_text, job_title, company_name)
    lines = [ln.strip() for ln in description_text.splitlines() if ln.strip()]
    low = description_text.lower()

    # Experience extraction
    exp_match = re.search(r"(\d+\+?\s*(?:to|-|–)?\s*\d*\s+years?\s+(?:of\s+)?experience[^\n.,]*)", description_text, re.I)
    required_experience = exp_match.group(1).strip() if exp_match else "Not explicitly specified"

    # Seniority
    seniority = "Mid-Level"
    tl = job_title.lower()
    if any(w in tl for w in ["principal", "staff", "distinguished", "architect"]):
        seniority = "Staff / Principal"
    elif any(w in tl for w in ["senior", "sr.", "lead"]):
        seniority = "Senior"
    elif any(w in tl for w in ["junior", "jr.", "entry", "associate", "intern"]):
        seniority = "Junior / Entry"

    # Split sections heuristically to classify required vs preferred
    req_lines: List[str] = []
    pref_lines: List[str] = []
    resp_lines: List[str] = []
    edu_lines: List[str] = []

    mode = "general"
    for ln in lines:
        ln_low = ln.lower()
        if any(k in ln_low for k in ["preferred", "nice to have", "bonus", "plus", "desired"]):
            mode = "preferred"
            continue
        elif any(k in ln_low for k in ["requirements", "qualifications", "what you bring", "must have", "skills required"]):
            mode = "required"
            continue
        elif any(k in ln_low for k in ["responsibilities", "what you will do", "what you'll do", "your role", "duties"]):
            mode = "responsibilities"
            continue

        clean_ln = ln.lstrip("•-*– ").strip()
        if any(deg in ln_low for deg in ["bachelor", "master", "phd", "b.s.", "m.s.", "degree", "computer science"]):
            edu_lines.append(clean_ln)

        if mode == "preferred":
            pref_lines.append(clean_ln)
        elif mode == "required":
            req_lines.append(clean_ln)
        elif mode == "responsibilities":
            resp_lines.append(clean_ln)
        else:
            if ln.startswith(("•", "-", "*")):
                resp_lines.append(clean_ln)

    all_skills = extract_known_skills_from_text(description_text)
    req_skills = extract_known_skills_from_text("\n".join(req_lines)) if req_lines else []
    pref_skills = extract_known_skills_from_text("\n".join(pref_lines)) if pref_lines else []

    if not req_skills:
        # Take top skills mentioned early or multiple times
        freq = sorted(all_skills, key=lambda s: low.count(s.lower()), reverse=True)
        split_idx = max(1, (len(freq) * 2) // 3)
        req_skills = freq[:split_idx]
        pref_skills = [s for s in freq[split_idx:] if s not in req_skills]
    else:
        pref_skills = [s for s in (pref_skills or all_skills) if s not in req_skills]

    soft_skills = [s.title() for s in SOFT_SKILLS_LIST if s in low]

    # Industry knowledge keywords
    industry_terms = [
        term
        for term in [
            "SaaS",
            "FinTech",
            "E-commerce",
            "AI/ML",
            "Cloud Computing",
            "Microservices",
            "Distributed Systems",
            "Security",
            "DevOps",
            "Accessibility",
            "Performance Optimization",
            "SEO",
            "Analytics",
        ]
        if term.lower() in low
    ]

    # Categorize keywords
    must_have = req_skills[:6]
    important = req_skills[6:] + [s for s in all_skills if s not in req_skills and s not in pref_skills][:5]
    nice_to_have = pref_skills[:5]
    optional = pref_skills[5:] + soft_skills[:4]

    important_keywords = list(dict.fromkeys(must_have + important + industry_terms))
    ats_keywords = list(dict.fromkeys(all_skills + industry_terms + soft_skills))

    req = ExtractedJobRequirements(
        job_title=job_title,
        company=company_name,
        required_experience=required_experience,
        required_skills=req_skills,
        preferred_skills=pref_skills,
        technical_stack=all_skills,
        responsibilities=resp_lines[:8],
        education_requirements=edu_lines[:3] or ["Bachelor's degree in Computer Science or equivalent practical experience"],
        industry_knowledge=industry_terms,
        seniority_level=seniority,
        soft_skills=soft_skills,
        important_keywords=important_keywords,
        ats_keywords=ats_keywords,
        expected_qualifications=(req_lines or resp_lines)[:6],
        categorized_keywords={
            "must_have": must_have,
            "important": important,
            "nice_to_have": nice_to_have,
            "optional": optional,
        },
    )
    return req.model_dump()


def analyze_job_description(
    description_text: str,
    job_title: str,
    company_name: str,
    ai_provider: AIProvider,
) -> Tuple[Dict[str, Any], str]:
    sanitized = sanitize_untrusted_text(description_text)
    if not isinstance(ai_provider, LocalSmartProvider):
        try:
            prompt = PROMPTS["job_analysis"]
            result = ai_provider.generate_json(
                system_prompt=prompt["system"],
                user_prompt=prompt["user"].format(
                    job_title=job_title,
                    company_name=company_name,
                    job_description=sanitized,
                ),
                schema=ExtractedJobRequirements,
            )
            # Normalize extracted skills cleanly
            result["required_skills"] = [normalize_skill(s) for s in result.get("required_skills", [])]
            result["preferred_skills"] = [normalize_skill(s) for s in result.get("preferred_skills", [])]
            result["technical_stack"] = [normalize_skill(s) for s in result.get("technical_stack", [])]
            return result, ai_provider.provider_name
        except Exception:
            pass
    return heuristic_analyze_job(sanitized, job_title, company_name), "local_smart"
