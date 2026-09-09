import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getHealth } from "../services/api";
import type { HealthResponse } from "../types/api";

export default function Dashboard() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  useEffect(() => { getHealth().then(setHealth).catch(() => {}); }, []);
  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <Link to="/create" className="bg-mass-600 text-white px-4 py-2 rounded text-sm">+ New Project</Link>
      </div>
      <div className="grid md:grid-cols-3 gap-4">
        <div className="bg-white border rounded p-4"><div className="text-xs text-slate-500">Backend</div><div className="text-sm font-semibold">{health?.status || "loading"}</div><div className="text-xs text-slate-400">DB: {health?.database}</div></div>
        <div className="bg-white border rounded p-4"><div className="text-xs text-slate-500">Ollama</div><div className="text-sm">{health?.ollama?.status || "-"}</div><div className="text-xs text-slate-400">{health?.ollama?.configured_model}</div></div>
        <div className="bg-white border rounded p-4"><div className="text-xs text-slate-500">Mode</div><div className="text-sm">Supabase primary + mock fallback</div><div className="text-xs text-slate-400">feature/frontend-shell</div></div>
      </div>
      <div className="bg-slate-900 text-green-300 rounded p-4 font-mono text-xs">Frontend shell ready — mock API active until backend Step 2 (port 8005). `npm run dev` → http://localhost:5173</div>
    </div>
  );
}
