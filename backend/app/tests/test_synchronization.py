"""Tests for Module 3: Race conditions, Mutex Lock/RLock, Semaphore, and Condition."""

from backend.app.os_modules.synchronization import SynchronizationLab


def test_reproducible_race_condition_and_mutex_fix():
    lab = SynchronizationLab()

    race = lab.run_counter_experiment(threads=6, operations_per_thread=80, mode="unsynchronized")
    assert race["expected_result"] == 480
    assert race["actual_result"] < race["expected_result"]
    assert race["consistent"] is False
    assert race["lost_updates"] > 0

    locked = lab.run_counter_experiment(threads=6, operations_per_thread=80, mode="lock")
    assert locked["expected_result"] == 480
    assert locked["actual_result"] == 480
    assert locked["consistent"] is True

    rlocked = lab.run_counter_experiment(threads=4, operations_per_thread=50, mode="rlock")
    assert rlocked["expected_result"] == 200
    assert rlocked["actual_result"] == 200
    assert rlocked["consistent"] is True


def test_semaphore_limit_and_condition_signaling():
    lab = SynchronizationLab()
    sem_res = lab.run_semaphore_experiment(threads=8, max_concurrent=3, hold_ms=80)
    assert sem_res["limit_respected"] is True
    assert sem_res["peak_concurrent_holders"] <= 3
    assert len(sem_res["access_log"]) == 8

    cond_res = lab.run_condition_experiment(waiters=3)
    assert cond_res["all_woken"] is True
