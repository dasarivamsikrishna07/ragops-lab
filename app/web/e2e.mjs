// End-to-end check of the RAGOps Lab UI in CACHED mode (no Gemini calls).
//
//   python -m app.server --port 8010 --no-browser      (in another terminal)
//   node app/web/e2e.mjs [baseUrl] [outDir]
//
// Walks every tab in both themes at two projector sizes, asks all demo questions through
// A·B·C·D (D's ToC route panel included), opens saved runs and the case inspector, gates every candidate, and fails on any
// console error, page error, failed request, or wrong verdict. Screenshots go to outDir.
import { chromium } from "playwright-chromium";
import { existsSync, mkdirSync, readFileSync } from "node:fs";

const BASE = process.argv[2] || "http://127.0.0.1:8010";
const OUT = process.argv[3] || "presentation/build/ui";
mkdirSync(OUT, { recursive: true });

const problems = [];
const meta = await (await fetch(BASE + "/api/meta")).json();
const KEYS = Object.keys(meta.configs).sort();
const hasD = KEYS.includes("D");
const D_FILE = new URL("../../runs/demo/D-hybrid-stair.json", import.meta.url);
const dRunId = existsSync(D_FILE) ? JSON.parse(readFileSync(D_FILE, "utf-8")).run_id : null;
const dDecision = dRunId
  ? (await (await fetch(BASE + "/api/gate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ candidate: dRunId }) })).json()).decision
  : null;
const bench = (await fetch(BASE + "/api/retrieval-benchmark")).status === 200;
const check = (cond, msg) => { if (!cond) problems.push(msg); };

async function session(theme, width, height, full) {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  const tag = `${theme}-${width}`;
  page.on("console", (m) => { if (m.type() === "error") problems.push(`[${tag}] console: ${m.text()}`); });
  page.on("pageerror", (e) => problems.push(`[${tag}] pageerror: ${e.message}`));
  page.on("response", (r) => { if (r.status() >= 400) problems.push(`[${tag}] HTTP ${r.status()} ${r.url()}`); });

  await page.addInitScript((t) => localStorage.setItem("ragops-theme", t), theme);
  await page.goto(BASE + "/#ask", { waitUntil: "networkidle" });
  const shot = async (name) => page.screenshot({ path: `${OUT}/${tag}-${name}.png` });

  // ---------------- Act 1: Ask
  await page.getByText("Would you trust this answer?").waitFor();
  await shot("01-ask-empty");
  const chips = page.locator("button[title^='Dataset case']");
  const nChips = await chips.count();
  check(nChips === 7, `[${tag}] expected 7 demo questions, got ${nChips}`);

  // cold open: A only, F01
  await chips.nth(0).click();
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await page.getByText("Retrieved evidence ·").first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(1200);
  await shot("02-ask-A-coldopen");
  check(await page.getByText("Answered from the 2025 policy").count() === 1, `[${tag}] F01 via A should be flagged as answered from the 2025 policy`);

  // compare all configurations for every demo question (full run only)
  await page.getByText("Compare all (").click();
  const loops = full ? nChips : 1;
  for (let i = 0; i < loops; i++) {
    await chips.nth(i).click();
    await page.getByRole("button", { name: "Ask", exact: true }).click();
    await page.waitForFunction(() => document.querySelectorAll("[class*='legacy-glow'], .card").length > 3);
    await page.getByText("Retrieved evidence ·").nth(KEYS.length - 1).waitFor({ timeout: 30000 });
    const errs = await page.getByText("Error", { exact: true }).count();
    check(errs === 0, `[${tag}] demo question ${i + 1} shows an error card in cached mode`);
    if (i === 0) {
      await page.waitForTimeout(1300);
      await shot(`03-ask-compare-${KEYS.join("")}`);
      check(await page.getByText("Answered from the 2025 policy").count() === 2, `[${tag}] F01: A and C should answer from the 2025 policy`);
      check(await page.getByText("Declined", { exact: true }).count() >= 1, `[${tag}] F01: B should decline`);
    }
    if (hasD) {
      const panel = page.getByTestId("toc-route");
      await panel.waitFor({ timeout: 15000 });
      await page.waitForFunction(() => !document.querySelector("[data-testid='toc-route'] .skeleton"), null, { timeout: 15000 });
      const txt = await panel.innerText();
      check(txt.includes("not the STAIR model"), `[${tag}] ToC panel must say it is not the STAIR model`);
      check(txt.includes("#1") && txt.includes("#3"), `[${tag}] demo question ${i + 1}: ToC panel should highlight the top-3 route (got: ${txt.slice(0, 160).replace(/\s+/g, " ")})`);
      check(txt.toLowerCase().includes("superseded"), `[${tag}] ToC panel should tag the superseded chapter`);
      if (i === 0) {
        await panel.scrollIntoViewIfNeeded();
        await page.waitForTimeout(600);
        await shot("03b-ask-D-toc-route");
      }
    }
  }
  // evidence expand + manual drawer from a citation chip
  await page.getByLabel("Show passage").first().click();
  await page.locator("button[title*='handbook']").first().click();
  await page.getByText("Nimbus Employee Handbook 2026").waitFor();
  await page.waitForTimeout(700);
  await shot("04-manual-drawer");
  await page.keyboard.press("Escape");
  await page.waitForTimeout(400);

  // ---------------- Act 2: Evaluate
  await page.getByRole("button", { name: /Evaluate/ }).first().click();
  await page.getByText("Pass rate by case type").waitFor();
  await page.waitForTimeout(1200);
  await shot("05-evaluate-A");
  for (const k of KEYS.filter((x) => x !== "A")) {
    await page.getByRole("radio", { name: new RegExp(`^${k} ·`) }).click();
    await page.waitForTimeout(900);
    const passed = await page.locator("text=Cases passed").first().isVisible();
    check(passed, `[${tag}] Evaluate ${k}: KPIs missing`);
  }
  await shot("06-evaluate-C");
  await page.locator("tbody tr").first().click();
  await page.getByText("Retrieved evidence").last().waitFor();
  await page.waitForTimeout(600);
  await shot("07-case-inspector");
  await page.keyboard.press("Escape");
  await page.waitForTimeout(400);

  // ---------------- Act 3: Experiments
  await page.getByRole("button", { name: /Experiments/ }).first().click();
  await page.getByText("What changed?").waitFor();
  await page.waitForTimeout(1500);
  await shot("08-experiments");
  check(await page.getByText("fixed", { exact: true }).count() > 0, `[${tag}] A→B should show fixed cases`);
  const benchCard = page.getByTestId(bench ? "bench" : "bench-pending");
  await benchCard.waitFor({ timeout: 10000 });
  if (bench) {
    const rowsN = await benchCard.locator("tbody tr").count();
    check(rowsN >= 6, `[${tag}] retrieval benchmark should list 6 strategies, got ${rowsN}`);
    await page.getByRole("radio", { name: "k = 1" }).click();
    await page.waitForTimeout(300);
    check((await benchCard.locator("thead").innerText()).includes("RECALL@1"), `[${tag}] benchmark k selector did not update headers`);
    await page.getByRole("radio", { name: "k = 5" }).click();
  }
  await benchCard.scrollIntoViewIfNeeded();
  await page.waitForTimeout(1200);
  await shot("08b-experiments-benchmark");

  // ---------------- Act 4: Gate
  await page.getByRole("button", { name: /Release Gate/ }).first().click();
  await page.getByText("Ready to check").waitFor();
  const cards = page.locator("button[aria-pressed]").filter({ hasText: "/28" });
  const nc = await cards.count();
  check(nc === 4 + (dRunId ? 1 : 0), `[${tag}] expected ${4 + (dRunId ? 1 : 0)} candidate runs, got ${nc}`);
  const want = {
    ...(dRunId ? { [dRunId]: dDecision } : {}), "C-costcut-20261102-202922": "FAIL", "B-improved-20261102-202659": "PASS", "A-baseline-20261102-202442": "FAIL", "C-costcut-20261102-202747": "INCONCLUSIVE" };
  for (let i = 0; i < nc; i++) {
    const card = cards.nth(i);
    const text = await card.innerText();
    const id = Object.keys(want).find((r) => text.includes(r));
    await card.click();
    if (i > 0) {
      const ok = await page.getByText("Candidate changed").waitFor({ timeout: 3000 }).then(() => true, () => false);
      check(ok && (await page.getByText("exit code").count()) === 0, `[${tag}] stale verdict still visible after switching candidate`);
    }
    await page.getByRole("button", { name: "Run release gate" }).click();
    await page.getByText("exit code").waitFor();
    await page.waitForTimeout(1600);
    const verdict = await page.locator("div.text-\\[3\\.2rem\\]").innerText();
    check(verdict.trim() === want[id], `[${tag}] gate ${id}: expected ${want[id]}, got ${verdict}`);
    await shot(`09-gate-${want[id]}-${id.split("-")[0]}`);
  }

  // ---------------- Ops
  await page.getByRole("button", { name: /LLMOps/ }).first().click();
  await page.getByText("Versions in play").waitFor();
  await page.waitForTimeout(1000);
  await shot("10-ops");
  await page.getByText("v2 → v3 (the cost-cut)").click();
  await page.waitForTimeout(300);
  await page.locator("button").filter({ hasText: /trace|F01|encash/i }).first().click().catch(() => undefined);
  await page.mouse.wheel(0, 900);
  await page.waitForTimeout(500);
  await shot("11-ops-scrolled");

  // ---------------- live-mode safety prompt (cancel, never switch)
  await page.getByRole("radio", { name: "Live" }).click();
  await page.getByText("Switch to LIVE mode?").waitFor();
  await page.waitForTimeout(600);
  await shot("12-live-confirm");
  await page.getByRole("button", { name: "Stay on Cached" }).click();
  check(await page.getByRole("radio", { name: "Cached" }).getAttribute("aria-checked") === "true", `[${tag}] mode left cached after cancel`);

  await browser.close();
}

await session("dark", 1920, 1080, true);
await session("light", 1920, 1080, false);
await session("dark", 1366, 768, false);
await session("light", 1366, 768, false);

if (problems.length) {
  console.log("PROBLEMS:");
  for (const p of problems) console.log("  -", p);
  process.exit(1);
}
console.log("E2E OK — all checks passed, 0 console errors, 0 failed requests.");
