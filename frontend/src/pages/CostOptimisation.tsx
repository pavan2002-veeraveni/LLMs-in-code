import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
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
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../services/api";
import { experimentService } from "../services/experiment.service";
import type { OptimisationRunResponse } from "../types/api";

export function CostOptimisation() {
  const { hasPermission } = useAuth();
  const canRun = hasPermission("experiments:run");
  const [workloadSize, setWorkloadSize] = useState(100);
  const [smallModel, setSmallModel] = useState("gpt-4o-mini");
  const [largeModel, setLargeModel] = useState("gpt-4o");
  const [thresholdChars, setThresholdChars] = useState(280);
  const [enableExactCache, setEnableExactCache] = useState(true);
  const [enableSemanticCache, setEnableSemanticCache] = useState(true);
  const [semanticThreshold, setSemanticThreshold] = useState(0.92);
  const [result, setResult] = useState<OptimisationRunResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await experimentService.runCostOptimisation({
        workload_size: workloadSize,
        small_model: smallModel,
        large_model: largeModel,
        complexity_char_threshold: thresholdChars,
        enable_exact_cache: enableExactCache,
        enable_semantic_cache: enableSemanticCache,
        semantic_similarity_threshold: semanticThreshold,
      });
      setResult(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const chartData = result
    ? [
        {
          label: "Total Spend ($)",
          Baseline: result.baseline_cost_usd,
          Optimised: result.optimised_cost_usd,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white">Module 5: Cost Optimisation (Cache & Routing)</h2>
        <p className="text-sm text-slate-400">
          Benchmark exact-match caching, model routing, and semantic similarity threshold against uncached large-model baseline.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5 md:grid-cols-3">
        <div>
          <label className="block text-xs font-medium text-slate-400">Workload Size (Requests)</label>
          <input
            type="number"
            min={10}
            max={500}
            value={workloadSize}
            onChange={(e) => setWorkloadSize(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Small Model</label>
          <input
            type="text"
            value={smallModel}
            onChange={(e) => setSmallModel(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Large Model</label>
          <input
            type="text"
            value={largeModel}
            onChange={(e) => setLargeModel(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Router Char Threshold</label>
          <input
            type="number"
            value={thresholdChars}
            onChange={(e) => setThresholdChars(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Semantic Similarity Threshold</label>
          <input
            type="number"
            step="0.01"
            min={0.5}
            max={0.999}
            value={semanticThreshold}
            onChange={(e) => setSemanticThreshold(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div className="flex flex-col justify-center gap-2 text-xs text-slate-300">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={enableExactCache}
              onChange={(e) => setEnableExactCache(e.target.checked)}
            />
            Enable Exact-Match Cache
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={enableSemanticCache}
              onChange={(e) => setEnableSemanticCache(e.target.checked)}
            />
            Enable Semantic Cache (Stretch)
          </label>
        </div>
        <div className="flex flex-wrap items-center gap-3 md:col-span-3">
          <button
            type="button"
            onClick={() => void handleRun()}
            disabled={loading || !canRun}
            title={!canRun ? "Requires experiments:run permission" : undefined}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            Run 100-Request Benchmark
          </button>
          {!canRun && (
            <span className="text-xs text-amber-300">
              Read-only role: running experiments requires engineer/admin access.
            </span>
          )}
        </div>
      </div>

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingState label="Running OptimisationAgent workload..." />}

      {!loading && !result && (
        <EmptyState
          title="No cost optimisation benchmark yet"
          description="Run the workload to measure cache hit rate, spend reduction, and accuracy delta."
        />
      )}

      {!loading && result && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <MetricCard
              label="Cache Hit / Miss"
              value={`${result.hits} / ${result.misses}`}
              subtext={`Hit rate: ${result.hit_rate_pct}%`}
            />
            <MetricCard
              label="API Calls (Base vs Opt)"
              value={`${result.api_requests_baseline} → ${result.api_requests_optimised}`}
              subtext={`Eliminated ${result.api_requests_baseline - result.api_requests_optimised} calls`}
            />
            <MetricCard label="Baseline Cost" value={`$${result.baseline_cost_usd.toFixed(6)}`} />
            <MetricCard
              label="Optimised Cost"
              value={`$${result.optimised_cost_usd.toFixed(6)}`}
              subtext={`Saved ${result.savings_pct}%`}
            />
            <MetricCard
              label="Accuracy (Base vs Opt)"
              value={`${(result.baseline_accuracy * 100).toFixed(1)}% vs ${(result.optimised_accuracy * 100).toFixed(1)}%`}
              subtext={`Δ ${(result.accuracy_delta * 100).toFixed(1)}% · False hits: ${result.semantic_false_hits}${
                result.semantic_false_hit_rate_pct != null
                  ? ` (${result.semantic_false_hit_rate_pct}%)`
                  : ""
              }`}
            />
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">Baseline vs Optimised Spend</h3>
              <StatusBadge status={result.provider_mode} />
            </div>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="label" stroke="#94a3b8" />
                  <YAxis stroke="#94a3b8" />
                  <Tooltip
                    contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#fff" }}
                  />
                  <Legend />
                  <Bar dataKey="Baseline" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Optimised" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {result.sample_outcomes.length > 0 && (
            <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">
                Sample Request Routing & Cache Decisions (first {result.sample_outcomes.length})
              </h3>
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">#</th>
                    <th className="py-2 pr-3">Category</th>
                    <th className="py-2 pr-3">Routed Model</th>
                    <th className="py-2 pr-3">Cache Status</th>
                    <th className="py-2 pr-3">Accurate</th>
                    <th className="py-2 pr-3">Base Cost</th>
                    <th className="py-2">Opt Cost</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {result.sample_outcomes.map((o) => (
                    <tr key={o.index}>
                      <td className="py-2 pr-3 text-slate-400">{o.index}</td>
                      <td className="py-2 pr-3 font-medium text-slate-200">{o.category}</td>
                      <td className="py-2 pr-3 font-mono text-indigo-300">{o.routed_model}</td>
                      <td className="py-2 pr-3">
                        <StatusBadge
                          status={o.cache_status === "miss" ? "pending" : "success"}
                        />
                        <span className="ml-1.5 text-[11px] text-slate-400">{o.cache_status}</span>
                      </td>
                      <td className="py-2 pr-3">{o.correct ? "Yes" : "No"}</td>
                      <td className="py-2 pr-3">${o.baseline_cost_usd.toFixed(6)}</td>
                      <td className="py-2">${o.optimised_cost_usd.toFixed(6)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
