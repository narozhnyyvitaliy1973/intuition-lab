# Open Issues (non-blocking)

Engineering continues independently of these items. None of them permits publishing private data or secrets.

| # | Item | Needed before | Owner |
|---|---|---|---|
| 1 | Provisional protocol parameters (window, ITI, QC thresholds, nonce fraction, tie label, features v1, hyperparameter grid, 130 attempts, 10 % interruption warning) are to be locked in the preregistration after hardware validation | Confirmatory phase | Owner |
| 2 | Public-disclosure consent record for the participant (separate from participation) | Any publication of real data | Owner |
| 3 | Hostname/subdomain; Nginx/edge integration; results of the read-only VPS inspection (`docs/VPS_INSPECTION.md`) | First deployment | Owner |
| 4 | Path of the independent external backup medium | Before the confirmatory phase | Owner |
| 5 | Manual review of the sanitized firmware copy (no network name/password/addresses; distribution rights) | Publishing `hardware/firmware/` | Owner |
| 6 | Eligibility and rules compliance checks; handling of hardware-access requests (remote demonstration, no shipping promised) | Submission | Owner |
| 7 | Wi-Fi password in the legacy firmware is not rotated (owner decision); protection relies on `.gitignore`, hooks, CI scans and never copying the original file | Always | Owner |
| 8 | Registry choice for images (default: GitHub Container Registry), deploy user and SSH key | First deployment | Owner |
