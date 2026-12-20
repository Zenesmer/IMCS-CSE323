import React from "react";
import {
  Activity,
  BarChart3,
  BookOpen,
  Cpu,
  GitBranch,
  Layers,
  LayoutDashboard,
  Lock,
  MessageSquare,
  Moon,
  Settings,
  ShieldAlert,
  Sun,
} from "lucide-react";
import { useTheme } from "../context/ThemeContext";

export const NAV_ITEMS = [
  { id: "overview", label: "Overview Dashboard", icon: LayoutDashboard },
  { id: "chat", label: "Chat Application", icon: MessageSquare },
  { id: "threads", label: "Thread Management", icon: Cpu },
  { id: "producer-consumer", label: "Producer-Consumer", icon: Layers },
  { id: "synchronization", label: "Synchronization Lab", icon: Lock },
  { id: "deadlock", label: "Deadlock Laboratory", icon: ShieldAlert },
  { id: "monitoring", label: "System Monitoring", icon: Activity },
  { id: "analytics", label: "Performance Analytics", icon: BarChart3 },
  { id: "settings", label: "Settings", icon: Settings },
  { id: "docs", label: "OS Documentation", icon: BookOpen },
];

export default function DashboardLayout({
  activePage,
  onNavigate,
  health,
  currentUser,
  children,
}) {
  const { dark, toggleTheme } = useTheme();
  const isOnline = health?.status === "ok";

  return (
    <div className="min-h-screen flex bg-imcs-bg dark:bg-slate-950 transition-colors">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 border-r border-imcs-border dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col">
        <div className="p-5 border-b border-imcs-border dark:border-slate-800 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-imcs-green text-white flex items-center justify-center shadow-sm">
            <GitBranch className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-bold text-base tracking-tight text-imcs-dark dark:text-white leading-tight">
              IMCS Lab
            </h1>
            <p className="text-xs text-imcs-muted dark:text-slate-400">
              OS Concurrency Platform
            </p>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors text-left ${
                  active
                    ? "bg-imcs-green text-white shadow-sm"
                    : "text-imcs-dark dark:text-slate-300 hover:bg-imcs-bg dark:hover:bg-slate-800"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-imcs-border dark:border-slate-800 text-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-imcs-muted dark:text-slate-400">Backend Engine</span>
            <span
              className={`inline-flex items-center gap-1.5 font-medium ${
                isOnline ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600"
              }`}
            >
              <span
                className={`w-2 h-2 rounded-full ${
                  isOnline ? "bg-emerald-500 animate-pulse" : "bg-rose-500"
                }`}
              />
              {isOnline ? "Connected" : "Offline"}
            </span>
          </div>
          {health?.pid && (
            <div className="flex items-center justify-between text-imcs-muted dark:text-slate-400">
              <span>Server PID</span>
              <span className="font-mono text-imcs-dark dark:text-slate-200">{health.pid}</span>
            </div>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 border-b border-imcs-border dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur px-6 flex items-center justify-between sticky top-0 z-10">
          <div>
            <h2 className="text-base font-semibold text-imcs-dark dark:text-white">
              {NAV_ITEMS.find((i) => i.id === activePage)?.label || "IMCS"}
            </h2>
            <p className="text-xs text-imcs-muted dark:text-slate-400">
              Intelligent Multithreaded Communication System
            </p>
          </div>

          <div className="flex items-center gap-3">
            {currentUser && (
              <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-imcs-green-soft dark:bg-slate-800 text-xs font-medium text-imcs-dark dark:text-slate-200">
                <span className="w-2 h-2 rounded-full bg-emerald-500" />
                <span>@{currentUser.username}</span>
              </div>
            )}
            <button
              type="button"
              onClick={toggleTheme}
              className="imcs-btn-secondary px-3 py-2"
              title="Toggle light/dark mode"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
              <span className="hidden sm:inline">{dark ? "Light" : "Dark"}</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
