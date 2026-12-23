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
  StatusBadge,
} from "../components/common/StatusStates";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../services/api";
import { experimentService } from "../services/experiment.service";
import type { SamplingRunResponse } from "../types/api";

export function SamplingStudy() {
  const { hasPermission } = useAuth();
  const canRun = hasPermission("experiments:run");
  const [tempsInput, setTempsInput] = useState("0.0, 0.7, 1.2");
  const [topPsInput, setTopPsInput] = useState("1.0, 0.3");
  const [repetitions, setRepetitions] = useState(20);
  const [model, setModel] = useState("gpt-4o-mini");
  const [result, setResult] = useState<SamplingRunResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const parseNums = (raw: string) =>
    raw
      .split(",")
      .map((s) => Number(s.trim()))
      .filter((n) => !Number.isNaN(n));

  const handleSweep = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await experimentService.runSamplingSweep({
        model,
        temperatures: parseNums(tempsInput),
        top_ps: parseNums(topPsInput),
        repetitions,
      });
      setResult(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const chartData =
    result?.results.map((r) => ({
      config: `T=${r.temperature} P=${r.top_p}`,
      uniqueRatePct: Math.round(r.unique_output_rate * 100),
      accuracyPct: Math.round(r.accuracy * 100),
    })) ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white">Module 3: Sampling & Determinism Study</h2>
        <p className="text-sm text-slate-400">
          Quantify unique-output rate, modal share, and objective-answer accuracy across temperature and top_p sweeps.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5 md:grid-cols-5">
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
          <label className="block text-xs font-medium text-slate-400">Temperatures</label>
          <input
            type="text"
            value={tempsInput}
            onChange={(e) => setTempsInput(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">top_p Values</label>
          <input
            type="text"
            value={topPsInput}
            onChange={(e) => setTopPsInput(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Repetitions per Config</label>
          <input
            type="number"
            min={1}
            max={50}
            value={repetitions}
            onChange={(e) => setRepetitions(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div className="flex items-end">
          <button
            type="button"
            onClick={() => void handleSweep()}
            disabled={loading || !canRun}
            title={!canRun ? "Requires experiments:run permission" : undefined}
            className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            Execute Sweep
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingState label="Executing 6 x 20 sampling sweep..." />}

      {!loading && !result && (
        <EmptyState
          title="No sampling sweep run yet"
          description="Execute Sweep to run all temperature and top_p configurations and compute determinism metrics."
        />
      )}

      {!loading && result && (
        <div className="space-y-6">
          <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="text-sm text-slate-200">
              Total model executions: <strong>{result.total_executions}</strong>
            </div>
            <StatusBadge status={result.provider_mode} />
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">
              Unique-Output Rate vs Objective Accuracy (%)
            </h3>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="config" stroke="#94a3b8" fontSize={12} />
                  <YAxis stroke="#94a3b8" domain={[0, 100]} />
                  <Tooltip
                    contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#fff" }}
                  />
                  <Legend />
                  <Bar dataKey="uniqueRatePct" name="Unique Output %" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="accuracyPct" name="Accuracy %" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-3 text-xs text-slate-300">{result.recommendation}</p>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Temp</th>
                  <th className="py-2 pr-3">top_p</th>
                  <th className="py-2 pr-3">Unique Outputs</th>
                  <th className="py-2 pr-3">Modal Share</th>
                  <th className="py-2 pr-3">Accuracy</th>
                  <th className="py-2 pr-3">Tokens (In/Out)</th>
                  <th className="py-2">Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {result.results.map((row) => (
                  <tr key={`${row.temperature}-${row.top_p}`}>
                    <td className="py-2 pr-3 font-medium">{row.temperature}</td>
                    <td className="py-2 pr-3">{row.top_p}</td>
                    <td className="py-2 pr-3">
                      {row.unique_outputs}/{row.total_runs} ({(row.unique_output_rate * 100).toFixed(0)}%)
                    </td>
                    <td className="py-2 pr-3">{(row.modal_share * 100).toFixed(0)}%</td>
                    <td className="py-2 pr-3">{(row.accuracy * 100).toFixed(0)}%</td>
                    <td className="py-2 pr-3">
                      {row.input_tokens} / {row.output_tokens}
                    </td>
                    <td className="py-2">{row.duration_ms.toFixed(1)} ms</td>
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
