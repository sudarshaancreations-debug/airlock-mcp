import React from "react";

interface GlassCardProps {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  className?: string;
  children: React.ReactNode;
}

export function GlassCard({
  title,
  subtitle,
  action,
  className = "",
  children,
}: GlassCardProps) {
  return (
    <section
      className={`rounded-2xl border border-white/90 bg-[var(--surface-glass)] p-4 shadow-[0_8px_30px_rgba(15,23,42,0.05)] ring-1 ring-black/[0.04] backdrop-blur-md ${className}`}
    >
      {(title || action) && (
        <header className="mb-3 flex flex-wrap items-start justify-between gap-3 border-b border-black/[0.06] pb-2.5">
          <div>
            {title && (
              <h2 className="text-sm font-semibold tracking-tight text-[var(--ink-primary)]">
                {title}
              </h2>
            )}
            {subtitle && (
              <p className="mt-0.5 text-xs text-[var(--ink-secondary)]">{subtitle}</p>
            )}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}
