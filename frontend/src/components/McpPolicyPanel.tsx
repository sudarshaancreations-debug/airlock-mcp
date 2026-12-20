"use client";

import React, { useState } from "react";
import type { McpPolicyState } from "../lib/api";
import { GlassCard } from "./GlassCard";

const PRESETS: Record<string, { allow_apps: string[]; exclude_apps: string[] }> = {
  "macOS Safe Preset": {
    allow_apps: ["Safari", "Notes"],
    exclude_apps: ["1Password", "Keychain Access", "Bitwarden", "System Settings"],
  },
  "Windows Safe Preset": {
    allow_apps: ["msedge.exe", "notepad.exe", "code.exe"],
    exclude_apps: [
      "1Password.exe",
      "KeePassXC.exe",
      "CredentialUIBroker.exe",
      "SystemSettings.exe",
    ],
  },
  "Strict Coding Only": {
    allow_apps: ["Terminal", "Visual Studio Code", "Cursor", "code.exe"],
    exclude_apps: ["1Password", "Keychain Access", "1Password.exe", "KeePassXC.exe"],
  },
};

export function McpPolicyPanel({
  policy,
  onSave,
}: {
  policy: McpPolicyState | null;
  onSave: (next: { allow_apps: string[]; exclude_apps: string[] }) => Promise<void>;
}) {
  const [allowInput, setAllowInput] = useState("");
  const [excludeInput, setExcludeInput] = useState("");
  const [saving, setSaving] = useState(false);

  const allowApps = policy?.allow_apps ?? [];
  const excludeApps = policy?.exclude_apps ?? [];

  async function applyUpdate(nextAllow: string[], nextExclude: string[]) {
    setSaving(true);
    try {
      await onSave({ allow_apps: nextAllow, exclude_apps: nextExclude });
    } finally {
      setSaving(false);
    }
  }

  function addAllow() {
    const val = allowInput.trim();
    if (!val || allowApps.includes(val)) return;
    setAllowInput("");
    void applyUpdate([...allowApps, val], excludeApps);
  }

  function addExclude() {
    const val = excludeInput.trim();
    if (!val || excludeApps.includes(val)) return;
    setExcludeInput("");
    void applyUpdate(allowApps, [...excludeApps, val]);
  }

  return (
    <GlassCard
      title="MCP App Guard Policy"
      subtitle="Restrict coding agents to approved macOS windows"
      action={
        <div className="flex flex-wrap gap-2">
          {Object.entries(PRESETS).map(([label, preset]) => (
            <button
              key={label}
              type="button"
              disabled={saving}
              onClick={() => void applyUpdate(preset.allow_apps, preset.exclude_apps)}
              className="rounded-lg border border-black/[0.08] bg-white/80 px-2.5 py-1 text-[11px] font-medium text-gray-700 transition hover:border-[#B47B1B]/40 hover:text-[#B47B1B]"
            >
              {label}
            </button>
          ))}
        </div>
      }
    >
      <div className="grid gap-6 md:grid-cols-2">
        <div className="space-y-3">
          <div className="text-xs font-medium text-gray-800">
            Allowlist ({allowApps.length === 0 ? "All non-excluded" : allowApps.length})
          </div>
          <div className="flex gap-2">
            <input
              value={allowInput}
              onChange={(e) => setAllowInput(e.target.value)}
              placeholder="Add app (e.g. Safari)"
              className="w-full rounded-lg border border-black/[0.08] bg-[#EEF0F4] px-3 py-1.5 text-xs text-gray-900 placeholder:text-gray-400 focus:border-[#B47B1B]/50 focus:outline-none"
            />
            <button
              type="button"
              onClick={addAllow}
              className="rounded-lg border border-[#B47B1B]/35 bg-[#B47B1B]/15 px-3 py-1.5 text-xs font-semibold text-[#B47B1B] hover:bg-[#B47B1B]/25"
            >
              Add
            </button>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {allowApps.map((app) => (
              <button
                key={app}
                type="button"
                onClick={() =>
                  void applyUpdate(
                    allowApps.filter((a) => a !== app),
                    excludeApps
                  )
                }
                className="rounded-md border border-black/[0.08] bg-[#EEF0F4] px-2 py-0.5 text-xs text-gray-800 hover:border-[#C83A32]/50"
              >
                {app} &times;
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-3">
          <div className="text-xs font-medium text-gray-800">
            Excluded Apps ({excludeApps.length})
          </div>
          <div className="flex gap-2">
            <input
              value={excludeInput}
              onChange={(e) => setExcludeInput(e.target.value)}
              placeholder="Exclude app (e.g. 1Password)"
              className="w-full rounded-lg border border-black/[0.08] bg-[#EEF0F4] px-3 py-1.5 text-xs text-gray-900 placeholder:text-gray-400 focus:border-[#B47B1B]/50 focus:outline-none"
            />
            <button
              type="button"
              onClick={addExclude}
              className="rounded-lg border border-[#C83A32]/35 bg-[#C83A32]/10 px-3 py-1.5 text-xs font-semibold text-[#C83A32] hover:bg-[#C83A32]/20"
            >
              Block
            </button>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {excludeApps.map((app) => (
              <button
                key={app}
                type="button"
                onClick={() =>
                  void applyUpdate(
                    allowApps,
                    excludeApps.filter((a) => a !== app)
                  )
                }
                className="rounded-md border border-[#C83A32]/25 bg-[#C83A32]/10 px-2 py-0.5 text-xs text-[#C83A32] hover:bg-[#C83A32]/20"
              >
                {app} &times;
              </button>
            ))}
          </div>
        </div>
      </div>

      {policy?.upstream_command && (
        <div className="mt-5 rounded-xl border border-black/[0.06] bg-[#EEF0F4]/90 p-3">
          <div className="mb-1 text-[11px] uppercase tracking-wider text-gray-500">
            Wrapped Upstream Command
          </div>
          <code className="block break-all font-mono text-xs font-medium text-[#B47B1B]">
            {policy.upstream_command}
          </code>
        </div>
      )}
    </GlassCard>
  );
}
