// Print an HTML file to PDF with Chromium (A4, page numbers in the footer).
//   node slides/tools/html2pdf.mjs <in.html> <out.pdf> "<footer title>"
import { chromium } from 'playwright-chromium'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'

const [input, output, title = 'IT Resonance'] = process.argv.slice(2)
const browser = await chromium.launch()
const page = await browser.newPage()
await page.goto(pathToFileURL(resolve(input)).href, { waitUntil: 'networkidle' })
await page.pdf({
  path: output,
  format: 'A4',
  printBackground: true,
  margin: { top: '16mm', bottom: '16mm', left: '14mm', right: '14mm' },
  displayHeaderFooter: true,
  headerTemplate: '<div></div>',
  footerTemplate: `<div style="font-size:7.5px;width:100%;padding:0 14mm;color:#6b6b80;display:flex;justify-content:space-between;font-family:Segoe UI,Arial">
    <span>${title} · © 2026 IT Resonance, Inc. · FICTIONAL TRAINING EXAMPLE — Nimbus Technologies is fictional</span>
    <span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`,
})
await browser.close()
console.log('pdf', output)
