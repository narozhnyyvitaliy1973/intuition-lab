// Devpost gallery screenshots (1500x1000, 3:2). Starting a session is mocked in the browser, the
// device is never used. Stage pictures: KENO board without the operator logo, Lotto drawn studio.
// Usage: node e2e/gallery.mjs <base-url> <out-dir> <keno-board-without-logo.jpg>
import { readFileSync } from 'node:fs'
import { chromium } from 'playwright-core'

const [base, out, board] = process.argv.slice(2)
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1500, height: 1000 } })
await page.route('**/api/keno/background', (r) => r.fulfill({ body: readFileSync(board), contentType: 'image/jpeg' }))
await page.route('**/api/lotto/background', (r) => r.fulfill({ status: 404, json: { detail: 'none' } }))

// 1. KENO results of the session of 2026-12-01 (real data)
await page.goto(base)
await page.getByRole('navigation').getByRole('button', { name: 'KENO', exact: true }).click()
await page.waitForTimeout(1500)
const panel = page.locator('section .panel').nth(1)
await panel.scrollIntoViewIfNeeded()
await page.evaluate(() => window.scrollBy(0, 150))
await page.waitForTimeout(500)
await page.screenshot({ path: `${out}/2-keno-results.png` })

// stage screenshots with a mocked running session
let stim = { id: 'b1', n: 23, outcome: 'ITEM', variant: 0, kind: 'n', text: '20' }
const state = () => ({
  running: true, session_id: null, phase: 'stimulus', n: 70, attempts: 23, revealed: 0,
  seconds_left: 0, message: 'Just look. Keep still.', stimulus: stim, stimulus_s: 60, results: [],
  stabilization_us: [], test_segments: [], probe: null, lotto: null, stop_requested: false,
})
await page.route('**/api/series', (r) => r.fulfill({ json: state() }))
await page.route('**/api/keno', (r) => (r.request().method() === 'POST' ? r.fulfill({ json: state() }) : r.continue()))
await page.route('**/api/lotto', (r) => (r.request().method() === 'POST' ? r.fulfill({ json: { ...state(), n: 59 } }) : r.continue()))

// 2. KENO board with probability cells
await page.goto(base)
await page.getByRole('navigation').getByRole('button', { name: 'KENO', exact: true }).click()
await page.getByRole('button', { name: 'Start KENO session' }).click()
await page.waitForTimeout(2200)
await page.screenshot({ path: `${out}/1-keno-board.png` })
await browser.close()

// 3. Lotto stage (drawn studio, no photo): "relax" and a ball
const b2 = await chromium.launch({ channel: 'msedge', headless: true })
const p2 = await b2.newPage({ viewport: { width: 1500, height: 1000 } })
await p2.route('**/api/lotto/background', (r) => r.fulfill({ status: 404, json: { detail: 'none' } }))
stim = { id: 'l1', n: 12, outcome: 'ITEM', variant: 0, kind: 'n', text: '42' }
await p2.route('**/api/series', (r) => r.fulfill({ json: { ...state(), n: 59, attempts: 12 } }))
await p2.route('**/api/lotto', (r) => (r.request().method() === 'POST' ? r.fulfill({ json: { ...state(), n: 59 } }) : r.continue()))
await p2.goto(base)
await p2.getByRole('navigation').getByRole('button', { name: 'Lotto', exact: true }).click()
await p2.getByRole('button', { name: 'Start lotto session' }).click()
await p2.waitForTimeout(2200)
await p2.screenshot({ path: `${out}/3-lotto-ball.png` })
await b2.close()
console.log('done')
