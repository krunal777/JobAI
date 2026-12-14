import copy
import io
from pathlib import Path

import pymupdf as fitz
from docx import Document
from fastapi.testclient import TestClient

from app.main import app


def _make_blank_pdf_bytes() -> bytes:
    doc = fitz.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


def test_comprehensive_jd_conversational_workflow():
    sample_pdf = Path(__file__).resolve().parent.parent.parent / "sample_data" / "sample_master_resume.pdf"
    assert sample_pdf.exists()

    created_master_ids = []
    created_job_ids = []

    try:
        with TestClient(app) as client:
            # 1. Master PDF upload succeeds
            with open(sample_pdf, "rb") as f:
                res = client.post(
                    "/api/master-resumes/upload",
                    files={"file": ("master.pdf", f, "application/pdf")},
                    data={"profile_name": "Comprehensive Test Master"},
                )
            assert res.status_code == 200
            master = res.json()
            master_id = master["id"]
            created_master_ids.append(master_id)
            master_snapshot = copy.deepcopy(master["structured_data"])
            assert master["original_filename"] == "master.pdf"
            assert master["source_references"]

            # 2. Unsupported file type is rejected
            bad_type = client.post(
                "/api/master-resumes/upload",
                files={"file": ("resume.txt", io.BytesIO(b"hello world"), "text/plain")},
            )
            assert bad_type.status_code == 400
            assert bad_type.json()["detail"]["code"] == "unsupported_file_type"

            # 3. Corrupted PDF is handled correctly
            corrupted = client.post(
                "/api/master-resumes/upload",
                files={"file": ("broken.pdf", io.BytesIO(b"%PDF-1.4-not-valid-bytes"), "application/pdf")},
            )
            assert corrupted.status_code == 422
            assert corrupted.json()["detail"]["code"] == "corrupted_pdf"

            # 4. Empty extracted content (scanned/blank PDF) is handled correctly
            blank = client.post(
                "/api/master-resumes/upload",
                files={"file": ("blank.pdf", io.BytesIO(_make_blank_pdf_bytes()), "application/pdf")},
            )
            assert blank.status_code == 422
            assert blank.json()["detail"]["code"] == "empty_text"

            # 6 & 7. Empty / short JD is rejected; valid plain-text JD without optional fields succeeds
            short_jd = client.post("/api/jobs/analyze-and-optimize", json={"description_text": "short"})
            assert short_jd.status_code == 422

            jd_frontend = (
                "Acme Tech is hiring a Senior Frontend Engineer.\n"
                "Responsibilities:\n"
                "- Architect scalable UI applications with React, TypeScript, and Next.js.\n"
                "- Collaborate with product teams and write Playwright tests.\n"
                "Requirements:\n"
                "- 4+ years experience with React, TypeScript, Next.js, and Tailwind CSS.\n"
                "- Familiarity with GraphQL and Kubernetes.\n"
            )
            ws1_resp = client.post(
                "/api/jobs/analyze-and-optimize",
                json={"description_text": jd_frontend, "master_resume_id": master_id},
            )
            assert ws1_resp.status_code == 200
            ws1 = ws1_resp.json()
            job1_id = ws1["job"]["id"]
            created_job_ids.append(job1_id)

            # 8 & 9 & 10. Structured analysis & missing skills detected & V1 generated
            match1 = ws1["job"]["match_report"]
            assert "React" in match1["matched_skills"]
            assert "GraphQL" in match1["missing_skills"]
            assert "Kubernetes" in match1["missing_skills"]
            v1 = ws1["active_version"]
            assert v1["version_number"] == 1
            orig_projects = copy.deepcopy(v1["structured_content"]["projects"])
            orig_education = copy.deepcopy(v1["structured_content"]["education"])

            # 11. Fabricated achievement / unverified skill asks for confirmation
            fab_resp = client.post(
                f"/api/jobs/{job1_id}/chat",
                json={"instruction": "Add 95% revenue growth and claim Rust expertise."},
            )
            assert fab_resp.status_code == 200
            fab_ws = fab_resp.json()
            assert fab_ws["messages"][-1]["needs_confirmation"] is True
            assert fab_ws["active_version"]["id"] == v1["id"]  # Unchanged!

            # 12 & 13. Conversational section editing modifies ONLY summary, preserving unrelated sections
            chat_sum = client.post(
                f"/api/jobs/{job1_id}/chat",
                json={"instruction": "Rewrite my summary in a more confident tone focusing on React and Next.js."},
            )
            assert chat_sum.status_code == 200
            ws_v2 = chat_sum.json()
            v2 = ws_v2["active_version"]
            assert v2["version_number"] == 2
            assert v2["structured_content"]["profile"]["summary"] != v1["structured_content"]["profile"]["summary"]
            assert v2["structured_content"]["projects"] == orig_projects
            assert v2["structured_content"]["education"] == orig_education

            # 15 & 16 & 17. Manual edit + snapshot V3 + autosave update
            manual_content = copy.deepcopy(v2["structured_content"])
            manual_content["projects"][0]["description"] = "Custom manually edited telemetry project description for Acme."
            save_v3 = client.post(
                f"/api/jobs/{job1_id}/versions/save",
                json={
                    "structured_content": manual_content,
                    "create_version": True,
                    "expected_revision": ws_v2["job"]["current_revision"],
                },
            )
            assert save_v3.status_code == 200
            ws_v3 = save_v3.json()
            v3 = ws_v3["active_version"]
            assert v3["version_number"] == 3
            assert "Custom manually edited telemetry" in v3["structured_content"]["projects"][0]["description"]

            # 25. Stale expected_revision fails with 409 Conflict
            stale = client.post(
                f"/api/jobs/{job1_id}/versions/save",
                json={
                    "structured_content": manual_content,
                    "create_version": False,
                    "expected_revision": 1,
                },
            )
            assert stale.status_code == 409

            # 18. Restore previous version (V1), then restore V3 back
            rest_v1 = client.post(f"/api/jobs/{job1_id}/versions/restore", json={"version_id": v1["id"]})
            assert rest_v1.status_code == 200
            assert rest_v1.json()["active_version"]["version_number"] == 4

            rest_v3 = client.post(f"/api/jobs/{job1_id}/versions/restore", json={"version_id": v3["id"]})
            assert rest_v3.status_code == 200
            v5 = rest_v3.json()["active_version"]
            assert v5["version_number"] == 5
            assert "Custom manually edited telemetry" in v5["structured_content"]["projects"][0]["description"]

            # 19 & 20 & 21 & 22. ATS on latest content + PDF & DOCX export contain manual edits
            ats_final = client.post("/api/ats/analyze", json={"job_id": job1_id, "resume_version_id": v5["id"]})
            assert ats_final.status_code == 200

            pdf_res = client.get(f"/api/resumes/{v5['id']}/download/pdf")
            assert pdf_res.status_code == 200
            pdf_doc = fitz.open(stream=io.BytesIO(pdf_res.content), filetype="pdf")
            pdf_txt = "".join(p.get_text("text") for p in pdf_doc)
            pdf_doc.close()
            assert "Custom manually edited telemetry" in pdf_txt

            docx_res = client.get(f"/api/resumes/{v5['id']}/download/docx")
            assert docx_res.status_code == 200
            doc_obj = Document(io.BytesIO(docx_res.content))
            docx_txt = "\n".join(p.text for p in doc_obj.paragraphs)
            assert "Custom manually edited telemetry" in docx_txt

            # 14 & 24. Second independent Job Workspace remains isolated
            jd_backend = (
                "CloudScale Inc. is seeking a Backend Python Engineer.\n"
                "Requirements:\n"
                "- Python, FastAPI, PostgreSQL, Docker, AWS.\n"
            )
            ws2_resp = client.post(
                "/api/jobs/analyze-and-optimize",
                json={
                    "company_name": "CloudScale",
                    "job_title": "Backend Python Engineer",
                    "description_text": jd_backend,
                    "master_resume_id": master_id,
                },
            )
            assert ws2_resp.status_code == 200
            ws2 = ws2_resp.json()
            job2_id = ws2["job"]["id"]
            created_job_ids.append(job2_id)
            assert len(ws2["messages"]) == 1  # Independent conversation history
            assert "Custom manually edited telemetry" not in str(ws2["active_version"]["structured_content"])

            # 23. Master resume remains completely unchanged
            mr_check = client.get(f"/api/master-resumes/{master_id}")
            assert mr_check.status_code == 200
            assert mr_check.json()["structured_data"] == master_snapshot

        # 5. Persistence across fresh TestClient (simulated app restart)
        with TestClient(app) as client2:
            persisted_mr = client2.get(f"/api/master-resumes/{master_id}")
            assert persisted_mr.status_code == 200
            assert persisted_mr.json()["structured_data"] == master_snapshot
            persisted_ws1 = client2.get(f"/api/jobs/{job1_id}/workspace")
            assert persisted_ws1.status_code == 200
            assert len(persisted_ws1.json()["messages"]) >= 3
            assert "Custom manually edited telemetry" in persisted_ws1.json()["active_version"]["structured_content"]["projects"][0]["description"]
    finally:
        with TestClient(app) as cleanup_client:
            for jid in created_job_ids:
                cleanup_client.delete(f"/api/jobs/{jid}")
            for mid in created_master_ids:
                cleanup_client.delete(f"/api/master-resumes/{mid}")
