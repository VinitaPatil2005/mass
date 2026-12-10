import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getHealth, listWorkspaceProjects } from "../services/api";
import type { HealthResponse, WorkspaceProject } from "../types/api";

function timeAgo(iso: string): string {
  const then = new Date(iso).getTime();
  if (!Number.isFinite(then)) return "";
  const seconds = Math.max(0, (Date.now() - then) / 1000);
  if (seconds < 60) return "just now";
  const minutes = seconds / 60;
  if (minutes < 60) return `${Math.floor(minutes)}m ago`;
  const hours = minutes / 60;
  if (hours < 24) return `${Math.floor(hours)}h ago`;
  const days = hours / 24;
  if (days < 30) return `${Math.floor(days)}d ago`;
  return new Date(iso).toLocaleDateString();
}

function formatBytes(bytes: number): string {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function ProjectStatus({ project }: { project: WorkspaceProject }) {
  if (project.active && project.status === "waiting_for_review") {
    return (
      <span className="shrink-0 text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full border border-warning/40 bg-warning/10 text-warning">
        Needs review
      </span>
    );
  }
  if (project.active) {
    return (
      <span className="shrink-0 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full border border-accent/40 bg-accent/10 text-accent">
        <span className="w-1.5 h-1.5 rounded-full bg-accent animate-pulse" />
        Ongoing
      </span>
    );
  }
  return (
    <span className="shrink-0 text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full border border-line bg-elevated text-muted">
      Previous
    </span>
  );
}

export default function Dashboard() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [projects, setProjects] = useState<WorkspaceProject[]>([]);
  const [workspaceRoot, setWorkspaceRoot] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadProjects = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listWorkspaceProjects();
      setProjects(data.projects);
      setWorkspaceRoot(data.workspace_root);
      setError(null);
    } catch (err: any) {
      setError(err.message || "Could not load projects.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    getHealth().then(setHealth).catch(() => {});
    void loadProjects();
  }, [loadProjects]);

  const ongoing = projects.filter((p) => p.active);
  const previous = projects.filter((p) => !p.active);

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold text-ink">Dashboard</h1>
        <Link
          to="/create"
          className="bg-accent hover:bg-accenthover text-white px-4 py-2 rounded-lg text-sm font-medium transition"
        >
          + New Project
        </Link>
      </div>
      <div className="grid md:grid-cols-3 gap-4">
        <div className="ide-panel p-4">
          <div className="text-xs text-muted uppercase tracking-wider">Backend</div>
          <div className="text-sm font-semibold text-ink mt-1">{health?.status || "loading"}</div>
          <div className="text-xs text-muted mt-1">DB: {health?.database}</div>
        </div>
        <div className="ide-panel p-4">
          <div className="text-xs text-muted uppercase tracking-wider">Ollama</div>
          <div className="text-sm text-ink mt-1">{health?.ollama?.status || "-"}</div>
          <div className="text-xs text-muted mt-1">{health?.ollama?.configured_model}</div>
        </div>
        <div className="ide-panel p-4">
          <div className="text-xs text-muted uppercase tracking-wider">Mode</div>
          <div className="text-sm text-ink mt-1">Local-first multi-agent</div>
          <div className="text-xs text-muted mt-1">Qwen2.5-Coder + LangGraph</div>
        </div>
      </div>

      <section className="space-y-3">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-baseline gap-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-ink">Projects</h2>
            <span className="text-xs text-muted">
              {ongoing.length > 0 && `${ongoing.length} ongoing · `}
              {previous.length} previous
            </span>
          </div>
          <button
            type="button"
            onClick={() => void loadProjects()}
            disabled={loading}
            className="ide-btn"
            title="Refresh project list"
          >
            {loading ? "Loading…" : "↻ Refresh"}
          </button>
        </div>

        {error && (
          <div className="text-xs text-danger bg-danger/10 border border-danger/30 px-3 py-2 rounded-lg">
            {error}
          </div>
        )}

        {!error && !loading && projects.length === 0 && (
          <div className="ide-panel p-6 text-center text-sm text-muted">
            No projects yet. Start a run in the{" "}
            <Link to="/create" className="text-accent hover:underline">
              IDE Workspace
            </Link>{" "}
            and it will show up here.
          </div>
        )}

        {projects.length > 0 && (
          <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-3">
            {projects.map((project) => (
              <Link
                key={project.task_id}
                to={`/create?thread=${project.task_id}`}
                className="ide-panel p-4 flex flex-col gap-2 hover:border-accent/60 transition group"
              >
                <div className="flex items-start justify-between gap-2">
                  <span
                    className="text-sm font-semibold text-ink leading-snug line-clamp-2 group-hover:text-accent transition"
                    title={project.prompt || project.title}
                  >
                    {project.title}
                  </span>
                  <ProjectStatus project={project} />
                </div>
                <div className="text-[11px] font-mono text-muted truncate">{project.task_id}</div>
                <div className="flex items-center gap-3 text-[11px] text-muted mt-auto">
                  <span>{project.file_count} files</span>
                  <span>{formatBytes(project.size_bytes)}</span>
                  <span className="ml-auto">{timeAgo(project.updated_at)}</span>
                </div>
              </Link>
            ))}
          </div>
        )}

        {workspaceRoot && (
          <p className="text-[11px] text-muted font-mono truncate" title={workspaceRoot}>
            Generated projects are stored in {workspaceRoot}
          </p>
        )}
      </section>
    </div>
  );
}
