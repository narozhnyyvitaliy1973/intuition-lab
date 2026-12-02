// Records the demo video (1920x1080 WebM, no sound) from the running lab with real data.
// The lottery stage scene replays the app's own UI with a mocked series (no device use).
// Usage: node e2e/demo-video.mjs <base-url> <out-dir> <keno-board-without-logo.jpg> <images-dir>
import { readFileSync, renameSync, readdirSync } from 'node:fs'
import { chromium } from 'playwright-core'

const [base, out, board, imgDir] = process.argv.slice(2)
const W = 1920, H = 1080
const browser = await chromium.launch({ channel: 'msedge', headless: true })
const ctx = await browser.newContext({ viewport: { width: W, height: H }, recordVideo: { dir: out, size: { width: W, height: H } } })
const page = await ctx.newPage()
const wait = (s) => page.waitForTimeout(s * 1000)
const b64 = (f) => `data:image/png;base64,${readFileSync(`${imgDir}/${f}`).toString('base64')}`

const CSS = `html{margin:0;width:100%;height:100%;overflow:hidden;background:#0b0618}
  body{margin:0;width:100vw;height:100vh;overflow:hidden;display:flex;align-items:center;justify-content:center;
  background:radial-gradient(ellipse at 50% 30%,#2e1065,#0b0618 70%);color:#f5f3ff;font-family:'Segoe UI',system-ui;overflow:hidden}
  .c{max-width:1500px;padding:0 80px;text-align:center}
  h1{font-size:84px;margin:0 0 30px;line-height:1.1} h2{font-size:52px;margin:0 0 26px;color:#c4b5fd}
  p{font-size:40px;line-height:1.4;margin:14px 0;color:#e9d5ff} .s{font-size:30px;color:#a78bfa}
  .g{color:#86efac;font-weight:700} table{margin:20px auto;font-size:38px;border-collapse:collapse}
  td{padding:10px 26px;border-bottom:1px solid #4c1d95;text-align:left} td.r{text-align:right;color:#86efac;font-weight:700}
  .ghost{position:absolute;font-size:120px;opacity:.18} .cap{position:fixed;bottom:40px;left:0;right:0;text-align:center;
  font:600 34px 'Segoe UI';color:#fff;text-shadow:0 2px 8px #000}`
const card = async (html, secs) => {
  await page.setContent(`<html><head><style>${CSS}</style></head><body><span class="ghost" style="left:60px;top:60px">👻</span>
    <span class="ghost" style="right:80px;bottom:70px">🎃</span><div class="c">${html}</div></body></html>`)
  await wait(secs)
}
const caption = async (text, top = false) => {
  await page.evaluate(([t, tp]) => {
    let el = document.getElementById('cap')
    if (!el) {
      el = document.createElement('div')
      el.id = 'cap'
      el.style.cssText = 'position:fixed;z-index:999;bottom:36px;left:50%;transform:translateX(-50%);background:rgba(17,10,40,.82);color:#fff;font:600 34px Segoe UI;padding:14px 30px;border-radius:14px;max-width:1600px;text-align:center'
      document.body.appendChild(el)
    }
    el.style.top = tp ? '96px' : ''
    el.style.bottom = tp ? '' : '36px'
    el.textContent = t
  }, [text, top])
}

// warm-up: the very first frames of a new page are rendered before the layout settles
// (on the initial about:blank document the cards render with a grey border; a real page fixes it)
await page.goto(`${base}/api/status`)
await page.setContent(`<html><head><style>${CSS}</style></head><body></body></html>`)
await wait(0.5)
// 1. hook
await card('<h1>My skin reacts to lottery numbers —<br>before the draw.</h1><p class="s">Intuition Lab · built with Kiro · Kiroween 2026</p>', 6)
// 2. story
await card(`<h2>A scientist with an inverted gut feeling</h2>
  <p>When I worried I would be called to the blackboard — I never was.<br>When I was calm — I was.</p>
  <p>Science: most of what the brain knows never reaches consciousness,<br>and the body reacts before the mind knows why.</p>
  <p class="s">Chernigovskaya · Soon et al. 2008 · Bechara &amp; Damasio 1997 · Born et al. 1999</p>`, 12)
// 3. the instrument
await card(`<h2>The instrument</h2><p>A ~20 € skin-conductance sensor on two fingers · ESP32 · 50 Hz</p>
  <p>Every number of a real lottery rolls in once, in cryptographically random order.</p>
  <p>The app reads the skin around each ball — before anyone knows the result.</p>`, 9)

