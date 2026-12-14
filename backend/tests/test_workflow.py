import io
from pathlib import Path
import pymupdf as fitz
from docx import Document
from fastapi.testclient import TestClient

from app.main import app


def test_full_resume_optimization_workflow():
    with TestClient(app) as client:
        # 1. Health check & Dashboard
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        dash = client.get("/api/dashboard")
        assert dash.status_code == 200
        assert dash.json()["metrics"]["total_jobs_analyzed"] >= 1

        # 2. Upload sample PDF master resume
        sample_pdf = Path(__file__).resolve().parent.parent.parent / "sample_data" / "sample_master_resume.pdf"
        assert sample_pdf.exists()
        with open(sample_pdf, "rb") as f:
            up = client.post(
                "/api/master-resumes/upload",
                files={"file": ("sample_master_resume.pdf", f, "application/pdf")},
                data={"profile_name": "E2E Test Master PDF"},
            )
        assert up.status_code == 200
        master_id = up.json()["id"]
        assert up.json()["structured_data"]["personal_info"]["full_name"] != ""
        assert "source_references" in up.json()

        # 3. Analyze & Optimize Job Description in 1 streamlined call
        jd = (
            "Google is hiring a Frontend Developer.\n"
            "Responsibilities:\n"
            "- Build web apps with React, TypeScript, and Next.js.\n"
            "- Write automated Playwright and Jest tests.\n"
            "Requirements:\n"
            "- 3+ years of React and TypeScript experience.\n"
            "- Familiarity with REST APIs, Docker, and CI/CD.\n"
            "Preferred:\n"
            "- GraphQL experience.\n"
        )
        ws_resp = client.post(
            "/api/jobs/analyze-and-optimize",
            json={
                "company_name": "Google",
                "job_title": "Frontend Developer",
                "description_text": jd,
                "master_resume_id": master_id,
            },
        )
        assert ws_resp.status_code == 200
        ws = ws_resp.json()
        job_id = ws["job"]["id"]
        ver_id = ws["active_version"]["id"]
        assert ws["active_version"]["version_number"] == 1
        assert ws["job"]["match_percentage"] > 0

        # 4. Conversational AI edit (Summary only)
        chat_resp = client.post(
            f"/api/jobs/{job_id}/chat",
            json={"instruction": "Make my professional summary stronger."},
        )
        assert chat_resp.status_code == 200
        ws2 = chat_resp.json()
        assert ws2["active_version"]["version_number"] == 2
        ver_id = ws2["active_version"]["id"]

        # 5. Run Final ATS Analyzer on active version
        ats_resp = client.post("/api/ats/analyze", json={"job_id": job_id, "resume_version_id": ver_id})
        assert ats_resp.status_code == 200
        assert 0 <= ats_resp.json()["overall_score"] <= 100
        assert "disclaimer" in ats_resp.json()

        # 6. Export & Download PDF and DOCX
        pdf_dl = client.get(f"/api/resumes/{ver_id}/download/pdf")
        assert pdf_dl.status_code == 200
        pdf_doc = fitz.open(stream=io.BytesIO(pdf_dl.content), filetype="pdf")
        extracted_text = "".join(p.get_text("text") for p in pdf_doc)
        pdf_doc.close()
        assert "Alex Morgan" in extracted_text

        docx_dl = client.get(f"/api/resumes/{ver_id}/download/docx")
        assert docx_dl.status_code == 200
        doc_obj = Document(io.BytesIO(docx_dl.content))
        docx_text = "\n".join(p.text for p in doc_obj.paragraphs)
        assert "Alex Morgan" in docx_text

        # 7. Clean up test job & test master resume
        assert client.delete(f"/api/jobs/{job_id}").status_code == 200
        assert client.delete(f"/api/master-resumes/{master_id}").status_code == 200


def test_page_footer_artifacts_removed_from_parse_and_export(tmp_path):
    from app.services.document_parser import heuristic_parse_resume
    from app.services.exporter import generate_docx_resume, generate_pdf_resume

    raw = (
        "Jane Doe\n"
        "Frontend Engineer\n"
        "jane@example.com\n"
        "Skills\n"
        "React, TypeScript, Page 1 of 2\n"
        "Education\n"
        "B.S. Computer Science - State University - 2020\n"
        "Page 2 of 2\n"
    )
    parsed = heuristic_parse_resume(raw)
    edu_text = " ".join(e.get("degree", "") for e in parsed["education"])
    skills_text = " ".join(parsed["technical_skills"].get("other", []))
    assert "Page 2 of 2" not in edu_text
    assert "Page 1 of 2" not in skills_text

    # Also verify exporter strips Page X of Y if injected directly
    dirty = {
        "personal_info": {"full_name": "Jane Doe", "email": "jane@example.com"},
        "profile": {"headline": "Frontend Engineer", "summary": "Frontend specialist."},
        "education": [{"id": "1", "degree": "B.S. CS", "institution": "State U", "graduation_year": "2020"}, {"id": "2", "degree": "Page 2 of 2", "institution": ""}],
        "technical_skills": {"other": ["React", "Page 1 of 2"]},
    }
    pdf_out = tmp_path / "out.pdf"
    docx_out = tmp_path / "out.docx"
    generate_pdf_resume(dirty, "modern_professional", {}, pdf_out)
    generate_docx_resume(dirty, "modern_professional", {}, docx_out)

    pdf_doc = fitz.open(str(pdf_out))
    ptxt = "".join(p.get_text("text") for p in pdf_doc)
    pdf_doc.close()
    assert "Page 2 of 2" not in ptxt
    assert "Page 1 of 2" not in ptxt

    dtxt = "\n".join(p.text for p in Document(str(docx_out)).paragraphs)
    assert "Page 2 of 2" not in dtxt
    assert "Page 1 of 2" not in dtxt
