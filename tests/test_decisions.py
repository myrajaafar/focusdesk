"""Tests for decide(), overrides and alert deferral."""

from core import rules


def msgs(alerts):
    return [a["message"] for a in alerts]


def test_focus_with_noise_defers_alert():
    # DND during focus: non-critical noise alert is deferred, not shown.
    am = rules.AlertManager()
    dec = rules.decide(["FocusActive"], ["Noisy", "NoisyDuringFocus"])
    assert dec["mode"] == "DeepWork" and dec["dnd"] is True
    visible = am.update(dec["alerts"], dec["dnd"])
    assert visible == []
    assert len(am.pending) == 1


def test_deferred_alert_released_when_dnd_lifts():
    am = rules.AlertManager()
    dec = rules.decide(["FocusActive"], ["Noisy", "NoisyDuringFocus"])
    am.update(dec["alerts"], dec["dnd"])
    # next tick: slot free, DND off
    dec2 = rules.decide(["SlotFree"], ["Noisy"])
    visible = am.update(dec2["alerts"], dec2["dnd"])
    assert any("earbuds" in m for m in msgs(visible))


def test_meeting_noise_alert_is_critical_and_visible():
    am = rules.AlertManager()
    dec = rules.decide(["MeetingActive"], ["Noisy", "NoisyDuringMeeting"])
    assert dec["mode"] == "Meeting" and dec["dnd"] is True
    visible = am.update(dec["alerts"], dec["dnd"])
    assert any("meeting" in m for m in msgs(visible))  # critical beats DND


def test_ongoing_alert_shown_once_and_nothing_accumulates():
    # An ongoing critical alert stays visible each tick; the redundant
    # generic noise alert is deferred (not duplicated, not piling up).
    am = rules.AlertManager()
    dec = rules.decide(["MeetingActive"], ["Noisy", "NoisyDuringMeeting"])
    first = am.update(dec["alerts"], dec["dnd"])
    second = am.update(dec["alerts"], dec["dnd"])
    assert len(first) == 1 and "meeting" in first[0]["message"]
    assert len(second) == 1
    assert len(am.pending) == 1          # generic noise alert deferred once
    assert am.pending[0]["message"] == "Noise level is above the alert threshold"


def test_empty_desk_saves_energy():
    dec = rules.decide(["DeskEmpty"], ["PlannedButEmpty"])
    assert dec["mode"] == "Off" and dec["lamp"] == "Off"
    assert any("cancelled" in m for m in msgs(dec["alerts"]))


def test_dark_turns_lamp_on():
    dec = rules.decide(["SlotFree"], ["Dark"])
    assert dec["lamp"] == "On"
    assert dec["mode"] == "Break"


def test_meeting_sets_dnd():
    dec = rules.decide(["MeetingActive"], [])
    assert dec["mode"] == "Meeting" and dec["dnd"] is True


def test_unknown_state_defaults_to_idle():
    dec = rules.decide([], [])
    assert dec["mode"] == "Idle" and dec["dnd"] is False


def test_override_beats_automatic():
    dec = rules.decide(["MeetingActive"], ["Dark"],
                       override={"dnd": False, "lamp": "Off", "mode": "DeepWork"})
    assert dec["dnd"] is False
    assert dec["lamp"] == "Off"
    assert dec["mode"] == "DeepWork"


def test_no_override_leaves_decision_untouched():
    dec = rules.decide(["FocusActive"], [], override=None)
    assert dec["mode"] == "DeepWork" and dec["dnd"] is True
