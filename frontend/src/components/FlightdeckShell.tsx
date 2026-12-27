"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import React, { useEffect, useRef, useState } from "react";
import { connectLiveSocket, studioApi } from "../lib/api";
import { RuntimeSwitcher } from "./RuntimeSwitcher";

const NAV_ITEMS = [
  { href: "/", label: "Live Monitor" },
  { href: "/replay", label: "Replay & Latency" },
  { href: "/tasks", label: "Tasks" },
  { href: "/macros", label: "Macro Library" },
  { href: "/mcp", label: "MCP Guard" },
  { href: "/settings", label: "Settings" },
];

export function FlightdeckShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [halted, setHalted] = useState(false);
  const [platformDisplay, setPlatformDisplay] = useState("macOS");
  const [stopHotkey, setStopHotkey] = useState("⌘⇧X");
  const [safetyPrompt, setSafetyPrompt] = useState<{
    action: string;
    category: string;
    remaining: number;
  } | null>(null);
  const lastEscRef = useRef<number>(0);

  useEffect(() => {
    if (typeof navigator !== "undefined" && /Win/i.test(navigator.platform)) {
      setPlatformDisplay("Windows");
      setStopHotkey("Ctrl+Shift+X");
    }
    studioApi
      .health()
      .then((h) => {
        setHalted(Boolean(h.halted));
        if (h.platform_display) setPlatformDisplay(h.platform_display);
        if (h.stop_hotkey_label) setStopHotkey(h.stop_hotkey_label);
      })
      .catch(() => {});

    const ws = connectLiveSocket((msg) => {
      if (msg.type === "emergency_stop") setHalted(true);
      if (msg.type === "emergency_stop_reset") setHalted(false);
      if (msg.type === "safety_confirm") {
        setSafetyPrompt({
          action: String(msg.action ?? "Sensitive action"),
          category: String(msg.category ?? "risky"),
          remaining: Number(msg.countdown_s ?? 5),
        });
      }
    });
    return () => ws.close();
  }, []);

  useEffect(() => {
    if (!safetyPrompt || safetyPrompt.remaining <= 0) return;
    const timer = setTimeout(() => {
      setSafetyPrompt((prev) =>
        prev ? { ...prev, remaining: Math.max(0, prev.remaining - 1) } : null
      );
    }, 1000);
    return () => clearTimeout(timer);
  }, [safetyPrompt]);

  async function triggerStop() {
    setHalted(true);
    try {
      await studioApi.emergencyStop();
    } catch {
      // keep halted UI state
    }
  }

  async function handleReset() {
    try {
      await studioApi.resetEmergencyStop();
      setHalted(false);
    } catch {
      // ignore if backend offline
    }
  }

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === "x") {
        e.preventDefault();
        void triggerStop();
        return;
      }
      if (e.key === "Escape") {
        const now = Date.now();
        if (now - lastEscRef.current < 450) {
          e.preventDefault();
          void triggerStop();
          lastEscRef.current = 0;
        } else {
          lastEscRef.current = now;
        }
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <div className="min-h-screen bg-transparent text-gray-900 antialiased selection:bg-[#B47B1B]/15 selection:text-[#B47B1B]">
      {/* Top Luminous Liquid Glass Header */}
      <header className="sticky top-0 z-40 border-b border-black/[0.06] bg-white/75 backdrop-blur-[48px]">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-3 px-4 py-2.5">
          <div className="flex items-center gap-3">
            <span
              className={`h-2.5 w-2.5 rounded-full ${
                halted ? "bg-[#C83A32]" : "bg-[#B47B1B]"
              }`}
            />
            <span className="text-sm font-semibold tracking-tight text-gray-900">
              Airlock
            </span>
            <span className="rounded-md border border-black/[0.08] bg-[#EEF0F4] px-2 py-0.5 font-mono text-[10px] text-gray-600">
              {platformDisplay} · v1.1.0
            </span>
          </div>

          <div className="flex items-center gap-3">
            <RuntimeSwitcher />
            <button
              type="button"
              onClick={() => void triggerStop()}
              className="rounded-xl border border-[#C83A32]/70 bg-[#C83A32] px-3.5 py-1.5 font-mono text-xs font-semibold text-white shadow-sm transition hover:bg-[#b2322b]"
            >
              STOP ({stopHotkey})
            </button>
          </div>
        </div>

        {halted && (
          <div className="border-t border-[#C83A32]/25 bg-[#C83A32]/10 px-6 py-2.5 backdrop-blur-[48px]">
            <div className="mx-auto flex max-w-7xl items-center justify-between text-xs">
              <span className="font-medium text-[#991B1B]">
                Execution Halted — Emergency Stop Active
              </span>
              <button
                type="button"
                onClick={() => void handleReset()}
                className="rounded-lg border border-black/[0.1] bg-white/90 px-3 py-1 font-medium text-gray-800 hover:border-[#B47B1B]/50 hover:text-[#B47B1B]"
              >
                Reset
              </button>
            </div>
          </div>
        )}
      </header>

      {/* Main Bento Layout */}
      <div className="mx-auto flex max-w-[1400px] flex-col gap-4 px-4 py-4 md:flex-row">
        <aside className="flex shrink-0 flex-col justify-between rounded-2xl border border-black/[0.06] bg-white/75 p-3 shadow-[0_8px_30px_rgba(15,23,42,0.05)] backdrop-blur-[48px] md:w-48">
          <nav className="flex flex-row gap-1 md:flex-col">
            {NAV_ITEMS.map((item) => {
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`rounded-xl border px-3 py-1.5 text-sm font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60 ${
                    active
                      ? "border-[#D9A44E]/40 bg-[#D9A44E]/15 text-[#8A5B10]"
                      : "border-transparent text-[var(--ink-secondary)] hover:border-black/[0.06] hover:bg-white/80 hover:text-[var(--ink-primary)]"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <div className="mt-4 hidden rounded-xl border border-black/[0.06] bg-[#EEF0F4]/80 p-2.5 text-[11px] text-gray-600 md:block">
            <div className="flex items-center justify-between">
              <span>API</span>
              <span className="font-mono font-medium text-[#B47B1B]">
                127.0.0.1:8787
              </span>
            </div>
            <div className="mt-1 flex items-center justify-between">
              <span>Safety</span>
              <span className="font-mono font-medium text-gray-800">
                {halted ? "HALTED" : "ARMED"}
              </span>
            </div>
          </div>
        </aside>

        <main className="min-w-0 flex-1 space-y-4">{children}</main>
      </div>

      {safetyPrompt && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Safety confirmation required"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/20 p-4 backdrop-blur-sm"
        >
          <div className="w-full max-w-md rounded-2xl border border-white/90 bg-white/90 p-5 shadow-2xl backdrop-blur-[48px]">
            <h2 className="text-sm font-semibold text-[#1D2129]">
              Confirm Sensitive Action ({safetyPrompt.category})
            </h2>
            <p className="mt-1.5 text-xs text-[#4B5563]">
              Airlock flagged <span className="font-mono font-medium">{safetyPrompt.action}</span>.
              {safetyPrompt.remaining > 0
                ? ` Wait ${safetyPrompt.remaining}s or cancel immediately.`
                : " Ready to confirm or cancel."}
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => {
                  setSafetyPrompt(null);
                  void triggerStop();
                }}
                className="rounded-xl border border-[#C83A32]/60 bg-[#C83A32] px-3.5 py-1.5 text-xs font-semibold text-white"
              >
                Cancel &amp; Stop
              </button>
              <button
                type="button"
                disabled={safetyPrompt.remaining > 0}
                onClick={() => setSafetyPrompt(null)}
                className="rounded-xl border border-[#D9A44E]/45 bg-[#D9A44E]/15 px-3.5 py-1.5 text-xs font-semibold text-[#8A5B10] disabled:opacity-40"
              >
                Proceed
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
