import React, { useCallback, useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { apiRequest } from "../services/api";

export default function SettingsPage({ health, onRefresh }) {
  const { dark, toggleTheme } = useTheme();
  const { user } = useAuth();
  const [pipeline, setPipeline] = useState(null);
  const [capacity, setCapacity] = useState(50);
  const [workers, setWorkers] = useState(4);
  const [msg, setMsg] = useState("");

  const loadPipeline = useCallback(async () => {
    try {
      const data = await apiRequest("/api/chat/pipeline/stats");
      setPipeline(data);
      setCapacity(data.capacity);
      setWorkers(data.worker_count);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    loadPipeline();
  }, [loadPipeline]);

  const applyPipeline = async (e) => {
    e.preventDefault();
    setMsg("");
    try {
      const updated = await apiRequest("/api/chat/pipeline/reconfigure", {
        method: "POST",
        body: JSON.stringify({ capacity, worker_count: workers }),
      });
      setPipeline(updated);
      setMsg("Pipeline worker pool reconfigured cleanly.");
    } catch (err) {
      setMsg(err.message);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div className="imcs-card p-6 space-y-4">
        <h3 className="text-base font-semibold text-imcs-dark dark:text-white">
          Interface & Appearance
        </h3>
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-imcs-dark dark:text-slate-200">
              Color Theme
            </p>
            <p className="text-xs text-imcs-muted dark:text-slate-400">
              Switch between light academic dashboard and dark mode
            </p>
          </div>
          <button type="button" onClick={toggleTheme} className="imcs-btn-secondary">
            {dark ? "Switch to Light Mode" : "Switch to Dark Mode"}
          </button>
        </div>
      </div>

      <div className="imcs-card p-6 space-y-4">
        <h3 className="text-base font-semibold text-imcs-dark dark:text-white">
          Message Processing Pipeline Configuration
        </h3>
        <p className="text-xs text-imcs-muted">
          Adjust the bounded <code>queue.Queue</code> capacity and worker thread pool size
          (requires login on Chat page).
        </p>
        <form onSubmit={applyPipeline} className="flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs text-imcs-muted mb-1">Queue Capacity</label>
            <input
              type="number"
              min={1}
              max={500}
              value={capacity}
              onChange={(e) => setCapacity(Number(e.target.value) || 1)}
              className="imcs-input w-28"
            />
          </div>
          <div>
            <label className="block text-xs text-imcs-muted mb-1">Worker Threads</label>
            <input
              type="number"
              min={1}
              max={16}
              value={workers}
              onChange={(e) => setWorkers(Number(e.target.value) || 1)}
              className="imcs-input w-28"
            />
          </div>
          <button type="submit" disabled={!user} className="imcs-btn-primary">
            {user ? "Apply Configuration" : "Sign in on Chat to Edit"}
          </button>
        </form>
        {msg && <p className="text-xs text-imcs-green font-medium">{msg}</p>}
        {pipeline && (
          <div className="text-xs font-mono text-imcs-muted">
            Current: capacity={pipeline.capacity}, workers={pipeline.worker_count}, processed=
            {pipeline.total_processed}
          </div>
        )}
      </div>

      <div className="imcs-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-semibold text-imcs-dark dark:text-white">
            Backend Runtime Configuration
          </h3>
          <button type="button" onClick={onRefresh} className="imcs-btn-secondary">
            Re-check Health
          </button>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
          <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
            <span className="text-xs text-imcs-muted dark:text-slate-400">Application</span>
            <p className="font-medium mt-0.5">{health?.app_name || "IMCS"}</p>
          </div>
          <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
            <span className="text-xs text-imcs-muted dark:text-slate-400">Process ID</span>
            <p className="font-mono font-medium mt-0.5">{health?.pid ?? "—"}</p>
          </div>
          <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
            <span className="text-xs text-imcs-muted dark:text-slate-400">Active Threads</span>
            <p className="font-mono font-medium mt-0.5">{health?.active_threads ?? "—"}</p>
          </div>
          <div className="p-3 rounded-xl bg-imcs-bg dark:bg-slate-800/60">
            <span className="text-xs text-imcs-muted dark:text-slate-400">Started At (UTC)</span>
            <p className="font-mono text-xs mt-1">{health?.started_at || "—"}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
