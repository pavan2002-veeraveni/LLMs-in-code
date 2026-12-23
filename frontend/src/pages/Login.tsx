import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../services/api";
import { ErrorBanner } from "../components/common/StatusStates";

const DEMO_ACCOUNTS = [
  {
    role: "Admin",
    badgeClass: "bg-indigo-500/20 text-indigo-300",
    email: "admin@platform.local",
    password: "Adm-eb_XjFt8wlxmogRA!",
    access: "Full access + RBAC & Audit Logs",
  },
  {
    role: "Engineer",
    badgeClass: "bg-emerald-500/20 text-emerald-300",
    email: "engineer@platform.local",
    password: "EngineerPass123!",
    access: "Run experiments, agents & reports",
  },
  {
    role: "Viewer",
    badgeClass: "bg-amber-500/20 text-amber-300",
    email: "viewer@platform.local",
    password: "ViewerPass123!",
    access: "Read-only dashboards & reports",
  },
];

export function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || "/";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await login(email, password);
      navigate(from, { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const applyDemo = (demoEmail: string, demoPassword: string) => {
    setEmail(demoEmail);
    setPassword(demoPassword);
    setError(null);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/90 p-8 shadow-xl">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-600/20 text-indigo-400 ring-1 ring-indigo-500/40">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-white">Sign in to Agentic Platform</h1>
          <p className="mt-1 text-xs text-slate-400">
            Role-based access control protects experiments, agents, and reports.
          </p>
        </div>

        {error && (
          <div className="mb-4">
            <ErrorBanner message={error} />
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div>
            <label htmlFor="login-email" className="block text-xs font-medium text-slate-300">
              Email Address
            </label>
            <input
              id="login-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@platform.local"
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="login-password" className="block text-xs font-medium text-slate-300">
              Password
            </label>
            <input
              id="login-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:opacity-50"
          >
            {submitting ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <div className="mt-6 rounded-xl border border-slate-800 bg-slate-950/70 p-4">
          <div className="mb-2.5 flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-200">Demo Assessment Accounts</span>
            <span className="text-[10px] text-slate-400">Click Use to autofill</span>
          </div>
          <div className="space-y-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <div
                key={acc.email}
                className="flex items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-slate-900/60 px-3 py-2"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${acc.badgeClass}`}
                    >
                      {acc.role}
                    </span>
                    <span className="truncate text-[10px] text-slate-400">{acc.access}</span>
                  </div>
                  <div className="mt-1 truncate font-mono text-[11px] text-slate-200">
                    {acc.email}
                  </div>
                  <div className="truncate font-mono text-[10px] text-slate-400">
                    {acc.password}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => applyDemo(acc.email, acc.password)}
                  className="shrink-0 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] font-medium text-slate-200 transition hover:bg-indigo-600 hover:text-white"
                >
                  Use
                </button>
              </div>
            ))}
          </div>
        </div>

        <p className="mt-5 text-center text-xs text-slate-400">
          Need an account?{" "}
          <Link to="/register" className="font-medium text-indigo-400 hover:text-indigo-300">
            Create Viewer Account
          </Link>
        </p>
      </div>
    </div>
  );
}
