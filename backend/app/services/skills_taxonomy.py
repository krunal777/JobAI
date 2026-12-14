from typing import Dict, List, Set, Tuple

# Canonical skill name -> category
SKILL_CATALOG: Dict[str, str] = {
    # Programming Languages
    "Python": "programming_languages",
    "TypeScript": "programming_languages",
    "JavaScript": "programming_languages",
    "Java": "programming_languages",
    "Go": "programming_languages",
    "Rust": "programming_languages",
    "C++": "programming_languages",
    "C#": "programming_languages",
    "SQL": "programming_languages",
    "HTML": "programming_languages",
    "CSS": "programming_languages",
    "Bash": "programming_languages",
    # Frameworks
    "React": "frameworks",
    "Next.js": "frameworks",
    "Node.js": "frameworks",
    "Express": "frameworks",
    "FastAPI": "frameworks",
    "Django": "frameworks",
    "Flask": "frameworks",
    "Spring Boot": "frameworks",
    "Angular": "frameworks",
    "Vue.js": "frameworks",
    "Tailwind CSS": "frameworks",
    "NestJS": "frameworks",
    ".NET": "frameworks",
    # Libraries
    "Redux": "libraries",
    "TanStack Query": "libraries",
    "Pandas": "libraries",
    "NumPy": "libraries",
    "PyTorch": "libraries",
    "TensorFlow": "libraries",
    "scikit-learn": "libraries",
    "SQLAlchemy": "libraries",
    "Pydantic": "libraries",
    "Prisma": "libraries",
    "GraphQL": "libraries",
    "REST APIs": "libraries",
    # Databases
    "PostgreSQL": "databases",
    "MySQL": "databases",
    "SQLite": "databases",
    "MongoDB": "databases",
    "Redis": "databases",
    "Elasticsearch": "databases",
    "DynamoDB": "databases",
    # Cloud & DevOps
    "AWS": "cloud_technologies",
    "GCP": "cloud_technologies",
    "Azure": "cloud_technologies",
    "Docker": "cloud_technologies",
    "Kubernetes": "cloud_technologies",
    "Terraform": "cloud_technologies",
    "CI/CD": "cloud_technologies",
    "GitHub Actions": "cloud_technologies",
    "Vercel": "cloud_technologies",
    "Linux": "cloud_technologies",
    # Tools
    "Git": "tools",
    "Jest": "tools",
    "Pytest": "tools",
    "Playwright": "tools",
    "Cypress": "tools",
    "Figma": "tools",
    "Jira": "tools",
    "Webpack": "tools",
    "Vite": "tools",
    "Kafka": "tools",
}

# Lowercase alias -> canonical skill name
SKILL_ALIASES: Dict[str, str] = {
    "py": "Python",
    "python3": "Python",
    "ts": "TypeScript",
    "js": "JavaScript",
    "es6": "JavaScript",
    "ecmascript": "JavaScript",
    "reactjs": "React",
    "react.js": "React",
    "nextjs": "Next.js",
    "next": "Next.js",
    "nodejs": "Node.js",
    "node": "Node.js",
    "expressjs": "Express",
    "express.js": "Express",
    "vuejs": "Vue.js",
    "vue": "Vue.js",
    "tailwind": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    "postgres": "PostgreSQL",
    "psql": "PostgreSQL",
    "mongo": "MongoDB",
    "amazon web services": "AWS",
    "ec2": "AWS",
    "s3": "AWS",
    "lambda": "AWS",
    "ecs": "AWS",
    "google cloud": "GCP",
    "google cloud platform": "GCP",
    "microsoft azure": "Azure",
    "k8s": "Kubernetes",
    "ci cd": "CI/CD",
    "github action": "GitHub Actions",
    "rest": "REST APIs",
    "restful": "REST APIs",
    "restful apis": "REST APIs",
    "rest api": "REST APIs",
    "sklearn": "scikit-learn",
    "react query": "TanStack Query",
}

# Related cloud/ecosystem indicators that imply relevant experience
RELATED_SKILL_INDICATORS: Dict[str, List[str]] = {
    "AWS": ["ec2", "s3", "lambda", "rds", "cloudfront", "iam", "ecs", "eks", "aws"],
    "GCP": ["bigquery", "cloud run", "gke", "pub/sub", "gcp", "google cloud"],
    "Azure": ["aks", "azure functions", "cosmos db", "azure"],
    "CI/CD": ["github actions", "jenkins", "gitlab ci", "circleci", "ci/cd", "pipeline"],
    "SQL": ["postgresql", "mysql", "sqlite", "sql server", "oracle", "sql"],
    "React": ["next.js", "redux", "react native", "react"],
    "JavaScript": ["typescript", "react", "node.js", "next.js", "javascript"],
    "TypeScript": ["next.js", "nest", "angular", "typescript"],
    "Testing": ["pytest", "jest", "playwright", "cypress", "unit testing", "integration testing"],
}

STRONG_ACTION_VERBS: Dict[str, str] = {
    "worked on": "Engineered",
    "helped with": "Collaborated to deliver",
    "responsible for": "Led",
    "made": "Built",
    "did": "Executed",
    "handled": "Managed",
    "improved": "Optimized",
    "created": "Architected and implemented",
    "built": "Developed",
    "used": "Leveraged",
    "fixed": "Resolved",
    "maintained": "Sustained and enhanced",
}


def normalize_skill(raw: str) -> str:
    cleaned = raw.strip()
    low = cleaned.lower()
    if low in SKILL_ALIASES:
        return SKILL_ALIASES[low]
    for canonical in SKILL_CATALOG:
        if canonical.lower() == low:
            return canonical
    return cleaned


