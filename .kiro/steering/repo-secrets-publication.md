---
inclusion: always
---

# Repository, secrets and publication rules

- **Never read, copy or quote `_reference/`** into project files, tests, logs or chat. It contains credentials. The legacy firmware and logger are protocol documentation only; the protocol is re-implemented from the documented behavior.
- Never print or store Wi-Fi names, passwords, device addresses or tokens. Device address and ports come only from the git-ignored `.env.local` or environment variables (`IL_ESP32_HOST`, ...). CLI output must not echo the host.
- **No Git initialization, staging, commit, push, publication or deployment without explicit owner authorization.** `.gitignore` already excludes `_reference/`, `data/`, env files, databases and secrets. The Kiro configuration directory must never be ignored.
- Only approved, allow-list-serialized, pseudonymized bundles may be published, and only after a recorded public-disclosure consent.
- Run `il scan-secrets` (script `scripts/scan.ps1`) before any commit candidate. Findings are reported as file, line and rule id only.
- The owner has decided not to rotate the legacy Wi-Fi password (accepted risk); protection relies on the rules above.
