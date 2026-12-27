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
              aria-label="Allowed app name"
              value={allowInput}
              onChange={(e) => setAllowInput(e.target.value)}
              placeholder="Add app (e.g. Safari)"
              className="w-full rounded-lg border border-black/[0.08] bg-[var(--surface-well)] px-3 py-1.5 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-secondary)] focus-visible:border-[#8A5B10] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/40"
            />
            <button
              type="button"
              onClick={addAllow}
              className="min-h-[32px] rounded-lg border border-[#D9A44E]/45 bg-[#D9A44E]/15 px-3 py-1.5 text-xs font-semibold text-[#8A5B10] hover:bg-[#D9A44E]/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60"
            >
              Add
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {allowApps.map((app) => (
              <button
                key={app}
                type="button"
                aria-label={`Remove ${app} from allowlist`}
                onClick={() =>
                  void applyUpdate(
                    allowApps.filter((a) => a !== app),
                    excludeApps
                  )
                }
                className="min-h-[32px] rounded-md border border-black/[0.08] bg-[var(--surface-well)] px-2.5 py-1 text-xs text-[var(--ink-primary)] hover:border-[#C83A32]/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60"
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
              aria-label="Excluded app name"
              value={excludeInput}
              onChange={(e) => setExcludeInput(e.target.value)}
              placeholder="Exclude app (e.g. 1Password)"
              className="w-full rounded-lg border border-black/[0.08] bg-[var(--surface-well)] px-3 py-1.5 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-secondary)] focus-visible:border-[#8A5B10] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/40"
            />
            <button
              type="button"
              onClick={addExclude}
              className="min-h-[32px] rounded-lg border border-[#C83A32]/35 bg-[#C83A32]/10 px-3 py-1.5 text-xs font-semibold text-[#A62821] hover:bg-[#C83A32]/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C83A32]/60"
            >
              Block
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {excludeApps.map((app) => (
              <button
                key={app}
                type="button"
                aria-label={`Unblock ${app}`}
                onClick={() =>
                  void applyUpdate(
                    allowApps,
                    excludeApps.filter((a) => a !== app)
                  )
                }
                className="min-h-[32px] rounded-md border border-[#C83A32]/25 bg-[#C83A32]/10 px-2.5 py-1 text-xs text-[#A62821] hover:bg-[#C83A32]/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C83A32]/60"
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
