// Click "Quick debug run" in the GUI (installed Edge), capture the stimulus screen and results.
// Usage: node e2e/debug-run.mjs <base-url> [screenshot-dir]
import { chromium } from 'playwright-core'

const base = process.argv[2] ?? 'http://127.0.0.1:8765'
const shots = process.argv[3]
const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--autoplay-policy=no-user-gesture-required'] })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
await page.goto(base)
await page.getByRole('navigation').getByRole('button', { name: 'Experiment', exact: true }).click()
const t0 = Date.now()
await page.getByRole('button', { name: 'Quick debug run' }).click()
const stim = page.locator('[aria-label^="Stimulus "]')
await stim.waitFor({ timeout: 200000 })
console.log(`stimulus shown after ${Math.round((Date.now() - t0) / 1000)} s: ${await stim.getAttribute('aria-label')}`)
if (shots) await page.screenshot({ path: `${shots}/stimulus.png` })
await stim.waitFor({ state: 'hidden', timeout: 10000 })
await page.locator('table tbody tr').first().waitFor({ timeout: 300000 })
console.log(`finished after ${Math.round((Date.now() - t0) / 1000)} s`)
const err = page.getByRole('alert')
if (await err.count()) console.log('UI error:', await err.innerText())
for (const row of await page.locator('table tbody tr').all()) console.log((await row.innerText()).replace(/\s+/g, ' '))
await page.getByRole('navigation').getByRole('button', { name: 'Research', exact: true }).click()
await page.waitForTimeout(1500)
if (shots) await page.screenshot({ path: `${shots}/research.png`, fullPage: true })
const resp = await (await page.request.get(`${base}/api/research/response`)).json()
console.log('post n', JSON.stringify(resp.n_post), 'peak', JSON.stringify(resp.post_peak_mean), 'post points', resp.post.RED?.length ?? 0, resp.post.BLACK?.length ?? 0)
await browser.close()
