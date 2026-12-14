import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pymupdf as fitz
from docx import Document

from app.ai.prompts import PROMPTS, sanitize_untrusted_text
from app.ai.provider import AIProvider, LocalSmartProvider
from app.schemas.schemas import StructuredResumeData
from app.services.skills_taxonomy import categorize_skills, extract_known_skills_from_text

ALLOWED_MASTER_EXTENSIONS = {".pdf"}
ALLOWED_EXTENSIONS = {".pdf", ".docx"}


class PDFExtractionError(ValueError):
    def __init__(self, message: str, code: str = "pdf_error"):
        super().__init__(message)
        self.code = code


def validate_upload_file(filename: str, size_bytes: int, max_bytes: int, pdf_only: bool = True) -> str:
    ext = Path(filename or "").suffix.lower()
    allowed = ALLOWED_MASTER_EXTENSIONS if pdf_only else ALLOWED_EXTENSIONS
    if ext not in allowed:
        if pdf_only:
            raise ValueError(f"Unsupported file type '{ext or 'unknown'}'. Please upload a PDF resume (.pdf).")
        raise ValueError(f"Unsupported file type '{ext}'. Only PDF and DOCX files are supported.")
    if size_bytes <= 0:
        raise ValueError("Uploaded file is empty.")
    if size_bytes > max_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.")
    return ext.lstrip(".")


def extract_text_from_pdf(file_path: Path) -> Tuple[str, Dict[str, Any]]:
    try:
        pdf_bytes = file_path.read_bytes()
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise PDFExtractionError(
            "The uploaded PDF file appears corrupted or invalid. Please re-export a valid PDF or paste your resume text manually.",
            code="corrupted_pdf",
        ) from exc

    try:
        if doc.is_encrypted or doc.needs_pass:
            raise PDFExtractionError(
                "This PDF is password-protected. Please remove the password protection or paste your resume text manually.",
                code="password_protected",
            )
        pages_text: List[str] = []
        for page in doc:
            pages_text.append(page.get_text("text"))
        full_text = "\n".join(pages_text)
        page_count = len(doc)
    except PDFExtractionError:
        raise
    except Exception as exc:
        raise PDFExtractionError(
            "Could not read text from this PDF file. Please upload a valid text-based PDF or paste your resume text manually.",
            code="corrupted_pdf",
        ) from exc
    finally:
        doc.close()

    cleaned = sanitize_untrusted_text(full_text)
    if len(cleaned.strip()) < 25:
        raise PDFExtractionError(
            "No extractable text was found in this PDF (it may be a scanned image or empty). Please upload a text-selectable PDF or paste your resume text manually.",
            code="empty_text",
        )

    meta = {
        "page_count": page_count,
        "pages_preview": [p.strip()[:2000] for p in pages_text],
        "selectable_text": True,
    }
    return cleaned, meta


def extract_text_from_docx(file_path: Path) -> Tuple[str, Dict[str, Any]]:
    doc = Document(str(file_path))
    lines: List[str] = []
    for para in doc.paragraphs:
        if para.text.strip():
            lines.append(para.text.strip())
    has_tables = len(doc.tables) > 0
    for table in doc.tables:
        for row in table.rows:
            row_vals = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_vals:
                lines.append(" | ".join(row_vals))
    full_text = "\n".join(lines)
    meta = {
        "page_count": 1,
        "pages_preview": [full_text[:4000]],
        "has_tables": has_tables,
        "selectable_text": True,
    }
    return sanitize_untrusted_text(full_text), meta


def extract_document_text(file_path: Path, file_type: str) -> Tuple[str, Dict[str, Any]]:
    if file_type == "pdf":
        return extract_text_from_pdf(file_path)
    if file_type == "docx":
        return extract_text_from_docx(file_path)
    raise ValueError(f"Unsupported file type: {file_type}")


PAGE_ARTIFACT_RE = re.compile(r"^(?:page\s+\d+(?:\s+of\s+\d+)?|\d+\s*/\s*\d+)$", re.I)


def is_page_artifact(line: str) -> bool:
    return bool(PAGE_ARTIFACT_RE.match((line or "").strip(" |-–—•")))


