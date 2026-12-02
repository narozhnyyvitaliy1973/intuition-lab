# Kiroween 2026 submission — draft

Working draft of the Devpost texts. Numbers marked **[final]** are filled in on 2026-12-03 from
the research log; everything else is current as of 2026-11-19.

- **Category:** Frankenstein
- **Bonus prizes:** Bonus Blog Prize, Social Blitz Prize (optional), Best Demo (automatic)
- **Author:** Vitaliy Narozhnyy, PhD — 25 years a university teacher
- **Repository:** github.com/<account>/intuition-lab **[final]**
- **Working app:** public demo (simulation + the real recorded sessions) **[final]**

## Title

**Intuition Lab — catching a gut feeling with a home-built skin sensor and a tamper-proof logbook**

## Elevator pitch (one line)

A man who has noticed an inverted "gut feeling" all his life builds, with Kiro, a laboratory that
records his skin's reaction to future lottery numbers and seals every prediction in a hash chain
before the draw — so the answer is honest whether it is yes or no.

## Inspiration

For most of the 19th century the doctors who refused to wash their hands laughed at Ignaz
Semmelweis. Until 1999, waking up at a chosen time without an alarm was dismissed too; then
Born et al. measured the stress hormone rising an hour before the planned wake-up.

I can do that. I also have a second, stranger gift: when I worried that I would be called to the
blackboard, I never was; when I was calm, I was. When I feared a fight, nothing happened; when I
was relaxed, I got into trouble. People thought I was crazy, so I stopped talking about it.

This hackathon was the first time I had a partner able to build the instrument with me.

## What it does

- **Measures** skin conductance (GSR) at 50 Hz with an ESP32 and a MIKROE GSR Click on two
  fingers of the left hand.
- **Shows the future** without anyone knowing it: every number of a real lottery (6 out of 49
  twice a week, 20 out of 70 every day) rolls onto the screen once, in cryptographically random
  order — 10 s "relax", 10 s ball.
- **Reads the body** with several filters: reaction on the ball, the "stump" (the level stops
  drifting), the delayed response after the ball, calm before the ball.
- **Seals** every ranking and ticket into an append-only hash chain before the draw; protocols
  and hypotheses are committed before the sessions that test them.
- **Evaluates** after the official draw: where did the drawn numbers rank, what would each
  ticket have won, and how far is that from chance.

It also contains the earlier experiment it grew out of (RED/BLACK presentiment trials with a
logistic model, protocol lock and frozen models), a hardware check bench and an AI Studio.

## How we built it

Python/FastAPI backend with SQLite triggers that enforce the trial order capture → predict →
commit → random outcome → reveal; a Vue 3 + TypeScript laboratory UI; an ESP32 adapter with a
fake firmware for tests; Edge/Playwright scripts for end-to-end checks. All of it was written
with Kiro — see *How Kiro was used*.

## What we found (so far)

- The stimulus works: a harsh red screen produced +2.7 µS; responses habituate quickly.
- On a real stake (lottery) the body reacts; on a red/black card it hardly does.
- Sleepiness almost switches the signal off (one explicit reaction in 59 balls).
- Two families of signals: the reaction **on** the ball changes sign between games — it behaves
  like attention. The reaction **after** the ball (the level holds, then a delayed rise) was on
  the drawn side in all four sessions so far (post-hoc).
- In the first daily draw the 10 numbers with the strongest on-ball reaction contained **no**
  drawn number (chance 2.6 %) — the participant's "inverted" feeling? (post-hoc)
- Pre-registered tests H1 (exclusion) and H2 (inclusion): **[final]**.

A negative result is a result. The instrument is the product: anyone who believes they have such
a gift can test it without fooling themselves.

## Challenges

- A $20 sensor with 1 mV steps: reactions of a few hundredths of a microsiemens.
- Drift, movement and typing change the signal more than any "feeling" — hands-off automation,
  stabilization and motion QC.
- Not fooling ourselves: dozens of possible filters, so every new idea is pre-registered before
  the next draw, and post-hoc findings are labelled as such.

## What's next

More draws, a second participant, a cleaner sensor, and a public "bring your own gut feeling"
version.

## How Kiro was used

See `docs/KIRO_USAGE.md` (specs, steering, hooks, sub-agents, property-based tests, web research,
browser verification). **[final]**

## Demo video (under 3 minutes) — script outline

1. 0:00–0:20 — the story: Semmelweis, the wake-up gift, the inverted gut feeling.
2. 0:20–0:50 — the device on the hand, the live signal, the hands-off session.
3. 0:50–1:30 — a lottery session: relax, the ball rolls in, the skin chart.
4. 1:30–2:10 — the hash chain: tickets sealed before the draw; entering the result.
5. 2:10–2:45 — what we found: attention vs. after-response, the exclusion surprise, H1/H2.
6. 2:45–3:00 — "a negative result is a result"; how Kiro made it possible.

No third-party trademarks, logos, photos or music in the video or the public demo (own drawn
stage, neutral game names).

## Disclosures

- The ESP32 firmware was written by the author **before** the hackathon for earlier GSR work
  (interest in lie detection). It is used unchanged as a measuring device. The application, the
  analysis and all documents in this repository were created during the Submission Period.
- Single participant; exploratory research, not a clinical or scientific claim.
