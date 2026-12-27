"use client";

import { useEffect, useState } from "react";
import { GlassCard } from "../../components/GlassCard";
import { studioApi, type HealthResponse } from "../../lib/api";

const CATEGORIES = ["send", "delete", "pay", "password", "quit", "close"];

export default function SettingsPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [countdown, setCountdown] = useState(5);
  const [pauseOnManual, setPauseOnManual] = useState(true);
  const [tolerancePx, setTolerancePx] = useState(24);
  const [privateApp, setPrivateApp] = useState("");
  const [sttModel, setSttModel] = useState("whisper-local");
  const [spokenReplies, setSpokenReplies] = useState(false);
  const [appId, setAppId] = useState("");
  const [noteText, setNoteText] = useState("");
  const [notes, setNotes] = useState<Array<{ app_id: string; note: string }>>([]);

  useEffect(() => {
    studioApi.health().then(setHealth).catch(() => {});
    studioApi
      .getSettings()
      .then((s) => {
        if (typeof s.safety_countdown_s === "number") setCountdown(s.safety_countdown_s);
        if (typeof s.pause_on_manual_input === "boolean") setPauseOnManual(s.pause_on_manual_input);
        if (typeof s.pointer_tolerance_px === "number") setTolerancePx(s.pointer_tolerance_px);
        if (typeof s.private_app === "string") setPrivateApp(s.private_app);
        if (typeof s.stt_model === "string") setSttModel(s.stt_model);
        if (typeof s.spoken_replies === "boolean") setSpokenReplies(s.spoken_replies);
        if (Array.isArray(s.app_notes)) {
          setNotes(s.app_notes as Array<{ app_id: string; note: string }>);
        }
      })
      .catch(() => {});
  }, []);

  async function saveSetting(patch: Record<string, unknown>) {
    await studioApi.updateSettings(patch).catch(() => {});
  }

  async function addNote(e: React.FormEvent) {
    e.preventDefault();
    if (!appId.trim() || !noteText.trim()) return;
    try {
      const res = await studioApi.saveAppNote(appId.trim(), noteText.trim());
      setNotes(res.app_notes);
    } catch {
      setNotes((prev) => [...prev, { app_id: appId.trim(), note: noteText.trim() }]);
    }
    setAppId("");
    setNoteText("");
  }

  return (
    <div className="space-y-6">
      <GlassCard
        title="Platform, Safety & Pointer Controls"
        subtitle="Host OS detection, safety countdowns, and Assistive Pointer Tolerance"
        action={
          <span className="rounded-lg border border-black/[0.08] bg-[#EEF0F4] px-2.5 py-1 font-mono text-[11px] text-[#6B7280]">
            Codex CLI · Local
          </span>
        }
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
            <div className="text-[11px] text-[#6B7280]">Safety Countdown</div>
            <div className="mt-1 flex items-center gap-2">
              <input
                aria-label="Safety countdown seconds"
                type="number"
                min={1}
                max={15}
                value={countdown}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  setCountdown(val);
                  void saveSetting({ safety_countdown_s: val });
                }}
                className="w-16 rounded border border-black/[0.08] bg-white px-2 py-0.5 font-mono text-xs text-[#1D2129] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60"
              />
              <span className="text-xs text-[#6B7280]">sec ({CATEGORIES.join(", ")})</span>
            </div>
          </div>
        </div>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <label className="flex items-center justify-between rounded-xl border border-black/[0.06] bg-white/80 px-4 py-3 text-xs">
            <span className="font-medium text-[#1D2129]">Pause on Manual Input</span>
            <input
              type="checkbox"
              checked={pauseOnManual}
              onChange={(e) => {
                setPauseOnManual(e.target.checked);
                void saveSetting({ pause_on_manual_input: e.target.checked });
              }}
            />
          </label>
          <div className="flex items-center justify-between rounded-xl border border-black/[0.06] bg-white/80 px-4 py-3 text-xs">
            <span className="font-medium text-[#1D2129]">
              Pointer Tolerance ({tolerancePx} px)
            </span>
            <input
              aria-label="Assistive pointer tolerance pixels"
              type="range"
              min={8}
              max={64}
              value={tolerancePx}
              onChange={(e) => {
                const val = Number(e.target.value);
                setTolerancePx(val);
                void saveSetting({ pointer_tolerance_px: val });
              }}
            />
          </div>
        </div>
      </GlassCard>

      <GlassCard
        title="Voice, STT & Privacy"
        subtitle="Loopback whisper-local, opt-in Parakeet/Multilingual, and Private Mode"
        action={
          <span className="rounded-lg border border-[#D9A44E]/40 bg-[#D9A44E]/15 px-2.5 py-0.5 font-mono text-[10px] text-[#B47B1B]">
            Realtime Live: Preview
          </span>
        }
      >
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-1">
            <label htmlFor="stt-model-select" className="text-[11px] text-[#4B5563]">
              STT Model
            </label>
            <select
              id="stt-model-select"
              value={sttModel}
              onChange={(e) => {
                setSttModel(e.target.value);
                void saveSetting({ stt_model: e.target.value });
              }}
              className="w-full rounded-xl border border-black/[0.08] bg-[#EEF0F4] px-3 py-2 font-mono text-xs text-[#1D2129] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60"
            >
              <option value="whisper-local">whisper-local (loopback)</option>
              <option value="parakeet:v3">parakeet:v3 (opt-in)</option>
              <option value="multilingual">multilingual (opt-in)</option>
            </select>
          </div>
          <div className="space-y-1">
            <label htmlFor="private-app-input" className="text-[11px] text-[#4B5563]">
              Private Mode Single App
            </label>
            <input
              id="private-app-input"
              value={privateApp}
              onChange={(e) => {
                setPrivateApp(e.target.value);
                void saveSetting({ private_app: e.target.value });
              }}
              placeholder="e.g. Notes or msedge.exe"
              className="w-full rounded-xl border border-black/[0.08] bg-[#EEF0F4] px-3 py-2 font-mono text-xs text-[#1D2129] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60"
            />
          </div>
          <label className="flex items-center justify-between self-end rounded-xl border border-black/[0.06] bg-white/80 px-3.5 py-2 text-xs">
            <span className="text-[#1D2129]">Spoken Replies (TTS)</span>
            <input
              type="checkbox"
              checked={spokenReplies}
              onChange={(e) => {
                setSpokenReplies(e.target.checked);
                void saveSetting({ spoken_replies: e.target.checked });
              }}
            />
          </label>
        </div>
      </GlassCard>

      <GlassCard
        title="Per-App Contextual Notes"
        subtitle="Works with macOS bundle IDs (com.apple.Safari) and Windows executables (msedge.exe, code.exe)"
      >
        <form onSubmit={(e) => void addNote(e)} className="flex flex-wrap gap-3">
          <input
            aria-label="App identifier or executable"
            value={appId}
            onChange={(e) => setAppId(e.target.value)}
            placeholder="com.apple.Safari or msedge.exe / code.exe"
            className="min-w-0 w-full flex-1 rounded-xl border border-black/[0.08] bg-[var(--surface-well)] px-3.5 py-2 font-mono text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-secondary)] focus-visible:border-[#8A5B10] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/40 sm:w-auto sm:min-w-[220px]"
          />
          <input
            aria-label="Contextual instruction note"
            value={noteText}
            onChange={(e) => setNoteText(e.target.value)}
            placeholder="Instruction for this app only..."
            className="min-w-0 w-full flex-1 rounded-xl border border-black/[0.08] bg-[var(--surface-well)] px-3.5 py-2 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-secondary)] focus-visible:border-[#8A5B10] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/40 sm:w-auto sm:min-w-[220px]"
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
                key={`${n.app_id}-${idx}`}
                className="flex items-center justify-between rounded-xl border border-black/[0.06] bg-white/80 px-3.5 py-2 text-xs"
              >
                <span className="font-mono font-medium text-[#B47B1B]">{n.app_id}</span>
                <span className="text-[#1D2129]">{n.note}</span>
              </li>
            ))}
          </ul>
        )}
      </GlassCard>
    </div>
  );
}
