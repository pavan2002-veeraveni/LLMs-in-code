import React, { useEffect, useState } from "react";
import { RefreshCw, Shield, UserPlus } from "lucide-react";
import { ErrorBanner, LoadingState, StatusBadge } from "../components/common/StatusStates";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../services/api";
import { authService } from "../services/auth.service";
import type { AuditLogItem, PermissionItem, RoleItem, UserProfile } from "../types/api";

export function AccessControl() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [roles, setRoles] = useState<RoleItem[]>([]);
  const [permissions, setPermissions] = useState<PermissionItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [newEmail, setNewEmail] = useState("");
  const [newName, setNewName] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState("engineer");

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [u, r, p, a] = await Promise.all([
        authService.listUsers(),
        authService.listRoles(),
        authService.listPermissions(),
        authService.listAuditLogs(50),
      ]);
      setUsers(u);
      setRoles(r);
      setPermissions(p);
      setAuditLogs(a);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const handleToggleRole = async (target: UserProfile, roleName: string) => {
    setError(null);
    setSuccessMsg(null);
    const hasIt = target.roles.includes(roleName);
    const updated = hasIt
      ? target.roles.filter((r) => r !== roleName)
      : [...target.roles, roleName];
    if (updated.length === 0) {
      setError("Each user must retain at least one role.");
      return;
    }
    try {
      await authService.updateUserRoles(target.id, updated);
      setSuccessMsg(`Updated roles for ${target.email}.`);
      await loadAll();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleToggleActive = async (target: UserProfile) => {
    setError(null);
    setSuccessMsg(null);
    try {
      await authService.updateUserStatus(target.id, !target.is_active);
      setSuccessMsg(`${target.email} is now ${!target.is_active ? "active" : "deactivated"}.`);
      await loadAll();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);
    try {
      await authService.createUser({
        email: newEmail,
        full_name: newName,
        password: newPassword,
        roles: [newRole],
      });
      setNewEmail("");
      setNewName("");
      setNewPassword("");
      setSuccessMsg(`Created user ${newEmail} with role '${newRole}'.`);
      await loadAll();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="flex items-center gap-2 text-2xl font-bold text-white">
            <Shield className="h-6 w-6 text-indigo-400" />
            Access Control & RBAC Console
          </h2>
          <p className="text-sm text-slate-400">
            Manage platform users, role assignments, permission matrices, and security audit logs.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadAll()}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {error && <ErrorBanner message={error} />}
      {successMsg && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-950/30 p-3 text-xs text-emerald-200">
          {successMsg}
        </div>
      )}
      {loading && <LoadingState label="Loading RBAC users, roles, and audit events..." />}

      {!loading && (
        <>
          <form
            onSubmit={(e) => void handleCreateUser(e)}
            className="grid grid-cols-1 gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-5 md:grid-cols-5"
          >
            <div className="md:col-span-5 flex items-center gap-2 text-sm font-semibold text-white">
              <UserPlus className="h-4 w-4 text-indigo-400" />
              Provision New User
            </div>
            <input
              type="text"
              required
              placeholder="Full name"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
            <input
              type="email"
              required
              placeholder="Email address"
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="Password (min 8)"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
            <select
              value={newRole}
              onChange={(e) => setNewRole(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            >
              {roles.map((r) => (
                <option key={r.name} value={r.name}>
                  {r.name}
                </option>
              ))}
            </select>
            <button
              type="submit"
              className="rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
            >
              Create User
            </button>
          </form>

          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">Users & Role Assignments</h3>
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-4">User</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Roles</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="py-2.5 pr-4">
                      <div className="font-medium text-white">{u.full_name || "—"}</div>
                      <div className="font-mono text-[11px] text-slate-400">{u.email}</div>
                    </td>
                    <td className="py-2.5 pr-4">
                      <StatusBadge status={u.is_active ? "success" : "failed"} />
                    </td>
                    <td className="py-2.5 pr-4">
                      <div className="flex flex-wrap gap-2">
                        {roles.map((role) => {
                          const assigned = u.roles.includes(role.name);
                          return (
                            <label
                              key={role.name}
                              className={`inline-flex cursor-pointer items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] ${
                                assigned
                                  ? "border-indigo-500/60 bg-indigo-600/20 text-indigo-200"
                                  : "border-slate-700 bg-slate-950 text-slate-400"
                              }`}
                            >
                              <input
                                type="checkbox"
                                checked={assigned}
                                onChange={() => void handleToggleRole(u, role.name)}
                                disabled={u.id === currentUser?.id && role.name === "admin"}
                              />
                              {role.name}
                            </label>
                          );
                        })}
                      </div>
                    </td>
                    <td className="py-2.5">
                      <button
                        type="button"
                        disabled={u.id === currentUser?.id}
                        onClick={() => void handleToggleActive(u)}
                        className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] text-slate-200 hover:bg-slate-700 disabled:opacity-40"
                      >
                        {u.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">Role-Permission Matrix</h3>
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-4">Permission</th>
                  {roles.map((r) => (
                    <th key={r.name} className="py-2 pr-4 uppercase">
                      {r.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {permissions.map((perm) => (
                  <tr key={perm.code}>
                    <td className="py-2 pr-4">
                      <div className="font-mono text-slate-200">{perm.code}</div>
                      <div className="text-[11px] text-slate-500">{perm.description}</div>
                    </td>
                    {roles.map((r) => (
                      <td key={`${r.name}-${perm.code}`} className="py-2 pr-4">
                        {r.permissions.includes(perm.code) ? (
                          <span className="font-semibold text-emerald-400">Allowed</span>
                        ) : (
                          <span className="text-slate-600">—</span>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">Security & Auth Audit Logs</h3>
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Time</th>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Resource</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {auditLogs.map((entry) => (
                  <tr key={entry.id}>
                    <td className="py-2 pr-3 text-slate-400">
                      {new Date(entry.created_at).toLocaleString()}
                    </td>
                    <td className="py-2 pr-3 font-mono text-indigo-300">{entry.action}</td>
                    <td className="py-2 pr-3 font-mono text-slate-300">{entry.resource}</td>
                    <td className="py-2 pr-3">
                      <StatusBadge
                        status={
                          entry.status === "success"
                            ? "success"
                            : entry.status === "denied" || entry.status === "failed"
                              ? "failed"
                              : entry.status
                        }
                      />
                    </td>
                    <td className="py-2 font-mono text-[11px] text-slate-400">
                      {JSON.stringify(entry.details)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
