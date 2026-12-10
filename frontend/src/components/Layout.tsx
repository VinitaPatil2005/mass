import { Link, useLocation } from "react-router-dom";

const nav = [
  { path: "/", label: "Dashboard" },
  { path: "/create", label: "IDE Workspace" },
];

export default function Layout({ children }: { children: React.ReactNode }) {
  const loc = useLocation();
  const isIde = loc.pathname.startsWith("/create");
  return (
    <div className="h-dvh bg-base text-ink flex flex-col overflow-hidden">
      <header className="shrink-0 z-20 bg-surface border-b border-line">
        <div className="w-full px-3 py-1 flex items-center justify-between gap-3">
          <Link to="/" className="flex items-center p-1.5">
            <img src="/mass-logo-white.png" alt="MASS" className="h-6 sm:h-7 w-auto" />
          </Link>
          <nav className="flex gap-1">
            {nav.map((n) => {
              const active = loc.pathname === n.path;
              return (
                <Link
                  key={n.path}
                  to={n.path}
                  className={`px-2.5 py-1 rounded-lg text-sm whitespace-nowrap transition border ${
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
            className="hidden sm:inline text-xs text-muted hover:text-accent transition"
          >
            API Docs →
          </a>
        </div>
      </header>
      <main
        className={
          isIde
            ? "flex-1 min-h-0 overflow-hidden px-2 py-2"
            : "flex-1 min-h-0 overflow-y-auto w-full max-w-[1900px] mx-auto px-4 py-4"
        }
      >
        {children}
      </main>
    </div>
  );
}
