import { useEffect, useState } from "react";
import { RefreshCw, StopCircle } from "lucide-react";
import {
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from "../components/common/StatusStates";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../services/api";
import { agentService } from "../services/agent.service";
import type { AgentLogItem, AgentRunStatusItem } from "../types/api";

export function AgentMonitor() {
  const { hasPermission } = useAuth();
  const canCancel = hasPermission("agents:cancel");
  const [runs, setRuns] = useState<AgentRunStatusItem[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [logs, setLogs] = useState<AgentLogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRuns = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await agentService.getAgentStatus();
      setRuns(list);
      if (list.length > 0 && !selectedRunId) {
        setSelectedRunId(list[0].run_id);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadRuns();
  }, []);

  useEffect(() => {
    if (!selectedRunId) return;
    void agentService
      .getAgentLogs(selectedRunId)
      .then(setLogs)
      .catch((err) => setError(extractErrorMessage(err)));
  }, [selectedRunId]);

  const handleCancel = async (runId: string) => {
    setError(null);
    try {
      await agentService.cancelRun(runId);
      await loadRuns();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white">Agent Execution Monitor</h2>
          <p className="text-sm text-slate-400">
            Inspect Supervisor and specialised agent states, retries, durations, and structured logs.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadRuns()}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingState label="Loading agent run telemetry..." />}

      {!loading && runs.length === 0 && (
        <EmptyState
          title="No agent runs recorded"
          description="Execute any assessment module to inspect live agent orchestration logs."
        />
      )}

      {!loading && runs.length > 0 && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Agent</th>
                  <th className="py-2 pr-3">State</th>
                  <th className="py-2 pr-3">Duration</th>
                  <th className="py-2 pr-3">Retries</th>
                  <th className="py-2 pr-3">Error</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {runs.map((r) => (
                  <tr
                    key={r.run_id}
                    onClick={() => setSelectedRunId(r.run_id)}
                    className={`cursor-pointer hover:bg-slate-800/50 ${
                      selectedRunId === r.run_id ? "bg-indigo-950/40" : ""
                    }`}
                  >
                    <td className="py-2.5 pr-3 font-medium text-indigo-300">{r.agent_name}</td>
                    <td className="py-2.5 pr-3">
                      <StatusBadge status={r.state} />
                    </td>
                    <td className="py-2.5 pr-3">{r.duration_ms.toFixed(1)} ms</td>
                    <td className="py-2.5 pr-3">{r.retry_count}</td>
                    <td className="py-2.5 pr-3 text-[11px] text-rose-300">
                      {r.error_detail ? r.error_detail.slice(0, 40) : "—"}
                    </td>
                    <td className="py-2.5">
                      {canCancel && (r.state === "running" || r.state === "pending") ? (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            void handleCancel(r.run_id);
                          }}
                          className="inline-flex items-center gap-1 rounded bg-rose-600/20 px-2 py-0.5 text-[11px] text-rose-300 hover:bg-rose-600/40"
                        >
                          <StopCircle className="h-3 w-3" />
                          Cancel
                        </button>
                      ) : (
                        <span className="font-mono text-[11px] text-slate-400">
                          {r.run_id.slice(0, 8)}...
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <h3 className="mb-3 text-sm font-semibold text-white">
              Execution Logs {selectedRunId ? `(${selectedRunId.slice(0, 8)}...)` : ""}
            </h3>
            <div className="max-h-96 space-y-2 overflow-y-auto">
              {logs.map((log) => (
                <div key={log.id} className="rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-indigo-300">
                      {log.agent_name} · {log.event_type}
                    </span>
                    <span className="text-[11px] text-slate-500">
                      {new Date(log.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                  <pre className="mt-1 overflow-x-auto font-mono text-[11px] text-slate-400">
                    {JSON.stringify(log.metadata)}
                  </pre>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
