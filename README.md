# IMCS — Intelligent Multithreaded Communication System

An academic Operating Systems Design (CSE 323) platform combining a **real-time multi-user WebSocket communication system** with **six interactive OS laboratories** built with **FastAPI, Python `threading`/`queue`/`psutil`, SQLite (SQLAlchemy), React, Vite, Tailwind CSS, and Recharts**.

Project Demo: https://youtu.be/D71OxlJFwnE

---

## Architecture Overview





```text
React + Vite Frontend  ──(REST + JWT WebSockets)──▶  FastAPI + Uvicorn Backend
                                                         ├── Communication Engine (Bounded queue.Queue + Worker Pool)
                                                         ├── OS Laboratories (Threads, Producer-Consumer, Sync, Deadlock)
                                                         ├── psutil Resource Monitor & Concurrent Load Tester
                                                         └── SQLite (WAL mode via SQLAlchemy)
```

### Key Features
- **Multi-User Chat**: Bcrypt password hashing, JWT authentication, private 1:1 conversations (with 403 isolation), group rooms, global broadcast, real-time WebSocket delivery, and SQLite message history.
- **Bounded Message Processing Pipeline**: Messages pass through `queue.Queue(maxsize=N)` drained by `IMCS-MsgWorker-*` threads, tracking `queue_wait_ms`, `processing_ms`, and `delivery_ms`.
- **Module 1 — Thread Management Lab**: Observed thread lifecycle (`Created → Runnable → Running → Waiting/Blocked → Completed`), cooperative pause/resume/stop via `threading.Event`, and event timeline.
- **Module 2 — Producer-Consumer Lab**: Configurable producers, consumers, and capacity using `queue.Queue` or `threading.Semaphore + Lock`, with presets to trigger full/empty blocking.
- **Module 3 — Synchronization Lab**: Reproducible read-yield-write race condition, `threading.Lock` / `threading.RLock` mutual exclusion comparison, `threading.Semaphore(k)` pool limiting, and `threading.Condition` signaling.
- **Module 4 — Deadlock Laboratory**: Isolated test threads/locks, live SVG Resource Allocation Graph (RAG) with DFS cycle detection, Coffman condition tracker, Global Ordering & Timed Backoff prevention, and Cooperative Recovery.
- **Module 5 — System Monitoring**: Real `psutil` metrics separating Whole-System, Backend Process (PID), and IMCS Application metrics, plus live `threading.enumerate()` table.
- **Module 6 — Performance Analytics & Load Testing**: Real concurrent WebSocket client benchmarks (5, 10, 25, 50, custom), SQLite run storage, comparison charts, and CSV export.

---

## Running on Windows 11

### Prerequisites
- Python 3.11+ (`python --version`)
- Node.js 18+ and npm (`node --version`)

### 1. Install Dependencies
```powershell
pip install -r requirements.txt
cd frontend
npm install
cd ..
```

### 2. Optional Environment File
```powershell
Copy-Item .env.example .env
```

### 3. Start Backend & Frontend (Two Terminals or One Script)

**Option A — Single PowerShell Launcher:**
```powershell
.\start_imcs.ps1
```

**Option B — Manual Two Terminals:**
Terminal 1 (Backend on `http://127.0.0.1:8000`):
```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
Terminal 2 (Frontend on `http://127.0.0.1:5173`):
```powershell
cd frontend
npm run dev
```

Open `http://127.0.0.1:5173` in your browser (and `http://127.0.0.1:8000/docs` for OpenAPI/Swagger).

---

## Running Automated Tests

```powershell
python -m pytest backend/app/tests -v
```

---

## Faculty Demonstration Checklist
1. Open **Overview Dashboard** to verify backend PID, active threads, and live event feed.
2. Open **Chat Application** in two browser tabs, register/log in two users, and exchange private + group messages in real time.
3. Open **Thread Management**, run a concurrency test, pause/resume, and test cooperative cancellation.
4. Open **Producer-Consumer**, run `3P / 2C`, then trigger **Force Queue Full** and **Force Queue Empty**.
5. Open **Synchronization Lab**, run **Race Condition (No Lock)** vs. **Run with Mutex**, then test **Semaphore(3)**.
6. Open **Deadlock Laboratory**, click **Trigger Controlled Deadlock**, inspect the red RAG cycle, click **Safe Recovery**, then run **Resource Ordering** and **Timed Backoff**.
7. Open **System Monitoring** to view live `psutil` Host vs. Process metrics and active threads.
8. Open **Performance Analytics**, run `5`, `10`, `25` client WebSocket load tests, compare latency/throughput charts, and click **Export CSV**.
