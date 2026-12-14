from datetime import datetime, timezone
import json
from typing import Any, Dict, List
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup

from app.ai.prompts import PROMPTS
from app.ai.provider import AIProvider, LocalSmartProvider
from app.services.skills_taxonomy import (
    extract_known_skills_from_text,
    find_skill_in_resume,
    flatten_technical_skills,
)

ROLE_MARKET_BENCHMARKS: Dict[str, List[str]] = {
    "frontend": ["TypeScript", "React", "Next.js", "Tailwind CSS", "Playwright", "GraphQL", "CI/CD", "Accessibility"],
    "backend": ["Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes", "Redis", "AWS", "REST APIs", "CI/CD"],
    "fullstack": ["TypeScript", "React", "Next.js", "Python", "Node.js", "PostgreSQL", "Docker", "AWS", "CI/CD"],
    "ai": ["Python", "PyTorch", "FastAPI", "Docker", "AWS", "SQL", "REST APIs", "Kubernetes"],
    "devops": ["Docker", "Kubernetes", "Terraform", "AWS", "CI/CD", "GitHub Actions", "Linux", "Python"],
    "data": ["Python", "SQL", "PostgreSQL", "Pandas", "NumPy", "AWS", "Docker", "scikit-learn"],
}


def _fetch_web_market_snippets(target_role: str, industry: str) -> List[Dict[str, str]]:
    """Lightweight optional web search returning snippets and source URLs."""
    query = quote_plus(f"{target_role} {industry} in demand skills hiring trends 2025 2026")
    url = f"https://html.duckduckgo.com/html/?q={query}"
    sources: List[Dict[str, str]] = []
    try:
        with httpx.Client(
            timeout=8.0,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AIResumeStudio/1.0"},
            follow_redirects=True,
        ) as client:
            resp = client.get(url)
            resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        now_iso = datetime.now(timezone.utc).isoformat()
        for res in soup.select(".result")[:5]:
            title_el = res.select_one(".result__title a")
            snippet_el = res.select_one(".result__snippet")
            if title_el:
                href = title_el.get("href", "")
                sources.append(
                    {
                        "title": title_el.get_text(" ", strip=True),
                        "url": href,
                        "snippet": snippet_el.get_text(" ", strip=True) if snippet_el else "",
                        "retrieved_at": now_iso,
                    }
                )
    except Exception:
        pass
    return sources


