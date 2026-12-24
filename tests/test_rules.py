"""Tests for the two-layer rule engine."""

from core import rules

TH = dict(rules.DEFAULT_THRESHOLDS)


def ctx(**kw):
    base = {"noise": 45.0, "lux": 400.0, "presence": 4, "session_min": 10.0,
            "trend_noise": 0.0, "planned": "Focus", "next_block_min": 60.0}
    base.update(kw)
    return base


# -- layer 1: activities ------------------------------------------
def test_focus_active():
    assert "FocusActive" in rules.layer1(ctx(), TH)


def test_meeting_active():
    assert "MeetingActive" in rules.layer1(ctx(planned="Meeting"), TH)


def test_slot_free_during_break():
    assert "SlotFree" in rules.layer1(ctx(planned="Break"), TH)


def test_desk_empty():
    acts = rules.layer1(ctx(presence=0), TH)
    assert "DeskEmpty" in acts


def test_planned_but_empty():
    c = ctx(presence=0, planned="Focus")
    sits = rules.layer2(c, rules.layer1(c, TH), TH)
    assert "PlannedButEmpty" in sits


def test_full_pipeline_empty_desk_alert():
    # end-to-end: layer1 -> layer2 -> decide must produce the alert
    c = ctx(presence=0, planned="Meeting")
    acts = rules.layer1(c, TH)
    sits = rules.layer2(c, acts, TH)
    dec = rules.decide(acts, sits)
    assert dec["mode"] == "Off" and dec["lamp"] == "Off"
    assert any("cancelled" in a["message"] for a in dec["alerts"])


def test_presence_sensor_silent_gives_no_activity():
    assert rules.layer1(ctx(presence=None), TH) == []


# -- layer 2: situations ------------------------------------------
def test_noisy_during_focus():
    sits = rules.layer2(ctx(noise=80), rules.layer1(ctx(noise=80), TH), TH)
    assert "Noisy" in sits and "NoisyDuringFocus" in sits


def test_noisy_during_meeting():
    c = ctx(noise=80, planned="Meeting")
    sits = rules.layer2(c, rules.layer1(c, TH), TH)
    assert "NoisyDuringMeeting" in sits


def test_quiet_no_noise_situation():
    sits = rules.layer2(ctx(noise=45), ["FocusActive"], TH)
    assert "Noisy" not in sits


def test_dark_and_occupied():
    c = ctx(lux=100)
    sits = rules.layer2(c, rules.layer1(c, TH), TH)
    assert "Dark" in sits


def test_dark_but_empty_not_dark():
    c = ctx(lux=100, presence=0)
    sits = rules.layer2(c, rules.layer1(c, TH), TH)
    assert "Dark" not in sits


def test_focus_overrun():
    c = ctx(session_min=52)
    sits = rules.layer2(c, rules.layer1(c, TH), TH)
    assert "FocusOverrun" in sits


def test_no_overrun_under_threshold():
    c = ctx(session_min=44)
    sits = rules.layer2(c, rules.layer1(c, TH), TH)
    assert "FocusOverrun" not in sits


def test_rising_noise():
    c = ctx(trend_noise=8.0)
    sits = rules.layer2(c, rules.layer1(c, TH), TH)
    assert "RisingNoise" in sits


def test_silent_noise_sensor_no_noise_situations():
    c = ctx(noise=None, trend_noise=None, planned="Focus")
    sits = rules.layer2(c, ["FocusActive"], TH)
    assert "Noisy" not in sits and "RisingNoise" not in sits
