"use client";

import { useEffect, useState } from "react";
import { GlassCard } from "../../components/GlassCard";
import { MacroStepList } from "../../components/MacroStepList";
import {
  studioApi,
  type MacroItem,
  type MacroRunResult,
} from "../../lib/api";

export default function MacrosPage() {
  const [macros, setMacros] = useState<MacroItem[]>([]);
  const [selected, setSelected] = useState<MacroItem | null>(null);
  const [runResult, setRunResult] = useState<MacroRunResult | null>(null);
  const [exportedScript, setExportedScript] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    studioApi
      .listMacros()
      .then((res) => {
        setMacros(res.macros);
        if (res.macros[0]) setSelected(res.macros[0]);
      })
      .catch(() => {});
  }, []);

  async function handleRun(simulateDrift: boolean) {
    if (!selected) return;
    setRunning(true);
    try {
      const res = await studioApi.runMacro(selected.name, {
        dry_run: true,
        simulate_drift: simulateDrift,
      });
      setRunResult(res);
    } finally {
      setRunning(false);
    }
  }

  async function handleExport(fmt: "shell" | "powershell" | "raycast") {
    if (!selected) return;
    const res = await studioApi.exportMacro(selected.name, fmt);
    setExportedScript(res.script);
  }

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <GlassCard
        title="Saved Macro Library"
        subtitle="YAML macros replayed deterministically"
      >
        <div className="space-y-2">
          {macros.length === 0 ? (
            <p className="text-xs text-gray-500">No macros found in macros/.</p>
          ) : (
            macros.map((m) => (
              <button
                key={m.path}
                type="button"
                onClick={() => {
                  setSelected(m);
                  setRunResult(null);
                  setExportedScript(null);
                }}
                className={`w-full rounded-xl border p-3 text-left transition ${
                  selected?.name === m.name
                    ? "border-[#B47B1B]/40 bg-[#B47B1B]/10"
                    : "border-black/[0.06] bg-white/70 hover:bg-white"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-gray-900">
                    {m.name}
                  </span>
                  <span className="font-mono text-[11px] text-gray-500">
                    {m.step_count} steps
                  </span>
                </div>
                <p className="mt-1 text-xs text-gray-500">{m.description}</p>
              </button>
            ))
          )}
        </div>
      </GlassCard>

      <div className="space-y-6 lg:col-span-2">
        {selected && (
          <GlassCard
            title={selected.name}
            subtitle={`Target: ${selected.target_app ?? "System"} · Mode: ${selected.mode}`}
            action={
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={running}
                  onClick={() => void handleRun(false)}
                  className="rounded-xl border border-black/[0.1] bg-white/90 px-3 py-1.5 text-xs font-medium text-gray-800 hover:border-black/[0.2] disabled:opacity-50"
                >
                  Run (Dry-Run)
                </button>
                <button
                  type="button"
                  disabled={running}
                  onClick={() => void handleRun(true)}
                  className="rounded-xl border border-[#B47B1B]/35 bg-[#B47B1B]/15 px-3 py-1.5 text-xs font-semibold text-[#B47B1B] hover:bg-[#B47B1B]/25 disabled:opacity-50"
                >
                  Run (Hybrid Fallback)
                </button>
                <button
                  type="button"
                  onClick={() => void handleExport("shell")}
                  className="rounded-xl border border-black/[0.08] bg-[#EEF0F4] px-2.5 py-1.5 text-xs text-gray-700 hover:border-[#B47B1B]/40"
                >
                  Export .sh
                </button>
                <button
                  type="button"
                  onClick={() => void handleExport("powershell")}
                  className="rounded-xl border border-black/[0.08] bg-[#EEF0F4] px-2.5 py-1.5 text-xs text-gray-700 hover:border-[#B47B1B]/40"
                >
                  Export .ps1
                </button>
                <button
                  type="button"
                  onClick={() => void handleExport("raycast")}
                  className="rounded-xl border border-black/[0.08] bg-[#EEF0F4] px-2.5 py-1.5 text-xs text-gray-700 hover:border-[#B47B1B]/40"
                >
                  Raycast
                </button>
              </div>
            }
          >
            <MacroStepList
              steps={selected.steps}
              runSteps={runResult?.steps}
            />

            {runResult && (
              <div className="mt-4 flex items-center justify-between rounded-xl border border-black/[0.06] bg-[#EEF0F4] px-4 py-2.5 text-xs">
                <span className="text-gray-600">
                  Status:{" "}
                  <strong
                    className={
                      runResult.ok ? "text-[#B47B1B]" : "text-[#C83A32]"
                    }
                  >
                    {runResult.halted
                      ? "HALTED"
                      : runResult.ok
                        ? "PASSED"
                        : "FAILED"}
                  </strong>{" "}
                  · Fallbacks: {runResult.fallback_count}
                </span>
                <span className="font-mono text-gray-500">
                  {runResult.total_latency_ms.toFixed(2)} ms
                </span>
              </div>
            )}

            {exportedScript && (
              <div className="mt-4 rounded-xl border border-black/[0.08] bg-[#EEF0F4] p-3">
                <div className="mb-1 text-[11px] font-medium uppercase tracking-wider text-gray-500">
                  Exported Launcher Script
                </div>
                <pre className="overflow-x-auto font-mono text-[11px] text-[#1D2129]">
                  {exportedScript}
                </pre>
              </div>
            )}

            <details className="mt-4">
              <summary className="cursor-pointer text-xs text-gray-500 hover:text-gray-900">
                Inspect YAML
              </summary>
              <pre className="mt-2 overflow-x-auto rounded-xl border border-black/[0.06] bg-[#EEF0F4] p-3 font-mono text-[11px] text-gray-700">
                {selected.yaml}
              </pre>
            </details>
          </GlassCard>
        )}
      </div>
    </div>
  );
}
