"use client";

import { useEffect, useState } from "react";
import { GlassCard } from "../../components/GlassCard";
import { studioApi, type HealthResponse } from "../../lib/api";

export default function SettingsPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [appId, setAppId] = useState("");
  const [noteText, setNoteText] = useState("");
  const [notes, setNotes] = useState<Array<{ app: string; note: string }>>([]);

  useEffect(() => {
    studioApi.health().then(setHealth).catch(() => {});
  }, []);

  function addNote(e: React.FormEvent) {
    e.preventDefault();
    if (!appId.trim() || !noteText.trim()) return;
    setNotes((prev) => [...prev, { app: appId.trim(), note: noteText.trim() }]);
    setAppId("");
    setNoteText("");
  }

  return (
    <div className="space-y-6">
      <GlassCard
        title="Platform & Hotkey Configuration"
        subtitle="Detected host OS, safety hotkeys, and loopback endpoints"
      >
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-black/[0.06] bg-[#EEF0F4] p-3">
            <div className="text-[11px] text-[#6B7280]">Host OS</div>
            <div className="mt-1 font-mono text-sm font-semibold text-[#1D2129]">
              {health?.platform_display ?? "macOS"} ({health?.platform ?? "darwin"})
            </div>
          </div>
          <div className="rounded-xl border border-black/[0.06] bg-[#EEF0F4] p-3">
            <div className="text-[11px] text-[#6B7280]">Emergency Stop</div>
            <div className="mt-1 font-mono text-sm font-semibold text-[#C83A32]">
              {health?.stop_hotkey_label ?? "⌘⇧X"} / Double-Esc
            </div>
          </div>
          <div className="rounded-xl border border-black/[0.06] bg-[#EEF0F4] p-3">
            <div className="text-[11px] text-[#6B7280]">Push-to-Talk</div>
            <div className="mt-1 font-mono text-sm font-semibold text-[#B47B1B]">
              {health?.ptt_hotkey_label ?? "⌃Space"}
            </div>
          </div>
        </div>
      </GlassCard>

      <GlassCard
        title="Per-App Contextual Notes"
        subtitle="Works with macOS bundle IDs (com.apple.Safari) and Windows executables (msedge.exe, code.exe)"
      >
        <form onSubmit={addNote} className="flex flex-wrap gap-3">
          <input
            value={appId}
            onChange={(e) => setAppId(e.target.value)}
            placeholder="com.apple.Safari or msedge.exe / code.exe"
            className="min-w-[240px] flex-1 rounded-xl border border-black/[0.08] bg-[#EEF0F4] px-3.5 py-2 font-mono text-xs text-[#1D2129] placeholder:text-[#6B7280] focus:border-[#D9A44E] focus:outline-none"
          />
          <input
            value={noteText}
            onChange={(e) => setNoteText(e.target.value)}
            placeholder="Instruction for this app only..."
            className="min-w-[240px] flex-1 rounded-xl border border-black/[0.08] bg-[#EEF0F4] px-3.5 py-2 text-xs text-[#1D2129] placeholder:text-[#6B7280] focus:border-[#D9A44E] focus:outline-none"
          />
          <button
            type="submit"
            className="rounded-xl border border-[#D9A44E]/40 bg-[#D9A44E]/15 px-4 py-2 text-xs font-semibold text-[#B47B1B] hover:bg-[#D9A44E]/25"
          >
            Save Note
          </button>
        </form>

        {notes.length > 0 && (
          <ul className="mt-4 space-y-2">
            {notes.map((n, idx) => (
              <li
                key={`${n.app}-${idx}`}
                className="flex items-center justify-between rounded-xl border border-black/[0.06] bg-white/80 px-3.5 py-2 text-xs"
              >
                <span className="font-mono font-medium text-[#B47B1B]">{n.app}</span>
                <span className="text-[#1D2129]">{n.note}</span>
              </li>
            ))}
          </ul>
        )}
      </GlassCard>
    </div>
  );
}
