import React, { useCallback, useEffect, useState } from "react";
import { AlertOctagon, CheckCircle2, RotateCcw, ShieldAlert, ShieldCheck } from "lucide-react";
import { apiRequest } from "../services/api";

export default function DeadlockPage() {
  const [status, setStatus] = useState(null);
  const [res1, setRes1] = useState("R1");
  const [res2, setRes2] = useState("R2");
  const [busy, setBusy] = useState(false);

  const loadStatus = useCallback(async () => {
    try {
      const data = await apiRequest("/api/labs/deadlock/status");
      setStatus(data);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    loadStatus();
    const timer = setInterval(loadStatus, 450);
    return () => clearInterval(timer);
  }, [loadStatus]);

  const startScenario = async (strategy) => {
    setBusy(true);
    try {
      const data = await apiRequest("/api/labs/deadlock/start", {
        method: "POST",
        body: JSON.stringify({ strategy, res1, res2 }),
      });
      setStatus(data);
    } finally {
      setBusy(false);
    }
  };

  const recover = async () => {
    setBusy(true);
    try {
      const data = await apiRequest("/api/labs/deadlock/recover", { method: "POST" });
      setStatus(data);
    } finally {
      setBusy(false);
    }
  };

  const deadlocked = status?.deadlock_detected;
  const threads = status?.threads || [];
  const resources = status?.resources || [];

  // Coordinates for clean SVG Resource Allocation Graph
  const threadPos = {
    "Thread-A": { x: 110, y: 75 },
    "Thread-B": { x: 110, y: 205 },
  };
  const resourcePos = {
    R1: { x: 390, y: 45 },
    R2: { x: 390, y: 110 },
    R3: { x: 390, y: 175 },
    R4: { x: 390, y: 240 },
  };

  return (
    <div className="space-y-6">
      <div className="imcs-card p-5 space-y-2">
        <div className="flex items-center gap-2 text-imcs-green font-semibold">
          <ShieldAlert className="w-5 h-5" />
          <h3>Module 4: Isolated Deadlock Detection, Prevention & Recovery</h3>
        </div>
        <p className="text-sm text-imcs-muted dark:text-slate-400">
          Runs strictly in isolated test threads using dedicated locks completely separated from
          live chat and SQLite operations. Trigger a real circular wait, inspect the Resource
          Allocation Graph (RAG), test prevention strategies, or execute cooperative recovery.
        </p>
      </div>

      {/* Controls */}
      <div className="imcs-card p-5 space-y-4">
        <div className="flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-medium text-imcs-muted mb-1">
              Resource 1
            </label>
            <select
              className="imcs-input w-44"
              value={res1}
              onChange={(e) => setRes1(e.target.value)}
            >
              <option value="R1">R1 — Lab DB Lock</option>
              <option value="R2">R2 — Lab History Lock</option>
              <option value="R3">R3 — Lab File Lock</option>
              <option value="R4">R4 — Lab Queue Lock</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-imcs-muted mb-1">
              Resource 2
            </label>
            <select
              className="imcs-input w-44"
              value={res2}
              onChange={(e) => setRes2(e.target.value)}
            >
              <option value="R2">R2 — Lab History Lock</option>
              <option value="R1">R1 — Lab DB Lock</option>
              <option value="R3">R3 — Lab File Lock</option>
              <option value="R4">R4 — Lab Queue Lock</option>
            </select>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => startScenario("deadlock")}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-sm font-medium transition-colors"
            >
              <AlertOctagon className="w-4 h-4" />
              Trigger Controlled Deadlock
            </button>

            <button
              type="button"
              disabled={busy}
              onClick={() => startScenario("ordering")}
              className="imcs-btn-primary"
            >
              <ShieldCheck className="w-4 h-4" />
              Prevention A: Resource Ordering
            </button>

            <button
              type="button"
              disabled={busy}
              onClick={() => startScenario("timeout")}
              className="imcs-btn-secondary"
            >
              Prevention B: Timed Backoff
            </button>

            <button
              type="button"
              disabled={busy}
              onClick={recover}
              className="imcs-btn-secondary border-emerald-500 text-emerald-700 dark:text-emerald-300"
            >
              <RotateCcw className="w-4 h-4" />
              Safe Recovery / Emergency Reset
            </button>
          </div>
        </div>

        {/* Outcome Banner */}
        <div
          className={`p-3.5 rounded-xl border flex items-center gap-3 text-sm font-medium ${
            deadlocked
              ? "bg-rose-50 border-rose-300 text-rose-800 dark:bg-rose-950/40 dark:border-rose-800 dark:text-rose-200"
              : "bg-imcs-green-soft/60 border-imcs-border text-imcs-dark dark:bg-slate-800/60 dark:border-slate-700 dark:text-slate-200"
          }`}
        >
          {deadlocked ? (
            <AlertOctagon className="w-5 h-5 text-rose-600 shrink-0" />
          ) : (
            <CheckCircle2 className="w-5 h-5 text-imcs-green shrink-0" />
          )}
          <span>{status?.outcome || "Ready."}</span>
        </div>
      </div>

      {/* RAG + Coffman Conditions */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="imcs-card p-5 xl:col-span-7 space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
              Resource Allocation Graph (RAG)
            </h4>
            <div className="flex items-center gap-4 text-[11px]">
              <span className="flex items-center gap-1.5">
                <span className="w-3 h-0.5 bg-emerald-600 inline-block" /> Held By (Allocation)
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-3 h-0.5 bg-rose-600 inline-block" /> Waiting For (Request)
              </span>
            </div>
          </div>

          <div className="rounded-xl border border-imcs-border dark:border-slate-800 bg-imcs-bg/40 dark:bg-slate-950/40 p-2">
            <svg viewBox="0 0 520 280" className="w-full h-64">
              <defs>
                <marker
                  id="arrow-alloc"
                  markerWidth="8"
                  markerHeight="8"
                  refX="7"
                  refY="4"
                  orient="auto"
                >
                  <path d="M0,0 L8,4 L0,8 Z" fill="#059669" />
                </marker>
                <marker
                  id="arrow-req"
                  markerWidth="8"
                  markerHeight="8"
                  refX="7"
                  refY="4"
                  orient="auto"
                >
                  <path d="M0,0 L8,4 L0,8 Z" fill="#e11d48" />
                </marker>
              </defs>

              {/* Allocation Edges: Resource -> Thread */}
              {(status?.allocation_edges || []).map((edge, i) => {
                const from = resourcePos[edge.from];
                const to = threadPos[edge.to];
                if (!from || !to) return null;
                return (
                  <line
                    key={`alloc-${i}`}
                    x1={from.x - 52}
                    y1={from.y}
                    x2={to.x + 56}
                    y2={to.y}
                    stroke="#059669"
                    strokeWidth="2.5"
                    markerEnd="url(#arrow-alloc)"
                  />
                );
              })}

              {/* Request Edges: Thread -> Resource */}
              {(status?.request_edges || []).map((edge, i) => {
                const from = threadPos[edge.from];
                const to = resourcePos[edge.to];
                if (!from || !to) return null;
                return (
                  <line
                    key={`req-${i}`}
                    x1={from.x + 56}
                    y1={from.y + 8}
                    x2={to.x - 52}
                    y2={to.y + 8}
                    stroke="#e11d48"
                    strokeWidth="2.5"
                    strokeDasharray="6 4"
                    markerEnd="url(#arrow-req)"
                  />
                );
              })}

              {/* Thread Nodes (Circles) */}
              {threads.map((t) => {
                const pos = threadPos[t.name];
                return (
                  <g key={t.name} transform={`translate(${pos.x}, ${pos.y})`}>
                    <circle
                      r="46"
                      fill={deadlocked ? "#fff1f2" : "#eaf0ea"}
                      stroke={deadlocked ? "#e11d48" : "#648568"}
                      strokeWidth="2.5"
                    />
                    <text
                      textAnchor="middle"
                      y="-4"
                      className="fill-slate-800 text-xs font-bold"
                    >
                      {t.name}
                    </text>
                    <text
                      textAnchor="middle"
                      y="14"
                      className="fill-slate-500 text-[10px]"
                    >
                      {t.state}
                    </text>
                  </g>
                );
              })}

              {/* Resource Nodes (Rectangles) */}
              {resources.map((r) => {
                const pos = resourcePos[r.id];
                return (
                  <g key={r.id} transform={`translate(${pos.x - 48}, ${pos.y - 22})`}>
                    <rect
                      width="115"
                      height="44"
                      rx="10"
                      fill={r.held_by ? "#ecfdf5" : "#ffffff"}
                      stroke={r.held_by ? "#059669" : "#94a3b8"}
                      strokeWidth="2"
                    />
                    <text
                      x="57"
                      y="19"
                      textAnchor="middle"
                      className="fill-slate-800 text-xs font-bold"
                    >
                      {r.id} ({r.name.replace("Lab ", "")})
                    </text>
                    <text
                      x="57"
                      y="34"
                      textAnchor="middle"
                      className="fill-slate-500 text-[10px]"
                    >
                      {r.held_by ? `Held by ${r.held_by}` : "Free"}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
        </div>

        {/* Coffman Conditions */}
        <div className="imcs-card p-5 xl:col-span-5 space-y-3">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Coffman Deadlock Conditions
          </h4>
          <div className="space-y-2.5">
            {(status?.coffman_conditions || []).map((c) => (
              <div
                key={c.condition}
                className={`p-3 rounded-xl border text-xs ${
                  c.active
                    ? "border-amber-300 bg-amber-50/70 dark:bg-amber-950/30 dark:border-amber-800"
                    : "border-emerald-300 bg-emerald-50/60 dark:bg-emerald-950/30 dark:border-emerald-800"
                }`}
              >
                <div className="flex items-center justify-between font-semibold">
                  <span>{c.condition}</span>
                  <span className={c.active ? "text-amber-700 dark:text-amber-300" : "text-emerald-700 dark:text-emerald-300"}>
                    {c.active ? "Present" : "Broken / Mitigated"}
                  </span>
                </div>
                <p className="text-imcs-muted dark:text-slate-400 mt-1">{c.detail}</p>
              </div>
            ))}
          </div>

          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white pt-2">
            Experiment Event Log
          </h4>
          <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
            {(status?.timeline || [])
              .slice()
              .reverse()
              .map((ev) => (
                <div
                  key={ev.id}
                  className="px-2.5 py-1.5 rounded-lg bg-imcs-bg/60 dark:bg-slate-800/40 text-xs"
                >
                  <strong>{ev.actor}:</strong>{" "}
                  <span className="text-imcs-muted dark:text-slate-300">{ev.message}</span>
                </div>
              ))}
          </div>
        </div>
      </div>
    </div>
  );
}
