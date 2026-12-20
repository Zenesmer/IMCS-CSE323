import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Lock, RotateCcw, Shield } from "lucide-react";
import { apiRequest } from "../services/api";

export default function SynchronizationPage() {
  const [status, setStatus] = useState(null);
  const [threads, setThreads] = useState(6);
  const [ops, setOps] = useState(120);
  const [semThreads, setSemThreads] = useState(8);
  const [semLimit, setSemLimit] = useState(3);
  const [busy, setBusy] = useState(false);

  const loadStatus = useCallback(async () => {
    try {
      const data = await apiRequest("/api/labs/synchronization/status");
      setStatus(data);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const runCounter = async (mode) => {
    setBusy(true);
    try {
      await apiRequest("/api/labs/synchronization/counter", {
        method: "POST",
        body: JSON.stringify({ threads, operations_per_thread: ops, mode }),
      });
      await loadStatus();
    } finally {
      setBusy(false);
    }
  };

  const runSemaphore = async () => {
    setBusy(true);
    try {
      await apiRequest("/api/labs/synchronization/semaphore", {
        method: "POST",
        body: JSON.stringify({ threads: semThreads, max_concurrent: semLimit, hold_ms: 150 }),
      });
      await loadStatus();
    } finally {
      setBusy(false);
    }
  };

  const runCondition = async () => {
    setBusy(true);
    try {
      await apiRequest("/api/labs/synchronization/condition", {
        method: "POST",
        body: JSON.stringify({ waiters: 3 }),
      });
      await loadStatus();
    } finally {
      setBusy(false);
    }
  };

  const resetAll = async () => {
    setBusy(true);
    try {
      const data = await apiRequest("/api/labs/synchronization/reset", { method: "POST" });
      setStatus(data);
    } finally {
      setBusy(false);
    }
  };

  const runs = status?.counter_runs || [];
  const sem = status?.semaphore_run;
  const cond = status?.condition_run;

  return (
    <div className="space-y-6">
      <div className="imcs-card p-5 space-y-2">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-imcs-green font-semibold">
            <Lock className="w-5 h-5" />
            <h3>Module 3: Mutual Exclusion & Synchronization Laboratory</h3>
          </div>
          <button type="button" onClick={resetAll} disabled={busy} className="imcs-btn-secondary">
            <RotateCcw className="w-4 h-4" />
            Reset Results
          </button>
        </div>
        <p className="text-sm text-imcs-muted dark:text-slate-400">
          Reproduces lost-update race conditions in an unsynchronized read-modify-write critical
          section, then verifies mutual exclusion with <code>threading.Lock</code> /{" "}
          <code>threading.RLock</code>, bounded concurrency with <code>threading.Semaphore</code>,
          and thread signaling with <code>threading.Condition</code>.
        </p>
      </div>

      {/* Demo A & B: Race Condition vs Mutex */}
      <div className="imcs-card p-5 space-y-4">
        <div>
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Demonstrations A & B: Race Condition vs. Mutual Exclusion
          </h4>
          <p className="text-xs text-imcs-muted mt-0.5">
            Multiple threads simultaneously increment a shared counter guarded by a{" "}
            <code>threading.Barrier</code>.
          </p>
        </div>

        <div className="flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-medium text-imcs-muted mb-1">Threads</label>
            <input
              type="number"
              min={2}
              max={16}
              value={threads}
              onChange={(e) => setThreads(Number(e.target.value) || 2)}
              className="imcs-input w-24"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-imcs-muted mb-1">
              Ops / Thread
            </label>
            <input
              type="number"
              min={10}
              max={1000}
              value={ops}
              onChange={(e) => setOps(Number(e.target.value) || 10)}
              className="imcs-input w-28"
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => runCounter("unsynchronized")}
              className="imcs-btn-secondary border-amber-400 text-amber-700 dark:text-amber-300"
            >
              <AlertTriangle className="w-4 h-4" />
              Run Race Condition (No Lock)
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => runCounter("lock")}
              className="imcs-btn-primary"
            >
              <Lock className="w-4 h-4" />
              Run with Mutex (threading.Lock)
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => runCounter("rlock")}
              className="imcs-btn-secondary"
            >
              <Shield className="w-4 h-4" />
              Run with Reentrant RLock
            </button>
          </div>
        </div>

        {runs.length > 0 && (
          <div className="overflow-x-auto pt-2">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-imcs-border dark:border-slate-800 text-imcs-muted">
                  <th className="py-2 pr-3">Mode</th>
                  <th className="py-2 pr-3">Sync Enabled</th>
                  <th className="py-2 pr-3">Threads × Ops</th>
                  <th className="py-2 pr-3">Expected</th>
                  <th className="py-2 pr-3">Actual</th>
                  <th className="py-2 pr-3">Duration</th>
                  <th className="py-2">Data Consistency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-imcs-border/60 dark:divide-slate-800">
                {runs
                  .slice()
                  .reverse()
                  .map((r, idx) => (
                    <tr key={idx}>
                      <td className="py-2.5 pr-3 font-semibold uppercase">{r.mode}</td>
                      <td className="py-2.5 pr-3">
                        {r.synchronization_enabled ? "Yes" : "No"}
                      </td>
                      <td className="py-2.5 pr-3 font-mono">
                        {r.threads} × {r.operations_per_thread}
                      </td>
                      <td className="py-2.5 pr-3 font-mono font-semibold">
                        {r.expected_result}
                      </td>
                      <td className="py-2.5 pr-3 font-mono font-bold">
                        {r.actual_result}{" "}
                        {r.lost_updates > 0 && (
                          <span className="text-rose-500">(-{r.lost_updates} lost)</span>
                        )}
                      </td>
                      <td className="py-2.5 pr-3 font-mono">{r.duration_ms} ms</td>
                      <td className="py-2.5">
                        {r.consistent ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300 font-semibold">
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            Consistent
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300 font-semibold">
                            <AlertTriangle className="w-3.5 h-3.5" />
                            Corrupted (Race)
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Demo C & D: Semaphore & Condition */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="imcs-card p-5 space-y-4">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Demonstration C: Bounded Resource Access (threading.Semaphore)
          </h4>
          <p className="text-xs text-imcs-muted">
            Restrict simultaneous access to a simulated database pool to at most K concurrent
            threads.
          </p>
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <label className="block text-xs text-imcs-muted mb-1">Client Threads</label>
              <input
                type="number"
                min={2}
                max={20}
                value={semThreads}
                onChange={(e) => setSemThreads(Number(e.target.value) || 2)}
                className="imcs-input w-24"
              />
            </div>
            <div>
              <label className="block text-xs text-imcs-muted mb-1">Semaphore Limit (K)</label>
              <input
                type="number"
                min={1}
                max={10}
                value={semLimit}
                onChange={(e) => setSemLimit(Number(e.target.value) || 1)}
                className="imcs-input w-24"
              />
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={runSemaphore}
              className="imcs-btn-primary"
            >
              Run Semaphore Test
            </button>
          </div>

          {sem && (
            <div className="space-y-3 pt-2">
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="p-2.5 rounded-xl bg-imcs-bg dark:bg-slate-800">
                  <span className="text-imcs-muted">Limit (K)</span>
                  <p className="font-mono font-bold text-sm">{sem.semaphore_limit}</p>
                </div>
                <div className="p-2.5 rounded-xl bg-imcs-bg dark:bg-slate-800">
                  <span className="text-imcs-muted">Peak Concurrent</span>
                  <p className="font-mono font-bold text-sm">{sem.peak_concurrent_holders}</p>
                </div>
                <div className="p-2.5 rounded-xl bg-imcs-bg dark:bg-slate-800">
                  <span className="text-imcs-muted">Enforced?</span>
                  <p className="font-bold text-sm text-emerald-600">
                    {sem.limit_respected ? "Yes" : "No"}
                  </p>
                </div>
              </div>
              <div className="max-h-40 overflow-y-auto space-y-1 text-xs">
                {sem.access_log.map((row) => (
                  <div
                    key={row.thread}
                    className="flex justify-between px-3 py-1.5 rounded-lg bg-imcs-bg/60 dark:bg-slate-800/40 font-mono"
                  >
                    <span>{row.thread}</span>
                    <span>
                      active={row.concurrent_inside}/{sem.semaphore_limit} • wait={row.wait_ms}ms
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="imcs-card p-5 space-y-4">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Demonstration D: Condition Variable (threading.Condition)
          </h4>
          <p className="text-xs text-imcs-muted">
            Three worker threads sleep on <code>cond.wait()</code> until the coordinator updates
            a predicate and broadcasts <code>cond.notify_all()</code>.
          </p>
          <button
            type="button"
            disabled={busy}
            onClick={runCondition}
            className="imcs-btn-primary"
          >
            Run Condition Signal Test
          </button>

          {cond && (
            <div className="space-y-2 pt-2">
              <div className="text-xs font-semibold text-emerald-600">
                All {cond.waiters} waiters woken cleanly: {cond.all_woken ? "Yes" : "No"}
              </div>
              <div className="space-y-1.5 max-h-48 overflow-y-auto">
                {cond.events.map((ev, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-between px-3 py-2 rounded-lg bg-imcs-bg/60 dark:bg-slate-800/40 text-xs"
                  >
                    <span>
                      <strong className="font-mono">{ev.thread}</strong>: {ev.action}
                    </span>
                    <span className="font-mono text-imcs-muted">+{ev.offset_ms} ms</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
