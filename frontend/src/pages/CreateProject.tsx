import { useState, useRef, useEffect } from "react";
import {
  streamOrchestration,
  submitOrchestrationReview,
  StreamEvent,
} from "../services/api";
import AgentOutputRenderer from "../components/AgentOutputRenderer";

const PIPELINE_STAGES = [
  { id: "requirement_analyst", label: "Requirements" },
  { id: "uiux_designer", label: "UI/UX Design" },
  { id: "database_designer", label: "Database" },
  { id: "backend_developer", label: "Backend" },
  { id: "tester", label: "Testing" },
  { id: "security_auditor", label: "Security" },
  { id: "documentation", label: "Docs" },
];

interface ProgressLog {
  agent: string;
  step: string;
  detail?: string;
  timestamp: string;
  kind?: "progress" | "tool";
  ok?: boolean;
}

export default function CreateProject() {
  const [req, setReq] = useState(
    "Build a task management app with auth, task CRUD, assignment, status, search, admin dashboard."
  );
  const [name, setName] = useState("");
  const [threadId, setThreadId] = useState<string>("");
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [logs, setLogs] = useState<string[]>([]);
  const [progressLogs, setProgressLogs] = useState<ProgressLog[]>([]);
  const [showThinking, setShowThinking] = useState(true);
  const [waitingNext, setWaitingNext] = useState<string[] | null>(null);
  const [feedback, setFeedback] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const stageStartRef = useRef<number>(0);
  const [liveElapsed, setLiveElapsed] = useState<number>(0);
  const [stageDurations, setStageDurations] = useState<Record<string, number>>({});

  useEffect(() => {
    if (!isStreaming) return;
    const interval = setInterval(() => {
      if (stageStartRef.current > 0) {
        setLiveElapsed(
          Number(((performance.now() - stageStartRef.current) / 1000).toFixed(1))
        );
      }
    }, 100);
    return () => clearInterval(interval);
  }, [isStreaming]);

  function handleStreamEvent(event: StreamEvent) {
    if (event.thread_id) {
      setThreadId(event.thread_id);
    }
    if (event.status === "log" && event.message) {
      const ts = new Date().toLocaleTimeString();
      setLogs((prev) => [...prev, `[${ts}] ${event.message}`]);
    } else if (event.status === "tool") {
      setShowThinking(true);
      setProgressLogs((prev) => [
        ...prev,
        {
          agent: event.agent || "agent",
          step: `${event.tool || "tool"}${event.exit_code !== undefined && event.exit_code !== null ? ` → exit ${event.exit_code}` : ""}`,
          detail: event.detail,
          kind: "tool",
          ok: event.ok,
          timestamp: new Date().toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
          }),
        },
      ]);
    } else if (event.status === "progress") {
      setShowThinking(true);
      setProgressLogs((prev) => [
        ...prev,
        {
          agent: event.agent || "agent",
          step: event.step || "Working...",
          detail: event.detail,
          timestamp: new Date().toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
          }),
        },
      ]);
    } else if (event.status === "completed") {
      const tookSeconds = Number(
        ((performance.now() - stageStartRef.current) / 1000).toFixed(1)
      );
      if (event.agent) {
        setStageDurations((prev) => ({ ...prev, [event.agent!]: tookSeconds }));
      }
      stageStartRef.current = performance.now();
      setEvents((prev) => [...prev, event]);
      setWaitingNext(null);
      setShowThinking(false);
    } else if (event.status === "waiting_for_review") {
      setWaitingNext(event.next || []);
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setEvents([]);
    setLogs([]);
    setProgressLogs([]);
    setStageDurations({});
    setWaitingNext(null);
    stageStartRef.current = performance.now();
    setLiveElapsed(0);
    setIsStreaming(true);

    const fullPrompt = name.trim() ? `Project Name: ${name.trim()}\n${req}` : req;

    try {
      await streamOrchestration(fullPrompt, undefined, handleStreamEvent);
    } catch (err: any) {
      setError(err.message || "Failed to connect to MASS orchestration stream.");
    } finally {
      setIsStreaming(false);
    }
  }

  async function handleReview(approved: boolean) {
    if (!threadId) return;
    setError(null);
    stageStartRef.current = performance.now();
    setLiveElapsed(0);
    setIsStreaming(true);

    try {
      await submitOrchestrationReview(
        threadId,
        approved,
        approved ? null : feedback,
        handleStreamEvent
      );
      if (!approved) setFeedback("");
    } catch (err: any) {
      setError(err.message || "Failed to submit review.");
    } finally {
      setIsStreaming(false);
    }
  }

  const completedAgents = new Set(events.map((e) => e.agent));
  const totalElapsed = Object.values(stageDurations)
    .reduce((sum, val) => sum + val, 0)
    .toFixed(1);

  return (
    <div className="max-w-5xl mx-auto space-y-6 pb-12">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Create Software Project</h1>
          <p className="text-sm text-slate-500">
            Autonomous 7-agent engineering pipeline with human-in-the-loop review gates
          </p>
        </div>
        <div className="flex items-center gap-2">
          {Number(totalElapsed) > 0 && (
            <span className="text-xs font-mono bg-indigo-50 text-indigo-700 px-3 py-1.5 rounded-lg border border-indigo-200">
              Total Time: {totalElapsed}s
            </span>
          )}
          {threadId && (
            <span className="text-xs font-mono bg-slate-100 text-slate-600 px-3 py-1.5 rounded-lg border border-slate-200">
              Thread: {threadId.slice(0, 12)}...
            </span>
          )}
        </div>
      </div>

      {/* Pipeline Progress Stepper */}
      <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-sm">
        <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-7 gap-2">
          {PIPELINE_STAGES.map((stage, index) => {
            const isDone = completedAgents.has(stage.id);
            const isNext = waitingNext?.includes(stage.id);

            return (
              <div
                key={stage.id}
                className={`flex items-center gap-2 px-3 py-2 rounded-xl border text-xs font-medium transition ${
                  isDone
                    ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                    : isNext
                    ? "bg-amber-50 border-amber-300 text-amber-900"
                    : "bg-slate-50 border-slate-100 text-slate-400"
                }`}
              >
                <span
                  className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold shrink-0 ${
                    isDone
                      ? "bg-emerald-600 text-white"
                      : isNext
                      ? "bg-amber-500 text-white"
                      : "bg-slate-200 text-slate-500"
                  }`}
                >
                  {isDone ? "✓" : index + 1}
                </span>
                <span className="truncate">{stage.label}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Prompt Input Card */}
      <form
        onSubmit={submit}
        className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-4"
      >
        <div>
          <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
            Project Name (Optional)
          </label>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g., TaskFlow Pro"
            className="w-full border border-slate-200 rounded-xl px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500"
            disabled={isStreaming}
          />
        </div>

        <div>
          <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
            Software Requirements & Goals
          </label>
          <textarea
            value={req}
            onChange={(e) => setReq(e.target.value)}
            rows={4}
            className="w-full border border-slate-200 rounded-xl px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500"
            disabled={isStreaming}
          />
        </div>

        <div className="flex items-center justify-between pt-1">
          <span className="text-xs text-slate-400">
            Powered by local Qwen2.5-Coder + LangGraph
          </span>
          <button
            type="submit"
            disabled={isStreaming}
            className="bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white px-5 py-2.5 rounded-xl text-sm font-semibold shadow-sm transition flex items-center gap-2"
          >
            {isStreaming && (
              <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            )}
            {isStreaming ? `Agent Working (${liveElapsed.toFixed(1)}s)...` : "Generate Project"}
          </button>
        </div>
      </form>

      {/* Error Banner */}
      {error && (
        <div className="text-sm text-rose-700 bg-rose-50 border border-rose-200 p-4 rounded-xl">
          {error}
        </div>
      )}

      {/* Live Background Thinking / Process Drawer */}
      {progressLogs.length > 0 && (
        <div className="bg-slate-900 text-slate-100 border border-slate-800 rounded-2xl overflow-hidden shadow-sm">
          <button
            type="button"
            onClick={() => setShowThinking((prev) => !prev)}
            className="w-full px-5 py-3.5 flex items-center justify-between text-left hover:bg-slate-800/60 transition"
          >
            <div className="flex items-center gap-2.5">
              {isStreaming ? (
                <span className="w-2.5 h-2.5 rounded-full bg-indigo-400 animate-ping" />
              ) : (
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-400" />
              )}
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-200">
                {isStreaming
                  ? `${progressLogs[progressLogs.length - 1].agent.replace(/_/g, " ")} — ${
                      progressLogs[progressLogs.length - 1].step
                    } (${liveElapsed.toFixed(1)}s)`
                  : `Completed ${progressLogs.length} background steps in ${totalElapsed}s`}
              </span>
            </div>
            <span className="text-xs text-slate-400">
              {showThinking ? "Hide steps ▲" : "Show steps ▼"}
            </span>
          </button>

          {showThinking && (
            <div className="px-5 pb-4 pt-1 border-t border-slate-800 space-y-2.5">
              {progressLogs.map((log, index) => {
                const isLatestActive = isStreaming && index === progressLogs.length - 1;
                return (
                  <div key={index} className="flex items-start gap-3 text-xs">
                    <span className="mt-0.5 shrink-0">
                      {isLatestActive && log.kind !== "tool" ? (
                        <span className="inline-block w-3.5 h-3.5 border-2 border-indigo-400/30 border-t-indigo-400 rounded-full animate-spin" />
                      ) : log.kind === "tool" ? (
                        <span className={log.ok ? "text-sky-400" : "text-rose-400 font-bold"}>
                          {log.ok ? "⚙" : "✗"}
                        </span>
                      ) : (
                        <span className="text-emerald-400 font-bold">✓</span>
                      )}
                    </span>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-slate-200">
                          <span className="text-indigo-400 font-mono mr-1.5">
                            [{log.agent.replace(/_/g, " ")}]
                          </span>
                          {log.step}
                        </span>
                        <span className="text-[11px] font-mono text-slate-500 shrink-0">
                          {log.timestamp}
                        </span>
                      </div>
                      {log.detail && (
                        <p className="text-slate-400 mt-0.5">{log.detail}</p>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Formatted Agent Output Cards */}
      {events.length > 0 && (
        <div className="space-y-5">
          {logs.length > 0 && (
            <div className="rounded-xl border border-slate-800 bg-slate-950 text-slate-200 p-4 space-y-1">
              <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
                Live Execution Log
              </div>
              <div className="max-h-40 overflow-y-auto font-mono text-xs space-y-1">
                {logs.map((line, i) => (
                  <div key={i} className="text-emerald-300">
                    {line}
                  </div>
                ))}
              </div>
            </div>
          )}
          {events.map((ev, idx) => (
            <div
              key={idx}
              className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-4"
            >
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                  <h2 className="font-bold text-sm uppercase tracking-wider text-slate-800">
                    {ev.agent?.replace(/_/g, " ")}
                  </h2>
                </div>
                <div className="flex items-center gap-2">
                  {ev.agent && stageDurations[ev.agent] !== undefined && (
                    <span className="text-xs font-mono text-slate-600 bg-slate-100 border border-slate-200 px-2.5 py-0.5 rounded-full">
                      ⏱ Generated in {stageDurations[ev.agent]}s
                    </span>
                  )}
                  <span className="text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200 px-2.5 py-0.5 rounded-full">
                    Completed
                  </span>
                </div>
              </div>

              <AgentOutputRenderer agent={ev.agent} data={ev.data} />

              {Array.isArray(ev.data?.generated_files) && ev.data!.generated_files.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-3">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Files in workspace:
                  </span>
                  {ev.data!.generated_files.map((file: any, i: number) => (
                    <span
                      key={i}
                      className="text-[11px] font-mono bg-slate-100 border border-slate-200 text-slate-600 px-2 py-0.5 rounded"
                    >
                      {file.path}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Human-in-the-Loop Review Bar */}
      {waitingNext && waitingNext.length > 0 && (
        <div className="bg-gradient-to-r from-amber-50 to-orange-50 border border-amber-200 rounded-2xl p-5 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <div className="text-sm font-semibold text-amber-950">
              Review Checkpoint — Up Next:{" "}
              <span className="uppercase tracking-wide text-amber-700">
                {waitingNext.join(", ").replace(/_/g, " ")}
              </span>
            </div>
            <span className="text-xs font-medium bg-amber-100 text-amber-800 px-2.5 py-0.5 rounded-full">
              Awaiting Approval
            </span>
          </div>

          <input
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
            placeholder="Want changes before moving forward? Type revision instructions here..."
            className="w-full border border-amber-200 rounded-xl px-3.5 py-2.5 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-amber-500/20"
            disabled={isStreaming}
          />

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => handleReview(true)}
              disabled={isStreaming}
              className="bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white px-5 py-2 rounded-xl text-sm font-semibold shadow-sm transition"
            >
              ✓ Approve & Continue
            </button>
            <button
              type="button"
              onClick={() => handleReview(false)}
              disabled={isStreaming || !feedback.trim()}
              className="bg-amber-600 hover:bg-amber-700 disabled:opacity-50 text-white px-5 py-2 rounded-xl text-sm font-semibold shadow-sm transition"
            >
              ↺ Request Revision
            </button>
          </div>
        </div>
      )}
    </div>
  );
}