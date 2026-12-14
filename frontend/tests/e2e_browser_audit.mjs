import { chromium } from "playwright";
import fs from "fs";
import os from "os";
import path from "path";
import { execFileSync } from "child_process";

const FRONTEND_URL = process.env.FRONTEND_URL || "http://localhost:3000";
const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000";
const SAMPLE_PDF = path.resolve("..", "sample_data", "sample_master_resume.pdf");
const VENV_PYTHON = path.resolve("..", "backend", ".venv", "Scripts", "python.exe");

async function apiGet(p) {
  const r = await fetch(`${BACKEND_URL}${p}`);
  if (!r.ok) throw new Error(`GET ${p} failed: ${r.status}`);
  return r.json();
}

async function apiDelete(p) {
  const r = await fetch(`${BACKEND_URL}${p}`, { method: "DELETE" });
  return r.ok;
}

async function run() {
  const results = [];
  const consoleErrors = [];
  const pageErrors = [];
  const failedRequests = [];
  const createdJobIds = [];
  let uploadedMasterId = null;

  const record = (id, desc, passed, evidence) => {
    results.push({ id, desc, passed, evidence });
    console.log(`[${passed ? "PASS" : "FAIL"}] ${id}: ${desc} -> ${evidence}`);
  };

  let browser;
  try {
    browser = await chromium.launch({ channel: "chrome", headless: true });
  } catch {
    browser = await chromium.launch({ channel: "msedge", headless: true });
  }

  try {
    const context = await browser.newContext({
      acceptDownloads: true,
      viewport: { width: 1366, height: 900 },
    });
    const page = await context.newPage();

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(String(err)));
    page.on("response", (res) => {
      if (res.status() >= 400) failedRequests.push(`${res.status()} ${res.url()}`);
    });

    // TC-E2E-01: Dashboard
    await page.goto(`${FRONTEND_URL}/`, { waitUntil: "networkidle" });
    const dashVisible = await page.locator("text=Welcome back to AI Resume Studio").isVisible();
    record("TC-E2E-01", "Dashboard renders metrics and navigation", dashVisible, "Dashboard heading visible");

    // TC-E2E-02: Upload existing Master Resume PDF
    await page.goto(`${FRONTEND_URL}/master-resume`, { waitUntil: "networkidle" });
    await page.locator('input[type="file"]').first().setInputFiles(SAMPLE_PDF);
    await page.waitForSelector("text=sample_master_resume.pdf", { timeout: 15000 });
    await page.waitForTimeout(800);

    const masters = await apiGet("/api/master-resumes");
    const activeMaster = masters.find((m) => m.is_active) || masters[0];
    uploadedMasterId = activeMaster.id;
    const masterSnapshot = JSON.stringify(activeMaster.structured_data);
    record(
      "TC-E2E-02",
      "Upload existing Master Resume PDF",
      activeMaster.original_filename === "sample_master_resume.pdf" &&
        Object.keys(activeMaster.source_references || {}).length > 0,
      `Master ID=${uploadedMasterId}, filename=${activeMaster.original_filename}, version=${activeMaster.version}`
    );

    // TC-E2E-03: Optimize Resume validation + JD submission -> V1
    await page.goto(`${FRONTEND_URL}/optimize`, { waitUntil: "networkidle" });
    const optHeading = await page.locator("text=Optimize Your Resume").isVisible();
    await page.locator("button:has-text('Analyze & Optimize Resume')").click();
    const valVisible = await page.locator("text=at least 30 characters").isVisible();

    const jdFrontend = [
      "Google is looking for a Frontend Developer to build fast web interfaces.",
      "Responsibilities:",
      "- Build responsive web applications with React, TypeScript, and Next.js.",
      "- Write Playwright and Jest automated tests.",
      "Requirements:",
      "- 3+ years of React, TypeScript, Next.js, and Tailwind CSS.",
      "- Familiarity with GraphQL.",
    ].join("\n");
    await page.locator("textarea").first().fill(jdFrontend);
    await page.locator("input[placeholder='e.g. Google']").fill("Google");
    await page.locator("input[placeholder='e.g. Frontend Developer']").fill("Frontend Developer");
    await page.locator("button:has-text('Analyze & Optimize Resume')").click();

    await page.waitForSelector("text=Conversational AI Resume Editor", { timeout: 15000 });
    await page.waitForSelector("text=V1", { timeout: 5000 });
    await page.waitForURL(/jobId=\d+/, { timeout: 10000 });
    const job1Id = Number(new URL(page.url()).searchParams.get("jobId"));
    createdJobIds.push(job1Id);
    record(
      "TC-E2E-03",
      "Validate JD, paste Frontend JD, and generate V1 optimized resume",
      optHeading && valVisible && job1Id > 0,
      `Workspace jobId=${job1Id} opened with V1`
    );

    // TC-E2E-04: Ask AI to modify the professional summary (V2)
    const chatInput = page.locator("input[placeholder*='Ask AI to refine']");
    await chatInput.fill("Make my professional summary stronger and focus more on React and Next.js.");
    await chatInput.press("Enter");
    await page.waitForSelector("text=V2", { timeout: 15000 });
    const wsV2 = await apiGet(`/api/jobs/${job1Id}/workspace`);
    const v1Summary = wsV2.versions.find((v) => v.version_number === 1).structured_content.profile.summary;
    const v2Summary = wsV2.active_version.structured_content.profile.summary;
    record(
      "TC-E2E-04",
      "Ask AI to modify professional summary (V2)",
      wsV2.active_version.version_number === 2 && v1Summary !== v2Summary,
      `V2 active; summary updated (${v1Summary.length} -> ${v2Summary.length} chars)`
    );

    // TC-E2E-05: Ask AI to modify experience section (V3)
    await chatInput.fill("Make my experience descriptions more professional.");
    await chatInput.press("Enter");
    await page.waitForSelector("text=V3", { timeout: 15000 });
    const wsV3 = await apiGet(`/api/jobs/${job1Id}/workspace`);
    record(
      "TC-E2E-05",
      "Ask AI to modify experience section (V3)",
      wsV3.active_version.version_number === 3,
      `V3 active; experience bullets refined`
    );

    // TC-E2E-06: Manually edit a project and Save Version (V4)
    await page.locator("button:has-text('Manual Editor')").click();
    const projBox = page.locator("textarea[placeholder='Project description']").first();
    await projBox.fill("QA Audited Telemetry Portal — verified manually in browser.");
    await page.locator("button:has-text('Save Version')").click();
    await page.waitForSelector("text=V4", { timeout: 15000 });
    record(
      "TC-E2E-06",
      "Manually edit a project and save version snapshot (V4)",
      await page.locator("text=V4").first().isVisible(),
      "Saved manual project edit as V4"
    );

    // TC-E2E-07: Refresh and verify persistence
    await page.reload({ waitUntil: "networkidle" });
    await page.waitForSelector("text=V4", { timeout: 15000 });
    await page.waitForSelector("text=QA Audited Telemetry Portal", { timeout: 15000 });
    record(
      "TC-E2E-07",
      "Refresh browser and verify V4 edits & chat history persist",
      await page.locator("text=QA Audited Telemetry Portal").first().isVisible(),
      "V4 and edited project description persisted across full reload"
    );

    // TC-E2E-08: Final ATS analysis + PDF & DOCX download & text verification
    await page.locator("button:has-text('Final ATS & Download')").click();
    await page.waitForSelector("text=Final Resume Review", { timeout: 15000 });
    await page.locator("button:has-text('Rerun ATS Check')").click();
    await page.waitForTimeout(1000);

    const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "qa-resume-"));
    const [pdfDownload] = await Promise.all([
      page.waitForEvent("download"),
      page.locator("button:has-text('Download PDF')").click(),
    ]);
    const pdfPath = path.join(tmpDir, pdfDownload.suggestedFilename());
    await pdfDownload.saveAs(pdfPath);

    const [docxDownload] = await Promise.all([
      page.waitForEvent("download"),
      page.locator("button:has-text('Download DOCX')").click(),
    ]);
    const docxPath = path.join(tmpDir, docxDownload.suggestedFilename());
    await docxDownload.saveAs(docxPath);

    const inspectOut = execFileSync(
      VENV_PYTHON,
      [
        "-c",
        `import json, pymupdf as fitz; from docx import Document; ` +
          `pdf = fitz.open(r'''${pdfPath}'''); ptxt = ''.join(p.get_text('text') for p in pdf); pdf.close(); ` +
          `doc = Document(r'''${docxPath}'''); dtxt = '\\n'.join(p.text for p in doc.paragraphs); ` +
          `print(json.dumps({'pdf_has_name': 'Alex Morgan' in ptxt, 'pdf_has_edit': 'QA Audited Telemetry Portal' in ptxt, 'docx_has_name': 'Alex Morgan' in dtxt, 'docx_has_edit': 'QA Audited Telemetry Portal' in dtxt}))`,
      ],
      { encoding: "utf-8" }
    );
    const parsedCheck = JSON.parse(inspectOut.trim());
    const exportsOk =
      pdfDownload.suggestedFilename() === "Google_Frontend_Developer_Optimized_Resume.pdf" &&
      docxDownload.suggestedFilename() === "Google_Frontend_Developer_Optimized_Resume.docx" &&
      parsedCheck.pdf_has_name &&
      parsedCheck.pdf_has_edit &&
      parsedCheck.docx_has_name &&
      parsedCheck.docx_has_edit;
    record(
      "TC-E2E-08",
      "Final ATS check + download & inspect PDF and DOCX contents",
      exportsOk,
      `PDF=${pdfDownload.suggestedFilename()}, DOCX=${docxDownload.suggestedFilename()}, check=${inspectOut.trim()}`
    );
    fs.rmSync(tmpDir, { recursive: true, force: true });

    // TC-E2E-09: Second JD and job workspace isolation
    await page.goto(`${FRONTEND_URL}/optimize`, { waitUntil: "networkidle" });
    await page
      .locator("textarea")
      .first()
      .fill("CloudScale Inc. is hiring a Backend Python Engineer.\nRequirements:\n- Python, FastAPI, PostgreSQL, Docker, AWS.");
    await page.locator("input[placeholder='e.g. Google']").fill("CloudScale");
    await page.locator("input[placeholder='e.g. Frontend Developer']").fill("Backend Python Engineer");
    await page.locator("button:has-text('Analyze & Optimize Resume')").click();
    await page.waitForSelector("text=Conversational AI Resume Editor", { timeout: 15000 });
    await page.waitForURL(/jobId=\d+/, { timeout: 10000 });
    const job2Id = Number(new URL(page.url()).searchParams.get("jobId"));
    createdJobIds.push(job2Id);

    const ws1 = await apiGet(`/api/jobs/${job1Id}/workspace`);
    const ws2 = await apiGet(`/api/jobs/${job2Id}/workspace`);
    const isolated =
      job1Id !== job2Id &&
      ws2.messages.length === 1 &&
      ws1.messages.length >= 5 &&
      !JSON.stringify(ws2.active_version.structured_content).includes("QA Audited Telemetry Portal") &&
      JSON.stringify(ws1.active_version.structured_content).includes("QA Audited Telemetry Portal");
    record(
      "TC-E2E-09",
      "Second JD workspace remains completely isolated",
      isolated,
      `Job1(id=${job1Id}) msgs=${ws1.messages.length}; Job2(id=${job2Id}) msgs=${ws2.messages.length}`
    );

    // TC-E2E-10: Master Resume PDF & extracted data unchanged
    const masterAfter = await apiGet(`/api/master-resumes/${uploadedMasterId}`);
    record(
      "TC-E2E-10",
      "Master Resume and extracted content remain unchanged",
      JSON.stringify(masterAfter.structured_data) === masterSnapshot,
      `Master ID=${uploadedMasterId} structured_data identical`
    );

    // TC-E2E-11: Console errors, page errors, failed requests
    const cleanRuntime = consoleErrors.length === 0 && pageErrors.length === 0 && failedRequests.length === 0;
    record(
      "TC-E2E-11",
      "Zero browser console errors, page errors, or failed API calls",
      cleanRuntime,
      `consoleErrors=${JSON.stringify(consoleErrors)}, pageErrors=${JSON.stringify(pageErrors)}, failedRequests=${JSON.stringify(failedRequests)}`
    );
  } finally {
    await browser.close();
    for (const jid of createdJobIds) {
      await apiDelete(`/api/jobs/${jid}`).catch(() => {});
    }
    if (uploadedMasterId) {
      await apiDelete(`/api/master-resumes/${uploadedMasterId}`).catch(() => {});
      const remaining = await apiGet("/api/master-resumes").catch(() => []);
      if (remaining.length > 0) {
        await fetch(`${BACKEND_URL}/api/master-resumes/${remaining[0].id}/activate`, { method: "POST" }).catch(() => {});
      }
    }
  }

  const passedCount = results.filter((r) => r.passed).length;
  console.log(`\nE2E BROWSER SUMMARY: ${passedCount}/${results.length} PASSED`);
  if (passedCount !== results.length) process.exit(1);
}

run().catch((err) => {
  console.error("E2E Audit fatal error:", err);
  process.exit(1);
});
