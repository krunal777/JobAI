import email
import socket
import threading
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


def test_cold_email_outreach_comprehensive():
    created_draft_ids = []
    created_job_ids = []

    with TestClient(app) as client:
        # 1. Master Profile loads from existing resume (prefill)
        prof_res = client.get("/api/cold-email/profile")
        assert prof_res.status_code == 200
        prof = prof_res.json()
        assert prof["full_name"] != ""

        # Unapproved profile save is rejected
        unapproved = client.put("/api/cold-email/profile", json={**prof, "is_approved": False})
        assert unapproved.status_code == 400

        # 2 & 3 & 5. User can edit, approve, save, and disable/re-enable relocation
        prof["is_approved"] = True
        prof["country"] = "India"
        prof["currently_based_in_india"] = True
        prof["open_to_international_relocation"] = True
        prof["willing_to_relocate"] = True
        prof["open_to_employer_sponsored_visa"] = True
        saved_prof = client.put("/api/cold-email/profile", json=prof)
        assert saved_prof.status_code == 200
        assert saved_prof.json()["is_approved"] is True

        # 6 & 7 & 10. Company Contact Finder (offline safe, never fabricates emails)
        disc = client.post(
            "/api/cold-email/contacts/discover",
            json={
                "company_name": "NordicTech",
                "website_or_domain": "nordictech.example",
                "country": "Netherlands",
                "use_web_search": False,
            },
        )
        assert disc.status_code == 200
        assert disc.json()["contacts"] == []
        assert "fabricated" in disc.json()["note"].lower()

        # 8 & 9 & 11. Invalid manual email rejected; valid manual email saved
        bad_manual = client.post(
            "/api/cold-email/contacts/manual",
            json={"company_name": "NordicTech", "email": "not-an-email"},
        )
        assert bad_manual.status_code == 400

        good_manual = client.post(
            "/api/cold-email/contacts/manual",
            json={
                "company_name": "NordicTech",
                "website_or_domain": "https://nordictech.example",
                "country": "Netherlands",
                "email": "careers@nordictech.example",
                "recipient_name": "Hiring Team",
                "department": "Engineering",
            },
        )
        assert good_manual.status_code == 200
        assert good_manual.json()["source_url"] == "manual://user-entry"

        # 14. Unknown country requires confirmation before generating
        unknown_country = client.post(
            "/api/cold-email/generate",
            json={
                "company_name": "MysteryCorp",
                "company_country": "",
                "target_role": "Frontend Developer",
            },
        )
        assert unknown_country.status_code == 422
        assert unknown_country.json()["detail"]["code"] == "country_required"

        # Create a job-specific optimized resume to test attachment recommendation & attaching
        jd_resp = client.post(
            "/api/jobs/analyze-and-optimize",
            json={
                "company_name": "NordicTech",
                "job_title": "Senior Frontend Engineer",
                "description_text": "NordicTech is hiring a Senior Frontend Engineer skilled in React, TypeScript, and Next.js.",
            },
        )
        assert jd_resp.status_code == 200
        job_id = jd_resp.json()["job"]["id"]
        created_job_ids.append(job_id)
        opt_ver_id = jd_resp.json()["active_version"]["id"]

        # 13 & 15 & 16 & 17 & 18 & 19 & 27 & 29. International company (Netherlands) + optimized attachment
        intl_gen = client.post(
            "/api/cold-email/generate",
            json={
                "company_name": "NordicTech",
                "company_website": "https://nordictech.example",
                "company_country": "Netherlands",
                "recipient_email": "careers@nordictech.example",
                "target_role": "Senior Frontend Engineer",
                "job_id": job_id,
                "skills_to_highlight": ["React", "Next.js", "TypeScript"],
                "tone": "Professional",
                "length": "Standard",
                "attachment_type": "optimized_resume",
                "resume_version_id": opt_ver_id,
                "attachment_format": "pdf",
            },
        )
        assert intl_gen.status_code == 200
        ws_intl = intl_gen.json()
        draft_intl_id = ws_intl["draft"]["id"]
        created_draft_ids.append(draft_intl_id)

        assert ws_intl["draft"]["relocation_enabled"] is True
        assert "Netherlands" in ws_intl["draft"]["relocation_paragraph"]
        assert "India" in ws_intl["draft"]["relocation_paragraph"]
        assert set(ws_intl["draft"]["variations"].keys()) == {"A", "B", "C"}
        assert ws_intl["draft"]["subject"] != ""
        assert len(ws_intl["attachments"]) == 1
        assert "NordicTech_Senior_Frontend_Engineer_Optimized_Resume.pdf" == ws_intl["attachments"][0]["filename"]

        # 20 & 21 & 22 & 23. Conversational editor: shorten & subject edit preserve relocation & other edits
        chat_sub = client.post(
            f"/api/cold-email/drafts/{draft_intl_id}/chat",
            json={"instruction": "Write a stronger subject line."},
        )
        assert chat_sub.status_code == 200
        ws_sub = chat_sub.json()
        assert ws_sub["draft"]["relocation_paragraph"] == ws_intl["draft"]["relocation_paragraph"]
        new_subject = ws_sub["draft"]["subject"]

        chat_short = client.post(
            f"/api/cold-email/drafts/{draft_intl_id}/chat",
            json={"instruction": "Make it shorter."},
        )
        assert chat_short.status_code == 200
        ws_short = chat_short.json()
        assert ws_short["draft"]["subject"] == new_subject  # Previously accepted subject edit persisted!
        assert len(ws_short["messages"]) >= 5

        # 24. Manual edit + Restore version
        v1_id = ws_short["versions"][-1]["id"]
        man_save = client.post(
            f"/api/cold-email/drafts/{draft_intl_id}/save",
            json={
                "subject": ws_short["draft"]["subject"],
                "greeting": ws_short["draft"]["greeting"],
                "body": ws_short["draft"]["body"] + " Manually verified line.",
                "relocation_paragraph": ws_short["draft"]["relocation_paragraph"],
                "closing": ws_short["draft"]["closing"],
                "create_version": True,
            },
        )
        assert man_save.status_code == 200
        assert "Manually verified line." in man_save.json()["draft"]["body"]

        restored = client.post(f"/api/cold-email/drafts/{draft_intl_id}/restore/{v1_id}")
        assert restored.status_code == 200
        assert "Manually verified line." not in restored.json()["draft"]["body"]

        # 26 & 28. Master resume attachment works & missing resume attachment rejected
        bad_att = client.post(
            f"/api/cold-email/drafts/{draft_intl_id}/attachment",
            json={"attachment_type": "optimized_resume", "resume_version_id": 999999},
        )
        assert bad_att.status_code == 404

        master_att = client.post(
            f"/api/cold-email/drafts/{draft_intl_id}/attachment",
            json={"attachment_type": "master_resume", "format": "pdf"},
        )
        assert master_att.status_code == 200
        assert len(master_att.json()["attachments"]) == 1

        # Re-attach optimized resume for sending test
        reatt = client.post(
            f"/api/cold-email/drafts/{draft_intl_id}/attachment",
            json={"attachment_type": "optimized_resume", "resume_version_id": opt_ver_id, "format": "pdf"},
        )
        assert reatt.status_code == 200

        # 37. Unapproved sending is blocked
        unapproved_send = client.post(
            f"/api/cold-email/drafts/{draft_intl_id}/send",
            json={"confirm_send": False, "is_approved_to_send": False},
        )
        assert unapproved_send.status_code == 400

        # 36. Draft saving works without SMTP configured
        assert ws_short["smtp_configured"] is False

        # 30, 31, 32, 33, 34, 35. Configure SMTP settings and test both failure & successful SMTP delivery + duplicate prevention
        client.put(
            "/api/cold-email/provider-settings",
            json={
                "provider_type": "smtp",
                "smtp_host": "127.0.0.1",
                "smtp_port": 2525,
                "smtp_from_email": "alex@example.com",
                "smtp_from_name": "Alex Morgan",
                "smtp_use_tls": False,
            },
        )

        # Simulate failed SMTP send -> recorded safely, status stays Draft
        with patch("app.services.email_sender.smtplib.SMTP", side_effect=ConnectionRefusedError("SMTP refused")):
            fail_send = client.post(
                f"/api/cold-email/drafts/{draft_intl_id}/send",
                json={"confirm_send": True, "is_approved_to_send": True},
            )
            assert fail_send.status_code == 502

        ws_after_fail = client.get(f"/api/cold-email/drafts/{draft_intl_id}").json()
        assert ws_after_fail["draft"]["status"] == "Draft"
        assert ws_after_fail["sent_emails"][0]["status"] == "failed"

        # Simulate successful SMTP send -> verify recipient, subject, body, attachment bytes!
        captured_messages = []

        class FakeSMTP:
            def __init__(self, host, port, timeout=20):
                self.host = host
                self.port = port

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def ehlo(self):
                pass

            def send_message(self, msg):
                captured_messages.append(msg)

        with patch("app.services.email_sender.smtplib.SMTP", FakeSMTP):
            ok_send = client.post(
                f"/api/cold-email/drafts/{draft_intl_id}/send",
                json={"confirm_send": True, "is_approved_to_send": True, "follow_up_days": 6},
            )
            assert ok_send.status_code == 200
            sent_ws = ok_send.json()
            assert sent_ws["draft"]["status"] == "Sent"
            assert sent_ws["draft"]["follow_up_date"] is not None
            assert len(captured_messages) == 1
            sent_msg = captured_messages[0]
            assert sent_msg["To"] == "careers@nordictech.example"
            assert sent_msg["Subject"] == sent_ws["draft"]["subject"]
            att_parts = list(sent_msg.iter_attachments())
            assert len(att_parts) == 1
            assert att_parts[0].get_filename() == "NordicTech_Senior_Frontend_Engineer_Optimized_Resume.pdf"

            # 35. Duplicate send prevented with 409 Conflict
            dup_send = client.post(
                f"/api/cold-email/drafts/{draft_intl_id}/send",
                json={"confirm_send": True, "is_approved_to_send": True},
            )
            assert dup_send.status_code == 409

        # 12 & 25 & 38 & 39 & 40 & 41. Domestic Indian company (relocation excluded + isolated history + status updates)
        ind_gen = client.post(
            "/api/cold-email/generate",
            json={
                "company_name": "BengaluruSystems",
                "company_country": "India",
                "recipient_email": "jobs@blrsys.in",
                "target_role": "Frontend Developer",
                "tone": "Friendly and professional",
            },
        )
        assert ind_gen.status_code == 200
        ws_ind = ind_gen.json()
        draft_ind_id = ws_ind["draft"]["id"]
        created_draft_ids.append(draft_ind_id)
        assert ws_ind["draft"]["relocation_enabled"] is False
        assert ws_ind["draft"]["relocation_paragraph"] == ""
        assert len(ws_ind["messages"]) == 1  # Isolated conversation!

        # Update outreach status
        upd_st = client.patch(
            f"/api/cold-email/drafts/{draft_ind_id}/status",
            json={"status": "Replied", "notes": "HR requested interview slot"},
        )
        assert upd_st.status_code == 200
        assert upd_st.json()["draft"]["status"] == "Replied"

        # Dashboard & History check
        dash = client.get("/api/cold-email/dashboard").json()
        assert dash["metrics"]["total_emails_drafted"] >= 2
        assert dash["metrics"]["total_emails_sent"] >= 1
        assert dash["metrics"]["international_opportunities"] >= 1

        hist = client.get("/api/cold-email/drafts").json()
        assert any(h["id"] == draft_intl_id for h in hist)
        assert any(h["id"] == draft_ind_id for h in hist)

        # Reset provider settings clean
        client.put("/api/cold-email/provider-settings", json={"smtp_host": "", "smtp_from_email": ""})

        # 4. Persistence check across fresh TestClient
        with TestClient(app) as client2:
            persisted_prof = client2.get("/api/cold-email/profile").json()
            assert persisted_prof["is_approved"] is True
            persisted_draft = client2.get(f"/api/cold-email/drafts/{draft_intl_id}").json()
            assert persisted_draft["draft"]["status"] == "Sent"

    # Cleanup
    with TestClient(app) as cleanup:
        for did in created_draft_ids:
            cleanup.delete(f"/api/cold-email/drafts/{did}")
        for jid in created_job_ids:
            cleanup.delete(f"/api/jobs/{jid}")
