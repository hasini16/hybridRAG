import type { ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { clearAuth, getEmail } from "../api/client";

const NAV_ITEMS = [
  { to: "/query", label: "Query Studio" },
  { to: "/documents", label: "Documents" },
  { to: "/evals", label: "Eval Benchmarks" },
];

export function Layout({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();

  function handleLogout() {
    clearAuth();
    navigate("/login");
  }

  return (
    <div className="min-h-screen flex flex-col bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="max-w-6xl mx-auto px-4 h-14 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <Link to="/query" className="font-semibold tracking-tight text-emerald-400">
              GroundTruth RAG
            </Link>
            <nav className="flex items-center gap-2 text-sm">
              {NAV_ITEMS.map((item) => (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`px-3 py-1.5 rounded-md transition ${
                    pathname === item.to
                      ? "bg-slate-800 text-white"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-400">
            <span>{getEmail()}</span>
            <button
              onClick={handleLogout}
              className="px-2.5 py-1 rounded border border-slate-700 hover:bg-slate-800 text-slate-200"
            >
              Sign out
            </button>
          </div>
        </div>
      </header>
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-6">{children}</main>
    </div>
  );
}
