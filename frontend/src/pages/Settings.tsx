import React, { useEffect, useState } from "react";
import { KeyRound } from "lucide-react";
import { ErrorBanner, LoadingState, StatusBadge } from "../components/common/StatusStates";
import { extractErrorMessage } from "../services/api";
import { agentService } from "../services/agent.service";
import { authService } from "../services/auth.service";
import type { HealthStatus, PlatformSettings } from "../types/api";

export function Settings() {
  const [settings, setSettings] = useState<PlatformSettings | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [pwMsg, setPwMsg] = useState<string | null>(null);
  const [pwError, setPwError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([agentService.getSettings(), agentService.getHealth()])
      .then(([s, h]) => {
        setSettings(s);
        setHealth(h);
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwMsg(null);
    setPwError(null);
    if (newPassword !== confirmPassword) {
      setPwError("New passwords do not match.");
      return;
    }
    try {
      await authService.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setPwMsg("Password updated. All previous refresh tokens have been revoked.");
    } catch (err) {
      setPwError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white">Platform Settings & Guardrails</h2>
        <p className="text-sm text-slate-400">
          Read-only runtime configuration loaded securely on the backend (secrets are never exposed to browser JS).
        </p>
      </div>

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingState label="Loading backend settings..." />}

      {!loading && settings && health && (
        <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-6 md:grid-cols-2">
          <div>
            <div className="text-xs text-slate-400">Effective Provider Mode</div>
            <div className="mt-1">
              <StatusBadge status={settings.effective_provider_mode} />
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-400">Database & Cache Connectivity</div>
            <div className="mt-1 text-sm text-slate-200">
              DB: <strong>{health.database}</strong> · Redis: <strong>{health.redis}</strong>
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-400">Small / Large / Embedding Models</div>
            <div className="mt-1 font-mono text-xs text-slate-200">
              {settings.small_model} / {settings.large_model} / {settings.embedding_model}
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-400">Server OpenAI Key Status</div>
            <div className="mt-1 font-mono text-xs text-slate-200">
              {settings.has_live_api_key
                ? `Configured (${settings.masked_api_key})`
                : "Not configured (offline simulated mode)"}
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-400">Max Run Budget / Agent Loops / Retries</div>
            <div className="mt-1 text-sm text-slate-200">
              ${settings.max_run_budget_usd.toFixed(2)} · {settings.max_agent_rounds} rounds ·{" "}
              {settings.max_agent_retries} retries
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-400">Upload Limit & Rate Limit</div>
            <div className="mt-1 text-sm text-slate-200">
              {(settings.max_upload_bytes / (1024 * 1024)).toFixed(1)} MB ·{" "}
              {settings.rate_limit_requests_per_minute} req/min
            </div>
          </div>
        </div>
      )}

      <form
        onSubmit={(e) => void handlePasswordChange(e)}
        className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-6"
      >
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <KeyRound className="h-4 w-4 text-indigo-400" />
          Account Security — Change Password
        </div>
        {pwError && <ErrorBanner message={pwError} />}
        {pwMsg && (
          <div className="rounded-lg border border-emerald-500/40 bg-emerald-950/30 p-3 text-xs text-emerald-200">
            {pwMsg}
          </div>
        )}
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <input
            type="password"
            required
            placeholder="Current password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          <input
            type="password"
            required
            minLength={8}
            placeholder="New password (min 8 chars)"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          <input
            type="password"
            required
            minLength={8}
            placeholder="Confirm new password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <button
          type="submit"
          className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
        >
          Update Password
        </button>
      </form>
    </div>
  );
}
