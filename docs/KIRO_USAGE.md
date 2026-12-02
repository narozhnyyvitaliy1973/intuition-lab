# How Kiro is used in Intuition Lab

Running log, updated with every milestone.

## Spec-driven development
- `.kiro/specs/intuition-lab/requirements.md` (37 requirements, MVP-Must/Should/Post-MVP), `design.md` (interfaces, state machine, transactions, canonical JSON, bundle hashing, testing), `tasks.md` (11 milestones, 73 tasks). Each document was reviewed by the owner before the next was produced. The design review found six concrete defects (circular hash dependencies, CAPTURING durability, Unicode canonicalization, raw-payload ordering, virtual time) that were fixed in the spec before any code existed.

## Steering (`.kiro/steering/`)
- `scientific-integrity.md` - mandatory capture -> predict -> commit -> generate -> reveal order, recovery never draws, no fabricated data.
- `honest-claims.md` - wording catalogue; no "precognition detected"; playback labelling.
- `repo-secrets-publication.md` - never read `_reference/`, no Git/publish/deploy without authorization.
- `windows-linux-conventions.md` - PowerShell, injected Clock, hardware tests opt-in.

## Hooks (`.kiro/hooks/`)
- `integrity-tests-on-save` - saving a core module runs architecture + unit tests (`scripts/hook-integrity.ps1`).
- `secret-scan-on-save`, `secret-scan-on-create` - every saved/created file triggers `il scan-secrets` (file:line:rule output only).
- `guard-protected-artifacts` - before the agent writes to `showcase-data/`, locked protocols, frozen models, schema/triggers, firmware or reference material, the user is asked to confirm (`scripts/hook-guard.ps1`).

## Automated and property-based tests
- M0/M2: architecture boundary tests (AST), parser round-trip and malformed-line properties (Hypothesis), virtual clock properties, quality gate, ESP32 adapter against an in-process fake firmware with fault injection, sealed-outcome leak tests, scanner tests with planted fake secrets.

## Milestone log
- M0 + M2 foundation: project skeleton, safety scanner, ESP32 transport/adapter/parser/QC, `il device self-test` / `il device capture`.
