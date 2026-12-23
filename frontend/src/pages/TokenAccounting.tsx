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
import type { TokenEstimateResponse, TokenRunResponse } from "../types/api";

export function TokenAccounting() {
  const { hasPermission } = useAuth();
  const canRun = hasPermission("experiments:run");
  const [model, setModel] = useState("gpt-4o-mini");
  const [maxOut, setMaxOut] = useState(300);
  const [systemPrompt, setSystemPrompt] = useState("You are a concise engineering assistant.");
  const [userPrompt, setUserPrompt] = useState(
    "Explain why per-message framing tokens must be included when estimating chat completion cost."
  );
  const [useDefault20, setUseDefault20] = useState(true);
  const [estimate, setEstimate] = useState<TokenEstimateResponse | null>(null);
  const [result, setResult] = useState<TokenRunResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleEstimate = async () => {
    setError(null);
    try {
      const res = await experimentService.estimateTokens({
        model,
        system_prompt: systemPrompt,
        user_prompt: userPrompt,
        max_output_tokens: maxOut,
      });
      setEstimate(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await experimentService.runTokenBenchmark({
        model,
        max_output_tokens: maxOut,
        use_default_20_prompts: useDefault20,
        prompts: useDefault20
          ? undefined
          : [{ label: "custom_prompt", system_prompt: systemPrompt, user_prompt: userPrompt }],
      });
      setResult(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white">Module 1: Token Accounting & Cost Estimation</h2>
        <p className="text-sm text-slate-400">
          Compare tiktoken pre-flight token counts against provider-reported usage across 20 varied prompts.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5 md:grid-cols-3">
        <div>
          <label className="block text-xs font-medium text-slate-400">Model</label>
          <select
            value={model}
            onChange={(e) => setModel(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          >
            <option value="gpt-4o-mini">gpt-4o-mini</option>
            <option value="gpt-4o">gpt-4o</option>
            <option value="gpt-3.5-turbo">gpt-3.5-turbo</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Max Output Tokens</label>
          <input
            type="number"
            min={1}
            max={4096}
            value={maxOut}
            onChange={(e) => setMaxOut(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div className="flex items-end">
          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={useDefault20}
              onChange={(e) => setUseDefault20(e.target.checked)}
              className="rounded border-slate-700"
            />
            Run full 20-prompt assessment suite
          </label>
        </div>
        <div className="md:col-span-3">
          <label className="block text-xs font-medium text-slate-400">System Prompt</label>
          <input
            type="text"
            value={systemPrompt}
            onChange={(e) => setSystemPrompt(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div className="md:col-span-3">
          <label className="block text-xs font-medium text-slate-400">Prompt Editor</label>
          <textarea
            rows={3}
            value={userPrompt}
            onChange={(e) => setUserPrompt(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div className="flex flex-wrap gap-3 md:col-span-3">
          <button
            type="button"
            onClick={() => void handleEstimate()}
            className="rounded-lg border border-indigo-500/40 bg-indigo-950/50 px-4 py-2 text-sm font-medium text-indigo-200 hover:bg-indigo-900/60"
          >
            Estimate Cost
          </button>
          <button
            type="button"
            onClick={() => void handleRun()}
            disabled={loading || !canRun}
            title={!canRun ? "Requires experiments:run permission" : undefined}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            Run Experiment
          </button>
          {!canRun && (
            <span className="self-center text-xs text-amber-300">
              Read-only role: running experiments requires engineer/admin access.
            </span>
          )}
        </div>
      </div>

      {estimate && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
          <MetricCard label="Encoding" value={estimate.encoding} />
          <MetricCard label="Predicted Input Tokens" value={estimate.predicted_input_tokens} />
          <MetricCard
            label="Estimated Input USD"
            value={`$${estimate.estimated_input_cost_usd.toFixed(6)}`}
          />
          <MetricCard
            label="Upper-Bound Total USD"
            value={`$${estimate.estimated_total_cost_usd.toFixed(6)}`}
          />
        </div>
      )}

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingState label="Running TokenAgent across prompts..." />}

      {!loading && !result && (
        <EmptyState
          title="No token experiment results yet"
          description="Click Run Experiment to benchmark predicted vs actual usage and persist comparison data."
        />
      )}

      {!loading && result && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
            <MetricCard
              label="Mean Error %"
              value={`${result.mean_error_pct}%`}
              subtext={result.within_2pct_target ? "Within <= 2% target" : "Above 2% target"}
            />
            <MetricCard
              label="Actual Spend"
              value={`$${result.total_actual_cost_usd.toFixed(6)}`}
            />
            <MetricCard label="Prompts Evaluated" value={result.rows.length} />
            <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
              <div className="text-xs font-medium uppercase text-slate-400">Provider Mode</div>
              <div className="mt-3">
                <StatusBadge status={result.provider_mode} />
              </div>
            </div>
          </div>

          {result.topic3_recomputed && (
            <div className="rounded-xl border border-indigo-500/30 bg-indigo-950/20 p-4 text-xs text-indigo-100">
              <div className="font-semibold uppercase tracking-wide text-indigo-300">
                Topic 3 Benchmark Cost Recomputed from Actual Usage
              </div>
              <div className="mt-1">
                Calls: <strong>{result.topic3_recomputed.total_calls}</strong> · Input Tokens:{" "}
                <strong>{result.topic3_recomputed.total_input_tokens.toLocaleString("en-US")}</strong> ·
                Output Tokens:{" "}
                <strong>{result.topic3_recomputed.total_output_tokens.toLocaleString("en-US")}</strong> ·
                Recomputed Spend: <strong>${result.topic3_recomputed.recomputed_cost_usd.toFixed(6)}</strong>
              </div>
              <div className="mt-1 text-slate-400">{result.topic3_recomputed.note}</div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">Predicted vs Actual Input Tokens</h3>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={result.rows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="prompt_label" hide />
                    <YAxis stroke="#94a3b8" fontSize={12} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#fff" }}
                    />
                    <Legend />
                    <Bar dataKey="predicted_tokens" name="Predicted" fill="#38bdf8" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="actual_tokens" name="Actual" fill="#10b981" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">Error Percentage by Prompt</h3>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={result.rows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="prompt_label" hide />
                    <YAxis stroke="#94a3b8" fontSize={12} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#fff" }}
                    />
                    <Bar dataKey="error_pct" name="Error %" fill="#6366f1" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
          <p className="text-xs text-slate-400">{result.discrepancy_explanation}</p>

          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Prompt</th>
                  <th className="py-2 pr-3">Predicted</th>
                  <th className="py-2 pr-3">Actual</th>
                  <th className="py-2 pr-3">Output</th>
                  <th className="py-2 pr-3">Error %</th>
                  <th className="py-2">Actual Cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {result.rows.map((r) => (
                  <tr key={r.prompt_label}>
                    <td className="py-2 pr-3 font-medium text-slate-200">{r.prompt_label}</td>
                    <td className="py-2 pr-3">{r.predicted_tokens}</td>
                    <td className="py-2 pr-3">{r.actual_tokens}</td>
                    <td className="py-2 pr-3">{r.output_tokens}</td>
                    <td className="py-2 pr-3">{r.error_pct}%</td>
                    <td className="py-2">${r.actual_cost_usd.toFixed(6)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
