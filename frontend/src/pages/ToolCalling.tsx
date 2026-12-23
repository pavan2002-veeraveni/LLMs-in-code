import { useEffect, useState } from "react";
import {
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from "../components/common/StatusStates";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage } from "../services/api";
import { experimentService } from "../services/experiment.service";
import type { ToolRunResponse } from "../types/api";

export function ToolCalling() {
  const { hasPermission } = useAuth();
  const canRun = hasPermission("experiments:run");
  const [goal, setGoal] = useState("Get the weather in Chennai and convert 250 USD into INR.");
  const [model, setModel] = useState("gpt-4o-mini");
  const [maxRounds, setMaxRounds] = useState(5);
  const [registry, setRegistry] = useState<Record<string, unknown>[]>([]);
  const [result, setResult] = useState<ToolRunResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void experimentService
      .listRegisteredTools()
      .then((res) => setRegistry(res.tools))
      .catch(() => {});
  }, []);

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await experimentService.runToolCalling({ model, goal, max_rounds: maxRounds });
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
        <h2 className="text-2xl font-bold text-white">Module 4: Native Parallel Function Calling</h2>
        <p className="text-sm text-slate-400">
          Demonstrate multi-tool dispatch, concurrent execution, and strict tool_call_id correlation.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5 md:grid-cols-6">
        <div className="md:col-span-3">
          <label className="block text-xs font-medium text-slate-400">User Goal</label>
          <input
            type="text"
            value={goal}
            onChange={(e) => setGoal(e.target.value)}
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
          <label className="block text-xs font-medium text-slate-400">Max Rounds</label>
          <input
            type="number"
            min={1}
            max={10}
            value={maxRounds}
            onChange={(e) => setMaxRounds(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
        </div>
        <div className="flex items-end">
          <button
            type="button"
            onClick={() => void handleRun()}
            disabled={loading || !canRun}
            title={!canRun ? "Requires experiments:run permission" : undefined}
            className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            Execute Tool Loop
          </button>
        </div>
      </div>

      {registry.length > 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="mb-2 text-xs font-semibold uppercase text-slate-400">
            Allowlisted Tool Registry
          </div>
          <div className="flex flex-wrap gap-2">
            {registry.map((t, idx) => {
              const fn = t.function as { name?: string; description?: string } | undefined;
              return (
                <div
                  key={fn?.name ?? idx}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs"
                >
                  <span className="font-mono font-semibold text-indigo-300">{fn?.name}</span>
                  <span className="ml-2 text-slate-400">{fn?.description}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {error && <ErrorBanner message={error} />}
      {loading && <LoadingState label="Executing native tool calling agent..." />}

      {!loading && !result && (
        <EmptyState
          title="No tool execution trace yet"
          description="Run Execute Tool Loop to inspect parallel tool calls, tool_call_id bindings, and JSON traces."
        />
      )}

      {!loading && result && (
        <div className="space-y-6">
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/20 p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase text-emerald-300">
                Final Assistant Response
              </span>
              <div className="flex items-center gap-2">
                <StatusBadge
                  status={result.parallel_batch_detected ? "parallel_batch" : "sequential"}
                />
                <StatusBadge status={result.provider_mode} />
              </div>
            </div>
            <p className="mt-2 text-sm text-white">{result.final_answer}</p>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">
              Parallel Execution Timeline & tool_call_id Mapping
            </h3>
            <div className="space-y-3">
              {result.tool_calls.map((tc) => (
                <div
                  key={tc.tool_call_id}
                  className="flex flex-col justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950 p-3 md:flex-row md:items-center"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-indigo-500/20 px-2 py-0.5 text-xs font-semibold text-indigo-300">
                        Round {tc.round_index}
                      </span>
                      <span className="font-mono text-sm font-bold text-white">{tc.tool_name}</span>
                      <span className="font-mono text-xs text-slate-400">
                        id: {tc.tool_call_id}
                      </span>
                    </div>
                    <div className="mt-1 font-mono text-xs text-slate-400">
                      args: {JSON.stringify(tc.arguments)} → result: {JSON.stringify(tc.result)}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-slate-400">{tc.duration_ms} ms</span>
                    <StatusBadge status={tc.status} />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">
              Native Calling vs Hand-Parsed JSON
            </h3>
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-4">Dimension</th>
                  <th className="py-2 pr-4">Native Function Calling</th>
                  <th className="py-2">Hand-Parsed JSON</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {result.comparison.map((row) => (
                  <tr key={row.dimension}>
                    <td className="py-2 pr-4 font-semibold text-slate-200">{row.dimension}</td>
                    <td className="py-2 pr-4 text-emerald-300">{row.native_function_calling}</td>
                    <td className="py-2 text-amber-300">{row.hand_parsed_json}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="mb-2 text-sm font-semibold text-white">Structured JSON Trace</h3>
            <pre className="max-h-72 overflow-auto rounded-lg bg-slate-950 p-4 font-mono text-xs text-slate-300">
              {JSON.stringify(result.structured_trace, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
