"use client";

import React, { useEffect, useState } from "react";
import { studioApi, type RunMode } from "../lib/api";

const PROVIDERS = [
  "ollama:local",
  "lmstudio:local",
  "vllm:local",
  "openai:gpt-4o",
  "anthropic:claude-3-7-sonnet",
  "gemini:live",
  "openrouter:auto",
  "deepseek:chat",
  "codex-cli",
];
const MODES: RunMode[] = ["dry-run", "background", "drive", "guide"];

export function RuntimeSwitcher({
  onChanged,
}: {
  onChanged?: (provider: string, mode: RunMode) => void;
}) {
  const [provider, setProvider] = useState("ollama:local");
  const [mode, setMode] = useState<RunMode>("dry-run");
  const [pendingDrive, setPendingDrive] = useState(false);

  useEffect(() => {
    studioApi
      .getRuntimeConfig()
      .then((cfg) => {
        setProvider(cfg.provider);
        setMode(cfg.mode);
      })
      .catch(() => {});
  }, []);

  async function commitConfig(nextProvider: string, nextMode: RunMode) {
    setProvider(nextProvider);
    setMode(nextMode);
    setPendingDrive(false);
    try {
      await studioApi.updateRuntimeConfig({ provider: nextProvider, mode: nextMode });
      onChanged?.(nextProvider, nextMode);
    } catch {
      // keep local state if backend is offline
    }
  }

  function handleModeSelect(nextMode: RunMode) {
    if (mode === "dry-run" && nextMode === "drive") {
      setPendingDrive(true);
      return;
    }
    void commitConfig(provider, nextMode);
  }

  return (
    <div className="relative flex items-center gap-2 rounded-xl border border-black/[0.08] bg-white/85 px-3 py-1.5 shadow-sm backdrop-blur-[48px]">
      <span className="text-[11px] font-medium uppercase tracking-wider text-gray-500">
        Provider
      </span>
      <select
        aria-label="Runtime Provider"
        value={provider}
        onChange={(e) => void commitConfig(e.target.value, mode)}
        className="rounded bg-transparent font-mono text-xs font-medium text-[#8A5B10] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60"
      >
        {PROVIDERS.map((p) => (
          <option key={p} value={p} className="bg-white text-gray-900">
            {p}
          </option>
        ))}
      </select>

      <span className="h-3.5 w-px bg-black/[0.08]" />

      <span className="text-[11px] font-medium uppercase tracking-wider text-gray-500">
        Mode
      </span>
      <select
        aria-label="Runtime Mode"
        value={mode}
        onChange={(e) => handleModeSelect(e.target.value as RunMode)}
        className="rounded bg-transparent font-mono text-xs font-medium text-gray-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60"
      >
        {MODES.map((m) => (
          <option key={m} value={m} className="bg-white text-gray-900">
            {m}
          </option>
        ))}
      </select>

      {pendingDrive && (
        <div className="absolute right-0 top-11 z-50 w-72 rounded-xl border border-black/[0.1] bg-white/95 p-4 shadow-xl backdrop-blur-[48px]">
          <p className="text-xs font-semibold text-gray-900">
            Switch from <span className="font-mono text-gray-500">dry-run</span> to{" "}
            <span className="font-mono text-[#B47B1B]">drive</span>?
          </p>
          <p className="mt-1 text-[11px] text-gray-600">
            Drive mode allows live macOS input execution. Emergency Stop (⌘⇧X) remains active.
          </p>
          <div className="mt-3 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setPendingDrive(false)}
              className="rounded-lg border border-black/[0.08] bg-[#EEF0F4] px-2.5 py-1 text-xs text-gray-700 hover:text-gray-900"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => void commitConfig(provider, "drive")}
              className="rounded-lg border border-[#B47B1B]/35 bg-[#B47B1B]/15 px-2.5 py-1 text-xs font-semibold text-[#B47B1B] hover:bg-[#B47B1B]/25"
            >
              Confirm Drive
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
