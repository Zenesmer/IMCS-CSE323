"""Tests for Module 4: Controlled deadlock detection, prevention, and safe recovery."""

import time
from backend.app.os_modules.deadlock_lab import DeadlockLab


def test_deadlock_reproduction_detection_and_recovery():
    lab = DeadlockLab()
    status = lab.start_scenario(strategy="deadlock", res1="R1", res2="R2")
    assert status["deadlock_detected"] is True
    assert len(status["cycle"]) >= 4

    recovered = lab.recover_and_reset()
    assert recovered["deadlock_detected"] is False
    assert recovered["running"] is False
    assert all(r["held_by"] is None for r in recovered["resources"])


def test_deadlock_prevention_strategies():
    lab = DeadlockLab()

    # Strategy A: Global Resource Ordering
    lab.start_scenario(strategy="ordering", res1="R1", res2="R2")
    time.sleep(0.8)
    order_status = lab.get_status()
    assert order_status["deadlock_detected"] is False
    assert all(t["state"] == "Completed" for t in order_status["threads"])

    # Strategy B: Timed Acquisition + Release Backoff
    lab.start_scenario(strategy="timeout", res1="R1", res2="R2")
    time.sleep(1.5)
    timeout_status = lab.get_status()
    assert timeout_status["deadlock_detected"] is False
    assert all(t["state"] in ("Completed", "Recovered") for t in timeout_status["threads"])
    lab.recover_and_reset()
