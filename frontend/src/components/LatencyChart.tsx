import React from "react";
import { GlassCard } from "./GlassCard";

export interface LatencyPoint {
  label: string;
  capture_ms: number;
  inference_ms: number;
  execution_ms: number;
}

export function LatencyChart({ points }: { points: LatencyPoint[] }) {
  return (
    <GlassCard
      title="Six-Clock Stage Latency"
      subtitle="Screen Capture vs. Planner Inference vs. OS Execution"
      action={
        <div className="flex items-center gap-3 text-[11px] text-gray-600">
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-slate-400" />
            Capture
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#B47B1B]" />
            Inference
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#1D2129]" />
            OS Exec
          </span>
        </div>
      }
    >
      {points.length === 0 ? (
        <p className="py-8 text-center text-xs text-gray-500">
          Select a session with recorded frames to inspect stage latency.
        </p>
      ) : (
        <div className="space-y-3.5">
          {points.map((pt) => {
            const total = Math.max(
              pt.capture_ms + pt.inference_ms + pt.execution_ms,
              0.1
            );
            return (
              <div key={pt.label} className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-gray-800">{pt.label}</span>
                  <span className="font-mono text-gray-500">
                    {total.toFixed(1)} ms
                  </span>
                </div>
                <div className="flex h-2 w-full overflow-hidden rounded-full bg-[#EEF0F4]">
                  <div
                    style={{ width: `${(pt.capture_ms / total) * 100}%` }}
                    className="bg-slate-400"
                    title={`Capture: ${pt.capture_ms} ms`}
                  />
                  <div
                    style={{ width: `${(pt.inference_ms / total) * 100}%` }}
                    className="bg-[#B47B1B]"
                    title={`Inference: ${pt.inference_ms} ms`}
                  />
                  <div
                    style={{ width: `${(pt.execution_ms / total) * 100}%` }}
                    className="bg-[#1D2129]"
                    title={`OS Exec: ${pt.execution_ms} ms`}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </GlassCard>
  );
}
