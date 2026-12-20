"use client";

import { useEffect, useState } from "react";
import {
  ActionTimeline,
  type TimelineEventItem,
} from "../components/ActionTimeline";
import { GlassCard } from "../components/GlassCard";
import { connectLiveSocket, studioApi, type RunMode } from "../lib/api";

const MODES: RunMode[] = ["dry-run", "background", "drive", "guide"];

export default function LiveMonitorPage() {
  const [mode, setMode] = useState<RunMode>("dry-run");
  const [events, setEvents] = useState<TimelineEventItem[]>([]);
  const [wsConnected, setWsConnected] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const ws = connectLiveSocket(
      (msg) => {
        if (msg.type === "action_event" && msg.event) {
          const ev = msg.event as Record<string, unknown>;
          const lat = (ev.latency as Record<string, number> | undefined) ?? {};
          setEvents((prev) => [
            ...prev.slice(-24),
            {
              id: String(ev.event_id ?? Math.random()),
              step_index: Number(ev.step_index ?? prev.length + 1),
              action_type: String(ev.action_type ?? "observe"),
              target: String(ev.target ?? "System"),
              capture_ms: lat.capture_ms ?? 0,
              inference_ms: lat.inference_ms ?? 0,
              execution_ms: lat.execution_ms ?? 0,
              status: String(ev.status ?? "ok"),
            },
          ]);
        }
      },
      setWsConnected
    );
    return () => ws.close();
  }, []);

  async function handleStartDemo() {
    setRunning(true);
    setError(null);
    try {
      const res = await studioApi.runDemoSession(mode);
      const mapped: TimelineEventItem[] = res.events.map((ev, i) => {
        const lat = (ev.latency as Record<string, number> | undefined) ?? {};
        return {
          id: String(ev.event_id ?? i),
          step_index: Number(ev.step_index ?? i + 1),
          action_type: String(ev.action_type ?? "observe"),
          target: String(ev.target ?? "System"),
          capture_ms: lat.capture_ms ?? 0,
          inference_ms: lat.inference_ms ?? 0,
          execution_ms: lat.execution_ms ?? 0,
          status: String(ev.status ?? "ok"),
        };
      });
      setEvents(mapped);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start demo stream");
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <GlassCard
        title="Live Session Monitor"
        subtitle="Real-time action stream from freefall brain or offline fake:demo simulator"
        action={
          <span className="inline-flex items-center gap-2 rounded-full border border-black/[0.08] bg-[#EEF0F4] px-3 py-1 text-xs text-gray-600">
            <span
              className={`h-2 w-2 rounded-full ${
                wsConnected ? "bg-[#B47B1B]" : "bg-slate-400"
              }`}
            />
            {wsConnected ? "WS Connected" : "Offline / Ready"}
          </span>
        }
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap gap-2">
            {MODES.map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                className={`rounded-xl border px-3 py-1.5 text-xs font-medium capitalize transition ${
                  mode === m
                    ? "border-[#B47B1B]/35 bg-[#B47B1B]/12 text-[#B47B1B]"
                    : "border-black/[0.08] bg-white/80 text-gray-600 hover:text-gray-900"
                }`}
              >
                {m}
              </button>
            ))}
          </div>

          <button
            type="button"
            disabled={running}
            onClick={() => void handleStartDemo()}
            className="rounded-xl border border-[#B47B1B]/35 bg-[#B47B1B]/15 px-4 py-2 text-xs font-semibold text-[#B47B1B] transition hover:bg-[#B47B1B]/25 disabled:opacity-50"
          >
            {running ? "Streaming..." : "Start Demo Stream"}
          </button>
        </div>

        {error && (
          <p className="mt-3 rounded-lg border border-[#C83A32]/30 bg-[#C83A32]/10 px-3 py-2 text-xs text-[#C83A32]">
            {error}
          </p>
        )}
      </GlassCard>

      <ActionTimeline events={events} />
    </div>
  );
}
