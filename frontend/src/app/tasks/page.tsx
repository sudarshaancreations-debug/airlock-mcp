"use client";

import { useEffect, useState } from "react";
import { GlassCard } from "../../components/GlassCard";
import { studioApi, type TaskItem, type TaskStatus } from "../../lib/api";

function statusBadge(status: TaskStatus) {
  if (status === "halted" || status === "failed") {
    return "border-[#C83A32]/35 bg-[#C83A32]/10 text-[#C83A32]";
  }
  if (status === "ready" || status === "completed" || status === "running") {
    return "border-[#B47B1B]/35 bg-[#B47B1B]/12 text-[#B47B1B]";
  }
  return "border-black/[0.08] bg-[#EEF0F4] text-[#6B7280]";
}

export default function TasksPage() {
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [targetApp, setTargetApp] = useState("Notes");
  const [stepAction, setStepAction] = useState("click");
  const [stepTarget, setStepTarget] = useState("Notes:Search");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [runningQueue, setRunningQueue] = useState(false);

  async function refresh(keepSelection = true) {
    const res = await studioApi.listTasks();
    setTasks(res.tasks);
    if (!keepSelection || !selectedId) {
      setSelectedId(res.tasks[0]?.id ?? null);
    } else if (selectedId && !res.tasks.some((t) => t.id === selectedId)) {
      setSelectedId(res.tasks[0]?.id ?? null);
    }
  }

  useEffect(() => {
    void refresh(false).catch(() => {});
  }, []);

  const selectedTask = tasks.find((t) => t.id === selectedId) ?? tasks[0] ?? null;

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    const created = await studioApi.createTask({
      title: title.trim(),
      description: title.trim(),
      target_app: targetApp.trim() || "Notes",
    });
    setTitle("");
    await refresh(false);
    setSelectedId(created.task.id);
  }

  async function handleAutoTeach(taskId: string) {
    setBusyId(taskId);
    try {
      await studioApi.teachTask(taskId);
      await refresh(true);
    } finally {
      setBusyId(null);
    }
  }

  async function handleStartTeach(taskId: string) {
    setBusyId(taskId);
    try {
      await studioApi.startTeaching(taskId);
      await refresh(true);
    } finally {
      setBusyId(null);
    }
  }

  async function handleAddStep(taskId: string) {
    setBusyId(taskId);
    try {
      await studioApi.addTeachStep(taskId, {
        action_type: stepAction,
        target: stepTarget,
        payload: stepAction === "click" ? { coordinates: [720, 148] } : {},
      });
      await refresh(true);
    } finally {
      setBusyId(null);
    }
  }

  async function handleFinishTeach(taskId: string) {
    setBusyId(taskId);
    try {
      await studioApi.finishTeaching(taskId);
      await refresh(true);
    } finally {
      setBusyId(null);
    }
  }

  async function handleRun(taskId: string) {
    setBusyId(taskId);
    try {
      await studioApi.runTask(taskId, true);
      await refresh(true);
    } finally {
      setBusyId(null);
    }
  }

  async function handleRunQueue() {
    setRunningQueue(true);
    try {
      await studioApi.runTaskQueue(true);
      await refresh(true);
    } finally {
      setRunningQueue(false);
    }
  }

  async function handleDelete(taskId: string) {
    await studioApi.deleteTask(taskId);
    await refresh(false);
  }

  return (
    <div className="space-y-4">
      <GlassCard
        title="Teach-Once Autonomous Task Manager"
        subtitle="Create a task, teach it step-by-step or record automatically, and run the autonomous queue"
        action={
          <button
            type="button"
            disabled={runningQueue || tasks.length === 0}
            onClick={() => void handleRunQueue()}
            className="rounded-xl border border-[#D9A44E]/40 bg-[#D9A44E]/15 px-4 py-1.5 text-xs font-semibold text-[#B47B1B] hover:bg-[#D9A44E]/25 disabled:opacity-50"
          >
            {runningQueue ? "Running Queue..." : "Run Ready Queue"}
          </button>
        }
      >
        <form onSubmit={(e) => void handleCreate(e)} className="flex flex-wrap gap-3">
          <input
            aria-label="Task description"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Describe task (e.g. Open Notes and search quarterly goals)"
            className="min-w-0 w-full flex-1 rounded-xl border border-black/[0.08] bg-[var(--surface-well)] px-3.5 py-2 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-secondary)] focus-visible:border-[#8A5B10] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/40 sm:w-auto sm:min-w-[240px]"
          />
          <input
            aria-label="Target application"
            value={targetApp}
            onChange={(e) => setTargetApp(e.target.value)}
            placeholder="Target App"
            className="w-full rounded-xl border border-black/[0.08] bg-[var(--surface-well)] px-3.5 py-2 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-secondary)] focus-visible:border-[#8A5B10] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/40 sm:w-36"
          />
          <button
            type="submit"
            className="rounded-xl border border-black/[0.1] bg-white px-4 py-2 text-xs font-medium text-[#1D2129] hover:border-[#D9A44E] hover:text-[#B47B1B]"
          >
            Add Task
          </button>
        </form>
      </GlassCard>

      {/* Two-Column Layout: Task Queue (Left) + Step-by-Step Teaching & Live Inspector (Right) */}
      <div className="grid gap-4 lg:grid-cols-2">
        <GlassCard title={`Task Queue (${tasks.length})`}>
          {tasks.length === 0 ? (
            <p className="py-8 text-center text-xs text-[#6B7280]">
              No tasks queued yet. Add a task above to begin teaching.
            </p>
          ) : (
            <div className="space-y-2.5">
              {tasks.map((task) => {
                const active = selectedTask?.id === task.id;
                return (
                  <div
                    key={task.id}
                    className={`rounded-xl border p-3.5 transition ${
                      active
                        ? "border-[#D9A44E]/60 bg-[#D9A44E]/10"
                        : "border-black/[0.06] bg-white/80 hover:border-black/[0.12]"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => setSelectedId(task.id)}
                      className="flex w-full items-center justify-between gap-2 rounded-lg text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60"
                    >
                      <div className="flex items-center gap-2">
                        <span
                          className={`rounded-md border px-2 py-0.5 font-mono text-[10px] uppercase ${statusBadge(task.status)}`}
                        >
                          {task.status}
                        </span>
                        <span className="text-sm font-medium text-[#1D2129]">
                          {task.title}
                        </span>
                      </div>
                      <span className="font-mono text-[11px] text-[#4B5563]">
                        [{task.target_app}]
                      </span>
                    </button>

                    {task.error_message && (
                      <p className="mt-2 font-mono text-xs text-[#C83A32]">
                        {task.error_message}
                      </p>
                    )}

                    <div className="mt-3 flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={busyId === task.id}
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleAutoTeach(task.id);
                        }}
                        className="rounded-lg border border-black/[0.08] bg-[#EEF0F4] px-2.5 py-1 text-[11px] font-medium text-[#1D2129] hover:border-[#D9A44E]"
                      >
                        Auto-Teach
                      </button>
                      <button
                        type="button"
                        disabled={busyId === task.id || !task.macro_path}
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleRun(task.id);
                        }}
                        className="rounded-lg border border-[#D9A44E]/40 bg-[#D9A44E]/15 px-2.5 py-1 text-[11px] font-semibold text-[#B47B1B] disabled:opacity-40"
                      >
                        Run (Dry-Run)
                      </button>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleDelete(task.id);
                        }}
                        className="rounded-lg border border-black/[0.08] px-2.5 py-1 text-[11px] text-[#6B7280] hover:border-[#C83A32] hover:text-[#C83A32]"
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </GlassCard>

        <GlassCard
          title="Step-by-Step Teaching & Live Inspector"
          subtitle={
            selectedTask
              ? `Inspecting: ${selectedTask.title}`
              : "Select a task from the queue"
          }
        >
          {!selectedTask ? (
            <p className="py-8 text-center text-xs text-[#6B7280]">
              Select a task on the left to record or inspect its steps.
            </p>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busyId === selectedTask.id}
                  onClick={() => void handleStartTeach(selectedTask.id)}
                  className="rounded-lg border border-black/[0.08] bg-[#EEF0F4] px-3 py-1.5 text-xs font-medium text-[#1D2129] hover:border-[#D9A44E]"
                >
                  1. Start Teaching
                </button>
                <button
                  type="button"
                  disabled={busyId === selectedTask.id}
                  onClick={() => void handleFinishTeach(selectedTask.id)}
                  className="rounded-lg border border-[#D9A44E]/40 bg-[#D9A44E]/15 px-3 py-1.5 text-xs font-semibold text-[#B47B1B]"
                >
                  3. Finish &amp; Compile YAML
                </button>
              </div>

              <div className="flex flex-wrap gap-2 rounded-xl border border-black/[0.06] bg-[#EEF0F4]/80 p-3">
                <select
                  aria-label="Step action type"
                  value={stepAction}
                  onChange={(e) => setStepAction(e.target.value)}
                  className="rounded-lg border border-black/[0.08] bg-white px-2.5 py-1.5 font-mono text-xs text-[#1D2129] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60"
                >
                  <option value="click">click</option>
                  <option value="type">type</option>
                  <option value="press">press</option>
                  <option value="wait">wait</option>
                </select>
                <input
                  aria-label="Step target"
                  value={stepTarget}
                  onChange={(e) => setStepTarget(e.target.value)}
                  placeholder="Target (e.g. Notes:Search)"
                  className="min-w-0 flex-1 rounded-lg border border-black/[0.08] bg-white px-2.5 py-1.5 font-mono text-xs text-[#1D2129] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8A5B10]/60"
                />
                <button
                  type="button"
                  disabled={busyId === selectedTask.id}
                  onClick={() => void handleAddStep(selectedTask.id)}
                  className="rounded-lg border border-black/[0.1] bg-white px-3 py-1.5 text-xs font-medium text-[#1D2129] hover:border-[#D9A44E]"
                >
                  2. Capture Step
                </button>
              </div>

              <div>
                <div className="mb-2 text-xs font-medium text-[#6B7280]">
                  Taught Steps ({selectedTask.steps.length})
                </div>
                {selectedTask.steps.length === 0 ? (
                  <p className="rounded-xl border border-black/[0.06] bg-white/60 p-4 text-center text-xs text-[#6B7280]">
                    No steps captured yet.
                  </p>
                ) : (
                  <ol className="space-y-2">
                    {selectedTask.steps.map((s) => (
                      <li
                        key={s.id}
                        className="flex items-center justify-between rounded-xl border border-black/[0.06] bg-white/80 px-3 py-2 font-mono text-xs"
                      >
                        <div className="flex items-center gap-2">
                          <span className="text-[#6B7280]">#{s.step_index}</span>
                          <span className="rounded bg-[#D9A44E]/15 px-1.5 py-0.5 text-[10px] uppercase text-[#B47B1B]">
                            {s.action_type}
                          </span>
                          <span className="text-[#1D2129]">{s.target}</span>
                        </div>
                        <span className="text-[10px] uppercase text-[#6B7280]">
                          {s.status}
                        </span>
                      </li>
                    ))}
                  </ol>
                )}
              </div>

              {selectedTask.macro_path && (
                <div className="rounded-xl border border-black/[0.06] bg-[#EEF0F4] p-2.5 font-mono text-[11px] text-[#6B7280]">
                  Macro: <span className="text-[#1D2129]">{selectedTask.macro_path}</span>
                </div>
              )}
            </div>
          )}
        </GlassCard>
      </div>
    </div>
  );
}