def extract_known_skills_from_text(text: str) -> List[str]:
    if not text:
        return []
    low = text.lower()
    found: Set[str] = set()
    import re

    for canonical in SKILL_CATALOG:
        escaped = re.escape(canonical.lower())
        pattern = rf"(?<![a-z0-9_]){escaped}(?![a-z0-9_])"
        if re.search(pattern, low):
            found.add(canonical)
    for alias, canonical in SKILL_ALIASES.items():
        if len(alias) <= 2:
            continue
        escaped = re.escape(alias)
        pattern = rf"(?<![a-z0-9_]){escaped}(?![a-z0-9_])"
        if re.search(pattern, low):
            found.add(canonical)
    return sorted(found)


def categorize_skills(skills: List[str]) -> Dict[str, List[str]]:
    grouped: Dict[str, List[str]] = {
        "programming_languages": [],
        "frameworks": [],
        "libraries": [],
        "tools": [],
        "databases": [],
        "cloud_technologies": [],
        "other": [],
    }
    seen: Set[str] = set()
    for skill in skills:
        canon = normalize_skill(skill)
        if not canon or canon.lower() in seen:
            continue
        seen.add(canon.lower())
        cat = SKILL_CATALOG.get(canon, "other")
        grouped[cat].append(canon)
    return grouped


def flatten_technical_skills(tech_dict: Dict[str, List[str]]) -> List[str]:
    result: List[str] = []
    seen: Set[str] = set()
    for cat in (
        "programming_languages",
        "frameworks",
        "libraries",
        "databases",
        "cloud_technologies",
        "tools",
        "other",
    ):
        for s in tech_dict.get(cat, []) or []:
            canon = normalize_skill(str(s))
            if canon and canon.lower() not in seen:
                seen.add(canon.lower())
                result.append(canon)
    return result


def collect_all_resume_text(resume_data: dict) -> str:
    parts: List[str] = []
    pi = resume_data.get("personal_info", {})
    prof = resume_data.get("profile", {})
    parts.extend([pi.get("full_name", ""), prof.get("headline", ""), prof.get("summary", "")])
    for exp in resume_data.get("work_experience", []):
        parts.extend([exp.get("company", ""), exp.get("job_title", "")])
        parts.extend(exp.get("responsibilities", []))
        parts.extend(exp.get("achievements", []))
        parts.extend(exp.get("technologies", []))
    for edu in resume_data.get("education", []):
        parts.extend([edu.get("institution", ""), edu.get("degree", ""), edu.get("field_of_study", "")])
    for proj in resume_data.get("projects", []):
        parts.extend([proj.get("name", ""), proj.get("description", "")])
        parts.extend(proj.get("contributions", []))
        parts.extend(proj.get("technologies", []))
    parts.extend(flatten_technical_skills(resume_data.get("technical_skills", {})))
    for cert in resume_data.get("certifications", []):
        parts.extend([cert.get("name", ""), cert.get("issuer", "")])
    parts.extend(resume_data.get("relevant_achievements", []))
    return "\n".join(str(p) for p in parts if p)


def find_skill_in_resume(skill: str, resume_data: dict) -> Tuple[str, str]:
    """
    Returns (status, evidence) where status is one of:
    'Strong match', 'Partial match', 'Relevant experience found', 'Missing from resume'
    """
    canon = normalize_skill(skill)
    canon_low = canon.lower()
    listed_skills = [s.lower() for s in flatten_technical_skills(resume_data.get("technical_skills", {}))]
    all_text = collect_all_resume_text(resume_data).lower()

    # Check direct presence in listed skills + experience/projects
    in_listed = canon_low in listed_skills or skill.lower() in listed_skills
    exp_evidence: List[str] = []
    for exp in resume_data.get("work_experience", []):
        blob = " ".join(
            [exp.get("job_title", "")]
            + exp.get("responsibilities", [])
            + exp.get("achievements", [])
            + exp.get("technologies", [])
        ).lower()
        if canon_low in blob or skill.lower() in blob:
            exp_evidence.append(f"{exp.get('job_title', 'Role')} at {exp.get('company', 'Company')}")

    proj_evidence: List[str] = []
    for proj in resume_data.get("projects", []):
        blob = " ".join(
            [proj.get("name", ""), proj.get("description", "")]
            + proj.get("contributions", [])
            + proj.get("technologies", [])
        ).lower()
        if canon_low in blob or skill.lower() in blob:
            proj_evidence.append(f"Project: {proj.get('name', 'Project')}")

    if in_listed and (exp_evidence or proj_evidence):
        ev = ", ".join((exp_evidence + proj_evidence)[:2])
        return "Strong match", f"Listed in Technical Skills and applied in {ev}"
    if exp_evidence:
        return "Strong match", f"Demonstrated in {', '.join(exp_evidence[:2])}"
    if proj_evidence and in_listed:
        return "Strong match", f"Listed in skills and used in {', '.join(proj_evidence[:2])}"
    if in_listed:
        return "Partial match", "Listed in Technical Skills; add concrete bullet examples in Experience/Projects to strengthen."
    if proj_evidence:
        return "Relevant experience found", f"Found in {', '.join(proj_evidence[:2])}"

    # Check equivalent / related ecosystem indicators
    indicators = RELATED_SKILL_INDICATORS.get(canon, [])
    for ind in indicators:
        if ind in all_text:
            return "Relevant experience found", f"Related ecosystem indicator '{ind}' found in resume."

    # Check aliases in raw text
    for alias, target in SKILL_ALIASES.items():
        if target.lower() == canon_low and alias in all_text:
            return "Strong match", f"Equivalent term '{alias}' found in resume."

    return "Missing from resume", "Not present in master resume skills, experience, or projects."
