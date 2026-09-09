import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api",
  timeout: 8000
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
    () => api.get("/health").then(r => r.data),
    { status: "ok (mock)", database: "up (mock)", ollama: { status: "down", base_url: "http://localhost:11434", configured_model: "qwen2.5-coder:7b", models: [] } }
  );
}
export async function listProjects() {
  return withMock(() => api.get("/projects").then(r => r.data), []);
}
export async function createProject(payload: { user_requirement: string; name?: string }) {
  return withMock(() => api.post("/projects", payload).then(r => r.data), { id: "mock-id", name: payload.name || "mock", status: "pending", user_requirement: payload.user_requirement });
}
export async function getProject(id: string) {
  return withMock(() => api.get(`/projects/${id}`).then(r => r.data), { id, name: "mock", status: "pending", user_requirement: "mock req" });
}

export default api;
