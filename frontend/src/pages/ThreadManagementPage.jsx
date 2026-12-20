import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Cpu,
  Pause,
  Play,
  PlusCircle,
  RotateCcw,
  Square,
  Zap,
} from "lucide-react";
import { apiRequest } from "../services/api";

const LIFECYCLE_STATES = [
  { id: "Created", desc: "Thread object allocated" },
  { id: "Runnable", desc: "Ready for OS scheduler" },
  { id: "Running", desc: "Executing task steps" },
  { id: "Waiting", desc: "Blocked / paused on Event" },
  { id: "Blocked", desc: "Simulated I/O wait" },
  { id: "Completed", desc: "Finished cleanly" },
];

const STATE_BADGE = {
  Created: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
  Runnable: "bg-sky-100 text-sky-700 dark:bg-sky-900/40 dark:text-sky-300",
  Running: "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300",
  Waiting: "bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300",
  Blocked: "bg-orange-100 text-orange-700 dark:bg-orange-900/40 dark:text-orange-300",
  Completed: "bg-imcs-green-soft text-imcs-green dark:bg-emerald-950 dark:text-emerald-300",
  Terminated: "bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300",
};

export default function ThreadManagementPage() {
  const [status, setStatus] = useState(null);
  const [count, setCount] = useState(4);
  const [durationSec, setDurationSec] = useState(4);
  const [busy, setBusy] = useState(false);

  const fetchStatus = useCallback(async () => {
    try {
      const data = await apiRequest("/api/labs/threads/status");
      setStatus(data);
    } catch {
      // ignore transient polling error
    }
  }, []);

  useEffect(() => {
    fetchStatus();
    const timer = setInterval(fetchStatus, 700);
    return () => clearInterval(timer);
  }, [fetchStatus]);

  const callAction = async (path, body = null) => {
    setBusy(true);
    try {
      const res = await apiRequest(path, {
        method: "POST",
        body: body ? JSON.stringify(body) : undefined,
      });
      setStatus(res.status || res);
    } finally {
      setBusy(false);
    }
  };

  const stateCounts = status?.state_counts || {};
  const tasks = status?.tasks || [];
  const timeline = status?.timeline || [];

  return (
    <div className="space-y-6">
      {/* Explanation Card */}
      <div className="imcs-card p-5 space-y-2">
        <div className="flex items-center gap-2 text-imcs-green font-semibold">
          <Cpu className="w-5 h-5" />
          <h3>Module 1: Multithreading & Thread Lifecycle Management</h3>
        </div>
        <p className="text-sm text-imcs-muted dark:text-slate-400">
          Demonstrates concurrent OS-backed Python threads (<code>threading.Thread</code>) with
          cooperative pause/resume and safe cancellation (<code>threading.Event</code>).{" "}
          {status?.note}
        </p>
      </div>

      {/* Interactive Lifecycle Diagram */}
      <div className="imcs-card p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Live Thread Lifecycle State Machine
          </h4>
          <span className="text-xs text-imcs-muted">
            Created → Runnable → Running → Waiting/Blocked → Runnable → Completed
          </span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {LIFECYCLE_STATES.map((st) => {
            const activeCount = stateCounts[st.id] || 0;
            return (
              <div
                key={st.id}
                className={`p-3 rounded-xl border transition-all ${
                  activeCount > 0
                    ? "border-imcs-green bg-imcs-green-soft/60 dark:bg-emerald-950/30 shadow-sm"
                    : "border-imcs-border dark:border-slate-800 bg-imcs-bg/40 dark:bg-slate-800/30"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-imcs-dark dark:text-white">
                    {st.id}
                  </span>
                  <span className="px-2 py-0.5 rounded-full text-xs font-mono font-semibold bg-white dark:bg-slate-800 border border-imcs-border dark:border-slate-700">
                    {activeCount}
                  </span>
                </div>
                <p className="text-[11px] text-imcs-muted dark:text-slate-400 mt-1">{st.desc}</p>
              </div>
            );
          })}
        </div>
      </div>

      {/* Controls */}
      <div className="imcs-card p-5 space-y-4">
        <div className="flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-medium text-imcs-muted mb-1">
              Thread Count (1–12)
            </label>
            <input
              type="number"
              min={1}
              max={12}
              className="imcs-input w-28"
              value={count}
              onChange={(e) => setCount(Number(e.target.value) || 1)}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-imcs-muted mb-1">
              Task Duration (sec)
            </label>
            <input
              type="number"
              min={0.5}
              max={30}
              step={0.5}
              className="imcs-input w-28"
              value={durationSec}
              onChange={(e) => setDurationSec(Number(e.target.value) || 1)}
            />
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                callAction("/api/labs/threads/create", {
                  count,
                  duration_sec: durationSec,
                  label: "Managed Lab Task",
                })
              }
              className="imcs-btn-secondary"
            >
              <PlusCircle className="w-4 h-4" />
              Create Test Threads
            </button>

            <button
              type="button"
              disabled={busy}
              onClick={() => callAction("/api/labs/threads/start")}
              className="imcs-btn-primary"
            >
              <Play className="w-4 h-4" />
              Start Concurrent Tasks
            </button>

            <button
              type="button"
              disabled={busy}
              onClick={() =>
                callAction(
                  status?.paused ? "/api/labs/threads/resume" : "/api/labs/threads/pause"
                )
              }
              className="imcs-btn-secondary"
            >
              <Pause className="w-4 h-4" />
              {status?.paused ? "Signal Resume" : "Pause / Signal Wait"}
            </button>

            <button
              type="button"
              disabled={busy}
              onClick={() => callAction("/api/labs/threads/stop")}
              className="imcs-btn-secondary text-rose-600 dark:text-rose-400"
            >
              <Square className="w-4 h-4" />
              Stop Safely
            </button>

            <button
              type="button"
              disabled={busy}
              onClick={() =>
                callAction("/api/labs/threads/concurrency-test", {
                  count,
                  duration_sec: durationSec,
                })
              }
              className="imcs-btn-primary"
            >
              <Zap className="w-4 h-4" />
              Run Concurrency Test
            </button>

            <button
              type="button"
              disabled={busy}
              onClick={() => callAction("/api/labs/threads/reset")}
              className="imcs-btn-secondary"
            >
              <RotateCcw className="w-4 h-4" />
              Reset
            </button>
          </div>
        </div>
      </div>

      {/* Active Threads Table + Timeline */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="imcs-card p-5 xl:col-span-2 overflow-x-auto">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white mb-3">
            Managed Worker Threads ({tasks.length})
          </h4>
          {tasks.length === 0 ? (
            <p className="text-sm text-imcs-muted py-8 text-center">
              Click "Create Test Threads" or "Run Concurrency Test" to spawn observed threads.
            </p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-imcs-border dark:border-slate-800 text-imcs-muted">
                  <th className="py-2 pr-3">Thread Name</th>
                  <th className="py-2 pr-3">OS / Py ID</th>
                  <th className="py-2 pr-3">State</th>
                  <th className="py-2 pr-3">Activity</th>
                  <th className="py-2 pr-3">Duration</th>
                  <th className="py-2">Progress</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-imcs-border/60 dark:divide-slate-800">
                {tasks.map((t) => (
                  <tr key={t.task_id}>
                    <td className="py-2.5 pr-3 font-medium">
                      <div>{t.thread_name}</div>
                      <div className="text-[10px] text-imcs-muted">{t.associated_task}</div>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-[11px]">
                      {t.native_id ?? t.thread_ident ?? "—"}
                    </td>
                    <td className="py-2.5 pr-3">
                      <span
                        className={`px-2 py-0.5 rounded-md font-semibold ${
                          STATE_BADGE[t.state] || STATE_BADGE.Created
                        }`}
                      >
                        {t.state}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 text-imcs-muted dark:text-slate-300">
                      {t.current_activity}
                    </td>
                    <td className="py-2.5 pr-3 font-mono">{t.execution_duration_ms} ms</td>
                    <td className="py-2.5 w-28">
                      <div className="w-full h-2 rounded-full bg-imcs-bg dark:bg-slate-800 overflow-hidden">
                        <div
                          className="h-full bg-imcs-green transition-all"
                          style={{ width: `${t.progress_pct}%` }}
                        />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="imcs-card p-5">
          <div className="flex items-center gap-2 mb-3">
            <Activity className="w-4 h-4 text-imcs-green" />
            <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
              Thread Event Timeline
            </h4>
          </div>
          <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
            {timeline.length === 0 ? (
              <p className="text-xs text-imcs-muted py-6 text-center">No transitions yet.</p>
            ) : (
              timeline
                .slice()
                .reverse()
                .map((ev) => (
                  <div
                    key={ev.id}
                    className="p-2.5 rounded-xl bg-imcs-bg/60 dark:bg-slate-800/50 text-xs space-y-0.5"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-imcs-dark dark:text-slate-200">
                        {ev.thread_name}
                      </span>
                      <span className="font-mono text-[10px] text-imcs-muted">
                        {new Date(ev.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                    <p className="text-imcs-muted dark:text-slate-400">
                      <span className="font-semibold text-imcs-green">{ev.state}</span> —{" "}
                      {ev.detail}
                    </p>
                  </div>
                ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
