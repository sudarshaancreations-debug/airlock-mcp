import type { Metadata } from "next";
import { FlightdeckShell } from "../components/FlightdeckShell";
import "./globals.css";

export const metadata: Metadata = {
  title: "Airlock",
  description:
    "Luminous Apple Liquid Glass workbench for Freefall: visual click-target replay, latency profiling, teach-once tasks, and MCP guardrails.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <FlightdeckShell>{children}</FlightdeckShell>
      </body>
    </html>
  );
}
