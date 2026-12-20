import React, { useCallback, useEffect, useState } from "react";
import { Layers, Minus, Pause, Play, Plus, RotateCcw, Square } from "lucide-react";
import { apiRequest } from "../services/api";

export default function ProducerConsumerPage() {
  const [status, setStatus] = useState(null);
  const [capacityInput, setCapacityInput] = useState(6);
  const [mode, setMode] = useState("queue");
  const [busy, setBusy] = useState(false);

  const fetchStatus = useCallback(async () => {
    try {
      const data = await apiRequest("/api/labs/producer-consumer/status");
      setStatus(data);
    } catch {
      // ignore polling error
    }
  }, []);

  useEffect(() => {
    fetchStatus();
    const timer = setInterval(fetchStatus, 450);
    return () => clearInterval(timer);
  }, [fetchStatus]);

  const postAction = async (path, body = null) => {
    setBusy(true);
    try {
      const data = await apiRequest(path, {
        method: "POST",
        body: body ? JSON.stringify(body) : undefined,
      });
      setStatus(data);
      if (data.capacity) setCapacityInput(data.capacity);
      if (data.mode) setMode(data.mode);
    } finally {
      setBusy(false);
    }
  };

  const applyPreset = (preset) => {
    if (preset === "normal") {
      postAction("/api/labs/producer-consumer/start", {
        producer_count: 3,
        consumer_count: 2,
        capacity: 6,
        produce_interval_ms: 550,
        consume_interval_ms: 750,
        mode,
      });
    } else if (preset === "full") {
      postAction("/api/labs/producer-consumer/start", {
        producer_count: 4,
        consumer_count: 1,
        capacity: 5,
        produce_interval_ms: 150,
        consume_interval_ms: 1200,
        mode,
      });
    } else if (preset === "empty") {
      postAction("/api/labs/producer-consumer/start", {
        producer_count: 1,
        consumer_count: 4,
        capacity: 5,
        produce_interval_ms: 1200,
        consume_interval_ms: 150,
        mode,
      });
    }
  };

  const capacity = status?.capacity ?? 6;
  const items = status?.queue_items ?? [];
  const slots = Array.from({ length: capacity }, (_, idx) => items[idx] || null);

  return (
    <div className="space-y-6">
      <div className="imcs-card p-5 space-y-2">
        <div className="flex items-center gap-2 text-imcs-green font-semibold">
          <Layers className="w-5 h-5" />
          <h3>Module 2: Producer-Consumer Bounded Buffer Laboratory</h3>
        </div>
        <p className="text-sm text-imcs-muted dark:text-slate-400">
          Demonstrates multi-thread coordination across a shared bounded buffer using{" "}
          <code>queue.Queue(maxsize=N)</code> or explicit{" "}
          <code>threading.Semaphore</code> + <code>threading.Lock</code>. Observe producers
          blocking when the buffer is full and consumers blocking when it is empty.
        </p>
      </div>

      {/* Controls & Scenarios */}
      <div className="imcs-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                postAction("/api/labs/producer-consumer/start", {
                  capacity: capacityInput,
                  mode,
                })
              }
              className="imcs-btn-primary"
            >
              <Play className="w-4 h-4" />
              Start
            </button>
            <button
              type="button"
              disabled={busy || !status?.running}
              onClick={() =>
                postAction(
                  status?.paused
                    ? "/api/labs/producer-consumer/resume"
                    : "/api/labs/producer-consumer/pause"
                )
              }
              className="imcs-btn-secondary"
            >
              <Pause className="w-4 h-4" />
              {status?.paused ? "Resume" : "Pause"}
            </button>
            <button
              type="button"
              disabled={busy || !status?.running}
              onClick={() => postAction("/api/labs/producer-consumer/stop")}
              className="imcs-btn-secondary text-rose-600"
            >
              <Square className="w-4 h-4" />
              Stop
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => postAction("/api/labs/producer-consumer/reset")}
              className="imcs-btn-secondary"
            >
              <RotateCcw className="w-4 h-4" />
              Reset
            </button>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => applyPreset("normal")}
              className="imcs-btn-secondary text-xs"
            >
              Normal (3P / 2C)
            </button>
            <button
              type="button"
              onClick={() => applyPreset("full")}
              className="imcs-btn-secondary text-xs"
            >
              Force Queue Full
            </button>
            <button
              type="button"
              onClick={() => applyPreset("empty")}
              className="imcs-btn-secondary text-xs"
            >
              Force Queue Empty
            </button>
          </div>
        </div>

        {/* Adjustable Parameters */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pt-2 border-t border-imcs-border dark:border-slate-800">
          <div className="p-3 rounded-xl bg-imcs-bg/60 dark:bg-slate-800/40 flex items-center justify-between">
            <div>
              <p className="text-xs text-imcs-muted">Producers</p>
              <p className="text-lg font-bold">{status?.producer_count ?? 3}</p>
            </div>
            <div className="flex gap-1">
              <button
                type="button"
                onClick={() =>
                  postAction("/api/labs/producer-consumer/config", {
                    producer_count: Math.max(1, (status?.producer_count ?? 3) - 1),
                  })
                }
                className="imcs-btn-secondary px-2.5 py-1.5"
                title="Decrease producers"
              >
                <Minus className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() =>
                  postAction("/api/labs/producer-consumer/config", {
                    producer_count: Math.min(10, (status?.producer_count ?? 3) + 1),
                  })
                }
                className="imcs-btn-secondary px-2.5 py-1.5"
                title="Increase producers"
              >
                <Plus className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          <div className="p-3 rounded-xl bg-imcs-bg/60 dark:bg-slate-800/40 flex items-center justify-between">
            <div>
              <p className="text-xs text-imcs-muted">Consumers</p>
              <p className="text-lg font-bold">{status?.consumer_count ?? 2}</p>
            </div>
            <div className="flex gap-1">
              <button
                type="button"
                onClick={() =>
                  postAction("/api/labs/producer-consumer/config", {
                    consumer_count: Math.max(1, (status?.consumer_count ?? 2) - 1),
                  })
                }
                className="imcs-btn-secondary px-2.5 py-1.5"
                title="Decrease consumers"
              >
                <Minus className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() =>
                  postAction("/api/labs/producer-consumer/config", {
                    consumer_count: Math.min(10, (status?.consumer_count ?? 2) + 1),
                  })
                }
                className="imcs-btn-secondary px-2.5 py-1.5"
                title="Increase consumers"
              >
                <Plus className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          <div className="p-3 rounded-xl bg-imcs-bg/60 dark:bg-slate-800/40 flex items-center justify-between gap-2">
            <div>
              <p className="text-xs text-imcs-muted">Queue Capacity</p>
              <input
                type="number"
                min={1}
                max={25}
                value={capacityInput}
                onChange={(e) => setCapacityInput(Number(e.target.value) || 1)}
                className="imcs-input w-20 py-1 mt-1"
              />
            </div>
            <button
              type="button"
              onClick={() =>
                postAction("/api/labs/producer-consumer/config", { capacity: capacityInput })
              }
              className="imcs-btn-secondary text-xs"
            >
              Apply
            </button>
          </div>

          <div className="p-3 rounded-xl bg-imcs-bg/60 dark:bg-slate-800/40">
            <p className="text-xs text-imcs-muted mb-1">Synchronization Primitive</p>
            <div className="grid grid-cols-2 gap-1.5">
              <button
                type="button"
                onClick={() => {
                  setMode("queue");
                  postAction("/api/labs/producer-consumer/config", { mode: "queue" });
                }}
                className={`py-1.5 rounded-lg text-xs font-semibold ${
                  (status?.mode || mode) === "queue"
                    ? "bg-imcs-green text-white"
                    : "bg-white dark:bg-slate-800 border border-imcs-border dark:border-slate-700"
                }`}
              >
                queue.Queue
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("semaphore");
                  postAction("/api/labs/producer-consumer/config", { mode: "semaphore" });
                }}
                className={`py-1.5 rounded-lg text-xs font-semibold ${
                  (status?.mode || mode) === "semaphore"
                    ? "bg-imcs-green text-white"
                    : "bg-white dark:bg-slate-800 border border-imcs-border dark:border-slate-700"
                }`}
              >
                Semaphore
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Live Telemetry Metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-8 gap-3">
        {[
          ["Buffer Size", `${status?.current_size ?? 0} / ${capacity}`],
          ["Produced", status?.messages_produced ?? 0],
          ["Consumed", status?.messages_consumed ?? 0],
          ["Waiting Prod", status?.waiting_producers ?? 0],
          ["Waiting Cons", status?.waiting_consumers ?? 0],
          ["Throughput", `${status?.throughput_mps ?? 0} msg/s`],
          ["Avg Wait", `${status?.avg_wait_ms ?? 0} ms`],
          ["Status", status?.running ? (status.paused ? "Paused" : "Active") : "Stopped"],
        ].map(([label, val]) => (
          <div key={label} className="imcs-card p-3.5">
            <p className="text-[11px] text-imcs-muted">{label}</p>
            <p className="text-base font-bold font-mono mt-1 text-imcs-dark dark:text-white">
              {val}
            </p>
          </div>
        ))}
      </div>

      {/* Visual Bounded Queue */}
      <div className="imcs-card p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Visual Bounded Buffer Slots ({items.length} / {capacity} occupied)
          </h4>
          <span className="text-xs font-mono text-imcs-muted">
            FIFO Head (Left) → Tail (Right)
          </span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3">
          {slots.map((item, idx) => (
            <div
              key={idx}
              className={`h-20 rounded-xl border-2 flex flex-col items-center justify-center p-2 transition-all ${
                item
                  ? "border-imcs-green bg-imcs-green-soft dark:bg-emerald-950/40"
                  : "border-dashed border-imcs-border dark:border-slate-700 bg-imcs-bg/40 dark:bg-slate-800/30"
              }`}
            >
              {item ? (
                <>
                  <span className="font-mono text-xs font-bold text-imcs-dark dark:text-white">
                    {item.id}
                  </span>
                  <span className="text-[11px] text-imcs-muted">{item.producer}</span>
                </>
              ) : (
                <span className="text-[11px] text-imcs-muted">Empty Slot #{idx + 1}</span>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Worker States & Event Log */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="imcs-card p-5 space-y-3">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Producer Threads ({status?.producers?.length ?? 0})
          </h4>
          <div className="space-y-2">
            {(status?.producers || []).map((p) => (
              <div
                key={p.name}
                className="p-2.5 rounded-xl bg-imcs-bg/60 dark:bg-slate-800/40 flex items-center justify-between text-xs"
              >
                <div>
                  <span className="font-semibold">{p.name}</span>
                  <p className="text-[11px] text-imcs-muted">{p.state}</p>
                </div>
                <span className="font-mono font-semibold">{p.handled_count} sent</span>
              </div>
            ))}
          </div>
        </div>

        <div className="imcs-card p-5 space-y-3">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Consumer Threads ({status?.consumers?.length ?? 0})
          </h4>
          <div className="space-y-2">
            {(status?.consumers || []).map((c) => (
              <div
                key={c.name}
                className="p-2.5 rounded-xl bg-imcs-bg/60 dark:bg-slate-800/40 flex items-center justify-between text-xs"
              >
                <div>
                  <span className="font-semibold">{c.name}</span>
                  <p className="text-[11px] text-imcs-muted">{c.state}</p>
                </div>
                <span className="font-mono font-semibold">{c.handled_count} recv</span>
              </div>
            ))}
          </div>
        </div>

        <div className="imcs-card p-5 space-y-3">
          <h4 className="text-sm font-semibold text-imcs-dark dark:text-white">
            Buffer Synchronization Events
          </h4>
          <div className="space-y-1.5 max-h-64 overflow-y-auto pr-1">
            {(status?.timeline || [])
              .slice()
              .reverse()
              .map((ev) => (
                <div
                  key={ev.id}
                  className="p-2 rounded-lg bg-imcs-bg/60 dark:bg-slate-800/40 text-xs"
                >
                  <span className="font-semibold">{ev.actor}:</span>{" "}
                  <span className="text-imcs-muted dark:text-slate-300">{ev.detail}</span>
                </div>
              ))}
          </div>
        </div>
      </div>
    </div>
  );
}
