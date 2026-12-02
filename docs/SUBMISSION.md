# Kiroween 2026 submission

Texts for the Devpost form. Numbers are from `docs/RESEARCH_LOG.md` (state 2026-12-02);
**[3.12]** marks values updated after the last KENO draw.

- **Category:** Frankenstein
- **Author:** Vitaliy Narozhnyy, PhD (Candidate of Technical Sciences), university teacher for
  25 years
- **Repository:** https://github.com/narozhnyyvitaliy1973/intuition-lab
- **Built with:** Kiro (IDE: specs, steering, agent hooks, sub-agents, web search, browser
  verification), Python, FastAPI, SQLite, Vue 3, TypeScript, Vite, ESP32, MIKROE GSR Click,
  Playwright, Hypothesis

## Title

**Intuition Lab â€” a pilot study of the body's gut feeling, sealed before the lottery draw**

## One line (the 30-second test)

A home lab that records your skin's reaction to every number of a real lottery and seals its
predictions in a hash chain **before** the draw â€” the pilot found above-chance signals and asks
for funding to test them at scale.

## Inspiration

Science has laughed at the body's knowledge before. Ignaz Semmelweis was mocked for asking doctors
to wash their hands. Waking up at a chosen time without an alarm was dismissed until 1999, when
Born et al. (*Nature*) measured the stress hormone rising an hour before the planned wake-up.

Modern cognitive science agrees that most of what the brain processes never reaches
consciousness â€” at least 80 %, as Tatiana Chernigovskaya puts it â€” and that decisions form in the
brain seconds before we are aware of them (Soon et al., *Nature Neuroscience* 2008). Bechara and
Damasio showed that the skin reacts to a risky choice before the person knows why (*Science* 1997).
A meta-analysis of 26 experiments reports physiological anticipation of unpredictable stimuli
(Mossbridge et al., *Frontiers in Psychology* 2012).

I have lived with such a signal all my life, with an inverted sign: when I worried that I would be
called to the blackboard, I never was; when I was calm, I was. I can also wake up at any chosen
minute. I am a scientist, and I wanted to measure it instead of arguing about it. Kiro gave me
the partner to build the instrument in five weeks.

## What it does

- **Measures** skin conductance at 50 Hz with an ESP32 and a GSR sensor on two fingers.
- **Shows the future, unknown to anyone:** every number of a real lottery (6 out of 49 twice a
  week; 20 out of 70 every day) rolls onto the screen once, in cryptographically random order â€”
  10 s "relax", then the ball for 10 s. On the daily board each number also appears in the result
  cells where it would land if drawn, brighter where it is more likely.
- **Reads the body** with eight filters (reaction on the ball, delayed response after it, the
  level that "holds", calm before the next winner, â€¦) and ranks all numbers.
- **Seals** every ranking and ticket in an append-only, hash-chained log **before** the draw.
  Protocols and hypotheses are committed with their SHA-256 before the sessions that test them.
  Nothing can be changed afterwards â€” not even by the author.
- **Evaluates** after the official draw: where the drawn numbers ranked, what each ticket type
  would have won, how far that is from chance.

## Pilot results (7 real sessions, 427 numbers, 4 weeks)

All values come from predictions sealed before the draw.

| Finding | Chance |
|---|---|
| Skin-based filters rank the drawn numbers above chance: D 52.8 %, F 51.5 %, A 51.2 % (random control 50.4 %) | 50 % |
| Filter F: 15 drawn numbers in its top 10 over 4 daily draws â€” 31 % more than chance | 11.4 expected |
| Filter F, 1.12: 3 of 3 (type 3, 1 â‚¬ â†’ 16 â‚¬) and 5 of 6 | 1 in 48 and 1 in 161 |
| Filter A, type 10: three winning draws in a row | 1 in 402 |
| Filter A, top 10: at least 5 drawn numbers in two draws in a row | 1 in 83 |
| Signals were strongest when a real stake was on the table; drowsiness suppressed them | â€” |

**Status:** a pilot with one participant. With 8 filters watched per draw, single striking
events are expected now and then; the two pre-registered primary tests have not yet reached
significance **[3.12]**. That is exactly why the next step is a larger study.

## The ask: funding for a pre-registered study

- 20 participants who report a gut feeling, plus 20 controls, 30 daily draws each
- medical-grade EDA sensors instead of the home-built one
- protocol, filters and analysis frozen and published before the first session
- an independent statistician; results published whatever they show
- the open-source tool for anyone who wants to test their own intuition honestly

## How we built it

Python/FastAPI backend; SQLite triggers enforce capture â†’ predict â†’ commit â†’ random outcome â†’
reveal and make records append-only; Vue 3 + TypeScript lab UI; ESP32 adapter with an in-process
fake firmware for tests; Playwright/Edge end-to-end checks; 160 automated tests including
property-based tests.

## How Kiro was used

See `docs/KIRO_USAGE.md`. In short: a spec (37 requirements â†’ design â†’ 73 tasks) written and
reviewed before any code; steering documents for scientific integrity, honest claims and secret
handling; agent hooks that scan every saved file for secrets, run integrity tests and guard
protected artifacts; sub-agents for codebase research; web research for the scientific
background and lottery rules; browser screenshots to verify every screen.

## Challenges

- A ~20 â‚¬ sensor with reactions of a few hundredths of a microsiemens.
- Drift, movement and typing change the signal more than any feeling: hands-off sessions,
  stabilization and motion checks.
- Not fooling ourselves while still exploring: every new filter is sealed before the next draw.

## What's next

The funded study above, a second sensor channel (heart rate), and a public version that lets
anyone run a sealed self-test.

## Demo video (under 3 minutes)

https://youtu.be/m56ShpU1m6s (script: `docs/VIDEO_SCRIPT.md`, narration: `docs/video/narration.json`).

## Disclosures

- The ESP32 firmware was written by the author before the hackathon for earlier GSR work and is
  used unchanged as a measuring device. It is not in the repository (it contains network
  credentials). The application, the analysis and all documents were created during the
  Submission Period.
- The lottery names are used only to describe the public draws; no logos or photos of the
  operators are part of the repository or the video.
- Single participant, exploratory pilot; not a clinical claim.
