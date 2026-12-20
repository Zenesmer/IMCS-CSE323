# IMCS — Intelligent Multithreaded Communication System
## Academic Project Report (Operating Systems Design — CSE 323)

---

## Chapter 1: Introduction
Modern networked applications rely heavily on Operating System primitives—threads, bounded buffers, mutexes, semaphores, condition variables, and resource monitoring—to serve multiple concurrent users reliably. The **Intelligent Multithreaded Communication System (IMCS)** bridges theoretical Operating Systems coursework and practical software engineering by embedding a real-time multi-user WebSocket communication platform alongside six interactive OS laboratories.

## Chapter 2: Problem Statement
Students studying Operating Systems often encounter concepts such as race conditions, producer-consumer blocking, Coffman deadlock conditions, and thread lifecycles only through static diagrams or isolated toy scripts. Conversely, typical student chat projects treat concurrency as a black box. There is a need for a unified, locally runnable platform where real multi-user communication and observable OS concurrency mechanisms operate side by side without risking system instability.

## Chapter 3: Objectives
1. Build an authenticated, real-time multi-user communication system supporting private, group, and broadcast messaging over WebSockets with SQLite persistence.
2. Process chat messages through a genuine bounded `queue.Queue` drained by a fixed pool of worker threads (`IMCS-MsgWorker-*`), measuring queue wait, processing, and delivery latencies.
3. Implement six interactive OS laboratories covering Thread Management, Producer-Consumer synchronization, Mutual Exclusion (`Lock`/`RLock`/`Semaphore`/`Condition`), Deadlock Detection/Prevention/Recovery, `psutil` Resource Monitoring, and Concurrent Load Testing.
4. Maintain strict scientific honesty by distinguishing OS-backed I/O threading from Python's GIL limitations on CPU-bound code, and separating isolated lab locks from production locks.

## Chapter 4: System Architecture
IMCS uses a four-tier modular architecture:
- **Presentation Tier (React + Vite + Tailwind CSS + Recharts)**: Ten-page academic product dashboard communicating strictly via REST (`/api/*`) and WebSockets (`/ws/chat`, `/ws/events`).
- **API & WebSocket Gateway (FastAPI + Uvicorn)**: Handles JWT authentication, conversation authorization, REST lab endpoints, and non-blocking WebSocket fan-out bridged to worker threads via `EventManager` and `WebSocketManager`.
- **Communication & OS Laboratory Tier (`services/` & `os_modules/`)**:
  - `message_queue.py`: Bounded `queue.Queue(maxsize=N)` + worker thread pool.
  - `threading_lab.py`: Cooperative lifecycle simulation (`Created → Runnable → Running → Waiting/Blocked → Completed`).
  - `producer_consumer.py`: Configurable `queue.Queue` and `Semaphore` bounded buffer simulator.
  - `synchronization.py`: Reproducible race condition, `Lock`/`RLock`, `Semaphore(k)`, and `Condition`.
  - `deadlock_lab.py`: Isolated circular wait, DFS Resource Allocation Graph cycle detector, Global Ordering, Timed Backoff, and Cooperative Recovery.
  - `resource_monitor.py`: Background `psutil` sampler separating host, PID, and app metrics.
  - `load_testing.py`: Real concurrent `websockets` load generator.
- **Persistence Tier (SQLite + SQLAlchemy)**: WAL-mode SQLite storing `users`, `conversations`, `conversation_members`, `messages`, and `performance_runs`.

## Chapter 5: Technology Stack
- **Frontend**: React 18, Vite 5, Tailwind CSS 3, Recharts 2, Lucide React, Inter & JetBrains Mono fonts.
- **Backend**: Python 3.14, FastAPI, Uvicorn, WebSockets, `threading`, `queue`, `asyncio`, `psutil`, `bcrypt`, `PyJWT`, SQLAlchemy 2.0.
- **Database**: SQLite with `PRAGMA journal_mode=WAL` and `check_same_thread=False`.
- **Testing**: `pytest`, FastAPI `TestClient`, `httpx`, `websockets`.

