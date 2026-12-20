"""Simulation laboratory API endpoints for Threading, Producer-Consumer, Synchronization, and Deadlock."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.app.os_modules.deadlock_lab import deadlock_lab
from backend.app.os_modules.producer_consumer import producer_consumer_lab
from backend.app.os_modules.synchronization import synchronization_lab
from backend.app.os_modules.threading_lab import threading_lab

router = APIRouter(prefix="/api/labs", tags=["OS Laboratories"])


class CreateThreadsRequest(BaseModel):
    count: int = Field(default=4, ge=1, le=12)
    duration_sec: float = Field(default=4.0, ge=0.5, le=30.0)
    label: str = Field(default="Simulated Client Worker", min_length=2, max_length=60)


class ProducerConsumerStartRequest(BaseModel):
    producer_count: int | None = Field(default=None, ge=1, le=10)
    consumer_count: int | None = Field(default=None, ge=1, le=10)
    capacity: int | None = Field(default=None, ge=1, le=25)
    produce_interval_ms: int | None = Field(default=None, ge=80, le=3000)
    consume_interval_ms: int | None = Field(default=None, ge=80, le=3000)
    mode: str | None = Field(default=None)


# --- Module 1: Thread Management ---
@router.get("/threads/status")
def get_threads_status() -> dict:
    return threading_lab.get_status()


@router.post("/threads/create")
def create_lab_threads(payload: CreateThreadsRequest) -> dict:
    created = threading_lab.create_test_threads(
        count=payload.count,
        duration_sec=payload.duration_sec,
        label=payload.label,
    )
    return {"created": created, "status": threading_lab.get_status()}


@router.post("/threads/start")
def start_lab_threads() -> dict:
    started = threading_lab.start_pending_tasks()
    return {"started": started, "status": threading_lab.get_status()}


@router.post("/threads/pause")
def pause_lab_threads() -> dict:
    return threading_lab.pause_all()


@router.post("/threads/resume")
def resume_lab_threads() -> dict:
    return threading_lab.resume_all()


@router.post("/threads/stop")
def stop_lab_threads() -> dict:
    return threading_lab.stop_all()


@router.post("/threads/concurrency-test")
def run_threads_concurrency_test(payload: CreateThreadsRequest) -> dict:
    return threading_lab.run_concurrency_test(
        count=payload.count,
        duration_sec=payload.duration_sec,
    )


@router.post("/threads/reset")
def reset_lab_threads() -> dict:
    return threading_lab.reset()


# --- Module 2: Producer-Consumer ---
@router.get("/producer-consumer/status")
def get_pc_status() -> dict:
    return producer_consumer_lab.get_status()


@router.post("/producer-consumer/start")
def start_pc_lab(payload: ProducerConsumerStartRequest) -> dict:
    return producer_consumer_lab.start(
        producer_count=payload.producer_count,
        consumer_count=payload.consumer_count,
        capacity=payload.capacity,
        produce_interval_ms=payload.produce_interval_ms,
        consume_interval_ms=payload.consume_interval_ms,
        mode=payload.mode,
    )


@router.post("/producer-consumer/config")
def configure_pc_lab(payload: ProducerConsumerStartRequest) -> dict:
    return producer_consumer_lab.update_config(
        producer_count=payload.producer_count,
        consumer_count=payload.consumer_count,
        capacity=payload.capacity,
        produce_interval_ms=payload.produce_interval_ms,
        consume_interval_ms=payload.consume_interval_ms,
        mode=payload.mode,
    )


@router.post("/producer-consumer/pause")
def pause_pc_lab() -> dict:
    return producer_consumer_lab.pause()


@router.post("/producer-consumer/resume")
def resume_pc_lab() -> dict:
    return producer_consumer_lab.resume()


@router.post("/producer-consumer/stop")
def stop_pc_lab() -> dict:
    return producer_consumer_lab.stop()


@router.post("/producer-consumer/reset")
def reset_pc_lab() -> dict:
    return producer_consumer_lab.reset()


# --- Module 3: Synchronization & Mutual Exclusion ---
class CounterExperimentRequest(BaseModel):
    threads: int = Field(default=6, ge=2, le=16)
    operations_per_thread: int = Field(default=120, ge=10, le=1000)
    mode: str = Field(default="unsynchronized")  # unsynchronized | lock | rlock


class SemaphoreExperimentRequest(BaseModel):
    threads: int = Field(default=8, ge=2, le=20)
    max_concurrent: int = Field(default=3, ge=1, le=10)
    hold_ms: int = Field(default=180, ge=30, le=1000)


class ConditionExperimentRequest(BaseModel):
    waiters: int = Field(default=3, ge=1, le=8)


@router.get("/synchronization/status")
def get_sync_status() -> dict:
    return synchronization_lab.get_status()


@router.post("/synchronization/counter")
def run_sync_counter(payload: CounterExperimentRequest) -> dict:
    return synchronization_lab.run_counter_experiment(
        threads=payload.threads,
        operations_per_thread=payload.operations_per_thread,
        mode=payload.mode,
    )


@router.post("/synchronization/semaphore")
def run_sync_semaphore(payload: SemaphoreExperimentRequest) -> dict:
    return synchronization_lab.run_semaphore_experiment(
        threads=payload.threads,
        max_concurrent=payload.max_concurrent,
        hold_ms=payload.hold_ms,
    )


@router.post("/synchronization/condition")
def run_sync_condition(payload: ConditionExperimentRequest) -> dict:
    return synchronization_lab.run_condition_experiment(waiters=payload.waiters)


@router.post("/synchronization/reset")
def reset_sync_lab() -> dict:
    return synchronization_lab.reset()


# --- Module 4: Deadlock Laboratory ---
class DeadlockStartRequest(BaseModel):
    strategy: str = Field(default="deadlock")  # deadlock | ordering | timeout
    res1: str = Field(default="R1")
    res2: str = Field(default="R2")


@router.get("/deadlock/status")
def get_deadlock_status() -> dict:
    return deadlock_lab.get_status()


@router.post("/deadlock/start")
def start_deadlock_lab(payload: DeadlockStartRequest) -> dict:
    return deadlock_lab.start_scenario(
        strategy=payload.strategy,
        res1=payload.res1,
        res2=payload.res2,
    )


@router.post("/deadlock/recover")
def recover_deadlock_lab() -> dict:
    return deadlock_lab.recover_and_reset()

