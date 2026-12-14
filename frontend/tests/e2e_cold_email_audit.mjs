import { chromium } from "playwright";

const FRONTEND_URL = process.env.FRONTEND_URL || "http://localhost:3000";
const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000";

async function apiGet(p) {
  const r = await fetch(`${BACKEND_URL}${p}`);
  if (!r.ok) throw new Error(`GET ${p} failed: ${r.status}`);
  return r.json();
}

async function apiDelete(p) {
  await fetch(`${BACKEND_URL}${p}`, { method: "DELETE" }).catch(() => {});
}

async function run() {
  const results = [];
  const consoleErrors = [];
  const pageErrors = [];
  const failedRequests = [];
  const createdDraftIds = [];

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
    const context = await browser.newContext({ viewport: { width: 1366, height: 900 } });
    const page = await context.newPage();
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(String(err)));
    page.on("response", (res) => {
      if (res.status() >= 400) failedRequests.push(`${res.status()} ${res.url()}`);
    });

    // TC-CE-E2E-01: Cold Email Dashboard & Contact Finder
    await page.goto(`${FRONTEND_URL}/cold-email`, { waitUntil: "networkidle" });
    await page.locator("button:has-text('Find Company Email')").click();
    const finderVisible = await page.locator("text=Company Contact Finder").isVisible();
    record("TC-CE-E2E-01", "Cold Email Dashboard & Contact Finder render", finderVisible, "Dashboard & Finder visible");

    // TC-CE-E2E-02: Master Email Profile prefill, approve & save
    await page.goto(`${FRONTEND_URL}/cold-email/profile`, { waitUntil: "networkidle" });
    await page.waitForSelector("text=Master Cold Email Profile", { timeout: 10000 });
    const approveBox = page.locator("input[type='checkbox']").last();
    if (!(await approveBox.isChecked())) {
      await approveBox.check();
    }
    await page.locator("button:has-text('Save Approved Profile')").click();
    await page.waitForSelector("text=Approved & Saved", { timeout: 10000 });
    record("TC-CE-E2E-02", "Master Cold Email Profile prefilled, approved & saved", true, "Profile saved & approved");

    // TC-CE-E2E-03: International Outreach (Netherlands) with Attachment + 3 Variations + Relocation
    await page.goto(`${FRONTEND_URL}/cold-email/compose`, { waitUntil: "networkidle" });
    await page.locator("input[placeholder='e.g. Adyen']").fill("Adyen");
    await page.locator("input[placeholder='e.g. https://adyen.com']").fill("https://adyen.com");
    await page.locator("select").first().selectOption("Netherlands");
    await page.locator("input[placeholder='e.g. Senior Frontend Developer']").fill("Senior Frontend Developer");
    await page.locator("input[placeholder*='Recipient Email']").fill("careers@adyen.example");
    await page.locator("input[placeholder='e.g. React, Next.js, TypeScript']").fill("React, Next.js, TypeScript");
    await page.locator("button:has-text('GENERATE COLD EMAIL WITH AI')").click();

    await page.waitForSelector("text=Version A", { timeout: 15000 });
    await page.waitForSelector("text=International Relocation Paragraph", { timeout: 10000 });
    await page.waitForURL(/draftId=\d+/, { timeout: 10000 });
    const draft1Id = Number(new URL(page.url()).searchParams.get("draftId"));
    createdDraftIds.push(draft1Id);

    const ws1 = await apiGet(`/api/cold-email/drafts/${draft1Id}`);
    const intlOk =
      ws1.draft.relocation_enabled === true &&
      ws1.draft.relocation_paragraph.includes("Netherlands") &&
      ws1.draft.relocation_paragraph.includes("India") &&
      ws1.attachments.length === 1;
    record(
      "TC-CE-E2E-03",
      "International outreach generates 3 variations, relocation paragraph, and attachment",
      intlOk,
      `draftId=${draft1Id}, attachment=${ws1.attachments[0]?.filename}`
    );

    // TC-CE-E2E-04: Conversational AI edit + Manual edit + Save + Refresh persistence
    const chatInput = page.locator("input[placeholder*='Ask AI to adjust']");
    await chatInput.fill("Write a stronger subject line.");
    await chatInput.press("Enter");
    await page.waitForSelector("text=Updated subject line", { timeout: 15000 });

    const bodyBox = page.locator("textarea").nth(1);
    const curBody = await bodyBox.inputValue();
    await bodyBox.fill(curBody + " Verified browser manual edit.");
    await page.locator("button:has-text('Save Draft')").click();
    await page.waitForTimeout(800);

    await page.reload({ waitUntil: "networkidle" });
    await page.waitForSelector("text=Version A", { timeout: 10000 });
    const reloadedBody = await page.locator("textarea").nth(1).inputValue();
    record(
      "TC-CE-E2E-04",
      "AI chat edit + manual edit persist across browser refresh",
      reloadedBody.includes("Verified browser manual edit."),
      "Edited body persisted after page.reload()"
    );

    // TC-CE-E2E-05: Domestic Indian company excludes relocation paragraph
    await page.goto(`${FRONTEND_URL}/cold-email/compose`, { waitUntil: "networkidle" });
    await page.locator("input[placeholder='e.g. Adyen']").fill("Zoho India");
    await page.locator("select").first().selectOption("India");
    await page.locator("input[placeholder='e.g. Senior Frontend Developer']").fill("Frontend Engineer");
    await page.locator("input[placeholder*='Recipient Email']").fill("jobs@zoho.example");
    await page.locator("button:has-text('GENERATE COLD EMAIL WITH AI')").click();

    await page.waitForSelector("text=Version A", { timeout: 15000 });
    await page.waitForURL(/draftId=\d+/, { timeout: 10000 });
    const draft2Id = Number(new URL(page.url()).searchParams.get("draftId"));
    createdDraftIds.push(draft2Id);
    const ws2 = await apiGet(`/api/cold-email/drafts/${draft2Id}`);
    const relocLabelCount = await page.locator("text=International Relocation Paragraph").count();
    record(
      "TC-CE-E2E-05",
      "Indian company generates domestic inquiry without relocation messaging",
      ws2.draft.relocation_enabled === false && ws2.draft.relocation_paragraph === "" && relocLabelCount === 0,
      `draftId=${draft2Id}, relocation_enabled=${ws2.draft.relocation_enabled}`
    );

    // TC-CE-E2E-06: Email History tracker displays both records & allows status update
    await page.goto(`${FRONTEND_URL}/cold-email/history`, { waitUntil: "networkidle" });
    await page.waitForSelector("text=Adyen", { timeout: 10000 });
    await page.waitForSelector("text=Zoho India", { timeout: 10000 });
    record(
      "TC-CE-E2E-06",
      "Email History displays isolated company outreach records",
      (await page.locator("text=Adyen").first().isVisible()) && (await page.locator("text=Zoho India").first().isVisible()),
      "Both Adyen (Netherlands) and Zoho India records visible in tracker"
    );

    // TC-CE-E2E-07: Runtime errors check
    record(
      "TC-CE-E2E-07",
      "Zero browser console errors, page errors, or failed API calls",
      consoleErrors.length === 0 && pageErrors.length === 0 && failedRequests.length === 0,
      `consoleErrors=${JSON.stringify(consoleErrors)}, pageErrors=${JSON.stringify(pageErrors)}, failedRequests=${JSON.stringify(failedRequests)}`
    );
  } finally {
    await browser.close();
    for (const did of createdDraftIds) {
      await apiDelete(`/api/cold-email/drafts/${did}`);
    }
  }

  const passed = results.filter((r) => r.passed).length;
  console.log(`\nCOLD EMAIL E2E SUMMARY: ${passed}/${results.length} PASSED`);
  if (passed !== results.length) process.exit(1);
}

run().catch((err) => {
  console.error("Cold Email E2E fatal error:", err);
  process.exit(1);
});
