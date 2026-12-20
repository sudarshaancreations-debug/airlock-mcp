"use client";

import { useEffect, useState } from "react";
import { ActionTimeline } from "../../components/ActionTimeline";
import { ClickOverlayCanvas } from "../../components/ClickOverlayCanvas";
import { GlassCard } from "../../components/GlassCard";
import { LatencyChart, type LatencyPoint } from "../../components/LatencyChart";
import {
  studioApi,
  type ActionEventRow,
  type LatencySummary,
  type ProviderComparison,
  type SessionSummary,
} from "../../lib/api";

export default function ReplayPage() {
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [events, setEvents] = useState<ActionEventRow[]>([]);
  const [summary, setSummary] = useState<LatencySummary | null>(null);
  const [comparisons, setComparisons] = useState<ProviderComparison[]>([]);
  const [selectedStep, setSelectedStep] = useState<number | null>(null);

  useEffect(() => {
    studioApi
      .listSessions()
      .then((res) => {
        setSessions(res.sessions);
        if (res.sessions[0]) {
          setSelectedId(res.sessions[0].id);
        }
      })
      .catch(() => {});
    studioApi
      .compareSessions()
      .then((res) => setComparisons(res.providers))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    studioApi
      .getSession(selectedId)
      .then((res) => {
        setEvents(res.events);
        setSummary(res.summary);
        setSelectedStep(res.events.length > 0 ? 0 : null);
      })
      .catch(() => {});
  }, [selectedId]);

  const chartPoints: LatencyPoint[] = events.map((ev) => ({
    label: `#${ev.step_index} ${ev.action_type} · ${ev.target}`,
    capture_ms: ev.capture_ms,
    inference_ms: ev.inference_ms,
    execution_ms: ev.execution_ms,
  }));

  return (
    <div className="space-y-6">
      <GlassCard
        title="Visual Session Replay & Latency Profiler"
        subtitle="Inspect click-target coordinates and per-stage capture, inference, and OS execution timings"
        action={
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-xl border border-black/[0.08] bg-[#EEF0F4] px-3 py-1.5 text-xs text-gray-800 focus:border-[#B47B1B]/50 focus:outline-none"
          >
            {sessions.length === 0 ? (
              <option value="">No recorded sessions</option>
            ) : (
              sessions.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.id} ({s.mode} · {s.total_steps} steps)
                </option>
              ))
            )}
          </select>
        }
      >
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <div className="rounded-xl border border-black/[0.06] bg-[#EEF0F4]/80 p-3">
            <div className="text-[11px] text-gray-500">Frames</div>
            <div className="mt-1 font-mono text-lg font-semibold text-gray-900">
              {summary?.event_count ?? 0}
            </div>
          </div>
          <div className="rounded-xl border border-black/[0.06] bg-[#EEF0F4]/80 p-3">
            <div className="text-[11px] text-gray-500">Avg Inference</div>
            <div className="mt-1 font-mono text-lg font-semibold text-[#B47B1B]">
              {summary?.avg_inference_ms.toFixed(1) ?? "0.0"} ms
            </div>
          </div>
          <div className="rounded-xl border border-black/[0.06] bg-[#EEF0F4]/80 p-3">
            <div className="text-[11px] text-gray-500">P50 Total</div>
            <div className="mt-1 font-mono text-lg font-semibold text-gray-900">
              {summary?.p50_total_ms.toFixed(1) ?? "0.0"} ms
            </div>
          </div>
          <div className="rounded-xl border border-black/[0.06] bg-[#EEF0F4]/80 p-3">
            <div className="text-[11px] text-gray-500">P95 Total</div>
            <div className="mt-1 font-mono text-lg font-semibold text-gray-900">
              {summary?.p95_total_ms.toFixed(1) ?? "0.0"} ms
            </div>
          </div>
        </div>
      </GlassCard>

      <ClickOverlayCanvas
        events={events}
        selectedStepIndex={selectedStep}
        onSelectStep={setSelectedStep}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <ActionTimeline
          events={events}
          selectedIndex={selectedStep}
          onSelect={setSelectedStep}
        />
        <LatencyChart points={chartPoints} />
      </div>

      {comparisons.length > 0 && (
        <GlassCard
          title="Multi-Provider Latency Comparison"
          subtitle="Average stage timings and P50/P95 totals across providers"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-black/[0.08] text-[#6B7280]">
                <tr>
                  <th className="py-2 pr-4">Provider</th>
                  <th className="py-2 pr-4">Sessions</th>
                  <th className="py-2 pr-4">Avg Capture</th>
                  <th className="py-2 pr-4">Avg Inference</th>
                  <th className="py-2 pr-4">P50 Total</th>
                  <th className="py-2">P95 Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.06] font-mono">
                {comparisons.map((row) => (
                  <tr key={row.provider}>
                    <td className="py-2 pr-4 font-medium text-[#B47B1B]">
                      {row.provider}
                    </td>
                    <td className="py-2 pr-4 text-[#1D2129]">{row.sessions}</td>
                    <td className="py-2 pr-4 text-[#6B7280]">
                      {row.avg_capture_ms.toFixed(1)} ms
                    </td>
                    <td className="py-2 pr-4 text-[#6B7280]">
                      {row.avg_inference_ms.toFixed(1)} ms
                    </td>
                    <td className="py-2 pr-4 text-[#1D2129]">
                      {row.avg_p50_ms.toFixed(1)} ms
                    </td>
                    <td className="py-2 text-[#1D2129]">
                      {row.avg_p95_ms.toFixed(1)} ms
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </GlassCard>
      )}
    </div>
  );
}
