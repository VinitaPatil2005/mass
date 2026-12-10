import { useEffect, useRef, useState, type CSSProperties } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  streamOrchestration,
  submitOrchestrationReview,
  getOrchestrationState,
  listWorkspaceFiles,
  readWorkspaceFile,
  saveWorkspaceFile,
  StreamEvent,
  OrchestrationState,
} from "../services/api";
import FileTree from "../components/ide/FileTree";
import CodeEditor from "../components/ide/CodeEditor";
import TerminalPanel, { TerminalLine } from "../components/ide/TerminalPanel";
import ChatPanel, { ChatProgressLog } from "../components/ide/ChatPanel";
import SplitHandle from "../components/ide/SplitHandle";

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

const LAYOUT_STORAGE_KEY = "mass.ide.layout.v1";
const HANDLE_SIZE = 8;

const DEFAULT_LAYOUT = { left: 240, right: 360, terminal: 196 };
const MIN_LEFT = 180;
const MAX_LEFT = 440;
const MIN_RIGHT = 280;
const MAX_RIGHT = 520;
const MIN_CENTER = 360;
const MIN_EDITOR = 160;
const MIN_TERMINAL = 96;
const MAX_TERMINAL = 420;

interface PaneLayout {
  left: number;
  right: number;
  terminal: number;
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), Math.max(min, max));
}

function readPaneLayout(): PaneLayout {
  try {
    const saved = JSON.parse(localStorage.getItem(LAYOUT_STORAGE_KEY) || "{}");
    return {
      left: clamp(Number(saved.left) || DEFAULT_LAYOUT.left, MIN_LEFT, MAX_LEFT),
      right: clamp(Number(saved.right) || DEFAULT_LAYOUT.right, MIN_RIGHT, MAX_RIGHT),
      terminal: clamp(Number(saved.terminal) || DEFAULT_LAYOUT.terminal, MIN_TERMINAL, MAX_TERMINAL),
    };
  } catch {
    return { ...DEFAULT_LAYOUT };
  }
}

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

/** Internal workspace folders the explorer should not show (VS Code hides .git too). */
const HIDDEN_WORKSPACE_SEGMENTS = new Set([
  ".git",
  ".home",
  ".tmp",
  "_audit",
  "_logs",
  "__pycache__",
  ".pytest_cache",
  "node_modules",
]);

function visibleWorkspacePaths(paths: string[]): string[] {
  return paths.filter(
    (path) => !path.split("/").some((segment) => HIDDEN_WORKSPACE_SEGMENTS.has(segment))
  );
}

