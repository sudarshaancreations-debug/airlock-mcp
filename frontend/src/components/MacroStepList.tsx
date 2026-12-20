import React from "react";
import type { MacroRunStepResult, MacroStepItem } from "../lib/api";

export function MacroStepList({
  steps,
  runSteps,
}: {
  steps: MacroStepItem[];
  runSteps?: MacroRunStepResult[];
}) {
  return (
    <ol className="space-y-2">
      {steps.map((step, idx) => {
        const result = runSteps?.find((r) => r.step_id === step.id);
        return (
          <li
            key={step.id}
            className="flex items-center justify-between rounded-xl border border-black/[0.06] bg-white/70 px-3.5 py-2.5 text-xs"
          >
            <div className="flex items-center gap-2.5">
              <span className="font-mono text-gray-500">#{idx + 1}</span>
              <span className="rounded border border-[#B47B1B]/30 bg-[#B47B1B]/10 px-1.5 py-0.5 font-mono uppercase text-[#B47B1B]">
                {step.action}
              </span>
              <span className="font-medium text-gray-900">{step.target}</span>
              {step.coordinates && (
                <span className="font-mono text-gray-500">
                  ({step.coordinates[0]}, {step.coordinates[1]})
                </span>
              )}
              {step.text && (
                <span className="font-mono text-gray-500">
                  &ldquo;{step.text}&rdquo;
                </span>
              )}
            </div>
            {result && (
              <div className="flex items-center gap-2 font-mono">
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] ${
                    result.mode_used === "halted"
                      ? "bg-[#C83A32]/15 text-[#C83A32]"
                      : result.mode_used === "llm_fallback"
                        ? "bg-[#B47B1B]/15 text-[#B47B1B]"
                        : "bg-[#EEF0F4] text-gray-700"
                  }`}
                >
                  {result.mode_used}
                </span>
                <span className="text-gray-500">
                  {result.latency_ms.toFixed(2)} ms
                </span>
              </div>
            )}
          </li>
        );
      })}
    </ol>
  );
}
