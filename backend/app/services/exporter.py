import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from app.services.document_parser import clean_resume_artifacts
from app.services.skills_taxonomy import flatten_technical_skills

TEMPLATE_DEFINITIONS: Dict[str, Dict[str, Any]] = {
    "modern_professional": {
        "label": "Modern Professional",
        "description": "Balanced hierarchy with crisp section dividers and subtle navy accent.",
        "default_accent": "#1e3a5f",
        "default_font": "Helvetica",
        "header_align": "left",
    },
    "minimal_ats": {
        "label": "Minimal ATS Friendly",
        "description": "Ultra-clean monochrome single-column layout optimized for maximum parser accuracy.",
        "default_accent": "#111827",
        "default_font": "Helvetica",
        "header_align": "left",
    },
    "software_engineer": {
        "label": "Software Engineer",
        "description": "Highlights technical skills and engineering projects prominently.",
        "default_accent": "#0f4c81",
        "default_font": "Helvetica",
        "header_align": "left",
    },
    "senior_developer": {
        "label": "Senior Developer",
        "description": "Emphasizes leadership, architecture impact, and work history depth.",
        "default_accent": "#1e293b",
        "default_font": "Times-Roman",
        "header_align": "left",
    },
    "executive_professional": {
        "label": "Executive Professional",
        "description": "Refined classic header with centered identity block and executive summary.",
        "default_accent": "#172554",
        "default_font": "Times-Roman",
        "header_align": "center",
    },
}


