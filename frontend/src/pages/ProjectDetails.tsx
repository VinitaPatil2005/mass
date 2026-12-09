import { useParams, Link } from "react-router-dom";

export default function ProjectDetails() {
  const { id } = useParams();
  return (
    <div className="space-y-4">
      <Link to="/" className="text-sm text-slate-500 hover:text-slate-300">
        ← Dashboard
      </Link>
      <h1 className="text-xl font-bold text-slate-100">Project {id}</h1>
      <div className="ide-panel p-4 text-xs text-amber-300/90">
        Project history will appear here once persisted project storage is wired. Live work happens in
        the IDE Workspace.
      </div>
    </div>
  );
}
