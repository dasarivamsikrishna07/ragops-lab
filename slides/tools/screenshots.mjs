// Capture real screenshots of the running RAGOps Lab web app for the ITR deck, Slidev and PDF docs.
//   1) start the app:  .venv\Scripts\python -m app.server --port 8010 --no-browser
//   2) node slides/tools/screenshots.mjs [outDir] [theme]      (default: docs/img, light)
// CACHED mode only (the app's default): replays recorded real responses, spends no API quota.
import { chromium } from 'playwright-chromium'
import { mkdirSync } from 'node:fs'

const URL = process.env.APP_URL || 'http://127.0.0.1:8010'
const out = process.argv[2] || 'docs/img'
const theme = process.argv[3] || 'light'
mkdirSync(out, { recursive: true })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1.5 })
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
await page.addInitScript((t) => localStorage.setItem('ragops-theme', t), theme)
await page.goto(URL + '/#ask', { waitUntil: 'networkidle' })
await page.getByText('Would you trust this answer?').waitFor({ timeout: 60000 })
if ((await page.getByRole('radio', { name: 'Cached' }).getAttribute('aria-checked')) !== 'true') throw new Error('app is not in Cached mode')

async function shot(name, opts = {}) {
  await page.waitForTimeout(1400) // let entrance animations finish
  await page.screenshot({ path: `${out}/${name}.png`, ...opts })
  console.log('saved', name)
}
async function tab(name) {
  await page.getByRole('button', { name }).first().click()
  await page.waitForTimeout(600)
  await page.evaluate(() => window.scrollTo(0, 0))
}
const chip = (caseText) => page.locator("button[title^='Dataset case']").filter({ hasText: caseText }).first()

// 1. Ask: cold open on config A (F01 — leave encashment question)
await chip('encash my unused leave').click()
await page.getByRole('button', { name: 'Ask', exact: true }).click()
await page.getByText('Retrieved evidence ·').first().waitFor({ timeout: 60000 })
await page.waitForTimeout(1400)
const card = page.locator('.card').filter({ hasText: 'Retrieved evidence ·' }).first()
await card.screenshot({ path: `${out}/app-ask-A-coldopen.png` })
console.log('saved app-ask-A-coldopen')

// 2. Ask: compare A · B · C, scrolled so the three answers fill the frame
await page.getByText('Compare all three').click()
await page.getByRole('button', { name: 'Ask', exact: true }).click()
await page.getByText('Retrieved evidence ·').nth(2).waitFor({ timeout: 60000 })
await page.locator('text=Question:').first().evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 84))
await shot('app-ask-compare-ABC')

// 3. Evaluate: saved run A opens automatically
await tab(/Evaluate/)
await page.getByText('Pass rate by case type').waitFor({ timeout: 60000 })
await shot('app-evaluate-A')

// 4. Experiments
await tab(/Experiments/)
await page.getByText('What changed?').waitFor({ timeout: 60000 })
await shot('app-experiments')

// 5. Release gate: candidate defaults to the latest real C run
await tab(/Release Gate/)
await page.getByRole('button', { name: 'Run release gate' }).click()
await page.getByText('exit code').waitFor({ timeout: 60000 })
await page.waitForTimeout(1200)
await shot('app-gate-C-fail')

await browser.close()
if (errors.length) {
  console.error('Browser errors:', errors)
  process.exit(1)
}