def generate_market_insights(
    target_role: str,
    industry: str,
    resume_data: Dict[str, Any],
    enable_web_search: bool,
    ai_provider: AIProvider,
) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    sources: List[Dict[str, str]] = []
    research_mode = "offline"

    if enable_web_search:
        sources = _fetch_web_market_snippets(target_role, industry)
        if sources:
            research_mode = "online"

    # Extract skills from web snippets if available + role benchmarks
    snippet_blob = " ".join(s.get("title", "") + " " + s.get("snippet", "") for s in sources)
    web_skills = extract_known_skills_from_text(snippet_blob)

    role_low = target_role.lower()
    benchmark_skills = ROLE_MARKET_BENCHMARKS["fullstack"]
    for key, vals in ROLE_MARKET_BENCHMARKS.items():
        if key in role_low:
            benchmark_skills = vals
            break

    market_skills = list(dict.fromkeys(web_skills + benchmark_skills))
    possessed: List[str] = []
    under_described: List[str] = []
    missing_from_master: List[str] = []

    for sk in market_skills:
        st, _ = find_skill_in_resume(sk, resume_data)
        if st == "Strong match":
            possessed.append(sk)
        elif st in ("Partial match", "Relevant experience found"):
            under_described.append(sk)
        else:
            missing_from_master.append(sk)

    # Optional LLM enrichment
    if not isinstance(ai_provider, LocalSmartProvider):
        try:
            prompt = PROMPTS["market_intelligence"]
            llm_out = ai_provider.generate_json(
                system_prompt=prompt["system"],
                user_prompt=prompt["user"].format(
                    target_role=target_role,
                    industry=industry,
                    web_snippets=json.dumps(sources, ensure_ascii=False),
                    resume_json=json.dumps(resume_data, ensure_ascii=False),
                ),
            )
            if isinstance(llm_out, dict) and llm_out.get("trending_skills"):
                return {
                    "target_role": target_role,
                    "industry": industry,
                    "research_mode": research_mode,
                    "trending_skills": llm_out.get("trending_skills", market_skills),
                    "in_demand_technologies": llm_out.get("in_demand_technologies", market_skills),
                    "possessed_skills": possessed,
                    "under_described_skills": under_described,
                    "missing_from_master": missing_from_master,
                    "recommended_learning": llm_out.get("recommended_learning", []),
                    "portfolio_project_suggestions": llm_out.get("portfolio_project_suggestions", []),
                    "career_progression": llm_out.get("career_progression", []),
                    "matching_job_titles": llm_out.get("matching_job_titles", []),
                    "market_relevance_summary": llm_out.get("market_relevance_summary", ""),
                    "sources": sources,
                    "research_date": now_iso,
                }
        except Exception:
            pass

    recommended_learning = []
    for idx, sk in enumerate(missing_from_master[:6]):
        priority = "High Priority" if idx < 2 else ("Medium Priority" if idx < 4 else "Low Priority")
        recommended_learning.append(
            {
                "skill": sk,
                "priority": priority,
                "reason": f"Frequently requested in {target_role} postings; not yet verified in your master resume.",
            }
        )

    portfolio_suggestions = [
        f"Build a production-grade {target_role} reference project integrating {', '.join(missing_from_master[:2] or market_skills[:2])} with automated tests and CI/CD.",
        f"Create a documented architecture case study highlighting {', '.join(possessed[:3] or ['core stack'])} scalability and performance.",
    ]

    master_headline = resume_data.get("profile", {}).get("headline", "") or target_role
    matching_titles = list(
        dict.fromkeys(
            [
                target_role,
                master_headline,
                f"Senior {target_role}" if "senior" not in role_low else target_role,
                "Full Stack Software Engineer",
                "Platform Engineer",
            ]
        )
    )[:5]

    career_progression = [
        f"Strengthen evidence for under-described skills ({', '.join(under_described[:3]) or 'existing projects'}) in work experience bullets.",
        f"Target high-priority skill gaps ({', '.join(missing_from_master[:3]) or 'system design'}) through hands-on portfolio projects before claiming them.",
        "Aim for Staff / Lead scope by documenting architectural trade-offs and cross-team delivery.",
    ]

    if not sources:
        sources = [
            {
                "title": "Local Offline Role Benchmark Index (Offline Mode)",
                "url": "local://market-benchmarks",
                "snippet": f"Offline curated benchmark for {target_role} in {industry}. Enable Market Research in Settings for live web sources.",
                "retrieved_at": now_iso,
            }
        ]

    summary = (
        f"Analyzed market expectations for {target_role} ({research_mode} mode). "
        f"You already demonstrate {len(possessed)} strong market-aligned skills, have {len(under_described)} skills that could be described more clearly in experience bullets, "
        f"and {len(missing_from_master)} skills recommended for future learning."
    )

    return {
        "target_role": target_role,
        "industry": industry,
        "research_mode": research_mode,
        "trending_skills": market_skills[:8],
        "in_demand_technologies": market_skills,
        "possessed_skills": possessed,
        "under_described_skills": under_described,
        "missing_from_master": missing_from_master,
        "recommended_learning": recommended_learning,
        "portfolio_project_suggestions": portfolio_suggestions,
        "career_progression": career_progression,
        "matching_job_titles": matching_titles,
        "market_relevance_summary": summary,
        "sources": sources,
        "research_date": now_iso,
    }


def build_career_skill_profiles(
    resume_data: Dict[str, Any],
    missing_skills_counter: Dict[str, int],
) -> List[Dict[str, str]]:
    profiles: List[Dict[str, str]] = []
    possessed = flatten_technical_skills(resume_data.get("technical_skills", {}))
    for sk in possessed[:10]:
        st, ev = find_skill_in_resume(sk, resume_data)
        if st == "Partial match":
            profiles.append(
                {
                    "skill_name": sk,
                    "category": "technical",
                    "status": "under_described",
                    "priority": "Medium Priority",
                    "evidence": ev,
                    "recommendation": f"Add a concrete work or project bullet demonstrating {sk} impact.",
                }
            )
        else:
            profiles.append(
                {
                    "skill_name": sk,
                    "category": "technical",
                    "status": "possessed",
                    "priority": "Low Priority",
                    "evidence": ev,
                    "recommendation": "Verified qualification in master resume.",
                }
            )

    sorted_gaps = sorted(missing_skills_counter.items(), key=lambda kv: kv[1], reverse=True)
    for idx, (gap_skill, count) in enumerate(sorted_gaps[:8]):
        priority = "High Priority" if idx < 3 or count >= 2 else "Medium Priority"
        profiles.append(
            {
                "skill_name": gap_skill,
                "category": "learning_recommendation",
                "status": "recommended_to_learn",
                "priority": priority,
                "evidence": f"Requested in {count} analyzed job(s); absent from master resume.",
                "recommendation": f"Learn {gap_skill} and build a portfolio project before adding to your resume.",
            }
        )
    return profiles
