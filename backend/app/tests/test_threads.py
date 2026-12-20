"""Tests for Module 1: Multithreading and cooperative thread lifecycle management."""

import time
from backend.app.os_modules.threading_lab import ThreadingLab


def test_threading_lab_lifecycle_and_cooperative_stop():
    lab = ThreadingLab()
    created = lab.create_test_threads(count=3, duration_sec=0.8, label="Unit Test Thread")
    assert len(created) == 3
    assert all(t["state"] == "Created" for t in created)

    started = lab.start_pending_tasks()
    assert started == 3

    time.sleep(0.25)
    lab.pause_all()
    time.sleep(0.25)
    paused_status = lab.get_status()
    assert paused_status["paused"] is True

    lab.resume_all()
    time.sleep(1.1)
    done_status = lab.get_status()
    assert all(t["state"] in ("Completed", "Terminated") for t in done_status["tasks"])

    # Cooperative cancellation test
    lab.reset()
    lab.run_concurrency_test(count=4, duration_sec=5.0)
    time.sleep(0.2)
    stopped = lab.stop_all()
    assert all(t["state"] == "Terminated" for t in stopped["tasks"])
