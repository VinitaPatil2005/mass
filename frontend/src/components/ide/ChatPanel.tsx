import AgentOutputRenderer from "../AgentOutputRenderer";
import type { StreamEvent } from "../../services/api";

export interface ChatProgressLog {
  agent: string;
  step: string;
  detail?: string;
  timestamp: string;
  kind?: "progress" | "tool";
  ok?: boolean;
}

interface ChatPanelProps {
  stages: { id: string; label: string }[];
  completedAgents: Set<string>;
  waitingNext: string[] | null;
  progressLogs: ChatProgressLog[];
  events: StreamEvent[];
  bugReport: Record<string, any> | null;
  isStreaming: boolean;
  liveElapsed: number;
  feedback: string;
  setFeedback: (value: string) => void;
  onReview: (approved: boolean) => void;
  threadId: string;
}

export default function ChatPanel({
  stages,
  completedAgents,
  waitingNext,
  progressLogs,
  events,
  bugReport,
  isStreaming,
  liveElapsed,
  feedback,
  setFeedback,
  onReview,
  threadId,
}: ChatPanelProps) {
  const waiting = Boolean(waitingNext && waitingNext.length > 0);
  const status = isStreaming ? "running" : waiting ? "review" : "idle";
  const statusLabel = isStreaming
    ? `Running · ${liveElapsed.toFixed(1)}s`
    : waiting
    ? "Waiting for review"
    : "Idle";

  return (
    <div className="ide-panel h-full">
      <div className="ide-panel-header">
        <div className="flex items-center gap-2">
          <span className="w-5 h-5 rounded-md bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-[10px] font-black text-white">
            M
          </span>
          <span className="text-slate-300">MASS Chat</span>
        </div>
        <span
          className={`text-[10px] normal-case flex items-center gap-1.5 ${
            status === "running" ? "text-indigo-300" : status === "review" ? "text-amber-300" : "text-emerald-300"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              status === "running"
                ? "bg-indigo-400 animate-pulse"
                : status === "review"
                ? "bg-amber-400"
                : "bg-emerald-400"
            }`}
          />
          {statusLabel}
        </span>
      </div>

      <div className="px-3 py-2 border-b border-[#1e2638] shrink-0 space-y-1.5">
        <div className="flex flex-wrap gap-1">
          {stages.map((stage, index) => {
            const done = completedAgents.has(stage.id);
            const next = waitingNext?.includes(stage.id);
            return (
              <span
                key={stage.id}
                className={`text-[10px] px-1.5 py-0.5 rounded border font-medium ${
                  done
                    ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                    : next
                    ? "bg-amber-500/10 border-amber-500/30 text-amber-300"
                    : "bg-[#0b1120] border-[#1e2638] text-slate-600"
                }`}
              >
                {done ? "✓ " : `${index + 1}. `}
                {stage.label}
              </span>
            );
          })}
        </div>
        {threadId && (
          <div className="text-[10px] font-mono text-slate-600 truncate">thread: {threadId}</div>
        )}
      </div>

      <div className="flex-1 min-h-0 overflow-y-auto ide-scroll px-3 py-2.5 space-y-2">
        {progressLogs.length === 0 && events.length === 0 && (
          <div className="text-xs text-slate-600 leading-relaxed py-4">
            Describe what to build, then press <span className="text-indigo-400">Generate</span>. Agent
            steps, tool calls, and outputs will stream here.
          </div>
        )}

        {progressLogs.map((log, index) => (
          <div key={index} className="flex items-start gap-2 text-[11px]">
            <span className="mt-0.5 shrink-0">
              {log.kind === "tool" ? (
                <span className={log.ok ? "text-sky-400" : "text-rose-400"}>{log.ok ? "⚙" : "✗"}</span>
              ) : (
                <span className="text-indigo-400">▸</span>
              )}
            </span>
            <div className="flex-1 min-w-0">
              <div className="flex items-baseline justify-between gap-2">
                <span className="font-medium text-slate-300 truncate">
                  <span className="text-indigo-400/80 font-mono mr-1">
                    [{log.agent.replace(/_/g, " ")}]
                  </span>
                  {log.step}
                </span>
                <span className="text-[10px] font-mono text-slate-600 shrink-0">{log.timestamp}</span>
              </div>
              {log.detail && <p className="text-slate-500 mt-0.5 break-words">{log.detail}</p>}
            </div>
          </div>
        ))}

        {bugReport && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-2.5 space-y-1.5">
            <div className="text-[10px] font-bold text-rose-300 uppercase tracking-wider">
              Test failure → sent to coder
            </div>
            {Array.isArray(bugReport.failing_tests) &&
              bugReport.failing_tests.map((test: string, i: number) => (
                <div key={i} className="font-mono text-[11px] text-rose-200 truncate">
                  {test}
                </div>
              ))}
            {bugReport.fix_description && (
              <p className="text-[11px] text-rose-200/80 leading-snug">{bugReport.fix_description}</p>
            )}
          </div>
        )}

        {events.map((ev, idx) => (
          <details key={idx} className="rounded-lg border border-[#1e2638] bg-[#0b1120] overflow-hidden">
            <summary className="cursor-pointer select-none px-2.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center justify-between hover:bg-[#111828]">
              <span className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                {ev.agent?.replace(/_/g, " ")}
              </span>
              <span className="text-slate-600 normal-case font-mono text-[10px]">output ▾</span>
            </summary>
            <div className="px-2.5 pb-2.5">
              <AgentOutputRenderer agent={ev.agent} data={ev.data} />
            </div>
          </details>
        ))}
      </div>

      {waiting && waitingNext && (
        <div className="border-t border-amber-500/20 bg-amber-500/5 p-3 space-y-2 shrink-0">
          <div className="text-[11px] font-semibold text-amber-200">
            Review gate · next:{" "}
            <span className="uppercase tracking-wide text-amber-300">
              {waitingNext.join(", ").replace(/_/g, " ")}
            </span>
          </div>
          <input
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
            placeholder="Revision instructions (required to request changes)…"
            className="ide-input text-xs"
            disabled={isStreaming}
          />
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => onReview(true)}
              disabled={isStreaming}
              className="flex-1 text-xs px-3 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-500 text-white font-semibold transition disabled:opacity-40"
            >
              ✓ Approve & Continue
            </button>
            <button
              type="button"
              onClick={() => onReview(false)}
              disabled={isStreaming || !feedback.trim()}
              className="flex-1 text-xs px-3 py-1.5 rounded-md bg-amber-600 hover:bg-amber-500 text-white font-semibold transition disabled:opacity-40"
            >
              ↺ Request Revision
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
