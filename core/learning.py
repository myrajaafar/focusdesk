"""Preference learning for FocusDesk (service S7).

When the user overrides the system, the relevant threshold moves with an
exponential moving average (alpha = 0.3) inside a bounded range.
Exactly two thresholds are learnable: "noise" and "focus_overrun".
"""

ALPHA = 0.3
MIN_DELTA = 0.1

# Only these two thresholds are learnable; everything else stays fixed.
LEARNABLE = ("noise", "focus_overrun")

BOUNDS = {
    "noise": (40.0, 90.0),
    "focus_overrun": (20.0, 120.0),
}


def ema(current, target, alpha=ALPHA):
    return current + alpha * (target - current)


def learn(kind, action, value, current, alpha=ALPHA):
    """Return the new threshold, or None if the intervention learns nothing.

    kind    -- "noise" or "focus_overrun"
    action  -- what the user did:
        "dismiss_noise_alert"  silenced a noise alert   -> tolerate more noise
        "enable_noise_alerts"  asked for alerts when calm -> want alerts earlier
        "dismiss_break_prompt" dismissed a break prompt  -> tolerate longer sessions
        "start_break_early"    started a break early     -> suggest breaks sooner
    value   -- the relevant context value (noise in dB, session in minutes)
    current -- the current threshold
    """
    if kind not in LEARNABLE or value is None:
        return None

    if kind == "noise":
        if action == "dismiss_noise_alert":
            target = value + 2.0
        elif action == "enable_noise_alerts":
            target = value - 2.0
        else:
            return None
    else:  # focus_overrun
        if action == "dismiss_break_prompt":
            target = value + 5.0
        elif action == "start_break_early":
            target = value
        else:
            return None

    lo, hi = BOUNDS[kind]
    new = round(min(hi, max(lo, ema(current, target, alpha))), 1)
    if abs(new - current) < MIN_DELTA:
        return None
    return new