## Chapter 6: Operating System Concepts
- **Processes vs. Threads**: Whole-system vs. single backend process PID vs. active Python/OS threads (`threading.enumerate()`).
- **GIL Awareness**: Python `threading` uses OS-native threads well suited for concurrent I/O and lock demonstrations, whereas CPU-bound Python bytecode is serialized by the GIL (`multiprocessing` is required for multi-core CPU parallelism).
- **Producer-Consumer & Backpressure**: Bounded buffers prevent memory exhaustion when producers outpace consumers, enforcing blocking via condition variables/semaphores.
- **Critical Sections & Mutual Exclusion**: Non-atomic read-modify-write sequences cause lost updates unless serialized by mutexes (`Lock`/`RLock`).
- **Coffman Deadlock Conditions**: Mutual Exclusion, Hold and Wait, No Preemption, and Circular Wait—all four must hold simultaneously for deadlock; breaking any one prevents deadlock.

## Chapter 7: Implementation
Each OS module is isolated in `backend/app/os_modules/` and exposed via `backend/app/api/simulations.py`, `monitoring.py`, and `analytics.py`. Thread-to-asyncio communication uses `loop.call_soon_threadsafe()` (`event_manager.py`) and `asyncio.run_coroutine_threadsafe()` (`websocket_manager.py`) so blocking OS primitives never freeze Uvicorn's event loop. Cooperative cancellation uses `threading.Event` and bounded timeouts (`acquire(timeout=0.2)`) so every module shuts down cleanly during FastAPI `lifespan` exit.

## Chapter 8: Testing and Results
Automated `pytest` suites verify:
- Health check, SQLite initialization, and event ring buffer (`test_health.py`).
- Bcrypt hashing, JWT auth, private conversation 403 isolation, group join, and 5 simultaneous WebSocket clients (`test_chat.py`).
- Bounded queue `OverflowError` capacity enforcement and Producer-Consumer full/empty blocking in both `queue.Queue` and `Semaphore` modes (`test_queue.py`).
- Thread lifecycle state transitions and cooperative cancellation (`test_threads.py`).
- Reproducible race condition data corruption, `Lock`/`RLock` consistency, `Semaphore(3)` concurrency enforcement, and `Condition.notify_all()` (`test_synchronization.py`).
- Controlled deadlock reproduction, RAG cycle detection, Global Ordering & Timed Backoff prevention, and cooperative recovery (`test_deadlock.py`).
- `psutil` host/PID/app metric separation and live ephemeral Uvicorn WebSocket load testing with CSV export (`test_monitoring.py`).

## Chapter 9: Performance Evaluation
The Load Testing module (`load_testing.py`) benchmarks 5, 10, 25, 50, or custom concurrent WebSocket clients, separating queue wait time and server processing time from end-to-end delivery latency, and persists time-series CPU, RSS memory, and queue depth snapshots in SQLite for visual comparison and CSV export.

## Chapter 10: Limitations
1. Single-process Python deployment shares the GIL across CPU-bound Python bytecode.
2. Application-observed thread states wrap Python synchronization primitives rather than reading raw Windows kernel ETHREAD dispatcher tables.
3. Deadlock lab threads poll `stop_event` at 0.2 s intervals while attempting `Lock.acquire(timeout=0.2)` so cooperative recovery never leaves unkillable threads behind.
4. Load testing on one host shares loopback networking and CPU cores with the server under test.

## Chapter 11: Future Improvements
- Add a `multiprocessing.Process` worker demonstration comparing GIL-bound threading vs. multi-core CPU hashing/encryption.
- Support PostgreSQL/Redis Pub-Sub for multi-node horizontal scaling of WebSocket rooms.
- Add end-to-end encrypted private channels and message read receipts per recipient.

## Chapter 12: Conclusion
IMCS successfully unifies a practical, secure, real-time multi-user communication server with six interactive, honest, and cleanly isolated Operating Systems laboratories suitable for classroom demonstration and experimental evaluation on Windows 11.
