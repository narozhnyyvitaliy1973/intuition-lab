"""Working EDA protocol "eda-p2" (provisional until locked before the confirmatory series).

eda-p2 (presentiment paradigm) replaced eda-p1: RED is an emotional stimulus, BLACK a calm one;
only the randomly selected stimulus is shown; post-stimulus GSR is recorded as a manipulation
check. Sessions recorded under eda-p1 stay in the database under their own protocol id.

Basis: docs/EDA_PROTOCOL.md (SPR recommendations, Boucsein et al. 2012; MIKROE GSR Click).
The order capture -> predict -> commit -> random outcome -> reveal is unchanged.
Values are stored in the database (protocols table) and their hash enters every commitment.
"""

from __future__ import annotations

from typing import Any

PROTOCOL: dict[str, Any] = {
    "id": "eda-p2",
    "status": "provisional",
    "paradigm": "presentiment: one randomly selected stimulus per trial; pre-stimulus GSR is "
                "used for the prediction, post-stimulus GSR is recorded as a manipulation check",
    "stimuli": {
        "RED": "emotional: full-screen saturated red screen with a short harsh sound, 2 s; "
               "one of 4 visual/sound variants (against habituation), no flicker",
        "BLACK": "calm: dark neutral screen, silence, 2 s",
        "red_variants": 4,
        "variant_choice": "CSPRNG, drawn after the outcome (cannot inform the prediction)",
    },
    "probe": {"when": "start of every sitting, after stabilization", "stimulus": "RED",
              "purpose": "responsiveness check", "trial": False, "used_for_prediction": False,
              "responsive_min_rise_us": "0.05", "window": "1-6 s after onset"},
    "post_stimulus": {"capture_s": 11, "used_for_prediction": False},
    "prediction_display": "hidden from the participant until the block ends",
    "covariates": ["previous outcome", "number of consecutive BLACK before the trial"],
    "hypothesis": "pre-event GSR carries no information about an independent RED/BLACK outcome "
    "(H0: hit rate 0.5)",
    "mapping": {"0": "RED", "1": "BLACK"},
    "capture": {"rate_hz": 50, "window_s": 10, "baseline_s": 2, "analysis_s": 8},
    "iti": {"min_s": 30, "max_s": 45, "from": "reveal", "jitter": "uniform, CSPRNG"},
    "reveal_display_s": 2,
    "stabilization": {"session_start_s": 300, "after_break_s": 180, "recorded": True,
                      "used_for_prediction": False},
    # Short sittings against fatigue and habituation; statistics accumulate over days.
    "block": {"trials": 10, "min_trials": 5, "max_sittings_per_day": 2,
              "sounds": "end of block only"},
    "sittings": "training: one session per sitting, closed after the block; confirmatory: one "
                "session spanning sittings on several days until the target is reached",
    "feedback": "stimulus only; prediction and hit shown after the block",
    "placement": {"hand": "non-dominant", "fingers": "index + middle, medial phalanges"},
    "room_temp_c": "20-25",
    "units": "conductance nS = counts * 10000 // (3300 - counts) (GSR Click divider, "
             "100 kOhm, 3.3 V, 1 count = 1 mV); approximate, uncalibrated",
    "qc": {
        "version": "4-p",
        "constant_window": "warning",
        "no_contact": "fail below 500 nS",
        "low_variability": "warning",
        "motion": {"block_ms": 200, "rate_ns_per_s": 600, "max_fraction": "0.20"},
        "nonce_min_fraction": "0.9",
        "rate_tolerance": "0.10",
    },
    "features": {"version": "v2", "scr_threshold_ns": 100},
    "model": {"family": "linear-fixed", "baseline": "constant RED",
              "cv": "forward-chaining", "l2": "1.0"},
    "confirmatory": {"target_revealed": 100, "max_attempts": 130, "alpha": "0.05",
                     "test": "exact binomial, two-sided",
                     "incomplete": "descriptive statistics and CI only, no p-value"},
    "interruption": {"warn_rate": "0.10"},
}

CAPTURE = PROTOCOL["capture"]
WINDOW_S = float(CAPTURE["window_s"])
BASELINE_S = float(CAPTURE["baseline_s"])
RATE_HZ = int(CAPTURE["rate_hz"])
WINDOW_N = int(WINDOW_S * RATE_HZ)
BASELINE_N = int(BASELINE_S * RATE_HZ)
ITI_MIN_S = float(PROTOCOL["iti"]["min_s"])
ITI_MAX_S = float(PROTOCOL["iti"]["max_s"])
REVEAL_DISPLAY_S = float(PROTOCOL["reveal_display_s"])
FEATURES_VERSION = str(PROTOCOL["features"]["version"])
POST_CAPTURE_S = float(PROTOCOL["post_stimulus"]["capture_s"])