export default function IDEWorkspace() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const requestedThread = searchParams.get("thread") || "";
  const loadedThreadRef = useRef("");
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
  const [restoredAgents, setRestoredAgents] = useState<string[]>([]);

  const [paneLayout, setPaneLayout] = useState<PaneLayout>(readPaneLayout);
  const layoutRef = useRef<HTMLDivElement>(null);
  const middleRef = useRef<HTMLDivElement>(null);

  const lineIdRef = useRef(0);
  const stageStartRef = useRef(0);
  const replayedCountRef = useRef(0);
  const pollTimerRef = useRef<number | null>(null);

  useEffect(() => {
    if (!isStreaming) return;
    const interval = setInterval(() => {
      if (stageStartRef.current > 0) {
        setLiveElapsed(Number(((performance.now() - stageStartRef.current) / 1000).toFixed(1)));
      }
    }, 100);
    return () => clearInterval(interval);
  }, [isStreaming]);

  useEffect(() => {
    if (!requestedThread || loadedThreadRef.current === requestedThread) return;
    loadedThreadRef.current = requestedThread;
    setThreadId(requestedThread);
    void loadWorkspace(requestedThread);
  }, [requestedThread]);

  useEffect(() => () => stopPolling(), []);

  useEffect(() => {
    const timeout = window.setTimeout(() => {
      try {
        localStorage.setItem(LAYOUT_STORAGE_KEY, JSON.stringify(paneLayout));
      } catch {
        /* storage unavailable */
      }
    }, 250);
    return () => window.clearTimeout(timeout);
  }, [paneLayout]);

  useEffect(() => {
    function clampToViewport() {
      const total = layoutRef.current?.clientWidth ?? 0;
      if (total < 1024) return;
      setPaneLayout((prev) => {
        const nextLeft = clamp(
          prev.left,
          MIN_LEFT,
          Math.min(MAX_LEFT, total - prev.right - MIN_CENTER - HANDLE_SIZE * 2)
        );
        const nextRight = clamp(
          prev.right,
          MIN_RIGHT,
          Math.min(MAX_RIGHT, total - prev.left - MIN_CENTER - HANDLE_SIZE * 2)
        );
        if (nextLeft === prev.left && nextRight === prev.right) return prev;
        return { ...prev, left: nextLeft, right: nextRight };
      });
    }

    clampToViewport();
    window.addEventListener("resize", clampToViewport);
    return () => window.removeEventListener("resize", clampToViewport);
  }, []);

  function resizeExplorer(delta: number) {
    const total = layoutRef.current?.clientWidth ?? 0;
    setPaneLayout((prev) => ({
      ...prev,
      left: clamp(
        prev.left + delta,
        MIN_LEFT,
        Math.min(MAX_LEFT, total - prev.right - MIN_CENTER - HANDLE_SIZE * 2)
      ),
    }));
  }

  function resizeChat(delta: number) {
    const total = layoutRef.current?.clientWidth ?? 0;
    setPaneLayout((prev) => ({
      ...prev,
      right: clamp(
        prev.right - delta,
        MIN_RIGHT,
        Math.min(MAX_RIGHT, total - prev.left - MIN_CENTER - HANDLE_SIZE * 2)
      ),
    }));
  }

  function resizeTerminal(delta: number) {
    const total = middleRef.current?.clientHeight ?? 0;
    setPaneLayout((prev) => ({
      ...prev,
      terminal: clamp(
        prev.terminal - delta,
        MIN_TERMINAL,
        Math.min(MAX_TERMINAL, total - MIN_EDITOR - HANDLE_SIZE)
      ),
    }));
  }

  function pushTerminal(kind: TerminalLine["kind"], text: string) {
    if (!text) return;
    setTerminalLines((prev) => [...prev, { id: ++lineIdRef.current, kind, text }]);
  }

  const now = () =>
    new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });

  function handleStreamEvent(event: StreamEvent, replay = false) {
    if (!replay && event.thread_id && event.thread_id !== loadedThreadRef.current) {
      loadedThreadRef.current = event.thread_id;
      setThreadId(event.thread_id);
      navigate(`/create?thread=${event.thread_id}`, { replace: true });
    }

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
          timestamp: event.ts || now(),
        },
      ]);
    } else if (event.status === "progress") {
      setProgressLogs((prev) => [
        ...prev,
        {
          agent: event.agent || "agent",
          step: event.step || "Working…",
          detail: event.detail,
          timestamp: event.ts || now(),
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
      if (!replay && event.thread_id) void refreshWorkspaceFiles(event.thread_id);
    } else if (event.status === "waiting_for_review") {
      setWaitingNext(event.next || []);
    }
  }

  /** Replay server-side progress history into the panels (after a reload). */
  function replayThread(state: OrchestrationState) {
    const fresh = state.events.slice(replayedCountRef.current);
    replayedCountRef.current = state.events.length;
    for (const event of fresh) handleStreamEvent(event, true);
    if (state.completed_agents.length > 0) setRestoredAgents(state.completed_agents);
    if (state.next.length > 0) setWaitingNext(state.next);
  }

  function stopPolling() {
    if (pollTimerRef.current !== null) {
      window.clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }

  /** Keep the restored view in sync while a run is still active elsewhere. */
  function startPolling(taskId: string) {
    stopPolling();
    pollTimerRef.current = window.setInterval(async () => {
      try {
        const state = await getOrchestrationState(taskId);
        replayThread(state);
        if (!state.active) stopPolling();
      } catch {
        stopPolling();
      }
    }, 2500);
  }

  async function refreshWorkspaceFiles(taskId: string) {
    if (!taskId) return;
    setRefreshing(true);
    try {
      const paths = visibleWorkspacePaths(await listWorkspaceFiles(taskId));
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

  /** Open an existing project workspace from disk (dashboard → IDE). */
  async function loadWorkspace(taskId: string) {
    stopPolling();
    replayedCountRef.current = 0;
    setRefreshing(true);
    setEvents([]);
    setProgressLogs([]);
    setTerminalLines([]);
    setWaitingNext(null);
    setBugReport(null);
    setRestoredAgents([]);
    try {
      const [allPaths, state] = await Promise.all([
        listWorkspaceFiles(taskId),
        getOrchestrationState(taskId).catch(() => null),
      ]);
      const paths = visibleWorkspacePaths(allPaths);
      setFiles(Object.fromEntries(paths.map((path) => [path, ""])));
      setSelectedFile(null);
      setEditedContent("");
      setDirty(false);
      pushTerminal("log", `Opened workspace ${taskId} (${paths.length} files from disk).`);
      if (state) {
        replayThread(state);
        if (state.prompt) setPrompt(state.prompt);
        if (state.next.length > 0) {
          pushTerminal("log", `Paused for review before: ${state.next.join(", ")}`);
        } else if (state.active) {
          pushTerminal("log", "This run is still active on the server; progress keeps updating.");
          startPolling(taskId);
        }
      }
    } catch (err: any) {
      pushTerminal("error", `Could not open workspace ${taskId}: ${err.message || err}`);
    } finally {
      setRefreshing(false);
    }
  }

  async function submit() {
    if (!prompt.trim() || isStreaming) return;
    stopPolling();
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
    setRestoredAgents([]);
    replayedCountRef.current = 0;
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
    stopPolling();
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

  const completedAgents = new Set([
    ...restoredAgents,
    ...events.map((e) => e.agent).filter((agent): agent is string => Boolean(agent)),
  ]);

  return (
    <div className="h-full flex flex-col gap-2 min-h-0">
      {error && (
        <div className="shrink-0 text-xs text-danger bg-danger/10 border border-danger/30 px-3 py-1.5 rounded-lg">
          {error}
        </div>
      )}

      <div
        ref={layoutRef}
        style={
          {
            "--left-pane": `${paneLayout.left}px`,
            "--right-pane": `${paneLayout.right}px`,
          } as CSSProperties
        }
        className="flex-1 min-h-0 flex flex-col lg:flex-row gap-2 lg:gap-0 overflow-y-auto lg:overflow-hidden"
      >
        {/* Left: explorer */}
        <div className="w-full lg:w-[var(--left-pane)] lg:shrink-0 min-h-[360px] lg:min-h-0">
          <FileTree
            files={Object.keys(files).sort()}
            selected={selectedFile}
            onSelect={selectFile}
            onRefresh={threadId ? () => refreshWorkspaceFiles(threadId) : undefined}
            refreshing={refreshing}
          />
        </div>

        <SplitHandle
          orientation="vertical"
          label="Resize explorer"
          onResize={resizeExplorer}
          onReset={() => setPaneLayout((prev) => ({ ...prev, left: DEFAULT_LAYOUT.left }))}
        />

        {/* Middle: editor + terminal */}
        <div
          ref={middleRef}
          className="w-full lg:flex-1 lg:min-w-0 flex flex-col gap-2 lg:gap-0 min-h-[560px] lg:min-h-0"
        >
          <div className="flex-1 min-h-0">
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
          </div>
          <SplitHandle
            orientation="horizontal"
            label="Resize editor and terminal"
            onResize={resizeTerminal}
            onReset={() => setPaneLayout((prev) => ({ ...prev, terminal: DEFAULT_LAYOUT.terminal }))}
          />
          <div className="shrink-0 min-h-[96px]" style={{ height: paneLayout.terminal }}>
            <TerminalPanel
              lines={terminalLines}
              onClear={() => setTerminalLines([])}
              running={isStreaming}
            />
          </div>
        </div>

        <SplitHandle
          orientation="vertical"
          label="Resize chat panel"
          onResize={resizeChat}
          onReset={() => setPaneLayout((prev) => ({ ...prev, right: DEFAULT_LAYOUT.right }))}
        />

        {/* Right: MASS chat */}
        <div className="w-full lg:w-[var(--right-pane)] lg:shrink-0 min-h-[480px] lg:min-h-0">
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
            prompt={prompt}
            setPrompt={setPrompt}
            onSubmit={submit}
          />
        </div>
      </div>
    </div>
  );
}
