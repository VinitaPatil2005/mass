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
  prompt: string;
  setPrompt: (value: string) => void;
  onSubmit: () => void;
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
  prompt,
  setPrompt,
  onSubmit,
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
          <span className="w-5 h-5 rounded-md bg-accent flex items-center justify-center text-[10px] font-black text-white">
            M
          </span>
          <span className="text-ink normal-case font-semibold">MASS Chat</span>
        </div>
        <span
          className={`text-[10px] normal-case flex items-center gap-1.5 ${
            status === "running" ? "text-accent" : status === "review" ? "text-warning" : "text-success"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              status === "running"
                ? "bg-accent animate-pulse"
                : status === "review"
                ? "bg-warning"
                : "bg-success"
            }`}
          />
          {statusLabel}
        </span>
      </div>

      <div className="px-3 py-2 border-b border-line shrink-0 space-y-1.5">
        <div className="flex flex-wrap gap-1">
          {stages.map((stage, index) => {
            const done = completedAgents.has(stage.id);
            const next = waitingNext?.includes(stage.id);
            return (
              <span
                key={stage.id}
                className={`text-[10px] px-1.5 py-0.5 rounded border font-medium ${
                  done
                    ? "bg-success/10 border-success/30 text-success"
                    : next
                    ? "bg-warning/10 border-warning/30 text-warning"
                    : "bg-base border-line text-muted"
                }`}
              >
                {done ? "✓ " : `${index + 1}. `}
                {stage.label}
              </span>
            );
          })}
        </div>
        {threadId && (
          <div className="text-[10px] font-mono text-muted truncate">thread: {threadId}</div>
        )}
      </div>

      <div className="flex-1 min-h-0 overflow-y-auto ide-scroll px-3 py-2.5 space-y-2">
        {progressLogs.length === 0 && events.length === 0 && (
          <div className="text-xs text-muted leading-relaxed py-4">
            Describe what to build, then press <span className="text-accent">Generate</span>. Agent
            steps, tool calls, and outputs will stream here.
          </div>
        )}

        {progressLogs.map((log, index) => (
          <div key={index} className="flex items-start gap-2 text-[11px]">
            <span className="mt-0.5 shrink-0">
              {log.kind === "tool" ? (
                <span className={log.ok ? "text-accent" : "text-danger"}>{log.ok ? "⚙" : "✗"}</span>
              ) : (
                <span className="text-accent">▸</span>
              )}
            </span>
            <div className="flex-1 min-w-0">
              <div className="flex items-baseline justify-between gap-2">
                <span className="font-medium text-secondary truncate">
                  <span className="text-accent/80 font-mono mr-1">
                    [{log.agent.replace(/_/g, " ")}]
                  </span>
                  {log.step}
                </span>
                <span className="text-[10px] font-mono text-muted shrink-0">{log.timestamp}</span>
              </div>
              {log.detail && <p className="text-muted mt-0.5 break-words">{log.detail}</p>}
            </div>
          </div>
        ))}

        {bugReport && (
          <div className="rounded-lg border border-danger/30 bg-danger/10 p-2.5 space-y-1.5">
            <div className="text-[10px] font-bold text-danger uppercase tracking-wider">
              Test failure → sent to coder
            </div>
            {Array.isArray(bugReport.failing_tests) &&
              bugReport.failing_tests.map((test: string, i: number) => (
                <div key={i} className="font-mono text-[11px] text-danger/80 truncate">
                  {test}
                </div>
              ))}
            {bugReport.fix_description && (
              <p className="text-[11px] text-secondary leading-snug">{bugReport.fix_description}</p>
            )}
          </div>
        )}

        {events.map((ev, idx) => (
          <details key={idx} className="rounded-lg border border-line bg-base overflow-hidden">
            <summary className="cursor-pointer select-none px-2.5 py-2 text-[11px] font-semibold uppercase tracking-wider text-muted flex items-center justify-between hover:bg-elevated">
              <span className="flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-success" />
                {ev.agent?.replace(/_/g, " ")}
              </span>
              <span className="text-muted normal-case font-mono text-[10px]">output ▾</span>
            </summary>
            <div className="px-2.5 pb-2.5">
              <AgentOutputRenderer agent={ev.agent} data={ev.data} />
            </div>
          </details>
        ))}
      </div>

      {waiting && waitingNext && (
        <div className="border-t border-warning/20 bg-warning/5 p-3 space-y-2 shrink-0">
          <div className="text-[11px] font-semibold text-warning">
            Review gate · next:{" "}
            <span className="uppercase tracking-wide text-warning">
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
              className="flex-1 text-xs px-3 py-1.5 rounded-md bg-success hover:bg-success/80 text-white font-semibold transition disabled:opacity-40"
            >
              ✓ Approve & Continue
            </button>
            <button
              type="button"
              onClick={() => onReview(false)}
              disabled={isStreaming || !feedback.trim()}
              className="flex-1 text-xs px-3 py-1.5 rounded-md bg-warning hover:bg-warning/80 text-base font-semibold transition disabled:opacity-40"
            >
              ↺ Request Revision
            </button>
          </div>
        </div>
      )}

      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (!isStreaming && prompt.trim()) onSubmit();
        }}
        className="border-t border-line bg-surface p-3 space-y-2 shrink-0"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="text-[10px] font-semibold uppercase tracking-wider text-muted">
            New run
          </span>
          <span className="text-[10px] text-muted">Enter to send · Shift+Enter for newline</span>
        </div>
        <textarea
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              if (!isStreaming && prompt.trim()) onSubmit();
            }
          }}
          rows={3}
          disabled={isStreaming}
          placeholder="Describe the project to build…"
          className="ide-input text-xs resize-none"
        />
        <button
          type="submit"
          disabled={isStreaming || !prompt.trim()}
          className="w-full text-xs px-3 py-2 rounded-lg bg-accent hover:bg-accenthover text-white font-semibold transition disabled:opacity-40 flex items-center justify-center gap-2"
        >
          {isStreaming ? (
            <>
              <span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              Agents working ({liveElapsed.toFixed(1)}s)
            </>
          ) : (
            "▶ Generate Project"
          )}
        </button>
      </form>
    </div>
  );
}
