"""Tests for bounded MessageQueuePipeline and Producer-Consumer laboratory."""

import queue
import time
from backend.app.os_modules.producer_consumer import ProducerConsumerLab
from backend.app.services.message_queue import MessageQueuePipeline


def test_bounded_queue_rejects_when_full():
    pipeline = MessageQueuePipeline(capacity=2, worker_count=1)
    pipeline._running = True
    pipeline._queue = queue.Queue(maxsize=2)
    pipeline._queue.put_nowait(None)
    pipeline._queue.put_nowait(None)

    raised = False
    try:
        pipeline.enqueue(
            conversation_id=1,
            sender_id=1,
            sender_username="tester",
            sender_display_name="Tester",
            content="overflow test",
            wait_for_result=False,
        )
    except OverflowError:
        raised = True

    assert raised is True
    stats = pipeline.get_stats()
    assert stats["total_rejected_full"] == 1
    assert stats["capacity"] == 2


def test_producer_consumer_full_and_empty_blocking():
    lab = ProducerConsumerLab()
    # Force queue full: fast producers (80ms), slow consumer (800ms), small capacity (2)
    lab.start(
        producer_count=3,
        consumer_count=1,
        capacity=2,
        produce_interval_ms=80,
        consume_interval_ms=800,
        mode="queue",
    )
    time.sleep(0.8)
    full_status = lab.get_status()
    assert full_status["messages_produced"] >= 2
    assert full_status["current_size"] <= 2
    assert full_status["waiting_producers"] >= 1 or any(
        "Full" in p["state"] for p in full_status["producers"]
    )
    lab.stop()

    # Force queue empty: slow producer (900ms), fast consumers (80ms)
    lab.start(
        producer_count=1,
        consumer_count=3,
        capacity=4,
        produce_interval_ms=900,
        consume_interval_ms=80,
        mode="semaphore",
    )
    time.sleep(0.45)
    empty_status = lab.get_status()
    assert empty_status["mode"] == "semaphore"
    assert empty_status["waiting_consumers"] >= 1 or any(
        "Empty" in c["state"] for c in empty_status["consumers"]
    )
    lab.reset()
