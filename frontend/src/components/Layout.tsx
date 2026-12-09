import { Link, useLocation } from "react-router-dom";

const nav = [
  { path: "/", label: "Dashboard" },
  { path: "/create", label: "IDE Workspace" },
];

export default function Layout({ children }: { children: React.ReactNode }) {
  const loc = useLocation();
  return (
    <div className="min-h-screen bg-[#0a0e17] text-slate-200 flex flex-col">
      <header className="sticky top-0 z-20 bg-[#0b0f1a]/95 backdrop-blur border-b border-[#1c2436]">
        <div className="max-w-[1900px] mx-auto px-4 py-2.5 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-2.5 font-bold text-slate-100">
            <span className="w-7 h-7 rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-xs font-black text-white shadow-lg shadow-indigo-950/60">
              M
            </span>
            <span>
              MASS{" "}
              <span className="font-normal text-slate-500 text-xs hidden sm:inline">
                Multi-Agent Software Engineering
              </span>
            </span>
          </Link>
          <nav className="flex gap-1.5">
            {nav.map((n) => (
              <Link
                key={n.path}
                to={n.path}
                className={`px-3 py-1.5 rounded-lg text-sm transition ${
                  loc.pathname === n.path
                    ? "bg-indigo-500/15 text-indigo-300 border border-indigo-500/30"
                    : "text-slate-400 hover:text-slate-200 hover:bg-[#161e30] border border-transparent"
                }`}
              >
                {n.label}
              </Link>
            ))}
          </nav>
          <a
            href="http://localhost:8005/docs"
            target="_blank"
            className="text-xs text-slate-500 hover:text-indigo-300 transition"
          >
            API Docs →
          </a>
        </div>
      </header>
      <main className="flex-1 max-w-[1900px] w-full mx-auto px-4 py-4">{children}</main>
      <footer className="text-center text-[11px] text-slate-600 pb-4">
        MASS · local-first multi-agent engineering · VinitaPatil2005
      </footer>
    </div>
  );
}
