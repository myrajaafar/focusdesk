"""Tests for preference learning (S7)."""

from core import learning


def test_dismissing_noise_alert_raises_threshold():
    new = learning.learn("noise", "dismiss_noise_alert", value=70.0, current=65.0)
    assert new is not None and new > 65.0


def test_asking_for_alerts_lowers_threshold():
    new = learning.learn("noise", "enable_noise_alerts", value=55.0, current=65.0)
    assert new is not None and new < 65.0


def test_dismissing_break_prompt_raises_limit():
    new = learning.learn("focus_overrun", "dismiss_break_prompt", value=50.0, current=45.0)
    assert new is not None and new > 45.0


def test_breaking_early_lowers_limit():
    new = learning.learn("focus_overrun", "start_break_early", value=30.0, current=45.0)
    assert new is not None and new < 45.0


def test_threshold_clamped_to_bounds():
    current = 88.0
    for _ in range(50):
        new = learning.learn("noise", "dismiss_noise_alert", value=89.0, current=current)
        if new is None:
            break
        current = new
    assert current <= 90.0

    current = 42.0
    for _ in range(50):
        new = learning.learn("noise", "enable_noise_alerts", value=41.0, current=current)
        if new is None:
            break
        current = new
    assert current >= 40.0


def test_no_change_at_bound_returns_none():
    # already at the upper bound: the EMA would move it further, but the
    # clamp keeps it in place -> no meaningful change -> None
    assert learning.learn("noise", "dismiss_noise_alert", value=89.0, current=90.0) is None
    assert learning.learn("noise", "enable_noise_alerts", value=41.0, current=40.0) is None


def test_unknown_kind_or_action_ignored():
    assert learning.learn("dark", "dismiss_noise_alert", 10.0, 200.0) is None
    assert learning.learn("noise", "nonsense", 70.0, 65.0) is None
    assert learning.learn("noise", "dismiss_noise_alert", None, 65.0) is None
