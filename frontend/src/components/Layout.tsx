import { Link, useLocation } from "react-router-dom";

const nav = [
  { path: "/", label: "Dashboard" },
  { path: "/create", label: "IDE Workspace" },
];

export default function Layout({ children }: { children: React.ReactNode }) {
  const loc = useLocation();
  return (
    <div className="min-h-screen bg-base text-ink flex flex-col">
      <header className="sticky top-0 z-20 bg-surface/95 backdrop-blur border-b border-line">
        <div className="max-w-[1900px] mx-auto px-4 py-2.5 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center">
            <img src="/mass-logo-white.png" alt="MASS" className="h-7 sm:h-8 w-auto" />
          </Link>
          <nav className="flex gap-1.5">
            {nav.map((n) => {
              const active = loc.pathname === n.path;
              return (
                <Link
                  key={n.path}
                  to={n.path}
                  className={`px-3 py-1.5 rounded-lg text-sm transition border ${
                    active
                      ? "bg-accent/10 text-accent border-accent/30"
                      : "text-secondary hover:text-ink hover:bg-elevated border-transparent"
                  }`}
                >
                  {n.label}
                </Link>
              );
            })}
          </nav>
          <a
            href="http://localhost:8005/docs"
            target="_blank"
            className="text-xs text-muted hover:text-accent transition"
          >
            API Docs →
          </a>
        </div>
      </header>
      <main className="flex-1 max-w-[1900px] w-full mx-auto px-4 py-4">{children}</main>
    </div>
  );
}