// 4. the stage (replay of the app UI)
await page.route('**/api/keno/background', (r) => r.fulfill({ body: readFileSync(board), contentType: 'image/jpeg' }))
const seq = [['RELAX', ''], ['ITEM', '20'], ['RELAX', ''], ['ITEM', '3'], ['RELAX', ''], ['ITEM', '45'], ['RELAX', ''], ['ITEM', '67']]
let k = 0
const state = () => {
  const [o, t] = seq[Math.min(k, seq.length - 1)]
  return { running: true, session_id: null, phase: 'stimulus', n: 70, attempts: 30 + Math.ceil(k / 2), revealed: 0,
    seconds_left: 0, message: 'Just look. Keep still.', stimulus: { id: `s${k}`, n: k, outcome: o, variant: 0, kind: 'n', text: t },
    stimulus_s: 60, results: [], stabilization_us: [], test_segments: [], probe: null, lotto: null, stop_requested: false }
}
await page.route('**/api/series', (r) => r.fulfill({ json: state() }))
await page.route('**/api/keno', (r) => (r.request().method() === 'POST' ? r.fulfill({ json: state() }) : r.continue()))
await page.goto(base)
await page.getByRole('navigation').getByRole('button', { name: 'KENO', exact: true }).click()
await page.getByRole('button', { name: 'Start KENO session' }).click()
await wait(1.2)
await caption('10 s "Relax" before every ball (shortened here)', true)
await wait(2.5)
const capt = {
  1: 'The ball stays 10 s — the skin response is recorded',
  3: 'Its number lights up where it would land if drawn — brighter = more likely',
  5: 'All 70 numbers, about 25 minutes, hands off',
}
for (k = 1; k < seq.length; k++) {
  await wait(0.4)
  if (capt[k]) await caption(capt[k], true)
  await wait(seq[k][0] === 'ITEM' ? 4.6 : 2.2)
}
await page.unrouteAll({ behavior: 'ignoreErrors' })

// 5. sealed before the draw (real data)
await card(`<h2>Sealed before the draw</h2><p>Eight filters rank all numbers.</p>
  <p>Every ranking goes into an append-only, hash-chained log <b>before</b> the draw.<br>Nobody can change it afterwards — not even me.</p>`, 8)
await page.goto(base)
await page.getByRole('navigation').getByRole('button', { name: 'KENO', exact: true }).click()
await wait(1.5)
const panel = page.locator('section .panel').nth(1)
await panel.evaluate((e) => e.scrollIntoView({ block: 'start' }))
await caption('Real session, 1 Dec 2026: rankings and chain hash, committed at 18:03 — draw at 19:10')
await wait(7)
await page.evaluate(() => window.scrollBy({ top: 330, behavior: 'smooth' }))
await caption('After the official draw: filter F — 3 of 3 (16 €) and 5 of 6 (15 €)')
await wait(8)
await page.evaluate(() => window.scrollBy({ top: 420, behavior: 'smooth' }))
await caption('Every number: green frame = drawn')
await wait(5)

// 6. pilot results
await card(`<h2>Pilot results — 7 real sessions, 427 numbers</h2><table>
  <tr><td>Skin filters rank drawn numbers above chance</td><td class="r">51–53 %</td></tr>
  <tr><td>Filter F, top 10: drawn numbers vs. chance</td><td class="r">+31 %</td></tr>
  <tr><td>3 of 3 · 5 of 6 (one draw)</td><td class="r">1 in 48 · 1 in 161</td></tr>
  <tr><td>Filter A: three winning draws in a row</td><td class="r">1 in 402</td></tr></table>
  <p class="s">One participant, 8 filters watched per draw — a pilot, not yet proof.</p>`, 12)
await page.setContent(`<html><body style="margin:0;background:#fff;display:flex;align-items:center;justify-content:center;height:${H}px">
  <img src="${b64('14-skin-around-every-drawn-ball.png')}" style="height:${H}px"></body></html>`)
await caption('Ball by ball: the skin around each of the 20 drawn numbers')
await wait(7)
await page.setContent(`<html><body style="margin:0;background:#fff;display:flex;align-items:center;justify-content:center;height:${H}px">
  <img src="${b64('15-drawn-vs-other-balls.png')}" style="height:${H}px"></body></html>`)
await caption('Drawn balls (green): the level holds for ~4 s after the ball appears')
await wait(7)

// 7. Kiro
await card(`<h2>Built with Kiro</h2><p>Spec first: 37 requirements → design → 73 tasks</p>
  <p>Steering for scientific integrity and honest claims</p><p>Hooks: secret scan on every save · integrity tests · guard for protected data</p>
  <p class="s">Sub-agents · web research · browser checks · 160 tests</p>`, 8)
const gh = 'https://github.com/narozhnyyvitaliy1973/intuition-lab'
for (const [path, cap, secs] of [
  ['/tree/main/.kiro', 'The .kiro folder in the public repository', 4],
  ['/blob/main/.kiro/specs/intuition-lab/requirements.md', 'Spec: requirements written before any code', 6],
  ['/blob/main/.kiro/hooks/secret-scan-on-save.json', 'Hook: every saved file is scanned for secrets', 5],
  ['/blob/main/.kiro/steering/scientific-integrity.md', 'Steering: capture → predict → commit → random outcome → reveal', 6],
]) {
  await page.goto(gh + path, { waitUntil: 'networkidle', timeout: 20000 }).catch(() => {})
  await page.getByText('Intuition Lab: GSR lab').first().waitFor({ timeout: 8000 }).catch(() => {})
  await wait(0.5)
  await caption(cap)
  await wait(secs)
}

// 8. the ask
await card(`<h1>Next: a real study</h1><p>20 people who report a gut feeling + 20 controls · 30 draws each</p>
  <p>Medical-grade sensors · protocol sealed in advance · independent statistician</p>
  <p class="g">We are looking for funding.</p><p class="s">Open source: github.com/narozhnyyvitaliy1973/intuition-lab</p>`, 9)

await ctx.close()
await browser.close()
const f = readdirSync(out).filter((x) => x.endsWith('.webm')).map((x) => `${out}/${x}`)
const newest = f.sort().at(-1)
renameSync(newest, `${out}/intuition-lab-demo.webm`)
console.log('video:', `${out}/intuition-lab-demo.webm`)
