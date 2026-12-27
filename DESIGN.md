# Airlock Design System (Luminous Apple Liquid Glass)

- **Mode:** Operate (high-precision desktop workbench, daylight light mode only)
- **Surface Tokens (`frontend/src/app/globals.css`):**
  - `--surface-backdrop`: `#F5F6F8`
  - `--surface-glass`: `rgba(255, 255, 255, 0.78)` (`backdrop-blur-md` on inner cards, `backdrop-blur-[48px]` on primary shell header/sidebar & modals)
  - `--surface-well`: `#EEF0F4`
- **Typography & Ink:**
  - `--ink-primary`: `#1D2129`
  - `--ink-secondary`: `#4B5563` (WCAG AA ≥ 4.5:1)
  - Sans: `'Segoe UI Variable', 'Segoe UI', 'SF Pro Display', -apple-system, 'Inter', sans-serif`
  - Mono: `'Cascadia Mono', 'SF Mono', ui-monospace, monospace` (`tabular-nums` for latencies & coordinates)
- **Semantic Accents:**
  - `--accent-gold`: `#D9A44E` (fills, borders, active reticles)
  - `--accent-gold-ink`: `#8A5B10` (WCAG AA ≥ 4.6:1 for small text/badges)
  - `--accent-crimson`: `#C83A32` (strictly reserved for STOP, halted, blocked, failed states)
