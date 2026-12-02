// More Devpost gallery images (1500x1000). Real data from the running lab; sessions are never
// started (start calls are mocked in the browser). Usage:
// node e2e/gallery2.mjs <base-url> <out-dir> <keno-board-without-logo.jpg> <data-lotto-dir>
import { readFileSync } from 'node:fs'
import { chromium } from 'playwright-core'

const [base, out, board, lottoDir] = process.argv.slice(2)
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const ctx = await browser.newContext({ viewport: { width: 1500, height: 1000 } })
const page = await ctx.newPage()
await page.route('**/api/keno/background', (r) => r.fulfill({ body: readFileSync(board), contentType: 'image/jpeg' }))
await page.route('**/api/lotto/background', (r) => r.fulfill({ status: 404, json: { detail: 'none' } }))
const nav = (name) => page.getByRole('navigation').getByRole('button', { name, exact: true }).click()
const shot = async (name) => { await page.waitForTimeout(900); await page.screenshot({ path: `${out}/${name}.png` }); console.log(name) }

// KENO: rankings sealed in the hash chain (top of the newest session with a result)
await page.goto(base)
await nav('KENO')
await page.waitForTimeout(1500)
await page.locator('section .panel').nth(1).evaluate((e) => e.scrollIntoView({ block: 'start' }))
await shot('04-keno-sealed-rankings')

// Lotto: tickets and the skin grid of the 6 out of 49 draw of 18.11
await nav('Lotto')
await page.waitForTimeout(1500)
const lp = page.locator('section .panel').filter({ hasText: 'Draw 2026-11-18' })
await lp.evaluate((e) => e.scrollIntoView({ block: 'start' }))
await shot('05-lotto-result-18-11')

// Research and AI Studio
await nav('Research')
await page.waitForTimeout(2500)
await shot('06-research')
await page.evaluate(() => window.scrollBy(0, 900))
await shot('07-research-stimulus-response')
// The Laboratory tab is not captured: it shows the device address.

// Stage: relax screen, KENO board ball 45, red stimulus variant (experiment)
let stim = { id: 'r1', n: -2, outcome: 'RELAX', variant: 0 }
const state = () => ({
  running: true, session_id: null, phase: 'stimulus', n: 70, attempts: 31, revealed: 0,
  seconds_left: 0, message: 'Just look. Keep still.', stimulus: stim, stimulus_s: 60, results: [],
  stabilization_us: [], test_segments: [], probe: null, lotto: null, stop_requested: false,
})
await page.route('**/api/series', (r) => r.fulfill({ json: state() }))
await page.route('**/api/keno', (r) => (r.request().method() === 'POST' ? r.fulfill({ json: state() }) : r.continue()))
await page.goto(base)
await nav('KENO')
await page.getByRole('button', { name: 'Start KENO session' }).click()
await shot('11-relax-before-each-ball')
stim = { id: 'b45', n: 32, outcome: 'ITEM', variant: 0, kind: 'n', text: '45' }
await page.waitForTimeout(2000)
await shot('12-keno-board-ball-45')
await ctx.close()

// Red emotional stimulus (RED/BLACK experiment), variant 1
const c2 = await browser.newContext({ viewport: { width: 1500, height: 1000 } })
const p2 = await c2.newPage()
const s2 = { running: true, session_id: null, phase: 'stimulus', n: 10, attempts: 1, revealed: 0, seconds_left: 0,
  message: 'Keep still', stimulus: { id: 'x', n: 1, outcome: 'RED', variant: 1 }, stimulus_s: 60, results: [],
  stabilization_us: [], test_segments: [], probe: null, lotto: null, stop_requested: false }
await p2.route('**/api/lab/stimulus-test', (r) => r.fulfill({ json: s2 }))
await p2.route('**/api/series', (r) => r.fulfill({ json: s2 }))
await p2.goto(base)
await p2.getByRole('button', { name: 'Stimulus test' }).click()
await p2.waitForTimeout(900)
await p2.screenshot({ path: `${out}/13-red-stimulus.png` })
console.log('13-red-stimulus')

// Analysis charts (SVG from the research analysis), rendered on white 3:2
for (const [file, name] of [['atlas-2026-11-27-KENO.svg', '14-skin-around-every-drawn-ball'],
  ['shape-3draws.svg', '15-drawn-vs-other-balls']]) {
  const svg = readFileSync(`${lottoDir}/${file}`, 'utf8')
  await p2.setContent(`<html><body style="margin:0;display:flex;align-items:center;justify-content:center;width:1500px;height:1000px;background:#fff">
    <div style="width:1460px">${svg.replace('<svg ', '<svg style="width:100%;height:auto" ')}</div></body></html>`)
  await p2.waitForTimeout(300)
  await p2.screenshot({ path: `${out}/${name}.png` })
  console.log(name)
}

// Kiro in the public repository
await p2.goto('https://github.com/narozhnyyvitaliy1973/intuition-lab/tree/main/.kiro', { waitUntil: 'networkidle' }).catch(() => {})
await p2.waitForTimeout(1500)
await p2.screenshot({ path: `${out}/16-kiro-folder-on-github.png` })
console.log('16-kiro-folder-on-github')
await browser.close()
