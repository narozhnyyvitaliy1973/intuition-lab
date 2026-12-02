# How Kiro was used in Intuition Lab

The whole project — hardware adapter, backend, UI, analysis and documents — was built in the Kiro
IDE in about five weeks by one researcher who is not a professional programmer. Kiro worked as
the engineering partner; the researcher supplied the question, the gift being tested and every
scientific decision.

## 1. Spec-driven development (`.kiro/specs/intuition-lab/`)

- `requirements.md` — 37 requirements (MVP-Must / Should / Post-MVP), written before any code
  and reviewed by the owner.
- `design.md` — interfaces, trial state machine, transactions, canonical JSON, hash chain,
  testing strategy. The design review found six defects before implementation (circular hash
  dependencies, durability of the capturing state, Unicode canonicalization, raw-payload
  ordering, virtual time) — all fixed on paper, none reached the code.
- `tasks.md` — 11 milestones, 73 tasks, each with deliverable, acceptance check and requirement
  references.

Compared with vibe coding, the spec made the non-negotiable part explicit: *capture → predict →
commit → random outcome → reveal*. Kiro implemented it as SQLite triggers, so even a bug in the
application cannot reveal an outcome before the prediction is sealed.

Later the project changed direction several times (red/black cards → lottery 6 out of 49 →
daily KENO). The spec and the steering documents kept those pivots safe: every new rule was
written down and hash-committed before the draw that tested it.

## 2. Steering (`.kiro/steering/`)

- `scientific-integrity.md` — mandatory trial order, recovery never draws an outcome, never
  fabricate data.
- `honest-claims.md` — wording catalogue: what may and may not be claimed from the data.
- `repo-secrets-publication.md` — never read the legacy firmware folder (it contains Wi-Fi
  credentials), never print device addresses, no Git or publishing without the owner.
- `windows-linux-conventions.md` — PowerShell, injected clock, hardware tests opt-in.

The biggest effect came from the secrets steering: the legacy firmware with a Wi-Fi password sat
next to the project for five weeks and never leaked into code, logs, chat or the repository.

## 3. Agent hooks (`.kiro/hooks/`)

- `secret-scan-on-save` / `secret-scan-on-create` — every saved or created file runs the
  project's own scanner (private IPs, MAC addresses, credential patterns, forbidden paths);
  output is file + rule id only, never the secret itself.
- `integrity-tests-on-save` — saving a core module runs the architecture and unit tests.
- `guard-protected-artifacts` — before the agent writes to locked protocols, frozen models,
  schema/triggers or reference material, the owner is asked to confirm.

## 4. Sub-agents, web research and browser verification

- Context-gathering sub-agents mapped the codebase before larger changes.
- Web research supplied the scientific background (Bechara & Damasio, Soon et al., Mossbridge
  et al., Born et al., Spottiswoode & May), the official lottery rules and payout tables, and the
  hackathon requirements — with sources cited in the chat and in the documents.
- Every new screen was checked in a real browser (Playwright with the installed Edge): the
  lottery stage, the KENO board with probability cells, the stimulus variants — screenshots were
  inspected before the participant used them.

## 5. Tests

160 automated tests: architecture boundaries (AST), payload parser round-trip and malformed-line
properties (Hypothesis), virtual clock, quality gates, the ESP32 adapter against an in-process
fake firmware with fault injection, sealed-outcome leak tests, scanner tests with planted fake
secrets, lottery and KENO rule tests, and a check that the official KENO payout plan returns
about 50 %.

## 6. Data analysis with Kiro

Kiro analysed every session ball by ball (30 s curves around each of 78 drawn numbers), computed
exact hypergeometric probabilities and permutation tests, and kept a running research journal
(`docs/RESEARCH_LOG.md`) in which findings made after the draw are labelled as such.