def clean_resume_artifacts(data: Dict[str, Any]) -> Dict[str, Any]:
    """Remove PDF page-footer artifacts (e.g. 'Page 1 of 2', 'Page 2 of 2') from structured resume data."""
    if not isinstance(data, dict):
        return data
    pi_name = (data.get("personal_info") or {}).get("full_name", "").strip().lower()
    headline = (data.get("profile") or {}).get("headline", "").strip().lower()

    if isinstance(data.get("education"), list):
        cleaned_edu = []
        for edu in data["education"]:
            deg = (edu.get("degree") or "").strip()
            inst = (edu.get("institution") or "").strip()
            if is_page_artifact(deg) or is_page_artifact(inst):
                continue
            if pi_name and deg.lower() == pi_name and (not inst or inst.lower() == headline or "developer" in inst.lower() or "engineer" in inst.lower()):
                continue
            cleaned_edu.append(edu)
        data["education"] = cleaned_edu

    ts = data.get("technical_skills")
    if isinstance(ts, dict):
        for cat, vals in ts.items():
            if isinstance(vals, list):
                ts[cat] = [v for v in vals if not is_page_artifact(str(v))]

    for exp in data.get("work_experience", []) or []:
        if isinstance(exp.get("responsibilities"), list):
            exp["responsibilities"] = [b for b in exp["responsibilities"] if not is_page_artifact(b)]
        if isinstance(exp.get("achievements"), list):
            exp["achievements"] = [b for b in exp["achievements"] if not is_page_artifact(b)]

    if isinstance(data.get("certifications"), list):
        data["certifications"] = [c for c in data["certifications"] if not is_page_artifact(c.get("name", ""))]
    if isinstance(data.get("awards"), list):
        data["awards"] = [a for a in data["awards"] if not is_page_artifact(a)]
    return data


