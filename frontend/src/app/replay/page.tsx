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
  const [showGuidePreview, setShowGuidePreview] = useState(false);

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
    <div className="space-y-4">
      <GlassCard
        title="Visual Session Replay & Latency Profiler"
        subtitle="Inspect click-target coordinates and per-stage capture, inference, and OS execution timings"
        action={
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowGuidePreview((v) => !v)}
              className={`rounded-xl border px-3 py-1.5 text-xs font-medium transition ${
                showGuidePreview
                  ? "border-[#D9A44E] bg-[#D9A44E]/15 text-[#B47B1B]"
                  : "border-black/[0.08] bg-[#EEF0F4] text-[#6B7280]"
              }`}
            >
              {showGuidePreview ? "Guide Preview: ON" : "Guide Preview: OFF"}
            </button>
            <select
              aria-label="Select recorded session"
              value={selectedId}
              onChange={(e) => setSelectedId(e.target.value)}
              className="rounded-xl border border-black/[0.08] bg-[var(--surface-well)] px-3 py-1.5 text-xs text-[var(--ink-primary)] focus-visible:border-[#8A5B10] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/40"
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
          </div>
        }
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-6">
          {[
            ["Observation", summary?.avg_observation_ms ?? 0],
            ["Transport", summary?.avg_transport_ms ?? 0],
            ["Inference", summary?.avg_inference_ms ?? 0],
            ["Dispatch", summary?.avg_dispatch_ms ?? 0],
            ["App Response", summary?.avg_app_response_ms ?? 0],
            ["Feedback", summary?.avg_feedback_ms ?? 0],
          ].map(([label, val]) => (
            <div
              key={String(label)}
              className="rounded-xl border border-black/[0.06] bg-[#EEF0F4]/80 p-3"
            >
              <div className="text-[11px] text-[#6B7280]">{label}</div>
              <div className="mt-1 font-mono tabular-nums text-sm font-semibold text-[#1D2129]">
                {Number(val).toFixed(1)} ms
              </div>
            </div>
          ))}
        </div>

        {showGuidePreview && (
          <div className="mt-4 flex flex-wrap gap-2 rounded-xl border border-[#D9A44E]/30 bg-[#D9A44E]/10 px-4 py-2.5 text-xs text-[#1D2129]">
            <span className="font-semibold text-[#B47B1B]">Guide Annotations:</span>
            <span className="rounded bg-white/80 px-2 py-0.5 font-mono">label</span>
            <span className="rounded bg-white/80 px-2 py-0.5 font-mono">arrow</span>
            <span className="rounded bg-white/80 px-2 py-0.5 font-mono">circle</span>
            <span className="rounded bg-white/80 px-2 py-0.5 font-mono">highlight</span>
          </div>
        )}
      </GlassCard>

      <div className="grid gap-4 lg:grid-cols-2">
        <ClickOverlayCanvas
          events={events}
          selectedStepIndex={selectedStep}
          onSelectStep={setSelectedStep}
        />
        <ActionTimeline
          events={events}
          selectedIndex={selectedStep}
          onSelect={setSelectedStep}
        />
      </div>

      <LatencyChart points={chartPoints} />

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
