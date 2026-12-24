"""Tests for the simulator and context acquisition."""

from datetime import datetime

from core.context_manager import (ContextManager, Simulator, load_planning,
                                  next_block_minutes, planned_block)


def test_planning_is_loaded():
    planning = load_planning()
    assert len(planning) == 5
    assert all("type" in b for b in planning)


def test_focus_block_monday_0930():
    planning = load_planning()
    block = planned_block(datetime(2027, 1, 4, 9, 30), planning)  # Monday
    assert block and block["type"] == "Focus"


def test_no_block_saturday():
    planning = load_planning()
    assert planned_block(datetime(2027, 1, 9, 9, 30), planning) is None  # Saturday


def test_next_block_minutes_inside_block():
    planning = load_planning()
    # Monday 10:00 -> block ends 11:00 = 60 min
    assert next_block_minutes(datetime(2027, 1, 4, 10, 0), planning) == 60.0


def test_simulator_tick_advances_clock_and_session():
    sim = Simulator(seed=0)
    t0, s0 = sim.clock, sim.session_min
    sim.tick(1.0)
    assert sim.clock > t0
    assert sim.session_min > s0


def test_scenario_empty_resets_session():
    sim = Simulator(seed=0)
    sim.session_min = 30.0
    sim.set_scenario("empty")
    sim.tick(1.0)
    assert sim.session_min == 0.0


def test_faulted_sensor_yields_none():
    sim = Simulator(seed=0)
    sim.faults.add("noise")
    ctx = sim.context()
    assert ctx["noise"] is None
    assert "noise" in ctx["silent"]


def test_manual_override_wins():
    sim = Simulator(seed=0)
    sim.manual["noise"] = 99.0
    assert sim.context()["noise"] == 99.0


def test_mqtt_mode_drops_silent_sensors():
    class FakeMqtt:
        connected = True
        def latest(self, name, silence):
            return None if name == "lux" else 55.0
    cm = ContextManager(mqtt_bridge=FakeMqtt(), seed=0)
    cm.mode = "mqtt"
    ctx = cm.tick(1.0)
    assert ctx["lux"] is None and "lux" in ctx["silent"]
    assert ctx["noise"] == 55.0
    assert ctx["source"] == "mqtt"