def _safe_filename_part(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", (value or "").strip()).strip("_")
    return cleaned or "Resume"


def build_export_filename(
    full_name: str,
    company_name: str,
    job_title: str,
    ext: str,
) -> str:
    parts: List[str] = []
    if company_name and company_name.strip():
        parts.append(_safe_filename_part(company_name))
    if job_title and job_title.strip():
        parts.append(_safe_filename_part(job_title))
    elif full_name and full_name.strip():
        parts.append(_safe_filename_part(full_name))
    parts.extend(["Optimized", "Resume"])
    return f"{'_'.join(parts)}.{ext.lstrip('.')}"


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    hc = (hex_color or "#1e3a5f").lstrip("#")
    if len(hc) != 6:
        return (30, 58, 95)
    return tuple(int(hc[i : i + 2], 16) for i in (0, 2, 4))


def _map_pdf_font(font_name: str) -> Tuple[str, str]:
    low = (font_name or "").lower()
    if any(k in low for k in ["times", "georgia", "serif", "garamond"]):
        return ("Times-Roman", "Times-Bold")
    if any(k in low for k in ["courier", "mono", "consolas"]):
        return ("Courier", "Courier-Bold")
    return ("Helvetica", "Helvetica-Bold")


def _map_docx_font(font_name: str) -> str:
    low = (font_name or "").lower()
    if any(k in low for k in ["times", "georgia", "serif"]):
        return "Georgia"
    if any(k in low for k in ["courier", "mono"]):
        return "Consolas"
    return "Calibri"


def _escape_rl(text: str) -> str:
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def generate_pdf_resume(
    structured_content: Dict[str, Any],
    template_name: str,
    template_config: Dict[str, Any],
    output_path: Path,
) -> Path:
    import copy

    structured_content = clean_resume_artifacts(copy.deepcopy(structured_content))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmpl = TEMPLATE_DEFINITIONS.get(template_name, TEMPLATE_DEFINITIONS["modern_professional"])
    accent_hex = template_config.get("accent_color") or tmpl["default_accent"]
    accent_color = colors.HexColor(accent_hex)
    font_reg, font_bold = _map_pdf_font(template_config.get("font") or tmpl["default_font"])
    base_size = float(template_config.get("font_size", 10))
    line_spacing = float(template_config.get("line_spacing", 1.25))

    m_top = float(template_config.get("margin_top", 0.6)) * inch
    m_bottom = float(template_config.get("margin_bottom", 0.6)) * inch
    m_left = float(template_config.get("margin_left", 0.65)) * inch
    m_right = float(template_config.get("margin_right", 0.65)) * inch

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        topMargin=m_top,
        bottomMargin=m_bottom,
        leftMargin=m_left,
        rightMargin=m_right,
    )

    styles = getSampleStyleSheet()
    align = 1 if tmpl["header_align"] == "center" else 0
    name_style = ParagraphStyle(
        "ResumeName",
        parent=styles["Normal"],
        fontName=font_bold,
        fontSize=base_size + 8,
        leading=(base_size + 10),
        textColor=accent_color,
        alignment=align,
        spaceAfter=2,
    )
    contact_style = ParagraphStyle(
        "ResumeContact",
        parent=styles["Normal"],
        fontName=font_reg,
        fontSize=base_size - 1,
        leading=(base_size + 2),
        textColor=colors.HexColor("#334155"),
        alignment=align,
        spaceAfter=8,
    )
    section_hdr_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Normal"],
        fontName=font_bold,
        fontSize=base_size + 1,
        leading=(base_size + 4),
        textColor=accent_color,
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "ResumeBody",
        parent=styles["Normal"],
        fontName=font_reg,
        fontSize=base_size,
        leading=base_size * line_spacing,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=3,
    )
    sub_hdr_style = ParagraphStyle(
        "ItemHeader",
        parent=styles["Normal"],
        fontName=font_bold,
        fontSize=base_size,
        leading=base_size * line_spacing,
        textColor=colors.HexColor("#0f172a"),
        spaceBefore=4,
        spaceAfter=1,
    )
    bullet_style = ParagraphStyle(
        "ResumeBullet",
        parent=body_style,
        leftIndent=12,
        firstLineIndent=-8,
        spaceAfter=2,
    )

    story: List[Any] = []
    pi = structured_content.get("personal_info", {})
    prof = structured_content.get("profile", {})

    story.append(Paragraph(_escape_rl(pi.get("full_name") or "Candidate Name"), name_style))
    if prof.get("headline"):
        story.append(Paragraph(_escape_rl(prof["headline"]), contact_style))
    contact_items = [
        x
        for x in [
            pi.get("email"),
            pi.get("phone"),
            pi.get("location"),
            pi.get("linkedin"),
            pi.get("github"),
            pi.get("portfolio"),
        ]
        if x
    ]
    if contact_items:
        story.append(Paragraph(_escape_rl("  |  ".join(contact_items)), contact_style))

    story.append(HRFlowable(width="100%", thickness=1, color=accent_color, spaceAfter=6))

    def add_section_title(title: str):
        story.append(Paragraph(_escape_rl(title.upper()), section_hdr_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cbd5e1"), spaceAfter=4))

    section_order = template_config.get(
        "section_order",
        ["summary", "skills", "experience", "projects", "education", "certifications"],
    )

    for sec in section_order:
        if sec == "summary" and prof.get("summary"):
            add_section_title("Professional Summary")
            story.append(Paragraph(_escape_rl(prof["summary"]), body_style))

        elif sec == "skills":
            ts = structured_content.get("technical_skills", {})
            flat = flatten_technical_skills(ts)
            if flat:
                add_section_title("Technical Skills")
                cat_labels = [
                    ("Languages", ts.get("programming_languages", [])),
                    ("Frameworks", ts.get("frameworks", [])),
                    ("Libraries", ts.get("libraries", [])),
                    ("Databases", ts.get("databases", [])),
                    ("Cloud & DevOps", ts.get("cloud_technologies", [])),
                    ("Tools", ts.get("tools", [])),
                    ("Other", ts.get("other", [])),
                ]
                for lbl, vals in cat_labels:
                    if vals:
                        story.append(
                            Paragraph(
                                f"<b>{_escape_rl(lbl)}:</b> {_escape_rl(', '.join(vals))}",
                                body_style,
                            )
                        )

        elif sec == "experience" and structured_content.get("work_experience"):
            add_section_title("Work Experience")
            for exp in structured_content.get("work_experience", []):
                dates = " – ".join(x for x in [exp.get("start_date"), exp.get("end_date")] if x)
                hdr = " — ".join(x for x in [exp.get("job_title"), exp.get("company")] if x)
                if exp.get("location"):
                    hdr += f" ({exp.get('location')})"
                if dates:
                    hdr += f"  |  {dates}"
                story.append(Paragraph(_escape_rl(hdr), sub_hdr_style))
                for b in exp.get("achievements", []) + exp.get("responsibilities", []):
                    story.append(Paragraph(f"• {_escape_rl(b)}", bullet_style))

        elif sec == "projects" and structured_content.get("projects"):
            add_section_title("Projects")
            for proj in structured_content.get("projects", []):
                hdr = proj.get("name", "Project")
                if proj.get("technologies"):
                    hdr += f"  ({', '.join(proj['technologies'])})"
                story.append(Paragraph(_escape_rl(hdr), sub_hdr_style))
                if proj.get("description"):
                    story.append(Paragraph(_escape_rl(proj["description"]), body_style))
                for c in proj.get("contributions", []):
                    story.append(Paragraph(f"• {_escape_rl(c)}", bullet_style))

        elif sec == "education" and structured_content.get("education"):
            add_section_title("Education")
            for edu in structured_content.get("education", []):
                parts = [p for p in [edu.get("degree"), edu.get("field_of_study"), edu.get("institution"), edu.get("graduation_year")] if p]
                story.append(Paragraph(_escape_rl(" — ".join(parts)), body_style))

        elif sec == "certifications" and structured_content.get("certifications"):
            add_section_title("Certifications")
            for cert in structured_content.get("certifications", []):
                parts = [p for p in [cert.get("name"), cert.get("issuer"), cert.get("date")] if p]
                story.append(Paragraph(f"• {_escape_rl(' — '.join(parts))}", bullet_style))

    story.append(Spacer(1, 4))
    doc.build(story)
    return output_path


def generate_docx_resume(
    structured_content: Dict[str, Any],
    template_name: str,
    template_config: Dict[str, Any],
    output_path: Path,
) -> Path:
    import copy

    structured_content = clean_resume_artifacts(copy.deepcopy(structured_content))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmpl = TEMPLATE_DEFINITIONS.get(template_name, TEMPLATE_DEFINITIONS["modern_professional"])
    r, g, b = _hex_to_rgb(template_config.get("accent_color") or tmpl["default_accent"])
    accent_rgb = RGBColor(r, g, b)
    docx_font = _map_docx_font(template_config.get("font") or tmpl["default_font"])
    base_size = int(template_config.get("font_size", 10))

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(float(template_config.get("margin_top", 0.6)))
        section.bottom_margin = Inches(float(template_config.get("margin_bottom", 0.6)))
        section.left_margin = Inches(float(template_config.get("margin_left", 0.65)))
        section.right_margin = Inches(float(template_config.get("margin_right", 0.65)))

    pi = structured_content.get("personal_info", {})
    prof = structured_content.get("profile", {})

    name_p = doc.add_paragraph()
    if tmpl["header_align"] == "center":
        name_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    name_run = name_p.add_run(pi.get("full_name") or "Candidate Name")
    name_run.bold = True
    name_run.font.name = docx_font
    name_run.font.size = Pt(base_size + 8)
    name_run.font.color.rgb = accent_rgb
    name_p.paragraph_format.space_after = Pt(2)

    contact_items = [
        x
        for x in [
            pi.get("email"),
            pi.get("phone"),
            pi.get("location"),
            pi.get("linkedin"),
            pi.get("github"),
            pi.get("portfolio"),
        ]
        if x
    ]
    if contact_items:
        cp = doc.add_paragraph()
        if tmpl["header_align"] == "center":
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        crun = cp.add_run(" | ".join(contact_items))
        crun.font.name = docx_font
        crun.font.size = Pt(max(8, base_size - 1))
        cp.paragraph_format.space_after = Pt(6)

    def add_heading(title: str):
        hp = doc.add_paragraph()
        hp.paragraph_format.space_before = Pt(8)
        hp.paragraph_format.space_after = Pt(2)
        hr = hp.add_run(title.upper())
        hr.bold = True
        hr.font.name = docx_font
        hr.font.size = Pt(base_size + 1)
        hr.font.color.rgb = accent_rgb

    def add_body(text: str, bold_prefix: str = ""):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        if bold_prefix:
            br = p.add_run(bold_prefix)
            br.bold = True
            br.font.name = docx_font
            br.font.size = Pt(base_size)
        run = p.add_run(text)
        run.font.name = docx_font
        run.font.size = Pt(base_size)

    def add_bullet(text: str):
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(text)
        run.font.name = docx_font
        run.font.size = Pt(base_size)

    section_order = template_config.get(
        "section_order",
        ["summary", "skills", "experience", "projects", "education", "certifications"],
    )

    for sec in section_order:
        if sec == "summary" and prof.get("summary"):
            add_heading("Professional Summary")
            add_body(prof["summary"])
        elif sec == "skills":
            ts = structured_content.get("technical_skills", {})
            if flatten_technical_skills(ts):
                add_heading("Technical Skills")
                for lbl, key in [
                    ("Languages: ", "programming_languages"),
                    ("Frameworks: ", "frameworks"),
                    ("Libraries: ", "libraries"),
                    ("Databases: ", "databases"),
                    ("Cloud & DevOps: ", "cloud_technologies"),
                    ("Tools: ", "tools"),
                    ("Other: ", "other"),
                ]:
                    vals = ts.get(key, [])
                    if vals:
                        add_body(", ".join(vals), bold_prefix=lbl)
        elif sec == "experience" and structured_content.get("work_experience"):
            add_heading("Work Experience")
            for exp in structured_content.get("work_experience", []):
                dates = " – ".join(x for x in [exp.get("start_date"), exp.get("end_date")] if x)
                hdr = " — ".join(x for x in [exp.get("job_title"), exp.get("company")] if x)
                if dates:
                    hdr += f" ({dates})"
                add_body("", bold_prefix=hdr)
                for b_txt in exp.get("achievements", []) + exp.get("responsibilities", []):
                    add_bullet(b_txt)
        elif sec == "projects" and structured_content.get("projects"):
            add_heading("Projects")
            for proj in structured_content.get("projects", []):
                hdr = proj.get("name", "Project")
                if proj.get("technologies"):
                    hdr += f" ({', '.join(proj['technologies'])})"
                add_body("", bold_prefix=hdr)
                if proj.get("description"):
                    add_body(proj["description"])
                for c in proj.get("contributions", []):
                    add_bullet(c)
        elif sec == "education" and structured_content.get("education"):
            add_heading("Education")
            for edu in structured_content.get("education", []):
                parts = [p for p in [edu.get("degree"), edu.get("field_of_study"), edu.get("institution"), edu.get("graduation_year")] if p]
                add_body(" — ".join(parts))
        elif sec == "certifications" and structured_content.get("certifications"):
            add_heading("Certifications")
            for cert in structured_content.get("certifications", []):
                parts = [p for p in [cert.get("name"), cert.get("issuer"), cert.get("date")] if p]
                add_bullet(" — ".join(parts))

    doc.save(str(output_path))
    return output_path