def heuristic_parse_resume(raw_text: str) -> Dict[str, Any]:
    """Deterministic parser extracting structured fields from resume text without fabricating data."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip() and not is_page_artifact(ln)]
    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw_text)
    phone_match = re.search(r"(\+?\d[\d\s\-().]{7,}\d)", raw_text)
    linkedin_match = re.search(r"(https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?)", raw_text, re.I)
    github_match = re.search(r"(https?://(?:www\.)?github\.com/[A-Za-z0-9_-]+/?)", raw_text, re.I)
    portfolio_match = re.search(
        r"(https?://(?!(?:www\.)?(?:linkedin|github)\.com)[A-Za-z0-9.-]+\.[A-Za-z]{2,}[^\s]*)",
        raw_text,
        re.I,
    )

    full_name = ""
    headline = ""
    if lines:
        first = lines[0]
        if "@" not in first and len(first.split()) <= 5 and not re.search(r"\d{3}", first):
            full_name = first
        if len(lines) > 1 and "@" not in lines[1] and "|" not in lines[1] and len(lines[1]) < 90:
            headline = lines[1]

    # Section splitter
    section_headers = {
        "summary": r"^(professional\s+summary|summary|profile|about(\s+me)?|objective)\b",
        "experience": r"^(work\s+experience|experience|employment(\s+history)?|professional\s+experience)\b",
        "education": r"^(education|academic(\s+background)?)\b",
        "skills": r"^(technical\s+skills|skills|core\s+competencies|technologies)\b",
        "projects": r"^(projects|key\s+projects|selected\s+projects)\b",
        "certifications": r"^(certifications?|licenses?)\b",
        "awards": r"^(awards?|honors?)\b",
        "languages": r"^(languages?)\b",
    }

    sections: Dict[str, List[str]] = {"preamble": []}
    current = "preamble"
    for ln in lines:
        cleaned_hdr = re.sub(r"[:\-_]+$", "", ln).strip().lower()
        matched_sec = None
        if len(ln.split()) <= 5:
            for sec, pat in section_headers.items():
                if re.match(pat, cleaned_hdr):
                    matched_sec = sec
                    break
        if matched_sec:
            current = matched_sec
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(ln)

    summary_text = " ".join(sections.get("summary", []))
    years_match = re.search(r"(\d+(?:\.\d+)?)\+?\s+years?\s+(?:of\s+)?experience", raw_text, re.I)
    years_exp = float(years_match.group(1)) if years_match else None

    # Parse Work Experience
    work_experience: List[Dict[str, Any]] = []
    exp_lines = sections.get("experience", [])
    date_pat = re.compile(
        r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4})\s*[-–—to]+\s*((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4}|Present|Current)",
        re.I,
    )
    current_exp: Dict[str, Any] | None = None
    for ln in exp_lines:
        is_bullet = ln.startswith(("•", "-", "*", "–"))
        dm = date_pat.search(ln)
        if not is_bullet and (dm or "|" in ln or " at " in ln.lower() or " — " in ln):
            if current_exp:
                work_experience.append(current_exp)
            start_d, end_d = (dm.group(1), dm.group(2)) if dm else ("", "")
            header_clean = date_pat.sub("", ln).strip(" |-–—,")
            parts = [p.strip() for p in re.split(r"\s*[|@–—]\s*|\s+at\s+", header_clean) if p.strip()]
            title = parts[0] if parts else header_clean
            company = parts[1] if len(parts) > 1 else ""
            current_exp = {
                "id": str(uuid.uuid4())[:8],
                "company": company,
                "job_title": title,
                "location": parts[2] if len(parts) > 2 else "",
                "start_date": start_d,
                "end_date": end_d,
                "is_current": end_d.lower() in {"present", "current"},
                "responsibilities": [],
                "achievements": [],
                "technologies": [],
            }
        elif current_exp is not None:
            bullet_clean = ln.lstrip("•-*– ").strip()
            if bullet_clean:
                if re.search(r"\d+%|\$\d+|\d+x|reduced|increased|improved|saved", bullet_clean, re.I):
                    current_exp["achievements"].append(bullet_clean)
                else:
                    current_exp["responsibilities"].append(bullet_clean)
                found_tech = extract_known_skills_from_text(bullet_clean)
                for t in found_tech:
                    if t not in current_exp["technologies"]:
                        current_exp["technologies"].append(t)
    if current_exp:
        work_experience.append(current_exp)

    # Parse Education
    education: List[Dict[str, Any]] = []
    for ln in sections.get("education", []):
        yr_m = re.search(r"\b(19\d{2}|20\d{2})\b", ln)
        parts = [p.strip() for p in re.split(r"\s*[|–—-]\s*", ln) if p.strip()]
        if parts:
            education.append(
                {
                    "id": str(uuid.uuid4())[:8],
                    "degree": parts[0],
                    "institution": parts[1] if len(parts) > 1 else "",
                    "field_of_study": "",
                    "graduation_year": yr_m.group(1) if yr_m else "",
                    "gpa": None,
                    "highlights": [],
                }
            )

    # Parse Projects
    projects: List[Dict[str, Any]] = []
    cur_proj: Dict[str, Any] | None = None
    for ln in sections.get("projects", []):
        is_bullet = ln.startswith(("•", "-", "*", "–"))
        if not is_bullet and len(ln) < 110:
            if cur_proj:
                projects.append(cur_proj)
            parts = [p.strip() for p in re.split(r"\s*[|–—:]\s*", ln, maxsplit=1) if p.strip()]
            cur_proj = {
                "id": str(uuid.uuid4())[:8],
                "name": parts[0],
                "description": parts[1] if len(parts) > 1 else "",
                "contributions": [],
                "technologies": extract_known_skills_from_text(ln),
                "url": "",
            }
        elif cur_proj:
            clean_b = ln.lstrip("•-*– ").strip()
            cur_proj["contributions"].append(clean_b)
            for t in extract_known_skills_from_text(clean_b):
                if t not in cur_proj["technologies"]:
                    cur_proj["technologies"].append(t)
    if cur_proj:
        projects.append(cur_proj)

    # Parse Certifications
    certifications = [
        {"name": ln.lstrip("•-* ").strip(), "issuer": "", "date": ""}
        for ln in sections.get("certifications", [])
        if ln.strip()
    ]

    # Skills from entire resume + skills section
    skills_raw = extract_known_skills_from_text("\n".join(sections.get("skills", [])) + "\n" + raw_text)
    for ln in sections.get("skills", []):
        clean_ln = re.sub(r"^[A-Za-z\s&/]+:\s*", "", ln)
        for token in re.split(r"[,|•/]", clean_ln):
            tok = token.strip()
            if 1 < len(tok) <= 32 and tok not in skills_raw:
                skills_raw.append(tok)

    structured = StructuredResumeData(
        personal_info={
            "full_name": full_name,
            "email": email_match.group(0) if email_match else "",
            "phone": phone_match.group(1).strip() if phone_match else "",
            "location": "",
            "linkedin": linkedin_match.group(1) if linkedin_match else "",
            "portfolio": portfolio_match.group(1) if portfolio_match else "",
            "github": github_match.group(1) if github_match else "",
        },
        profile={
            "headline": headline,
            "summary": summary_text,
            "years_of_experience": years_exp,
        },
        work_experience=work_experience,
        education=education,
        technical_skills=categorize_skills(skills_raw),
        projects=projects,
        certifications=certifications,
        awards=[ln.lstrip("•-* ").strip() for ln in sections.get("awards", [])],
        languages=[ln.lstrip("•-* ").strip() for ln in sections.get("languages", [])],
        relevant_achievements=[],
    )
    return clean_resume_artifacts(structured.model_dump())


def extract_structured_resume(raw_text: str, ai_provider: AIProvider) -> Tuple[Dict[str, Any], str]:
    """Extract structured resume using configured AIProvider, falling back to deterministic parser."""
    sanitized = sanitize_untrusted_text(raw_text)
    if not isinstance(ai_provider, LocalSmartProvider):
        try:
            prompt = PROMPTS["resume_extraction"]
            result = ai_provider.generate_json(
                system_prompt=prompt["system"],
                user_prompt=prompt["user"].format(resume_text=sanitized),
                schema=StructuredResumeData,
            )
            # Ensure IDs on experience/education/projects
            for item in result.get("work_experience", []):
                item.setdefault("id", str(uuid.uuid4())[:8])
            for item in result.get("education", []):
                item.setdefault("id", str(uuid.uuid4())[:8])
            for item in result.get("projects", []):
                item.setdefault("id", str(uuid.uuid4())[:8])
            return clean_resume_artifacts(result), ai_provider.provider_name
        except Exception:
            pass
    return heuristic_parse_resume(sanitized), "local_smart"


def build_source_references(raw_text: str, structured_data: Dict[str, Any]) -> Dict[str, Any]:
    """Create verifiable source references mapping each extracted fact back to the original resume text."""
    lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip()]

    def _find_line_ref(snippet: str) -> Dict[str, Any]:
        if not snippet:
            return {"verified": False}
        needle = snippet.strip().lower()[:45]
        for idx, ln in enumerate(lines, start=1):
            if needle in ln.lower() or ln.lower()[:30] in snippet.lower():
                return {"verified": True, "line": idx, "excerpt": ln[:140]}
        return {"verified": bool(snippet in (raw_text or "")), "excerpt": snippet[:140]}

    refs: Dict[str, Any] = {
        "personal_info": {
            k: _find_line_ref(str(v))
            for k, v in (structured_data.get("personal_info") or {}).items()
            if v
        },
        "profile_summary": _find_line_ref((structured_data.get("profile") or {}).get("summary", "")),
        "work_experience": [],
        "projects": [],
        "education": [],
        "certifications": [],
    }
    for exp in structured_data.get("work_experience", []):
        refs["work_experience"].append(
            {
                "company": exp.get("company", ""),
                "job_title": exp.get("job_title", ""),
                "company_ref": _find_line_ref(exp.get("company", "")),
                "dates_ref": _find_line_ref(exp.get("start_date", "")),
                "bullet_count": len(exp.get("achievements", [])) + len(exp.get("responsibilities", [])),
            }
        )
    for proj in structured_data.get("projects", []):
        refs["projects"].append({"name": proj.get("name", ""), "ref": _find_line_ref(proj.get("name", ""))})
    for edu in structured_data.get("education", []):
        refs["education"].append({"institution": edu.get("institution", ""), "ref": _find_line_ref(edu.get("institution", ""))})
    for cert in structured_data.get("certifications", []):
        refs["certifications"].append({"name": cert.get("name", ""), "ref": _find_line_ref(cert.get("name", ""))})
    return refs
