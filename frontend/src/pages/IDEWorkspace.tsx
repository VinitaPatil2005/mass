import { useEffect, useRef, useState } from "react";
import {
  streamOrchestration,
  submitOrchestrationReview,
  listWorkspaceFiles,
  readWorkspaceFile,
  saveWorkspaceFile,
  StreamEvent,
} from "../services/api";
import FileTree from "../components/ide/FileTree";
import CodeEditor from "../components/ide/CodeEditor";
import TerminalPanel, { TerminalLine } from "../components/ide/TerminalPanel";
import ChatPanel, { ChatProgressLog } from "../components/ide/ChatPanel";

const PIPELINE_STAGES = [
  { id: "requirement_analyst", label: "Requirements" },
  { id: "uiux_designer", label: "UI/UX" },
  { id: "database_designer", label: "Database" },
  { id: "backend_developer", label: "Backend" },
  { id: "tester", label: "Testing" },
  { id: "security_auditor", label: "Security" },
  { id: "documentation", label: "Docs" },
];

const DEFAULT_PROMPT =
  "Build a task management app with auth, task CRUD, assignment, status, search, admin dashboard.";

function tailLines(text: string, max: number): string {
  const lines = text.split("\n");
  if (lines.length <= max) return text;
  return [`… (${lines.length - max} lines omitted)`, ...lines.slice(-max)].join("\n");
}

/** Merge every file-bearing agent output into the virtual workspace. */
function collectFiles(data: any): Record<string, string> {
  const out: Record<string, string> = {};
  const backend = data?.backend_code;
  if (backend?.files) {
    for (const f of backend.files) {
      const path = f.path || f.filename;
      if (path) out[path] = f.code ?? "";
    }
  }
  const uiux = data?.ui_ux_spec;
  if (uiux?.frontend_files) {
    for (const f of uiux.frontend_files) {
      if (f.filename) out[f.filename] = f.code ?? "";
    }
  }
  const db = data?.database_schema;
  if (db) {
    if (db.sql_ddl) out["database/schema.sql"] = db.sql_ddl;
    out["database/schema.json"] = JSON.stringify(db, null, 2);
  }
  const doc = data?.documentation;
  if (doc?.doc_files) {
    for (const f of doc.doc_files) {
      if (f.filename) out[f.filename] = f.content ?? "";
    }
  }
  if (Array.isArray(data?.generated_files)) {
    for (const f of data.generated_files) {
      if (f?.path && !(f.path in out)) out[f.path] = "";
    }
  }
  return out;
}

