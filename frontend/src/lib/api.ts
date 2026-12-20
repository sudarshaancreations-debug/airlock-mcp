export const API_BASE =
  typeof window !== "undefined" && window.location.port !== "3000"
    ? window.location.origin
    : "http://127.0.0.1:8787";
export const WS_BASE =
  typeof window !== "undefined" && window.location.port !== "3000"
    ? `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`
    : "ws://127.0.0.1:8787";

export type RunMode = "dry-run" | "background" | "drive" | "guide";

export interface HealthResponse {
  status: string;
  halted: boolean;
  mode: RunMode;
  provider: string;
  demo_mode: boolean;
  platform?: "darwin" | "win32" | "linux";
  platform_display?: string;
  stop_hotkey_label?: string;
  ptt_hotkey_label?: string;
  default_excluded_apps?: string[];
}

export interface RuntimeConfig {
  provider: string;
  mode: RunMode;
  halted: boolean;
  platform?: "darwin" | "win32" | "linux";
  platform_display?: string;
  stop_hotkey_label?: string;
  ptt_hotkey_label?: string;
  default_excluded_apps?: string[];
}

export interface SessionSummary {
  id: string;
  started_at: string;
  ended_at?: string | null;
  mode: string;
  provider: string;
  status: string;
  total_steps: number;
}

export interface ActionEventRow {
  id: string;
  session_id: string;
  step_index: number;
  timestamp_ms: number;
  action_type: string;
  target: string;
  payload: Record<string, unknown>;
  capture_ms: number;
  observation_ms?: number;
  transport_ms?: number;
  inference_ms: number;
  execution_ms: number;
  dispatch_ms?: number;
  app_response_ms?: number;
  feedback_ms?: number;
  total_ms: number;
  status: string;
}

export interface LatencySummary {
  session_id: string;
  event_count: number;
  avg_capture_ms: number;
  avg_observation_ms?: number;
  avg_transport_ms?: number;
  avg_inference_ms: number;
  avg_execution_ms: number;
  avg_dispatch_ms?: number;
  avg_app_response_ms?: number;
  avg_feedback_ms?: number;
  p50_total_ms: number;
  p95_total_ms: number;
}

export interface MacroStepItem {
  id: string;
  action: string;
  target: string;
  coordinates?: number[];
  text?: string;
  keys?: string[];
  timeout_ms: number;
}

export interface MacroItem {
  name: string;
  path: string;
  target_app?: string | null;
  mode: string;
  step_count: number;
  description: string;
  steps: MacroStepItem[];
  yaml: string;
}

export interface MacroRunStepResult {
  step_id: string;
  action: string;
  mode_used: "deterministic" | "llm_fallback" | "halted";
  ok: boolean;
  drifted: boolean;
  latency_ms: number;
  details: Record<string, unknown>;
}

export interface MacroRunResult {
  macro_name: string;
  ok: boolean;
  halted: boolean;
  total_steps: number;
  fallback_count: number;
  total_latency_ms: number;
  steps: MacroRunStepResult[];
}

export interface McpPolicyState {
  allow_apps: string[];
  exclude_apps: string[];
  redact_titles: boolean;
  upstream_command: string;
}

export interface McpAuditLog {
  id: number;
  timestamp_ms: number;
  tool_name: string;
  target_app: string | null;
  allowed: boolean;
  reason: string | null;
}

export type TaskStatus =
  | "needs_teaching"
  | "recording"
  | "ready"
  | "running"
  | "completed"
  | "failed"
  | "halted";

export interface TaskStepItem {
  id: string;
  task_id: string;
  step_index: number;
  action_type: string;
  target: string;
  payload: Record<string, unknown>;
  status: string;
}

export interface TaskItem {
  id: string;
  title: string;
  description: string;
  target_app: string;
  macro_path?: string | null;
  status: TaskStatus;
  order_index: number;
  created_at: string;
  last_run_at?: string | null;
  error_message?: string | null;
  steps: TaskStepItem[];
}

