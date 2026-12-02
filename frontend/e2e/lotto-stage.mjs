// Lotto test run in the GUI: screenshots of "relax" and of a ball, then the result.
// Usage: node e2e/lotto-stage.mjs <base-url> <screenshot-dir>
import { chromium } from 'playwright-core'

const [base, shots] = [process.argv[2], process.argv[3]]
const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--autoplay-policy=no-user-gesture-required'] })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
await page.goto(base)
await page.getByRole('navigation').getByRole('button', { name: 'Lotto', exact: true }).click()
await page.getByRole('button', { name: /Test run/ }).click()
const t0 = Date.now()
const relax = page.getByText('Расслабьтесь')
await relax.waitFor({ timeout: 120000 })
await page.waitForTimeout(1600)
await page.screenshot({ path: `${shots}/relax.png` })
const ball = page.locator('[aria-label^="Lotto ball"]')
await ball.waitFor({ timeout: 60000 })
console.log(`relax -> ball after ${Math.round((Date.now() - t0) / 1000)} s:`, await ball.getAttribute('aria-label'))
await page.waitForTimeout(6000)
console.log('ball still visible after 6 s:', await ball.isVisible())
await page.screenshot({ path: `${shots}/ball.png` })
let flashes = 0
page.on('console', () => {})
const done = page.getByText(/Recording works|no measurement/)
while (!(await done.isVisible())) {
  if (await page.locator('.flash').count()) flashes++
  await page.waitForTimeout(300)
}
console.log('irritant flashes seen:', flashes, `total ${Math.round((Date.now() - t0) / 1000)} s`)
console.log((await page.locator('section').innerText()).split('\n').slice(-9).join('\n'))
await browser.close()
