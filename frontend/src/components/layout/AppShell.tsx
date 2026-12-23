import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Coins,
  Cpu,
  FileSpreadsheet,
  Layers,
  LogOut,
  Settings as SettingsIcon,
  Shield,
  Sliders,
  Wrench,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: BarChart3, permission: "dashboard:read" },
  { to: "/tokens", label: "Token Accounting", icon: Coins, permission: "experiments:read" },
  { to: "/context", label: "Context Experiments", icon: Layers, permission: "experiments:read" },
  { to: "/sampling", label: "Sampling Study", icon: Sliders, permission: "experiments:read" },
  { to: "/tools", label: "Native Tool Calling", icon: Wrench, permission: "experiments:read" },
  { to: "/optimisation", label: "Cost Optimisation", icon: Cpu, permission: "experiments:read" },
  { to: "/agents", label: "Agent Monitor", icon: Activity, permission: "agents:monitor" },
  { to: "/reports", label: "Reports", icon: FileSpreadsheet, permission: "reports:read" },
  { to: "/settings", label: "Settings", icon: SettingsIcon, permission: "settings:read" },
  { to: "/access-control", label: "Access Control", icon: Shield, permission: "users:manage" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, hasPermission, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      <aside className="flex w-64 shrink-0 flex-col justify-between border-r border-slate-800 bg-slate-900/80 px-4 py-6">
        <div>
          <div className="mb-8 px-2">
            <div className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
              Topic 6 · LLMs in Code
            </div>
            <h1 className="mt-1 text-lg font-bold text-white">Agentic Engineering</h1>
          </div>
          <nav className="space-y-1">
            {NAV_ITEMS.filter((item) => hasPermission(item.permission)).map(
              ({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === "/"}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                      isActive
                        ? "bg-indigo-600/20 text-indigo-300 ring-1 ring-indigo-500/40"
                        : "text-slate-400 hover:bg-slate-800/70 hover:text-slate-100"
                    }`
                  }
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </NavLink>
              )
            )}
          </nav>
        </div>

        {user && (
          <div className="mt-6 rounded-xl border border-slate-800 bg-slate-950/70 p-3">
            <div className="truncate text-xs font-semibold text-white">
              {user.full_name || user.email}
            </div>
            <div className="truncate font-mono text-[10px] text-slate-400">{user.email}</div>
            <div className="mt-2 flex flex-wrap gap-1">
              {user.roles.map((r) => (
                <span
                  key={r}
                  className="rounded bg-indigo-500/20 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-indigo-300"
                >
                  {r}
                </span>
              ))}
            </div>
            <button
              type="button"
              onClick={() => void handleLogout()}
              className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </button>
          </div>
        )}
      </aside>
      <main className="flex-1 overflow-y-auto p-8">
        <div className="mx-auto max-w-6xl space-y-6">{children}</div>
      </main>
    </div>
  );
}