export interface ProviderComparison {
  provider: string;
  sessions: number;
  avg_capture_ms: number;
  avg_inference_ms: number;
  avg_execution_ms: number;
  avg_p50_ms: number;
  avg_p95_ms: number;
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${await res.text()}`);
  }
  return (await res.json()) as T;
}

export const studioApi = {
  health: () => fetchJson<HealthResponse>("/api/health"),
  emergencyStop: () =>
    fetchJson<{ type: string; halted: boolean; timestamp: string }>(
      "/api/emergency-stop",
      { method: "POST" }
    ),
  resetEmergencyStop: () =>
    fetchJson<{ type: string; halted: boolean; timestamp: string }>(
      "/api/emergency-stop/reset",
      { method: "POST" }
    ),
  getRuntimeConfig: () => fetchJson<RuntimeConfig>("/api/runtime/config"),
  updateRuntimeConfig: (config: { provider: string; mode: RunMode }) =>
    fetchJson<RuntimeConfig>("/api/runtime/config", {
      method: "PUT",
      body: JSON.stringify(config),
    }),
  listSessions: () => fetchJson<{ sessions: SessionSummary[] }>("/api/sessions"),
  compareSessions: () =>
    fetchJson<{ providers: ProviderComparison[] }>("/api/sessions/compare"),
  getSession: (id: string) =>
    fetchJson<{
      session: SessionSummary;
      summary: LatencySummary;
      events: ActionEventRow[];
    }>(`/api/sessions/${id}`),
  runDemoSession: (mode: RunMode, text = "open Notes and search airlock") =>
    fetchJson<{
      session_id: string;
      summary: LatencySummary;
      events: Array<Record<string, unknown>>;
    }>("/api/sessions/demo", {
      method: "POST",
      body: JSON.stringify({ mode, text }),
    }),
  listMacros: () => fetchJson<{ macros: MacroItem[] }>("/api/macros"),
  exportMacro: (name: string, fmt: "shell" | "powershell" | "raycast") =>
    fetchJson<{ name: string; format: string; script: string }>(
      `/api/macros/${encodeURIComponent(name)}/export?fmt=${fmt}`
    ),
  runMacro: (name: string, opts: { dry_run: boolean; simulate_drift?: boolean }) =>
    fetchJson<MacroRunResult>(`/api/macros/${encodeURIComponent(name)}/run`, {
      method: "POST",
      body: JSON.stringify({
        dry_run: opts.dry_run,
        simulate_drift: Boolean(opts.simulate_drift),
      }),
    }),
  listTasks: () => fetchJson<{ tasks: TaskItem[] }>("/api/tasks"),
  createTask: (input: { title: string; description?: string; target_app?: string }) =>
    fetchJson<{ task: TaskItem }>("/api/tasks", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  deleteTask: (taskId: string) =>
    fetchJson<{ deleted: boolean }>(`/api/tasks/${encodeURIComponent(taskId)}`, {
      method: "DELETE",
    }),
  teachTask: (taskId: string) =>
    fetchJson<{ task: TaskItem }>(`/api/tasks/${encodeURIComponent(taskId)}/teach`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  startTeaching: (taskId: string) =>
    fetchJson<{ task: TaskItem }>(
      `/api/tasks/${encodeURIComponent(taskId)}/teach/start`,
      { method: "POST" }
    ),
  addTeachStep: (
    taskId: string,
    step: { action_type: string; target: string; payload?: Record<string, unknown> }
  ) =>
    fetchJson<{ task: TaskItem }>(
      `/api/tasks/${encodeURIComponent(taskId)}/teach/step`,
      {
        method: "POST",
        body: JSON.stringify(step),
      }
    ),
  finishTeaching: (taskId: string) =>
    fetchJson<{ task: TaskItem }>(
      `/api/tasks/${encodeURIComponent(taskId)}/teach/finish`,
      {
        method: "POST",
        body: JSON.stringify({}),
      }
    ),
  runTask: (taskId: string, dryRun = true) =>
    fetchJson<{ task: TaskItem; result: MacroRunResult | null }>(
      `/api/tasks/${encodeURIComponent(taskId)}/run`,
      {
        method: "POST",
        body: JSON.stringify({ dry_run: dryRun }),
      }
    ),
  runTaskQueue: (dryRun = true) =>
    fetchJson<{ outcomes: Array<{ task: TaskItem; result: MacroRunResult | null }> }>(
      "/api/tasks/queue/run",
      {
        method: "POST",
        body: JSON.stringify({ dry_run: dryRun }),
      }
    ),
  getMcpPolicy: () => fetchJson<McpPolicyState>("/api/mcp/policy"),
  updateMcpPolicy: (policy: {
    allow_apps: string[];
    exclude_apps: string[];
    redact_titles?: boolean;
  }) =>
    fetchJson<McpPolicyState>("/api/mcp/policy", {
      method: "PUT",
      body: JSON.stringify(policy),
    }),
  getMcpAudit: () => fetchJson<{ logs: McpAuditLog[] }>("/api/mcp/audit"),
  getSettings: () => fetchJson<Record<string, unknown>>("/api/settings"),
  updateSettings: (payload: Record<string, unknown>) =>
    fetchJson<Record<string, unknown>>("/api/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  saveAppNote: (app_id: string, note: string) =>
    fetchJson<{ app_notes: Array<{ app_id: string; note: string }> }>(
      "/api/settings/notes",
      {
        method: "POST",
        body: JSON.stringify({ app_id, note }),
      }
    ),
};

export function connectLiveSocket(
  onMessage: (payload: Record<string, unknown>) => void,
  onStatus?: (connected: boolean) => void
): WebSocket {
  const ws = new WebSocket(`${WS_BASE}/ws/live`);
  ws.onopen = () => onStatus?.(true);
  ws.onclose = () => onStatus?.(false);
  ws.onerror = () => onStatus?.(false);
  ws.onmessage = (ev) => {
    try {
      onMessage(JSON.parse(ev.data) as Record<string, unknown>);
    } catch {
      // ignore malformed frames
    }
  };
  return ws;
}
