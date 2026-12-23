import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  EmptyState,
  ErrorBanner,
  LoadingState,
  MetricCard,
  StatusBadge,
} from "../components/common/StatusStates";
import { extractErrorMessage } from "../services/api";
import { agentService } from "../services/agent.service";
import { experimentService } from "../services/experiment.service";
import type { AgentRunStatusItem, DashboardMetrics, HealthStatus } from "../types/api";

export function Dashboard() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [runs, setRuns] = useState<AgentRunStatusItem[]>([]);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [m, r, h] = await Promise.all([
        experimentService.getDashboardMetrics(),
        agentService.getAgentStatus(),
        agentService.getHealth(),
      ]);
      setMetrics(m);
      setRuns(r);
      setHealth(h);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-white">Engineering Overview Dashboard</h2>
          <p className="text-sm text-slate-400">
            Live database-backed aggregates across all Topic 6 assessment modules.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {health && <StatusBadge status={health.provider_mode} />}
          <button
            type="button"
            onClick={() => void load()}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingState label="Loading platform metrics from database..." />}

      {!loading && metrics && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard label="Total Experiments" value={metrics.total_experiments} />
            <MetricCard
              label="Completed Experiments"
              value={metrics.completed_experiments}
              subtext={`Running: ${metrics.running_experiments}`}
            />
            <MetricCard label="Failed Experiments" value={metrics.failed_experiments} />
            <MetricCard
              label="Total Tokens"
              value={metrics.total_tokens.toLocaleString("en-US")}
              subtext="Input + Output tokens"
            />
            <MetricCard
              label="Total API Spend"
              value={`$${metrics.total_api_spend_usd.toFixed(6)}`}
            />
            <MetricCard label="Cache Hit Rate" value={`${metrics.cache_hit_rate_pct}%`} />
            <MetricCard
              label="Cost Savings"
              value={`$${metrics.cost_savings_usd.toFixed(6)}`}
            />
            <MetricCard
              label="Avg Execution Duration"
              value={`${metrics.avg_execution_duration_ms.toFixed(1)} ms`}
            />
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">Experiment Run Status Overview</h3>
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={[
                    { label: "Completed", count: metrics.completed_experiments },
                    { label: "Running", count: metrics.running_experiments },
                    { label: "Failed", count: metrics.failed_experiments },
                  ]}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="label" stroke="#94a3b8" fontSize={12} />
                  <YAxis stroke="#94a3b8" allowDecimals={false} fontSize={12} />
                  <Tooltip
                    contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#fff" }}
                  />
                  <Bar dataKey="count" name="Runs" fill="#6366f1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-4 text-sm font-semibold text-white">Recent Experiment Runs</h3>
            {runs.length === 0 ? (
              <EmptyState
                title="No experiments executed yet"
                description="Run any module from the sidebar to persist real metrics, traces, and reports."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-slate-400">
                    <tr>
                      <th className="py-2 pr-4">Experiment</th>
                      <th className="py-2 pr-4">Agent</th>
                      <th className="py-2 pr-4">State</th>
                      <th className="py-2 pr-4">Duration</th>
                      <th className="py-2">Run ID</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70 text-slate-200">
                    {runs.slice(0, 10).map((run) => (
                      <tr key={run.run_id}>
                        <td className="py-2.5 pr-4 font-medium">{run.experiment_name}</td>
                        <td className="py-2.5 pr-4 text-indigo-300">{run.agent_name}</td>
                        <td className="py-2.5 pr-4">
                          <StatusBadge status={run.state} />
                        </td>
                        <td className="py-2.5 pr-4">{run.duration_ms.toFixed(1)} ms</td>
                        <td className="py-2.5 font-mono text-[11px] text-slate-400">{run.run_id}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
