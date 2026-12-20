import React, { useCallback, useEffect, useState } from "react";
import { BarChart3, Download, Play, Trash2 } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../services/api";

export default function AnalyticsPage() {
  const [runs, setRuns] = useState([]);
  const [selectedRun, setSelectedRun] = useState(null);
  const [clientCount, setClientCount] = useState(10);
  const [msgsPerClient, setMsgsPerClient] = useState(5);
  const [runName, setRunName] = useState("");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const loadRuns = useCallback(async () => {
    try {
      const data = await apiRequest("/api/analytics/runs");
      const list = data.runs || [];
      setRuns(list);
      if (!selectedRun && list.length > 0) {
        setSelectedRun(list[0]);
      }
    } catch (err) {
      setError(err.message);
    }
  }, [selectedRun]);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);

  const executeLoadTest = async (overrideClients = null) => {
    const clients = overrideClients ?? clientCount;
    if (overrideClients) setClientCount(overrideClients);
    setRunning(true);
    setError("");
    try {
      const data = await apiRequest("/api/analytics/load-test", {
        method: "POST",
        body: JSON.stringify({
          client_count: clients,
          messages_per_client: msgsPerClient,
          run_name: runName.trim() || `${clients} Clients × ${msgsPerClient} Msgs`,
          transport: "websocket",
        }),
      });
      setSelectedRun(data.run);
      await loadRuns();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  };

  const deleteRun = async (id) => {
    await apiRequest(`/api/analytics/runs/${id}`, { method: "DELETE" });
    if (selectedRun?.id === id) setSelectedRun(null);
    await loadRuns();
  };

  const comparisonData = runs
    .slice()
    .reverse()
    .map((r) => ({
      name: `${r.client_count}c (${r.id})`,
      clients: r.client_count,
      avg_latency_ms: r.avg_latency_ms,
      throughput_mps: r.throughput_mps,
    }));

  const tsData = selectedRun?.timeseries || [];

  return (
    <div className="space-y-6">
      <div className="imcs-card p-5 space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-imcs-green font-semibold">
            <BarChart3 className="w-5 h-5" />
            <h3>Module 6: Performance Analytics & Concurrent Load Testing</h3>
          </div>
          <a
            href="/api/analytics/runs/export/csv"
            className="imcs-btn-secondary"
            download="imcs_performance_runs.csv"
          >
            <Download className="w-4 h-4" />
            Export CSV
          </a>
        </div>
        <p className="text-sm text-imcs-muted dark:text-slate-400">
          Spawns real concurrent authenticated WebSocket clients communicating through the live
          bounded queue, worker thread pool, and SQLite persistence. Server processing time
          (dequeue → DB commit) is measured separately from end-to-end WebSocket delivery latency.
        </p>
      </div>

      {/* Load Test Launcher */}
      <div className="imcs-card p-5 space-y-4">
        <div className="flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-medium text-imcs-muted mb-1">
              Simulated Clients (1–100)
            </label>
            <input
              type="number"
              min={1}
              max={100}
              value={clientCount}
              onChange={(e) => setClientCount(Number(e.target.value) || 1)}
              className="imcs-input w-32"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-imcs-muted mb-1">
              Messages / Client (1–20)
            </label>
            <input
              type="number"
              min={1}
              max={20}
              value={msgsPerClient}
              onChange={(e) => setMsgsPerClient(Number(e.target.value) || 1)}
              className="imcs-input w-32"
            />
          </div>
          <div className="flex-1 min-w-[180px]">
            <label className="block text-xs font-medium text-imcs-muted mb-1">
              Run Label (optional)
            </label>
            <input
              className="imcs-input"
              placeholder="e.g. Faculty Demo 25 Clients"
              value={runName}
              onChange={(e) => setRunName(e.target.value)}
            />
          </div>
          <button
            type="button"
            disabled={running}
            onClick={() => executeLoadTest()}
            className="imcs-btn-primary"
          >
            <Play className="w-4 h-4" />
            {running ? "Running WebSocket Load Test..." : "Run Custom Load Test"}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-imcs-border dark:border-slate-800">
          <span className="text-xs text-imcs-muted mr-1">Quick Presets:</span>
          {[5, 10, 25, 50].map((n) => (
            <button
              key={n}
              type="button"
              disabled={running}
              onClick={() => executeLoadTest(n)}
              className="imcs-btn-secondary text-xs"
            >
              Simulate {n} Clients
            </button>
          ))}
        </div>

        {error && (
          <p className="text-xs text-rose-600 bg-rose-50 dark:bg-rose-950/40 p-2.5 rounded-xl">
            {error}
          </p>
        )}
      </div>

      {/* Selected Run KPI Strip */}
      {selectedRun && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          {[
            ["Throughput", `${selectedRun.throughput_mps} msg/s`],
            ["Avg Delivery Latency", `${selectedRun.avg_latency_ms} ms`],
            ["Min / Max Latency", `${selectedRun.min_latency_ms} / ${selectedRun.max_latency_ms} ms`],
            ["Avg Queue Wait", `${selectedRun.avg_queue_wait_ms} ms`],
            ["Success / Failed", `${selectedRun.total_success} / ${selectedRun.total_failed}`],
          ].map(([label, val]) => (
            <div key={label} className="imcs-card p-3.5">
              <p className="text-[11px] text-imcs-muted">{label}</p>
              <p className="text-base font-bold font-mono mt-1 text-imcs-dark dark:text-white">
                {val}
              </p>
            </div>
          ))}
        </div>
      )}

      {/* Comparison Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="imcs-card p-5 space-y-3">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Client Count vs. Average Latency (ms)
          </h4>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparisonData}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="avg_latency_ms" name="Avg Latency (ms)" fill="#648568" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="imcs-card p-5 space-y-3">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Client Count vs. Throughput (messages/sec)
          </h4>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparisonData}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="throughput_mps" name="Throughput (msg/s)" fill="#0ea5e9" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Time-Series of Selected Run */}
      {tsData.length > 0 && (
        <div className="imcs-card p-5 space-y-3">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Run Telemetry Over Time — {selectedRun.run_name} (CPU %, Memory MB, Queue Size)
          </h4>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={tsData}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="t_sec" tick={{ fontSize: 10 }} unit="s" />
                <YAxis tick={{ fontSize: 10 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="cpu_pct" name="System CPU %" stroke="#648568" strokeWidth={2} />
                <Line type="monotone" dataKey="memory_mb" name="Process RSS (MB)" stroke="#f59e0b" strokeWidth={2} />
                <Line type="monotone" dataKey="queue_size" name="Queue Depth" stroke="#e11d48" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Saved SQLite Runs Table */}
      <div className="imcs-card p-5 overflow-x-auto">
        <h4 className="text-sm font-semibold text-imcs-dark dark:text-white mb-3">
          Saved Load Test Runs in SQLite ({runs.length})
        </h4>
        {runs.length === 0 ? (
          <p className="text-sm text-imcs-muted py-6 text-center">
            No load tests recorded yet. Click a preset above to benchmark the live server.
          </p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-imcs-border dark:border-slate-800 text-imcs-muted">
                <th className="py-2 pr-3">Run Name</th>
                <th className="py-2 pr-3">Clients × Msgs</th>
                <th className="py-2 pr-3">Success / Fail</th>
                <th className="py-2 pr-3">Throughput</th>
                <th className="py-2 pr-3">Avg Latency</th>
                <th className="py-2 pr-3">Avg Proc</th>
                <th className="py-2 pr-3">Peak CPU / RAM</th>
                <th className="py-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-imcs-border/60 dark:divide-slate-800">
              {runs.map((r) => (
                <tr
                  key={r.id}
                  onClick={() => setSelectedRun(r)}
                  className={`cursor-pointer ${
                    selectedRun?.id === r.id ? "bg-imcs-green-soft/50 dark:bg-slate-800/70" : ""
                  }`}
                >
                  <td className="py-2.5 pr-3 font-semibold">{r.run_name}</td>
                  <td className="py-2.5 pr-3 font-mono">
                    {r.client_count} × {r.messages_per_client}
                  </td>
                  <td className="py-2.5 pr-3 font-mono">
                    {r.total_success} / {r.total_failed}
                  </td>
                  <td className="py-2.5 pr-3 font-mono font-semibold">{r.throughput_mps} msg/s</td>
                  <td className="py-2.5 pr-3 font-mono">{r.avg_latency_ms} ms</td>
                  <td className="py-2.5 pr-3 font-mono">{r.avg_processing_ms} ms</td>
                  <td className="py-2.5 pr-3 font-mono">
                    {r.peak_cpu_pct}% / {r.peak_memory_mb} MB
                  </td>
                  <td className="py-2.5">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        deleteRun(r.id);
                      }}
                      className="text-rose-600 hover:text-rose-700 p-1"
                      title="Delete run"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
