import React, { useCallback, useEffect, useState } from "react";
import { Activity, Cpu, HardDrive, Network, RefreshCw, Server } from "lucide-react";
import {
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

export default function MonitoringPage() {
  const [metrics, setMetrics] = useState(null);

  const loadMetrics = useCallback(async () => {
    try {
      const data = await apiRequest("/api/monitoring/metrics");
      setMetrics(data);
    } catch {
      // ignore polling hiccup
    }
  }, []);

  useEffect(() => {
    loadMetrics();
    const timer = setInterval(loadMetrics, 1500);
    return () => clearInterval(timer);
  }, [loadMetrics]);

  const sys = metrics?.system || {};
  const proc = metrics?.process || {};
  const app = metrics?.application || {};
  const threads = metrics?.threads || [];
  const history = metrics?.history || [];

  return (
    <div className="space-y-6">
      <div className="imcs-card p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-imcs-green font-semibold">
            <Activity className="w-5 h-5" />
            <h3>Module 5: Process & System Resource Monitoring (psutil)</h3>
          </div>
          <p className="text-xs text-imcs-muted dark:text-slate-400 mt-1">
            Live OS measurements explicitly separating host-wide utilization from IMCS backend
            process (PID {proc.pid ?? "—"}) and application concurrency metrics.
          </p>
        </div>
        <button type="button" onClick={loadMetrics} className="imcs-btn-secondary">
          <RefreshCw className="w-4 h-4" />
          Sample Now
        </button>
      </div>

      {/* Three Distinct Metric Groups */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Whole-System */}
        <div className="imcs-card p-5 space-y-3">
          <div className="flex items-center gap-2 font-semibold text-sm text-imcs-dark dark:text-white">
            <HardDrive className="w-4 h-4 text-imcs-green" />
            <span>Whole-System Metrics (Host OS)</span>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">System CPU</span>
              <p className="text-lg font-bold font-mono mt-0.5">
                {sys.cpu_utilization_pct ?? "—"}%
              </p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">System RAM Used</span>
              <p className="text-lg font-bold font-mono mt-0.5">
                {sys.memory_utilization_pct ?? "—"}%
              </p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">Available RAM</span>
              <p className="font-mono font-semibold mt-0.5">
                {sys.memory_available_mb ?? "—"} MB
              </p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">CPU Cores (L/P)</span>
              <p className="font-mono font-semibold mt-0.5">
                {sys.cpu_cores_logical ?? "—"} / {sys.cpu_cores_physical ?? "—"}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60 col-span-2 flex items-center justify-between">
              <span className="text-imcs-muted flex items-center gap-1.5">
                <Network className="w-3.5 h-3.5" /> Host Net I/O
              </span>
              <span className="font-mono font-semibold">
                ↑ {sys.net_sent_mb ?? 0} MB / ↓ {sys.net_recv_mb ?? 0} MB
              </span>
            </div>
          </div>
        </div>

        {/* Backend Process */}
        <div className="imcs-card p-5 space-y-3">
          <div className="flex items-center gap-2 font-semibold text-sm text-imcs-dark dark:text-white">
            <Server className="w-4 h-4 text-imcs-green" />
            <span>Backend Process Metrics (IMCS PID)</span>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">Process ID (PID)</span>
              <p className="text-lg font-bold font-mono mt-0.5">{proc.pid ?? "—"}</p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">Process CPU</span>
              <p className="text-lg font-bold font-mono mt-0.5">{proc.cpu_pct ?? "—"}%</p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">Process RSS RAM</span>
              <p className="font-mono font-semibold mt-0.5">{proc.memory_rss_mb ?? "—"} MB</p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">OS Threads (PID)</span>
              <p className="font-mono font-semibold mt-0.5">{proc.os_thread_count ?? "—"}</p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60 col-span-2 flex items-center justify-between">
              <span className="text-imcs-muted">Server Uptime</span>
              <span className="font-mono font-semibold">
                {metrics?.uptime_seconds ?? 0} seconds
              </span>
            </div>
          </div>
        </div>

        {/* IMCS Application */}
        <div className="imcs-card p-5 space-y-3">
          <div className="flex items-center gap-2 font-semibold text-sm text-imcs-dark dark:text-white">
            <Cpu className="w-4 h-4 text-imcs-green" />
            <span>IMCS Application Metrics</span>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">Connected Users</span>
              <p className="text-lg font-bold font-mono mt-0.5">
                {app.connected_users ?? 0}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">Python Threads</span>
              <p className="text-lg font-bold font-mono mt-0.5">
                {app.python_thread_count ?? 0}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">Queue Depth</span>
              <p className="font-mono font-semibold mt-0.5">
                {app.pipeline_queue_size ?? 0} / {app.pipeline_queue_capacity ?? 50}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
              <span className="text-imcs-muted">Msgs Processed</span>
              <p className="font-mono font-semibold mt-0.5">
                {app.total_messages_processed ?? 0}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60 col-span-2 flex items-center justify-between">
              <span className="text-imcs-muted">Active WebSockets</span>
              <span className="font-mono font-semibold">{app.active_ws_sessions ?? 0}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Live Resource Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="imcs-card p-5 space-y-3">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            CPU Utilization Over Time (System vs. IMCS Process)
          </h4>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="time" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 10 }} domain={[0, 100]} />
                <Tooltip />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="system_cpu_pct"
                  name="System CPU %"
                  stroke="#648568"
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="process_cpu_pct"
                  name="IMCS Process CPU %"
                  stroke="#0ea5e9"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="imcs-card p-5 space-y-3">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Memory Usage Over Time (IMCS RSS MB & System RAM %)
          </h4>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="time" tick={{ fontSize: 10 }} />
                <YAxis yAxisId="left" tick={{ fontSize: 10 }} />
                <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Legend />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="process_rss_mb"
                  name="IMCS RSS (MB)"
                  stroke="#648568"
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="system_memory_pct"
                  name="System RAM %"
                  stroke="#f59e0b"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Live Thread Enumeration Table */}
      <div className="imcs-card p-5 overflow-x-auto">
        <h4 className="text-sm font-semibold text-imcs-dark dark:text-white mb-3">
          Active Application Threads ({threads.length})
        </h4>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-imcs-border dark:border-slate-800 text-imcs-muted">
              <th className="py-2 pr-3">Thread Name</th>
              <th className="py-2 pr-3">Python Ident</th>
              <th className="py-2 pr-3">OS Native ID</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2 pr-3">Task Assignment</th>
              <th className="py-2">Daemon</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-imcs-border/60 dark:divide-slate-800">
            {threads.map((t) => (
              <tr key={`${t.name}-${t.ident}`}>
                <td className="py-2 pr-3 font-mono font-semibold">{t.name}</td>
                <td className="py-2 pr-3 font-mono">{t.ident}</td>
                <td className="py-2 pr-3 font-mono">{t.native_id ?? "—"}</td>
                <td className="py-2 pr-3">
                  <span className="px-2 py-0.5 rounded-md bg-imcs-green-soft text-imcs-green font-semibold">
                    {t.status}
                  </span>
                </td>
                <td className="py-2 pr-3 text-imcs-muted dark:text-slate-300">{t.assignment}</td>
                <td className="py-2">{t.daemon ? "Yes" : "No"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
