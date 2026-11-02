// Capture real screenshots of the running RAGOps Lab app for the decks and PDF docs.
//   1) start the app:  .venv\Scripts\streamlit run app\streamlit_app.py --server.port 8599
//   2) node slides/tools/screenshots.mjs [outDir]
// Uses CACHED mode only: replays recorded real responses, spends no API quota.
import { chromium } from 'playwright-chromium'
import { mkdirSync } from 'node:fs'

const URL = process.env.APP_URL || 'http://localhost:8599'
const out = process.argv[2] || 'shots'
mkdirSync(out, { recursive: true })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1.5 })
await page.goto(URL, { waitUntil: 'networkidle' })
await page.getByText('Ask ORBIT-7', { exact: false }).first().waitFor({ timeout: 60000 })

// sidebar -> cached mode
await page.locator('[data-testid="stSidebar"]').getByText('cached', { exact: true }).click()
await page.waitForTimeout(1500)

async function tab(name) {
  await page.getByRole('tab', { name }).click()
  await page.waitForTimeout(1500)
}
async function shot(name) {
  await page.waitForTimeout(800)
  await page.screenshot({ path: `${out}/${name}.png` })
  console.log('saved', name)
}

// 1. Ask tab: cold open on config A (default question = F01)
await page.getByRole('button', { name: /Ask/ }).first().click()
await page.getByText('RECORDED REAL RESPONSE', { exact: false }).first().waitFor({ timeout: 60000 })
await page.mouse.wheel(0, 330)
await shot('app-ask-A-coldopen')

// 2. Ask tab: compare A · B · C
await page.mouse.wheel(0, -2000)
await page.getByText('Compare A · B · C side by side').click()
await page.getByRole('button', { name: /Ask/ }).first().click()
await page.waitForTimeout(6000)
await page.mouse.wheel(0, 330)
await shot('app-ask-compare-ABC')

// 3. Evaluate tab: open saved run (config A)
await page.mouse.wheel(0, -3000)
await tab('🧪 Evaluate')
await page.getByRole('button', { name: /Open saved run/ }).click()
await page.getByText('Cases passed').first().waitFor({ timeout: 60000 })
await page.mouse.wheel(0, 120)
await shot('app-evaluate-A')

// 4. Experiments tab
await page.mouse.wheel(0, -3000)
await tab('📊 Experiments')
await page.getByText('Quality metrics', { exact: false }).first().waitFor({ timeout: 60000 }).catch(() => {})
await page.waitForTimeout(2500)
await shot('app-experiments')

// 5. Release gate tab: candidate defaults to the latest C run
await tab('🚦 Release Gate')
await page.getByRole('button', { name: /Run release gate/ }).click()
await page.getByText('RELEASE GATE:', { exact: false }).first().waitFor({ timeout: 60000 })
await page.mouse.wheel(0, 420)
await shot('app-gate-C-fail')

await browser.close()
