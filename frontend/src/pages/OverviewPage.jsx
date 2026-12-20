import React from "react";
import {
  Activity,
  Cpu,
  HardDrive,
  Layers,
  MessageSquare,
  Server,
  ShieldCheck,
  Users,
} from "lucide-react";

export default function OverviewPage({ health, events, onRefresh, onNavigate }) {
  const cards = [
    {
      label: "Server Status",
      value: health?.status === "ok" ? "Online" : "Connecting...",
      sub: health?.pid ? `PID ${health.pid} • Up ${health.uptime_seconds ?? 0}s` : "Checking...",
      icon: Server,
    },
    {
      label: "Connected Users",
      value: health?.connected_users ?? 0,
      sub: "Authenticated WebSocket peers",
      icon: Users,
    },
    {
      label: "Active Threads",
      value: health?.active_threads ?? "—",
      sub: "Python / OS-backed threads",
      icon: Cpu,
    },
    {
      label: "Queue Utilization",
      value: `${health?.queue_utilization_pct ?? 0}%`,
      sub: `Pending messages: ${health?.pending_messages ?? 0}`,
      icon: Layers,
    },
    {
      label: "System CPU",
      value: health?.system_cpu_pct != null ? `${health.system_cpu_pct}%` : "—",
      sub: "Host CPU utilization (psutil)",
      icon: Activity,
    },
    {
      label: "System Memory",
      value: health?.system_memory_pct != null ? `${health.system_memory_pct}%` : "—",
      sub: "Host RAM utilization (psutil)",
      icon: HardDrive,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="imcs-card p-4 flex items-start justify-between">
              <div>
                <p className="text-[11px] font-medium uppercase tracking-wider text-imcs-muted dark:text-slate-400">
                  {card.label}
                </p>
                <p className="text-xl font-bold mt-1.5 text-imcs-dark dark:text-white">
                  {card.value}
                </p>
                <p className="text-[11px] text-imcs-muted dark:text-slate-400 mt-1">{card.sub}</p>
              </div>
              <div className="p-2 rounded-xl bg-imcs-green-soft dark:bg-slate-800 text-imcs-green">
                <Icon className="w-4 h-4" />
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="imcs-card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-semibold text-imcs-dark dark:text-white">
                Real-Time System Event Feed
              </h3>
              <p className="text-xs text-imcs-muted dark:text-slate-400">
                Live events streamed over WebSocket from worker threads and OS labs
              </p>
            </div>
            <button type="button" onClick={onRefresh} className="imcs-btn-secondary">
              Refresh
            </button>
          </div>
          <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
            {events.length === 0 ? (
              <p className="text-sm text-imcs-muted dark:text-slate-400 py-6 text-center">
                No events recorded yet.
              </p>
            ) : (
              events
                .slice()
                .reverse()
                .map((ev) => (
                  <div
                    key={ev.id}
                    className="p-3 rounded-xl border border-imcs-border dark:border-slate-800 bg-imcs-bg/60 dark:bg-slate-800/40 flex items-start justify-between gap-3 text-xs"
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 rounded-md bg-imcs-green-soft dark:bg-slate-700 text-imcs-green dark:text-emerald-300 font-semibold uppercase text-[10px]">
                          {ev.category}
                        </span>
                        <span className="font-mono text-imcs-muted dark:text-slate-400">
                          {ev.thread}
                        </span>
                      </div>
                      <p className="text-imcs-dark dark:text-slate-200 font-medium">
                        {ev.message}
                      </p>
                    </div>
                    <span className="text-imcs-muted dark:text-slate-400 font-mono shrink-0">
                      {new Date(ev.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                ))
            )}
          </div>
        </div>

        <div className="imcs-card p-5 space-y-4">
          <div className="flex items-center gap-2 text-imcs-green font-semibold">
            <ShieldCheck className="w-5 h-5" />
            <h3>Faculty Demo Quick Launch</h3>
          </div>
          <p className="text-xs text-imcs-muted dark:text-slate-400 leading-relaxed">
            Jump directly into the multi-user WebSocket chat or any of the six interactive
            Operating Systems laboratories.
          </p>
          <div className="space-y-2">
            <button
              type="button"
              onClick={() => onNavigate("chat")}
              className="imcs-btn-primary w-full justify-start"
            >
              <MessageSquare className="w-4 h-4" />
              Open Multi-User Chat
            </button>
            <button
              type="button"
              onClick={() => onNavigate("threads")}
              className="imcs-btn-secondary w-full justify-start"
            >
              Thread Management Lab
            </button>
            <button
              type="button"
              onClick={() => onNavigate("producer-consumer")}
              className="imcs-btn-secondary w-full justify-start"
            >
              Producer-Consumer Queue Lab
            </button>
            <button
              type="button"
              onClick={() => onNavigate("synchronization")}
              className="imcs-btn-secondary w-full justify-start"
            >
              Synchronization & Race Lab
            </button>
            <button
              type="button"
              onClick={() => onNavigate("deadlock")}
              className="imcs-btn-secondary w-full justify-start"
            >
              Deadlock Laboratory
            </button>
            <button
              type="button"
              onClick={() => onNavigate("analytics")}
              className="imcs-btn-secondary w-full justify-start"
            >
              Performance Load Testing
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
