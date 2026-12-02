// GUI walkthrough with the installed Microsoft Edge (playwright-core, no browser download).
// Usage: node e2e/gui-check.mjs <base-url> <sim|real> <screenshot-dir> [trials]
import { chromium } from 'playwright-core'

const [base, mode, shots, trialsArg] = process.argv.slice(2)
const trials = Number(trialsArg ?? 12)
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1280, height: 1000 } })
page.on('dialog', (d) => d.accept())
const step = (s) => console.log(`[${new Date().toISOString().slice(11, 19)}] ${s}`)
const shot = (name) => page.screenshot({ path: `${shots}/${mode}-${name}.png`, fullPage: true })
const tab = (name) => page.getByRole('navigation').getByRole('button', { name, exact: true }).click()
const noError = async (where) => {
  const err = page.getByRole('alert')
  if (await err.count()) throw new Error(`${where}: ${await err.innerText()}`)
}

await page.goto(base)
step('opened ' + base)

// Laboratory: connect + test + record
await page.getByLabel('Source').selectOption(mode === 'real' ? 'esp32' : 'simulated')
await page.getByRole('button', { name: 'Connect', exact: true }).click()
await page.getByText(/Connected \(|Not connected/).waitFor({ timeout: 30000 })
step('device: ' + (await page.getByText(/Connected \(|Not connected/).innerText()))
await noError('connect')
await page.getByLabel('Hands-off delay, s').fill('0')
await page.getByLabel('Duration, s').fill('10')
await page.getByRole('button', { name: 'Record' }).click()
await page.getByText(/samples · /).waitFor({ timeout: 60000 })
step('record: ' + (await page.getByText(/samples · /).innerText()))
await noError('record')
await shot('1-laboratory')
if (mode === 'real') { await browser.close(); process.exit(0) }

// Experiment: session + automatic series
await tab('Experiment')
await page.getByText('New session').click()
await page.getByLabel('Room °C').fill('22')
await page.getByRole('button', { name: 'Create' }).click()
await page.getByLabel('Trials in block').fill(String(trials))
await page.getByLabel('Stabilization').selectOption('0')
await page.getByRole('button', { name: 'Start series' }).click()
step(`series started (${trials} trials)`)
await page.getByText('Result', { exact: true }).waitFor({ timeout: 120000 })
await shot('2-experiment-result')
await page.getByText('Block finished').waitFor({ timeout: 900000 })
await noError('series')
await shot('3-experiment-finished')
step('series finished')
await page.getByRole('button', { name: 'Close session' }).click()
await page.waitForTimeout(500)

// AI Studio: train, activate, freeze
await tab('AI Studio')
await page.getByText(/revealed trials in closed training sessions/).waitFor()
step('training data: ' + (await page.getByText(/revealed trials in closed training sessions/).innerText()))
await page.getByRole('button', { name: 'Train logistic regression' }).click()
await page.getByText(/standardized coefficients/).waitFor({ timeout: 30000 })
await noError('train')
const row = page.locator('tr', { hasText: 'linear-fixed' }).last()
step('model: ' + (await row.innerText()).replace(/\s+/g, ' '))
await row.getByRole('button', { name: 'Activate' }).click()
await page.waitForTimeout(500)
await row.getByRole('button', { name: 'Freeze' }).click()
await page.waitForTimeout(500)
await noError('freeze')
await shot('4-ai-studio')
step('model activated and frozen')

// Research
await tab('Research')
await page.getByText(/Models vs baselines/).waitFor({ timeout: 10000 })
step('research: ' + (await page.locator('tr', { hasText: 'simulated/training' }).innerText()).replace(/\s+/g, ' '))
await page.getByRole('button', { name: 'signal' }).first().click()
await page.waitForTimeout(500)
await shot('5-research')
await noError('research')
step('done')
await browser.close()
