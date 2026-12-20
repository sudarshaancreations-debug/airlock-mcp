"use client";

import React from "react";
import type { ActionEventRow } from "../lib/api";
import { GlassCard } from "./GlassCard";

interface ClickPoint {
  stepIndex: number;
  index: number;
  x: number;
  y: number;
  width: number;
  height: number;
  target: string;
}

export function ClickOverlayCanvas({
  events,
  selectedStepIndex,
  onSelectStep,
}: {
  events: ActionEventRow[];
  selectedStepIndex: number | null;
  onSelectStep?: (idx: number) => void;
}) {
  const clickPoints: ClickPoint[] = [];
  events.forEach((ev, idx) => {
    if (ev.action_type !== "click") return;
    const payload = ev.payload ?? {};
    const coords = payload.coordinates as number[] | undefined;
    const x = typeof payload.x === "number" ? payload.x : coords?.[0];
    const y = typeof payload.y === "number" ? payload.y : coords?.[1];
    if (typeof x !== "number" || typeof y !== "number") return;
    const vp = (payload.viewport as { width?: number; height?: number } | undefined) ?? {};
    clickPoints.push({
      stepIndex: idx,
      index: clickPoints.length + 1,
      x,
      y,
      width: vp.width ?? 1440,
      height: vp.height ?? 900,
      target: ev.target,
    });
  });

  const activePoint =
    clickPoints.find((p) => p.stepIndex === selectedStepIndex) ??
    clickPoints[0] ??
    null;

  return (
    <GlassCard
      title="Visual Click-Target Overlay"
      subtitle="Proportional 16:10 macOS viewport with numbered click reticles"
      action={
        activePoint ? (
          <span className="rounded-lg border border-black/[0.08] bg-[#EEF0F4] px-2.5 py-1 font-mono text-xs font-medium text-[#B47B1B]">
            (x: {activePoint.x}, y: {activePoint.y})
          </span>
        ) : (
          <span className="font-mono text-xs text-gray-500">No click targets</span>
        )
      }
    >
      <div className="relative aspect-[16/10] max-h-[300px] w-full overflow-hidden rounded-xl border border-black/[0.08] bg-[#EEF0F4]/90">
        {/* Subtle daylight macOS viewport grid */}
        <div
          className="absolute inset-0 opacity-60"
          style={{
            backgroundImage:
              "linear-gradient(to right, rgba(15,23,42,0.05) 1px, transparent 1px), linear-gradient(to bottom, rgba(15,23,42,0.05) 1px, transparent 1px)",
            backgroundSize: "10% 10%",
          }}
        />

        {/* Dashed path connecting click reticles */}
        {clickPoints.length > 1 && (
          <svg
            viewBox="0 0 1440 900"
            className="pointer-events-none absolute inset-0 h-full w-full"
            preserveAspectRatio="none"
          >
            <polyline
              fill="none"
              stroke="#B47B1B"
              strokeOpacity="0.55"
              strokeWidth="3"
              strokeDasharray="10 8"
              points={clickPoints
                .map((p) => `${(p.x / p.width) * 1440},${(p.y / p.height) * 900}`)
                .join(" ")}
            />
          </svg>
        )}

        {/* Click target reticles */}
        {clickPoints.map((pt) => {
          const leftPct = (pt.x / pt.width) * 100;
          const topPct = (pt.y / pt.height) * 100;
          const isActive = pt.stepIndex === selectedStepIndex;
          return (
            <button
              key={`${pt.stepIndex}-${pt.index}`}
              type="button"
              onClick={() => onSelectStep?.(pt.stepIndex)}
              style={{ left: `${leftPct}%`, top: `${topPct}%` }}
              title={`${pt.target} (${pt.x}, ${pt.y})`}
              className={`absolute -translate-x-1/2 -translate-y-1/2 flex h-7 w-7 items-center justify-center rounded-full border font-mono text-xs font-semibold shadow-sm transition ${
                isActive
                  ? "scale-110 border-[#B47B1B] bg-[#B47B1B] text-white ring-4 ring-[#B47B1B]/25"
                  : "border-[#B47B1B]/60 bg-white/95 text-gray-900 hover:border-[#B47B1B]"
              }`}
            >
              {pt.index}
            </button>
          );
        })}
      </div>
    </GlassCard>
  );
}
