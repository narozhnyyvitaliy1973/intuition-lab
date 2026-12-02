# Intuition Lab

A home laboratory for testing a gut feeling honestly. A GSR sensor (ESP32 + MIKROE GSR Click)
records the skin's reaction while the numbers of a real lottery roll across the screen; every
ranking and ticket is sealed in a hash chain **before** the draw, and the official result is
evaluated afterwards. A negative result is a result.

Built with Kiro for Kiroween 2026 (category Frankenstein). Author: Vitaliy Narozhnyy.

- Research journal: `docs/RESEARCH_LOG.md`
- Submission texts: `docs/SUBMISSION.md`
- How Kiro was used: `docs/KIRO_USAGE.md`
- Spec, steering and hooks: `.kiro/`

## Sections of the app

| Tab | What it does |
|---|---|
| Laboratory | connect the device, test it, hands-off recording, stimulus test |
| Experiment | RED/BLACK presentiment sittings (capture → predict → commit → random outcome → reveal) |
| Lotto | 6 out of 49: 59 balls, tickets A–I, result entry and analysis |
| KENO | 20 out of 70 daily: 70 balls, seven rankings, every ticket type 2–10 |
| Research | statistics, model vs. baselines, stimulus response |
| AI Studio | train, activate and freeze models |

## Quick start (Windows 10/11, PowerShell)

```powershell
.\scripts\setup.ps1      # create backend\.venv and install
.\scripts\build-ui.ps1   # build the user interface
.\scripts\test.ps1       # automated tests (no hardware needed)
.\IntuitionLab.cmd       # start the lab (real device) and open the browser
```

Without hardware:

```powershell
backend\.venv\Scripts\python.exe -m intuition_lab serve --source simulated --port 8766 --data-dir "$env:TEMP\il-demo"
```

Simulated data is always labelled as simulated and never mixed with real sessions.

## Real device

1. Copy `.env.example` to `.env.local` (git-ignored) and set `IL_ESP32_HOST`.
2. Power the ESP32 on the same Wi-Fi network; `.\scripts\check-device.ps1` checks the link.
3. Stage pictures (optional, git-ignored): `data\lotto-background.jpg`, `data\keno-background.jpg`.

## License

MIT, see `LICENSE`.
