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
import type { ContextRunResponse } from "../types/api";

export function ContextExperiments() {
  const { hasPermission } = useAuth();
  const canRun = hasPermission("experiments:run");
  const [model, setModel] = useState("gpt-4o-mini");
  const [sizesInput, setSizesInput] = useState("2000, 8000, 32000, 100000");
  const [positionsInput, setPositionsInput] = useState("0.05, 0.5, 0.95");
  const [windowTokens, setWindowTokens] = useState(4000);
  const [overlapTokens, setOverlapTokens] = useState(400);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [result, setResult] = useState<ContextRunResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const parseNumbers = (raw: string) =>
    raw
      .split(",")
      .map((s) => Number(s.trim()))
      .filter((n) => !Number.isNaN(n));

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    try {
      const sizes = parseNumbers(sizesInput);
      const positions = parseNumbers(positionsInput);
      let res: ContextRunResponse;
      if (selectedFile) {
        const form = new FormData();
        form.append("file", selectedFile);
        form.append("model", model);
        form.append("sizes_json", JSON.stringify(sizes));
        form.append("positions_json", JSON.stringify(positions));
        res = await experimentService.uploadAndRunContext(form);
      } else {
        res = await experimentService.runContextExperiment({
          model,
          sizes,
          positions,
          run_sliding_window: true,
          run_map_reduce: true,
          window_tokens: windowTokens,
          overlap_tokens: overlapTokens,
        });
      }
      setResult(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const chartData = result
    ? Array.from(new Set(result.baseline_results.map((r) => r.document_tokens))).map((size) => {
        const baseSlice = result.baseline_results.filter((r) => r.document_tokens === size);
        const swSlice = result.sliding_window_results.filter((r) => r.document_tokens === size);
        const mrSlice = result.map_reduce_results.filter((r) => r.document_tokens === size);
        const avg = (arr: typeof baseSlice) =>
          arr.length ? Math.round((arr.reduce((a, b) => a + b.accuracy, 0) / arr.length) * 100) : 0;
        return {
          size: `${Math.round(size / 1000)}k`,
          Baseline: avg(baseSlice),
          SlidingWindow: avg(swSlice),
          MapReduce: avg(mrSlice),
        };
      })
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white">Module 2: Context Window & Sliding-Window Study</h2>
        <p className="text-sm text-slate-400">
          Probe needle retrieval (ORCHID-4417) across 2k-100k tokens and compare baseline vs sliding-window & map-reduce.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5 md:grid-cols-3">
        <div>
          <label className="block text-xs font-medium text-slate-400">Document Sizes (tokens)</label>
          <input
            type="text"
            value={sizesInput}
            onChange={(e) => setSizesInput(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Needle Positions (0.0-1.0)</label>
          <input
            type="text"
            value={positionsInput}
            onChange={(e) => setPositionsInput(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Model</label>
          <select
            value={model}
            onChange={(e) => setModel(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          >
            <option value="gpt-4o-mini">gpt-4o-mini</option>
            <option value="gpt-4o">gpt-4o</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Window Tokens</label>
          <input
            type="number"
            value={windowTokens}
            onChange={(e) => setWindowTokens(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Overlap Tokens</label>
          <input
            type="number"
            value={overlapTokens}
            onChange={(e) => setOverlapTokens(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-400">Upload Document (optional .txt/.md)</label>
          <input
            type="file"
            accept=".txt,.md,.csv,.json"
            onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
            className="mt-1 w-full text-xs text-slate-300"
          />
        </div>
        <div className="flex flex-wrap items-center gap-3 md:col-span-3">
          <button
            type="button"
            onClick={() => void handleRun()}
            disabled={loading || !canRun}
            title={!canRun ? "Requires experiments:run permission" : undefined}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            Execute Context Grid
          </button>
          {!canRun && (
            <span className="text-xs text-amber-300">
              Read-only role: running experiments requires engineer/admin access.
            </span>
          )}
        </div>
      </div>

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingState label="Running 4x3 needle-in-haystack + sliding-window evaluation..." />}

      {!loading && !result && (
        <EmptyState
          title="No context experiment executed yet"
          description="Click Execute Context Grid to observe truncation, lost-in-the-middle recall drop, and sliding-window recovery."
        />
      )}

      {!loading && result && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <MetricCard
              label="Baseline Overall Accuracy"
              value={`${(result.baseline_overall_accuracy * 100).toFixed(1)}%`}
            />
            <MetricCard
              label="Sliding-Window @ Max Size"
              value={`${(result.sliding_window_accuracy_at_max * 100).toFixed(1)}%`}
            />
            <MetricCard
              label="Map-Reduce @ Max Size"
              value={`${(result.map_reduce_accuracy_at_max * 100).toFixed(1)}%`}
            />
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">
              Baseline vs Sliding-Window vs Map-Reduce Accuracy (%)
            </h3>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="size" stroke="#94a3b8" />
                  <YAxis stroke="#94a3b8" domain={[0, 100]} />
                  <Tooltip
                    contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#fff" }}
                  />
                  <Legend />
                  <Bar dataKey="Baseline" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="SlidingWindow" fill="#10b981" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="MapReduce" fill="#6366f1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-3 text-xs text-slate-300">{result.lost_in_middle_analysis}</p>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">Retrieval Result Grid</h3>
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Strategy</th>
                  <th className="py-2 pr-3">Document Tokens</th>
                  <th className="py-2 pr-3">Needle Position</th>
                  <th className="py-2 pr-3">Truncated</th>
                  <th className="py-2">Retrieval</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {[
                  ...result.baseline_results,
                  ...result.sliding_window_results,
                  ...result.map_reduce_results,
                ].map((cell, i) => (
                  <tr key={`${cell.strategy}-${cell.document_tokens}-${cell.needle_position}-${i}`}>
                    <td className="py-2 pr-3 font-medium text-slate-200">{cell.strategy}</td>
                    <td className="py-2 pr-3">{cell.document_tokens.toLocaleString("en-US")}</td>
                    <td className="py-2 pr-3">{(cell.needle_position * 100).toFixed(0)}%</td>
                    <td className="py-2 pr-3">{cell.truncated ? "Yes" : "No"}</td>
                    <td className="py-2">
                      <StatusBadge status={cell.retrieval_success ? "success" : "failed"} />
                    </td>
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
