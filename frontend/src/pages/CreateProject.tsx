import { useState } from "react";
import { createProject } from "../services/api";

export default function CreateProject() {
  const [req, setReq] = useState("Build a task management app with auth, task CRUD, assignment, status, search, admin dashboard.");
  const [name, setName] = useState("");
  const [msg, setMsg] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const p = await createProject({ user_requirement: req, name: name || undefined });
    setMsg(`Mock created: ${p.id} — will be real after backend Step 2`);
  }
  return (
    <div className="max-w-2xl space-y-4">
      <h1 className="text-xl font-bold">Create Project</h1>
      <p className="text-sm text-slate-600">Requirement → Planner → Architect flow (mock until backend ready).</p>
      <form onSubmit={submit} className="bg-white border rounded p-6 space-y-3">
        <input value={name} onChange={e => setName(e.target.value)} placeholder="project name (optional)" className="w-full border rounded px-3 py-2 text-sm" />
        <textarea value={req} onChange={e => setReq(e.target.value)} rows={5} className="w-full border rounded px-3 py-2 text-sm" />
        <button className="bg-mass-600 text-white px-4 py-2 rounded text-sm">Create (mock)</button>
        {msg && <div className="text-xs bg-green-50 border p-2 rounded">{msg}</div>}
      </form>
    </div>
  );
}
