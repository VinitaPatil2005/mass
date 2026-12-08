import { useState } from "react";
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

export default function CreateProject() {
  const [req, setReq] = useState(
    "Build a task management app with auth, task CRUD, assignment, status, search, admin dashboard."
  );
  const [name, setName] = useState("");
  const [threadId, setThreadId] = useState<string>("");
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [logs, setLogs] = useState<string[]>([]);
  const [waitingNext, setWaitingNext] = useState<string[] | null>(null);
  const [feedback, setFeedback] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handleStreamEvent(event: StreamEvent) {
    if (event.thread_id) {
      setThreadId(event.thread_id);
    }
    if (event.status === "log" && (event as any).message) {
      const ts = new Date().toLocaleTimeString();
      setLogs((prev) => [...prev, `[${ts}] ${(event as any).message}`]);
    } else if (event.status === "completed") {
      setEvents((prev) => [...prev, event]);
      setWaitingNext(null);
    } else if (event.status === "waiting_for_review") {
      setWaitingNext(event.next || []);
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setEvents([]);
    setLogs([]);
    setWaitingNext(null);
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
        {threadId && (
          <span className="text-xs font-mono bg-slate-100 text-slate-600 px-3 py-1.5 rounded-lg border border-slate-200">
            Thread: {threadId.slice(0, 12)}...
          </span>
        )}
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
            {isStreaming ? "Agent Working..." : "Generate Project"}
          </button>
        </div>
      </form>

      {/* Error Banner */}
      {error && (
        <div className="text-sm text-rose-700 bg-rose-50 border border-rose-200 p-4 rounded-xl">
          {error}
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
                <span className="text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200 px-2.5 py-0.5 rounded-full">
                  Completed
                </span>
              </div>

              <AgentOutputRenderer agent={ev.agent} data={ev.data} />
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