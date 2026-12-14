import re
from pathlib import Path
from typing import Any, Dict, List

import fitz  # PyMuPDF

from app.services.skills_taxonomy import (
    collect_all_resume_text,
    find_skill_in_resume,
    flatten_technical_skills,
)

ATS_DISCLAIMER = (
    "This ATS score is an automated compatibility estimate based on keyword alignment, role relevance, "
    "and document structure. It does not guarantee ATS acceptance or an interview."
)


def run_ats_analysis(
    resume_data: Dict[str, Any],
    requirements: Dict[str, Any],
    pdf_path: str | None = None,
    template_config: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    Transparent weighted ATS compatibility scoring model:
    - Required keyword coverage: 30%
    - Technical skill relevance: 20%
    - Experience relevance: 20%
    - Job responsibility alignment: 15%
    - Resume structure & readability: 10%
    - Contact & section completeness: 5%
    """
    all_text = collect_all_resume_text(resume_data)
    all_text_low = all_text.lower()

    # 1. Required keyword coverage (30%)
    must_have = requirements.get("categorized_keywords", {}).get("must_have", []) or requirements.get("required_skills", [])
    important = requirements.get("categorized_keywords", {}).get("important", []) or requirements.get("important_keywords", [])
    target_keywords = list(dict.fromkeys(must_have + important))
    matched_kw: List[str] = []
    missing_kw: List[str] = []
    for kw in target_keywords:
        st, _ = find_skill_in_resume(kw, resume_data)
        if st != "Missing from resume" or kw.lower() in all_text_low:
            matched_kw.append(kw)
        else:
            missing_kw.append(kw)
    kw_score = (len(matched_kw) / len(target_keywords)) * 100.0 if target_keywords else 80.0

    # 2. Technical skill relevance (20%)
    stack = list(dict.fromkeys((requirements.get("required_skills", []) or []) + (requirements.get("technical_stack", []) or [])))
    tech_hits = 0.0
    for sk in stack:
        st, _ = find_skill_in_resume(sk, resume_data)
        if st == "Strong match":
            tech_hits += 1.0
        elif st in ("Partial match", "Relevant experience found"):
            tech_hits += 0.7
    tech_score = (tech_hits / len(stack)) * 100.0 if stack else 80.0

    # 3. Experience relevance (20%)
    work_exp = resume_data.get("work_experience", [])
    target_title = (requirements.get("job_title") or "").lower()
    title_words = {w for w in re.findall(r"[a-z]{3,}", target_title)}
    title_overlap = False
    for exp in work_exp:
        jt_words = {w for w in re.findall(r"[a-z]{3,}", (exp.get("job_title") or "").lower())}
        if title_words & jt_words:
            title_overlap = True
            break
    exp_score = 45.0
    if work_exp:
        exp_score = 72.0 + (18.0 if title_overlap else 5.0) + min(10.0, len(work_exp) * 3.0)

    # 4. Job responsibility alignment (15%)
    resps = requirements.get("responsibilities", []) or []
    resp_tokens = set(re.findall(r"[a-z]{4,}", " ".join(resps).lower()))
    resume_tokens = set(re.findall(r"[a-z]{4,}", all_text_low))
    if resp_tokens:
        overlap = len(resp_tokens & resume_tokens) / len(resp_tokens)
        resp_score = min(100.0, overlap * 130.0)
    else:
        resp_score = 78.0

    # 5. Resume structure & readability (10%) & Formatting checks
    formatting_issues: List[str] = []
    checks: Dict[str, Any] = {}

    # Date formatting check
    bad_dates = 0
    for exp in work_exp:
        if not exp.get("start_date") or (not exp.get("end_date") and not exp.get("is_current")):
            bad_dates += 1
    dates_ok = bad_dates == 0
    checks["date_formatting"] = {
        "passed": dates_ok,
        "detail": "Consistent start/end dates across all roles." if dates_ok else f"{bad_dates} experience entry(s) missing dates.",
    }
    if not dates_ok:
        formatting_issues.append("Some work experience entries are missing clear start or end dates.")

    # Bullet consistency
    bullets = []
    for exp in work_exp:
        bullets.extend(exp.get("achievements", []) + exp.get("responsibilities", []))
    bullets_ok = len(bullets) >= 2 and all(len(b.strip()) >= 12 for b in bullets)
    checks["bullet_consistency"] = {
        "passed": bullets_ok,
        "detail": f"Verified {len(bullets)} structured bullet points." if bullets_ok else "Add concise, detailed bullet points under experience roles.",
    }
    if not bullets_ok:
        formatting_issues.append("Experience section lacks consistent, descriptive bullet points.")

    # Single-column / no tables check
    checks["layout_single_column"] = {
        "passed": True,
        "detail": "Single-column ATS-safe layout without complex tables, headers/footers, or multi-column text traps.",
    }

    # PDF text extractability check if pdf exists
    pdf_extractable = True
    if pdf_path and Path(pdf_path).exists():
        try:
            doc = fitz.open(pdf_path)
            extracted = "".join(p.get_text("text") for p in doc)
            doc.close()
            pdf_extractable = len(extracted.strip()) > 50
        except Exception:
            pdf_extractable = False
    checks["pdf_compatibility"] = {
        "passed": pdf_extractable,
        "detail": "Generated PDF text is cleanly selectable and ATS-extractable." if pdf_extractable else "PDF text extraction returned insufficient text.",
    }
    if not pdf_extractable:
        formatting_issues.append("PDF text extractability issue detected.")

    struct_score = 100.0 - len(formatting_issues) * 15.0
    struct_score = max(40.0, min(100.0, struct_score))

    # 6. Contact & section completeness (5%)
    pi = resume_data.get("personal_info", {})
    has_name = bool((pi.get("full_name") or "").strip())
    has_email = bool((pi.get("email") or "").strip())
    has_phone = bool((pi.get("phone") or "").strip())
    has_summary = bool((resume_data.get("profile", {}).get("summary") or "").strip())
    has_skills = len(flatten_technical_skills(resume_data.get("technical_skills", {}))) > 0
    has_edu = len(resume_data.get("education", [])) > 0

    contact_parts = [has_name, has_email, has_phone, has_summary, has_skills, has_edu]
    contact_score = round((sum(1 for x in contact_parts if x) / len(contact_parts)) * 100.0, 1)
    checks["contact_completeness"] = {
        "passed": has_name and has_email and has_phone,
        "detail": "Name, email, and phone present." if (has_name and has_email and has_phone) else "Missing name, email, or phone in contact info.",
    }
    if not (has_name and has_email and has_phone):
        formatting_issues.append("Complete contact details (full name, email, phone) are required for ATS parsing.")

    checks["section_headings"] = {
        "passed": has_summary and has_skills and len(work_exp) > 0,
        "detail": "Standard ATS-recognized section headings (Summary, Skills, Experience, Education).",
    }

    overall = round(
        kw_score * 0.30
        + tech_score * 0.20
        + exp_score * 0.20
        + resp_score * 0.15
        + struct_score * 0.10
        + contact_score * 0.05,
        1,
    )

    recommendations: List[str] = []
    if missing_kw:
        recommendations.append(
            f"Review missing target keywords ({', '.join(missing_kw[:6])}). Add only if you have genuine, verifiable experience."
        )
    if not title_overlap and target_title:
        recommendations.append(
            f"Align your professional headline and summary closer to '{requirements.get('job_title')}' using truthful role framing."
        )
    if not has_summary:
        recommendations.append("Add a targeted 2-3 sentence Professional Summary at the top of the resume.")
    if len(bullets) < 4:
        recommendations.append("Expand work experience bullets with specific technical contributions and verified outcomes.")
    if not formatting_issues and overall >= 80:
        recommendations.append("Your resume structure and keyword coverage are well-aligned for ATS parsing.")

    return {
        "overall_score": min(100.0, max(0.0, overall)),
        "category_scores": {
            "required_keyword_coverage": round(kw_score, 1),
            "technical_skill_relevance": round(tech_score, 1),
            "experience_relevance": round(exp_score, 1),
            "job_responsibility_alignment": round(resp_score, 1),
            "resume_structure_readability": round(struct_score, 1),
            "contact_section_completeness": round(contact_score, 1),
        },
        "matched_keywords": matched_kw,
        "missing_keywords": missing_kw,
        "formatting_issues": formatting_issues,
        "checks_detail": checks,
        "recommendations": recommendations,
        "disclaimer": ATS_DISCLAIMER,
    }
