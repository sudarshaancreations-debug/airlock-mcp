"use client";

import { useEffect, useState } from "react";
import { GlassCard } from "../../components/GlassCard";
import { McpPolicyPanel } from "../../components/McpPolicyPanel";
import {
  studioApi,
  type McpAuditLog,
  type McpPolicyState,
} from "../../lib/api";

export default function McpGuardPage() {
  const [policy, setPolicy] = useState<McpPolicyState | null>(null);
  const [logs, setLogs] = useState<McpAuditLog[]>([]);

  async function refresh() {
    const [p, a] = await Promise.all([
      studioApi.getMcpPolicy(),
      studioApi.getMcpAudit(),
    ]);
    setPolicy(p);
    setLogs(a.logs);
  }

  useEffect(() => {
    void refresh().catch(() => {});
  }, []);

  async function handleSave(next: {
    allow_apps: string[];
    exclude_apps: string[];
  }) {
    const updated = await studioApi.updateMcpPolicy(next);
    setPolicy(updated);
  }

  return (
    <div className="space-y-6">
      <McpPolicyPanel policy={policy} onSave={handleSave} />

      <GlassCard
        title="MCP Tool Audit Log"
        subtitle="Allowed and blocked window/tool calls enforced by McpGuard"
      >
        {logs.length === 0 ? (
          <p className="py-6 text-center text-xs text-gray-500">
            No MCP tool calls audited yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-black/[0.08] text-gray-500">
                <tr>
                  <th className="py-2 pr-4">Tool</th>
                  <th className="py-2 pr-4">Target App</th>
                  <th className="py-2 pr-4">Decision</th>
                  <th className="py-2">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.06]">
                {logs.map((row) => (
                  <tr key={row.id}>
                    <td className="py-2.5 pr-4 font-mono text-gray-900">
                      {row.tool_name}
                    </td>
                    <td className="py-2.5 pr-4 text-gray-600">
                      {row.target_app ?? "—"}
                    </td>
                    <td className="py-2.5 pr-4">
                      <span
                        className={`rounded px-2 py-0.5 font-mono text-[10px] uppercase ${
                          row.allowed
                            ? "bg-[#B47B1B]/15 text-[#B47B1B]"
                            : "bg-[#C83A32]/15 text-[#C83A32]"
                        }`}
                      >
                        {row.allowed ? "allowed" : "blocked"}
                      </span>
                    </td>
                    <td className="py-2.5 text-gray-600">{row.reason ?? "ok"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </GlassCard>
    </div>
  );
}
