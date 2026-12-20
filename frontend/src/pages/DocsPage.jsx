import React, { useState } from "react";
import { ArrowRight, BookOpen } from "lucide-react";

const MODULES = [
  {
    id: "threads",
    title: "Module 1: Multithreading & Thread Management",
    page: "threads",
    definition:
      "A thread is the smallest unit of CPU execution inside a process, sharing the process's memory space while maintaining its own stack, registers, and instruction pointer.",
    importance:
      "Allows concurrent client handling and non-blocking I/O without spawning heavyweight OS processes for every user connection.",
    implementation:
      "IMCS uses a bounded pool of named worker threads (IMCS-MsgWorker-1..N) for chat delivery plus an interactive ThreadingLab that tracks Created, Runnable, Running, Waiting, Blocked, Completed, and Terminated states.",
    apis: "threading.Thread, threading.Event, threading.get_ident(), threading.get_native_id(), threading.enumerate()",
    realWorld:
      "Web servers, chat brokers, and database connection pools handling thousands of concurrent I/O streams.",
    demo: "Create 4–6 lab threads, start them concurrently, signal Pause/Waiting via threading.Event, and cancel cooperatively.",
    expected:
      "Threads transition cleanly through lifecycle stages and stop safely on cooperative cancellation without orphaned resources.",
    limitations:
      "Python's Global Interpreter Lock (GIL) serializes CPU-bound Python bytecode to one thread at a time; CPU-bound parallelism requires multiprocessing. Displayed states are application-observed wrappers around OS primitives.",
  },
  {
    id: "producer-consumer",
    title: "Module 2: Producer-Consumer Problem & Bounded Buffers",
    page: "producer-consumer",
    definition:
      "A classic synchronization pattern where producer threads insert items into a fixed-capacity shared buffer and consumer threads remove them safely.",
    importance:
      "Decouples bursty message arrival rates from backend persistence speeds and prevents unbounded memory growth via backpressure.",
    implementation:
      "Production chat routes messages through queue.Queue(maxsize=N). The Producer-Consumer Lab also provides an explicit Semaphore(N) empty_slots + Semaphore(0) filled_slots + Lock implementation.",
    apis: "queue.Queue, queue.Full, queue.Empty, threading.Semaphore, threading.Lock",
    realWorld:
      "Apache Kafka brokers, OS pipe buffers, printer spoolers, and video streaming decode buffers.",
    demo: "Run 3 Producers / 2 Consumers, then switch to 'Force Queue Full' and 'Force Queue Empty' presets.",
    expected:
      "Producers block when the buffer reaches capacity N; consumers block when the buffer is empty; zero messages are lost.",
    limitations:
      "Polling status snapshots at 450 ms intervals smooths UI updates and may miss sub-millisecond transitions between fast producer/consumer bursts.",
  },
  {
    id: "synchronization",
    title: "Module 3: Mutual Exclusion & Synchronization",
    page: "synchronization",
    definition:
      "Mechanisms ensuring that only an authorized number of threads enter a critical section touching shared mutable state at any time.",
    importance:
      "Prevents race conditions, lost updates, and torn data structures when concurrent threads modify shared counters, registries, or chat histories.",
    implementation:
      "SynchronizationLab demonstrates a reproducible read-yield-write race condition without locks, fixes it with threading.Lock / threading.RLock, bounds concurrent DB access with threading.Semaphore(k), and coordinates wakeups via threading.Condition.",
    apis: "threading.Lock, threading.RLock, threading.Semaphore, threading.Condition, threading.Barrier",
    realWorld:
      "Banking ledger updates, kernel spinlocks/mutexes, and database connection pool throttling.",
    demo: "Run 'Race Condition (No Lock)' then 'Run with Mutex' with 6 threads × 120 ops and compare actual vs. expected counts.",
    expected:
      "Unsynchronized runs lose updates (actual < expected); Lock and RLock always equal expected; Semaphore(K) never exceeds K concurrent holders.",
    limitations:
      "A brief yield inside the critical section makes OS context-switch races reliably observable during a short faculty demo.",
  },
  {
    id: "deadlock",
    title: "Module 4: Deadlock Detection, Prevention & Recovery",
    page: "deadlock",
    definition:
      "A state where two or more threads wait indefinitely for resources held by one another, forming a cycle in the Resource Allocation Graph.",
    importance:
      "Unresolved deadlocks stall subsystems permanently; understanding Coffman's 4 conditions lets engineers design deadlock-free locking protocols.",
    implementation:
      "Isolated test threads acquire dedicated lab locks (R1–R4) in opposite orders (Thread-A: R1→R2, Thread-B: R2→R1). A DFS detector identifies cycles in the RAG. Prevention modes enforce Global Resource Ordering and Timed Acquisition + Release Backoff.",
    apis: "threading.Lock.acquire(timeout=...), threading.Barrier, threading.Event",
    realWorld:
      "Database row-lock wait-for graphs, distributed transaction managers, and OS kernel lock-order validators (e.g., Linux lockdep).",
    demo: "Trigger Controlled Deadlock, inspect the red circular wait cycle in the SVG RAG, test Resource Ordering, then run Safe Recovery.",
    expected:
      "Circular wait is detected immediately; Prevention A and B complete without deadlock; Safe Recovery releases all locks in ≤0.25 s without freezing chat.",
    limitations:
      "To guarantee safe cooperative recovery on Windows/Python without leaking stuck OS threads, waiting loops re-check stop_event every 0.2 s while holding real locks.",
  },
  {
    id: "monitoring",
    title: "Module 5: Process & System Resource Monitoring",
    page: "monitoring",
    definition:
      "Continuous telemetry of CPU time, resident/virtual memory, active OS threads, and network I/O across host and process boundaries.",
    importance:
      "Distinguishing host-wide utilization from process-specific consumption prevents misdiagnosing background OS noise as server bottlenecks.",
    implementation:
      "ResourceMonitor queries psutil.cpu_percent(), psutil.virtual_memory(), psutil.net_io_counters(), psutil.Process(pid), and threading.enumerate() on a background sampler thread.",
    apis: "psutil.Process, psutil.cpu_percent, psutil.virtual_memory, psutil.net_io_counters, threading.enumerate",
    realWorld:
      "Prometheus node/process exporters, Windows Task Manager, Linux top/htop, and APM dashboards.",
    demo: "Open System Monitoring while running a Load Test or Producer-Consumer burst to observe live RSS memory, thread count, and CPU spikes.",
    expected:
      "Accurate live PID, thread table, and dual System vs. Process charts updated every 1.5 seconds.",
    limitations:
      "psutil reports non-normalized process CPU % across logical cores on multi-core hosts; memory RSS reflects Python interpreter + SQLite/FastAPI footprint.",
  },
  {
    id: "analytics",
    title: "Module 6: Performance Analytics & Load Testing",
    page: "analytics",
    definition:
      "Empirical benchmarking of latency, throughput, queue wait time, and resource saturation under escalating concurrent client loads.",
    importance:
      "Reveals queueing bottlenecks, thread contention, and capacity limits before deploying to real users.",
    implementation:
      "LoadTester spawns N concurrent authenticated asyncio WebSocket clients hitting /ws/chat, routing real messages through MessageQueuePipeline and SQLite, saving run metrics to SQLite with CSV export.",
    apis: "websockets.connect, asyncio.gather, time.perf_counter, psutil, csv.writer",
    realWorld:
      "k6, Locust, JMeter, and production SLA latency benchmarking.",
    demo: "Run 5, 10, 25, and 50 client presets sequentially and inspect Client Count vs. Latency and Throughput comparison charts.",
    expected:
      "Real measured throughput (msg/s), min/avg/max end-to-end latency, server processing time, and peak CPU/RAM saved to SQLite.",
    limitations:
      "Running both load bots and server on one Windows laptop shares local CPU cores and loopback network bandwidth.",
  },
];

