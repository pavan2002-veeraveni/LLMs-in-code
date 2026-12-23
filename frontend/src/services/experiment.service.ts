import { apiClient } from "./api";
import type {
  ContextRunResponse,
  DashboardMetrics,
  OptimisationRunResponse,
  SamplingRunResponse,
  TokenEstimateResponse,
  TokenRunResponse,
  ToolRunResponse,
} from "../types/api";

export const experimentService = {
  async getDashboardMetrics(): Promise<DashboardMetrics> {
    const { data } = await apiClient.get<DashboardMetrics>("/dashboard/metrics");
    return data;
  },

  async estimateTokens(payload: {
    model: string;
    system_prompt: string;
    user_prompt: string;
    max_output_tokens: number;
  }): Promise<TokenEstimateResponse> {
    const { data } = await apiClient.post<TokenEstimateResponse>("/tokens/estimate", payload);
    return data;
  },

  async runTokenBenchmark(payload: {
    model: string;
    max_output_tokens: number;
    use_default_20_prompts: boolean;
    prompts?: { label: string; system_prompt: string; user_prompt: string }[];
  }): Promise<TokenRunResponse> {
    const { data } = await apiClient.post<TokenRunResponse>("/tokens/run", payload);
    return data;
  },

  async runContextExperiment(payload: {
    model: string;
    sizes: number[];
    positions: number[];
    document_text?: string;
    run_sliding_window: boolean;
    run_map_reduce: boolean;
    window_tokens: number;
    overlap_tokens: number;
  }): Promise<ContextRunResponse> {
    const { data } = await apiClient.post<ContextRunResponse>("/context/run", payload);
    return data;
  },

  async uploadAndRunContext(formData: FormData): Promise<ContextRunResponse> {
    const { data } = await apiClient.post<ContextRunResponse>("/context/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },

  async runSamplingSweep(payload: {
    model: string;
    temperatures: number[];
    top_ps: number[];
    repetitions: number;
  }): Promise<SamplingRunResponse> {
    const { data } = await apiClient.post<SamplingRunResponse>("/sampling/run", payload);
    return data;
  },

  async listRegisteredTools(): Promise<{ tools: Record<string, unknown>[] }> {
    const { data } = await apiClient.get<{ tools: Record<string, unknown>[] }>("/tools/registry");
    return data;
  },

  async runToolCalling(payload: {
    model: string;
    goal: string;
    max_rounds: number;
  }): Promise<ToolRunResponse> {
    const { data } = await apiClient.post<ToolRunResponse>("/tools/run", payload);
    return data;
  },

  async runCostOptimisation(payload: {
    workload_size: number;
    small_model: string;
    large_model: string;
    complexity_char_threshold: number;
    enable_exact_cache: boolean;
    enable_semantic_cache: boolean;
    semantic_similarity_threshold: number;
  }): Promise<OptimisationRunResponse> {
    const { data } = await apiClient.post<OptimisationRunResponse>("/optimisation/run", payload);
    return data;
  },
};
