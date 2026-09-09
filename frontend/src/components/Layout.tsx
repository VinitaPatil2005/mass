import { Link, useLocation } from "react-router-dom";

const nav = [
  { path: "/", label: "Dashboard" },
  { path: "/create", label: "Create Project" }
];

export default function Layout({ children }: { children: React.ReactNode }) {
  const loc = useLocation();
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 bg-white border-b">
        <div className="max-w-7xl mx-auto px-6 py-3 flex items-center justify-between">
          <Link to="/" className="font-bold text-mass-700">MASS <span className="font-normal text-slate-500 text-sm">Multi-Agent</span></Link>
          <nav className="flex gap-3">
            {nav.map(n => (
              <Link key={n.path} to={n.path} className={`px-3 py-1.5 rounded text-sm ${loc.pathname === n.path ? "bg-mass-600 text-white" : "text-slate-600 hover:bg-slate-100"}`}>{n.label}</Link>
            ))}
          </nav>
          <a href="http://localhost:8005/docs" target="_blank" className="text-xs text-slate-500">API Docs →</a>
        </div>
      </header>
      <main className="max-w-7xl mx-auto px-6 py-8">{children}</main>
      <footer className="text-center text-xs text-slate-400 py-6">MASS — Supabase + Ollama local — VinitaPatil2005</footer>
    </div>
  );
}
