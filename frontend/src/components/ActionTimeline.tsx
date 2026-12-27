import React from "react";
import { GlassCard } from "./GlassCard";

export interface TimelineEventItem {
  id: string;
  step_index?: number;
  action_type: string;
  target: string;
  capture_ms?: number;
  inference_ms?: number;
  execution_ms?: number;
  total_ms?: number;
  status?: string;
}

export function ActionTimeline({
  events,
  selectedIndex,
  onSelect,
}: {
  events: TimelineEventItem[];
  selectedIndex?: number | null;
  onSelect?: (idx: number) => void;
}) {
  return (
    <GlassCard
      title="Action Timeline"
      subtitle="Step-by-step captured commands and per-stage latency"
    >
      {events.length === 0 ? (
        <p className="py-8 text-center text-xs text-gray-500">
          No action events yet. Start the offline demo stream or connect{" "}
          <code className="font-mono font-medium text-[#B47B1B]">freefall brain</code>.
        </p>
      ) : (
        <ol className="space-y-2">
          {events.map((ev, idx) => {
            const total =
              ev.total_ms ??
              (ev.capture_ms ?? 0) +
                (ev.inference_ms ?? 0) +
                (ev.execution_ms ?? 0);
            const active = selectedIndex === idx;
            const isHalted =
              ev.status === "halted" || ev.action_type === "emergency_stop";
            return (
              <li key={ev.id}>
                <button
                  type="button"
                  onClick={() => onSelect?.(idx)}
                  className={`flex w-full items-center justify-between rounded-xl border px-4 py-3 text-left transition ${
                    active
                      ? "border-[#B47B1B]/45 bg-[#B47B1B]/10"
                      : "border-black/[0.06] bg-white/70 hover:border-black/[0.12] hover:bg-white"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <span className="flex h-6 w-6 items-center justify-center rounded-full border border-black/[0.08] bg-[#EEF0F4] font-mono text-[11px] text-gray-600">
                      {ev.step_index ?? idx + 1}
                    </span>
                    <span
                      className={`rounded-md border px-2 py-0.5 font-mono text-[11px] uppercase ${
                        isHalted
                          ? "border-[#C83A32]/40 bg-[#C83A32]/10 text-[#A62821]"
                          : "border-[#D9A44E]/40 bg-[#D9A44E]/15 text-[#8A5B10]"
                      }`}
                    >
                      {ev.action_type}
                    </span>
                    <span className="text-sm font-medium text-gray-900">
                      {ev.target}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 font-mono tabular-nums text-xs text-[var(--ink-secondary)]">
                    <span>{total.toFixed(1)} ms</span>
                    <span className="rounded border border-black/[0.06] bg-[#EEF0F4] px-1.5 py-0.5 text-[10px] uppercase text-gray-600">
                      {ev.status ?? "ok"}
                    </span>
                  </div>
                </button>
              </li>
            );
          })}
        </ol>
      )}
    </GlassCard>
  );
}