const COMPARISON = [
  ["Kernel Threads vs. User Threads", "Managed by OS kernel scheduler; true multi-core CPU parallelism for native code.", "Python threading creates real OS threads for concurrent I/O & locks, while CPU-bound Python bytecode shares the GIL."],
  ["Thread State Transitions", "Kernel dispatcher transitions Ready ↔ Running ↔ Waiting.", "IMCS instruments application-observed states (Created, Runnable, Running, Waiting, Blocked, Completed, Terminated)."],
  ["Bounded Buffer IPC", "OS pipes and kernel message queues block writers when full.", "MessageQueuePipeline & Producer-Consumer Lab use queue.Queue(maxsize=N) and Semaphore(N) to enforce real blocking."],
  ["Deadlock & Recovery", "OS/DBMS kills victim processes or preempts resources.", "DeadlockLab isolates lab locks and uses cooperative Event cancellation + watchdog timeouts to recover safely."],
];

export default function DocsPage({ onNavigate }) {
  const [selectedId, setSelectedId] = useState("threads");
  const mod = MODULES.find((m) => m.id === selectedId) || MODULES[0];

  return (
    <div className="space-y-6">
      <div className="imcs-card p-5 space-y-2">
        <div className="flex items-center gap-2 text-imcs-green font-semibold">
          <BookOpen className="w-5 h-5" />
          <h3>Operating Systems Concepts & Academic Documentation</h3>
        </div>
        <p className="text-sm text-imcs-muted dark:text-slate-400">
          Structured reference mapping OS theory to actual Python/FastAPI implementation inside
          IMCS, including limitations and direct links to live demonstrations. Full university
          report chapters are also generated in <code>docs/ACADEMIC_REPORT.md</code>.
        </p>
      </div>

      {/* Module Selector */}
      <div className="flex flex-wrap gap-2">
        {MODULES.map((m) => (
          <button
            key={m.id}
            type="button"
            onClick={() => setSelectedId(m.id)}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold transition-colors ${
              selectedId === m.id
                ? "bg-imcs-green text-white"
                : "bg-white dark:bg-slate-900 border border-imcs-border dark:border-slate-800 text-imcs-dark dark:text-slate-300"
            }`}
          >
            {m.title.split(":")[0]}
          </button>
        ))}
      </div>

      {/* Selected Module 8-Part Breakdown */}
      <div className="imcs-card p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-imcs-border dark:border-slate-800 pb-4">
          <h4 className="text-base font-bold text-imcs-dark dark:text-white">{mod.title}</h4>
          <button
            type="button"
            onClick={() => onNavigate(mod.page)}
            className="imcs-btn-primary text-xs"
          >
            Launch Live Lab
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
          {[
            ["1. Concept Definition", mod.definition],
            ["2. Why It Matters", mod.importance],
            ["3. Implementation in IMCS", mod.implementation],
            ["4. Python & OS APIs Used", mod.apis],
            ["5. Real-World Application", mod.realWorld],
            ["6. Practical Demonstration", mod.demo],
            ["7. Expected Output", mod.expected],
            ["8. Academic Limitations & Honesty", mod.limitations],
          ].map(([heading, body]) => (
            <div
              key={heading}
              className="p-4 rounded-xl bg-imcs-bg/60 dark:bg-slate-800/40 border border-imcs-border/60 dark:border-slate-800 space-y-1.5"
            >
              <h5 className="text-xs font-bold uppercase tracking-wider text-imcs-green">
                {heading}
              </h5>
              <p className="text-xs leading-relaxed text-imcs-dark dark:text-slate-200">{body}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Theory vs Implementation Comparison */}
      <div className="imcs-card p-5 overflow-x-auto">
        <h4 className="text-sm font-semibold text-imcs-dark dark:text-white mb-3">
          Theoretical OS Concepts vs. IMCS Implementation
        </h4>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-imcs-border dark:border-slate-800 text-imcs-muted">
              <th className="py-2 pr-4">OS Mechanism</th>
              <th className="py-2 pr-4">Textbook / Kernel Model</th>
              <th className="py-2">IMCS Implementation</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-imcs-border/60 dark:divide-slate-800">
            {COMPARISON.map(([mech, theory, impl]) => (
              <tr key={mech}>
                <td className="py-3 pr-4 font-semibold">{mech}</td>
                <td className="py-3 pr-4 text-imcs-muted dark:text-slate-300">{theory}</td>
                <td className="py-3 text-imcs-dark dark:text-slate-200">{impl}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
