import { useParams, Link } from "react-router-dom";
export default function ProjectDetails() {
  const { id } = useParams();
  return (
    <div className="space-y-4">
      <Link to="/" className="text-sm text-slate-500">← Dashboard</Link>
      <h1 className="text-xl font-bold">Project {id}</h1>
      <div className="bg-amber-50 border p-3 rounded text-xs">Mock details — real data from GET /api/projects/{id}/requirements after backend Step 2 + Requirement Agent.</div>
    </div>
  );
}
