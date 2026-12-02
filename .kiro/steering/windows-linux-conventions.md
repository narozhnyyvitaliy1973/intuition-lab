---
inclusion: always
---

# Windows / Linux conventions

- Development shell is Windows PowerShell on Windows 10. Provide `.ps1` scripts (and `.sh` for CI). Separate commands with `;`, never `&&`.
- Local development is native: Python 3.12 venv in `backend/.venv`, Node 22 for the frontend. No Docker locally; containers are built and smoke-tested in CI.
- Use `pathlib`, UTF-8 and explicit newline handling. No OS-specific code outside scripts and CLI glue.
- Code that reads time must use the injected `Clock` (only `core/clock.py` imports `time`/`datetime`).
- Tests run without hardware or network; hardware tests are marked `hardware` and skipped unless `IL_RUN_HARDWARE=1`.
- Dependencies are pinned exactly; add new ones only when needed and record why in `docs/KIRO_USAGE.md`.
- Project layout and module dependency rules: `.kiro/specs/intuition-lab/design.md` section 2.
