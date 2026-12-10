import axios from "axios";
import type { WorkspaceProjectList } from "../types/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

const api = axios.create({
  baseURL: API_BASE,
  timeout: 8000,
});

// Mock fallback when backend not running (Step 2 not yet)
const USE_MOCK = false; // set true to force mock

async function withMock<T>(fn: () => Promise<T>, mock: T): Promise<T> {
  if (USE_MOCK) return mock;
  try {
    return await fn();
  } catch {
    return mock;
  }
}

export async function getHealth() {
  return withMock(
    () => api.get("/health").then((r) => r.data),
    {
      status: "ok (mock)",
      database: "up (mock)",
      ollama: {
        status: "down",
        base_url: "http://localhost:11434",
        configured_model: "qwen2.5-coder:3b",
        models: [],
      },
    }
  );
}

export async function listProjects() {
  return withMock(() => api.get("/projects").then((r) => r.data), []);
}

export async function createProject(payload: { user_requirement: string; name?: string }) {
  return withMock(
    () => api.post("/projects", payload).then((r) => r.data),
    {
      id: "mock-id",
      name: payload.name || "mock",
      status: "pending",
      user_requirement: payload.user_requirement,
    }
  );
}

export async function getProject(id: string) {
  return withMock(
    () => api.get(`/projects/${id}`).then((r) => r.data),
    { id, name: "mock", status: "pending", user_requirement: "mock req" }
  );
}

// --- MASS Multi-Agent SSE Streaming & Human-in-the-Loop Review ---

export interface StreamEvent {
  thread_id: string;
  agent?: string;
  status: "progress" | "completed" | "waiting_for_review" | "tool" | "log";
  step?: string;
  detail?: string;
  message?: string;
  tool?: string;
  ok?: boolean;
  exit_code?: number | null;
  data?: Record<string, any>;
  next?: string[];
  ts?: string;
}

export interface OrchestrationState {
  thread_id: string;
  exists: boolean;
  active: boolean;
  status: string;
  next: string[];
  prompt: string | null;
  is_complete: boolean | null;
  completed_agents: string[];
  events: StreamEvent[];
}

/** Graph snapshot + replayable events, used to restore the IDE after a reload. */
export async function getOrchestrationState(threadId: string): Promise<OrchestrationState> {
  const r = await api.get(`/orchestrate/state/${threadId}`);
  return {
    ...r.data,
    next: r.data.next || [],
    completed_agents: r.data.completed_agents || [],
    events: r.data.events || [],
  };
}

async function consumeSSEStream(
  response: Response,
  onEvent: (event: StreamEvent) => void
): Promise<void> {
  if (!response.ok || !response.body) {
    const errText = await response.text();
    throw new Error(`Stream error (${response.status}): ${errText}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() || "";

    for (const chunk of chunks) {
      const line = chunk.split("\n").find((l) => l.startsWith("data: "));
      if (!line) continue;

      const jsonStr = line.replace(/^data:\s*/, "").trim();
      if (!jsonStr) continue;

      onEvent(JSON.parse(jsonStr) as StreamEvent);
    }
  }
}

export async function streamOrchestration(
  userPrompt: string,
  threadId: string | undefined,
  onEvent: (event: StreamEvent) => void
): Promise<void> {
  const response = await fetch(`${API_BASE}/orchestrate/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_prompt: userPrompt,
      thread_id: threadId || undefined,
    }),
  });

  await consumeSSEStream(response, onEvent);
}

export async function submitOrchestrationReview(
  threadId: string,
  approved: boolean,
  feedback: string | null,
  onEvent: (event: StreamEvent) => void
): Promise<void> {
  const response = await fetch(`${API_BASE}/orchestrate/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      thread_id: threadId,
      approved,
      feedback: feedback || null,
    }),
  });

  await consumeSSEStream(response, onEvent);
}

// --- Workspace file API (IDE file explorer / editor) ---

export async function listWorkspaceProjects(): Promise<WorkspaceProjectList> {
  const r = await api.get("/workspace/projects");
  return { projects: r.data.projects || [], workspace_root: r.data.workspace_root || "" };
}

export async function listWorkspaceFiles(taskId: string): Promise<string[]> {
  const r = await api.get(`/workspace/${taskId}/files`);
  return r.data.files || [];
}

export async function readWorkspaceFile(taskId: string, path: string): Promise<string> {
  const r = await api.get(`/workspace/${taskId}/file`, { params: { path } });
  return r.data.content ?? "";
}

export async function saveWorkspaceFile(taskId: string, path: string, content: string): Promise<void> {
  await api.put(`/workspace/${taskId}/file`, { path, content });
}

export default api;