export default function IDEWorkspace() {
  const [prompt, setPrompt] = useState(DEFAULT_PROMPT);
  const [threadId, setThreadId] = useState("");
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [progressLogs, setProgressLogs] = useState<ChatProgressLog[]>([]);
  const [terminalLines, setTerminalLines] = useState<TerminalLine[]>([]);
  const [files, setFiles] = useState<Record<string, string>>({});
  const [selectedFile, setSelectedFile] = useState<string | null>(null);
  const [editedContent, setEditedContent] = useState("");
  const [dirty, setDirty] = useState(false);
  const [waitingNext, setWaitingNext] = useState<string[] | null>(null);
  const [feedback, setFeedback] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [bugReport, setBugReport] = useState<Record<string, any> | null>(null);
  const [liveElapsed, setLiveElapsed] = useState(0);
  const [saving, setSaving] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const lineIdRef = useRef(0);
  const stageStartRef = useRef(0);

  useEffect(() => {
    if (!isStreaming) return;
    const interval = setInterval(() => {
      if (stageStartRef.current > 0) {
        setLiveElapsed(Number(((performance.now() - stageStartRef.current) / 1000).toFixed(1)));
      }
    }, 100);
    return () => clearInterval(interval);
  }, [isStreaming]);

  function pushTerminal(kind: TerminalLine["kind"], text: string) {
    if (!text) return;
    setTerminalLines((prev) => [...prev, { id: ++lineIdRef.current, kind, text }]);
  }

  const now = () =>
    new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });

  function handleStreamEvent(event: StreamEvent) {
    if (event.thread_id) setThreadId(event.thread_id);

    if (event.status === "log" && event.message) {
      pushTerminal("log", event.message);
    } else if (event.status === "tool") {
      pushTerminal(
        event.ok ? "tool" : "error",
        `${event.agent?.replace(/_/g, " ")} · ${event.tool}${
          event.exit_code !== undefined && event.exit_code !== null ? ` (exit ${event.exit_code})` : ""
        }${event.detail ? `\n${event.detail}` : ""}`
      );
      setProgressLogs((prev) => [
        ...prev,
        {
          agent: event.agent || "agent",
          step: `${event.tool || "tool"}${
            event.exit_code !== undefined && event.exit_code !== null ? ` → exit ${event.exit_code}` : ""
          }`,
          detail: event.detail,
          kind: "tool",
          ok: event.ok,
          timestamp: now(),
        },
      ]);
    } else if (event.status === "progress") {
      setProgressLogs((prev) => [
        ...prev,
        {
          agent: event.agent || "agent",
          step: event.step || "Working…",
          detail: event.detail,
          timestamp: now(),
        },
      ]);
    } else if (event.status === "completed") {
      const newFiles = collectFiles(event.data);
      if (Object.keys(newFiles).length > 0) {
        setFiles((prev) => ({ ...prev, ...newFiles }));
      }

      const exec = event.data?.execution_result;
      if (exec) {
        pushTerminal("output", `$ ${exec.command || "pytest -v"}  → exit ${exec.exit_code}`);
        if (exec.stdout) {
          pushTerminal(exec.exit_code === 0 ? "success" : "output", tailLines(exec.stdout, 120));
        }
        if (exec.stderr) pushTerminal("error", tailLines(exec.stderr, 40));
      }
      if (event.data?.bug_report) setBugReport(event.data.bug_report);
      else if (event.agent === "tester") setBugReport(null);

      setEvents((prev) => [...prev, event]);
      setWaitingNext(null);

      // Sync the explorer with what the agents actually wrote to disk.
      if (event.thread_id) void refreshWorkspaceFiles(event.thread_id);
    } else if (event.status === "waiting_for_review") {
      setWaitingNext(event.next || []);
    }
  }

  async function refreshWorkspaceFiles(taskId: string) {
    if (!taskId) return;
    setRefreshing(true);
    try {
      const paths = await listWorkspaceFiles(taskId);
      setFiles((prev) => {
        const next = { ...prev };
        for (const path of paths) if (!(path in next)) next[path] = "";
        return next;
      });
    } catch {
      // Workspace may not exist yet (no files written in this run).
    } finally {
      setRefreshing(false);
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!prompt.trim() || isStreaming) return;
    setError(null);
    setEvents([]);
    setProgressLogs([]);
    setTerminalLines([]);
    setFiles({});
    setSelectedFile(null);
    setEditedContent("");
    setDirty(false);
    setWaitingNext(null);
    setBugReport(null);
    stageStartRef.current = performance.now();
    setLiveElapsed(0);
    setIsStreaming(true);
    pushTerminal("log", "Orchestrator started execution…");

    try {
      await streamOrchestration(prompt, undefined, handleStreamEvent);
    } catch (err: any) {
      setError(err.message || "Failed to connect to MASS orchestration stream.");
      pushTerminal("error", err.message || "stream failed");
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
      await submitOrchestrationReview(threadId, approved, approved ? null : feedback, handleStreamEvent);
      if (!approved) setFeedback("");
    } catch (err: any) {
      setError(err.message || "Failed to submit review.");
    } finally {
      setIsStreaming(false);
    }
  }

  async function selectFile(path: string) {
    setSelectedFile(path);
    const cached = files[path] ?? "";
    setEditedContent(cached);
    setDirty(false);
    if (!cached && threadId) {
      try {
        const content = await readWorkspaceFile(threadId, path);
        setFiles((prev) => ({ ...prev, [path]: content }));
        setEditedContent(content);
      } catch (err: any) {
        pushTerminal("error", `failed to read ${path}: ${err.message || err}`);
      }
    }
  }

  async function saveFile() {
    if (!selectedFile) return;
    if (!threadId) {
      setFiles((prev) => ({ ...prev, [selectedFile]: editedContent }));
      setDirty(false);
      pushTerminal("success", `saved ${selectedFile} (local — no workspace yet)`);
      return;
    }
    setSaving(true);
    try {
      await saveWorkspaceFile(threadId, selectedFile, editedContent);
      setFiles((prev) => ({ ...prev, [selectedFile]: editedContent }));
      setDirty(false);
      pushTerminal("success", `saved ${selectedFile}`);
    } catch (err: any) {
      pushTerminal("error", `save failed for ${selectedFile}: ${err.message || err}`);
    } finally {
      setSaving(false);
    }
  }

  const completedAgents = new Set(
    events.map((e) => e.agent).filter((agent): agent is string => Boolean(agent))
  );

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-bold text-slate-100">IDE Workspace</h1>
          <p className="text-[11px] text-slate-500">
            Multi-agent pipeline · files, terminal, and MASS chat in one view
          </p>
        </div>
        {error && (
          <div className="text-xs text-rose-300 bg-rose-500/10 border border-rose-500/30 px-3 py-1.5 rounded-lg">
            {error}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[240px_minmax(0,1fr)_360px] gap-3 h-[calc(100vh-190px)] min-h-[600px]">
        {/* Left: explorer + run prompt */}
        <div className="flex flex-col gap-3 min-h-0">
          <div className="flex-1 min-h-0">
            <FileTree
              files={Object.keys(files).sort()}
              selected={selectedFile}
              onSelect={selectFile}
              onRefresh={threadId ? () => refreshWorkspaceFiles(threadId) : undefined}
              refreshing={refreshing}
            />
          </div>
          <form onSubmit={submit} className="ide-panel p-3 space-y-2 shrink-0">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              New run
            </div>
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              rows={4}
              disabled={isStreaming}
              className="ide-input text-xs resize-none"
              placeholder="Describe the project to build…"
            />
            <button
              type="submit"
              disabled={isStreaming || !prompt.trim()}
              className="w-full text-xs px-3 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold transition disabled:opacity-40 flex items-center justify-center gap-2"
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

        {/* Middle: editor + terminal */}
        <div className="grid grid-rows-[minmax(0,3fr)_minmax(0,1.2fr)] gap-3 min-h-0">
          <CodeEditor
            path={selectedFile}
            content={editedContent}
            dirty={dirty}
            saving={saving}
            onChange={(value) => {
              setEditedContent(value);
              setDirty(true);
            }}
            onSave={saveFile}
            onReset={() => {
              setEditedContent(selectedFile ? files[selectedFile] ?? "" : "");
              setDirty(false);
            }}
          />
          <TerminalPanel
            lines={terminalLines}
            onClear={() => setTerminalLines([])}
            running={isStreaming}
          />
        </div>

        {/* Right: MASS chat */}
        <div className="min-h-0">
          <ChatPanel
            stages={PIPELINE_STAGES}
            completedAgents={completedAgents}
            waitingNext={waitingNext}
            progressLogs={progressLogs}
            events={events}
            bugReport={bugReport}
            isStreaming={isStreaming}
            liveElapsed={liveElapsed}
            feedback={feedback}
            setFeedback={setFeedback}
            onReview={handleReview}
            threadId={threadId}
          />
        </div>
      </div>
    </div>
  );
}
