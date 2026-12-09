import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getHealth } from "../services/api";
import type { HealthResponse } from "../types/api";

export default function Dashboard() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  useEffect(() => {
    getHealth().then(setHealth).catch(() => {});
  }, []);
  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold text-slate-100">Dashboard</h1>
        <Link
          to="/create"
          className="bg-indigo-600 hover:bg-indigo-500 text-white px-4 py-2 rounded-lg text-sm font-medium transition"
        >
          + New Project
        </Link>
      </div>
      <div className="grid md:grid-cols-3 gap-4">
        <div className="ide-panel p-4">
          <div className="text-xs text-slate-500 uppercase tracking-wider">Backend</div>
          <div className="text-sm font-semibold text-slate-100 mt-1">{health?.status || "loading"}</div>
          <div className="text-xs text-slate-500 mt-1">DB: {health?.database}</div>
        </div>
        <div className="ide-panel p-4">
          <div className="text-xs text-slate-500 uppercase tracking-wider">Ollama</div>
          <div className="text-sm text-slate-100 mt-1">{health?.ollama?.status || "-"}</div>
          <div className="text-xs text-slate-500 mt-1">{health?.ollama?.configured_model}</div>
        </div>
        <div className="ide-panel p-4">
          <div className="text-xs text-slate-500 uppercase tracking-wider">Mode</div>
          <div className="text-sm text-slate-100 mt-1">Local-first multi-agent</div>
          <div className="text-xs text-slate-500 mt-1">Qwen2.5-Coder + LangGraph</div>
        </div>
      </div>
      <div className="rounded-xl border border-[#1e2638] bg-[#0b1120] text-emerald-300 p-4 font-mono text-xs">
        Open the IDE Workspace to run the 7-agent pipeline with live file, terminal, and chat panels.
      </div>
    </div>
  );
}
