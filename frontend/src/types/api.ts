export type ProviderMode = "live" | "simulated";

export interface DashboardMetrics {
  total_experiments: number;
  completed_experiments: number;
  failed_experiments: number;
  running_experiments: number;
  total_tokens: number;
  total_api_spend_usd: number;
  cache_hit_rate_pct: number;
  cost_savings_usd: number;
  avg_execution_duration_ms: number;
}

export interface TokenEstimateResponse {
  model: string;
  encoding: string;
  predicted_input_tokens: number;
  max_output_tokens: number;
  estimated_input_cost_usd: number;
  estimated_max_output_cost_usd: number;
  estimated_total_cost_usd: number;
}

export interface TokenComparisonRow {
  prompt_label: string;
  model_name: string;
  predicted_tokens: number;
  actual_tokens: number;
  output_tokens: number;
  error_pct: number;
  actual_cost_usd: number;
}

export interface TokenRunResponse {
  run_id: string;
  experiment_id: string;
  status: string;
  provider_mode: ProviderMode;
  mean_error_pct: number;
  within_2pct_target: boolean;
  total_actual_cost_usd: number;
  rows: TokenComparisonRow[];
  topic3_recomputed?: {
    total_calls: number;
    total_input_tokens: number;
    total_output_tokens: number;
    recomputed_cost_usd: number;
    note: string;
  } | null;
  discrepancy_explanation: string;
}

export interface ContextCellResult {
  document_tokens: number;
  needle_position: number;
  strategy: string;
  retrieval_success: boolean;
  accuracy: number;
  truncated: boolean;
}

export interface ContextRunResponse {
  run_id: string;
  experiment_id: string;
  status: string;
  provider_mode: ProviderMode;
  baseline_results: ContextCellResult[];
  sliding_window_results: ContextCellResult[];
  map_reduce_results: ContextCellResult[];
  baseline_overall_accuracy: number;
  sliding_window_accuracy_at_max: number;
  map_reduce_accuracy_at_max: number;
  lost_in_middle_analysis: string;
}

export interface SamplingConfigSummary {
  temperature: number;
  top_p: number;
  total_runs: number;
  unique_outputs: number;
  unique_output_rate: number;
  modal_share: number;
  accuracy: number;
  input_tokens: number;
  output_tokens: number;
  duration_ms: number;
  sample_outputs: string[];
}

export interface SamplingRunResponse {
  run_id: string;
  experiment_id: string;
  status: string;
  provider_mode: ProviderMode;
  total_executions: number;
  results: SamplingConfigSummary[];
  recommendation: string;
}

export interface ToolTraceItem {
  round_index: number;
  tool_call_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  status: string;
  result: Record<string, unknown>;
  duration_ms: number;
  executed_at: string;
}

export interface ToolRunResponse {
  run_id: string;
  experiment_id: string;
  status: string;
  provider_mode: ProviderMode;
  goal: string;
  final_answer: string;
  rounds_used: number;
  parallel_batch_detected: boolean;
  tool_calls: ToolTraceItem[];
  structured_trace: Record<string, unknown>;
  comparison: {
    dimension: string;
    native_function_calling: string;
    hand_parsed_json: string;
  }[];
}

export interface OptimisationRunResponse {
  run_id: string;
  experiment_id: string;
  status: string;
  provider_mode: ProviderMode;
  workload_size: number;
  hits: number;
  misses: number;
  hit_rate_pct: number;
  api_requests_baseline: number;
  api_requests_optimised: number;
  baseline_cost_usd: number;
  optimised_cost_usd: number;
  savings_usd: number;
  savings_pct: number;
  baseline_accuracy: number;
  optimised_accuracy: number;
  accuracy_delta: number;
  semantic_false_hits: number;
  semantic_false_hit_rate_pct?: number | null;
  sample_outcomes: {
    index: number;
    category: string;
    routed_model: string;
    cache_status: string;
    correct: boolean;
    baseline_cost_usd: number;
    optimised_cost_usd: number;
  }[];
}

export interface AgentRunStatusItem {
  run_id: string;
  experiment_id: string;
  experiment_type: string;
  experiment_name: string;
  agent_name: string;
  state: string;
  started_at: string;
  completed_at?: string | null;
  duration_ms: number;
  retry_count: number;
  error_detail?: string | null;
}

export interface AgentLogItem {
  id: string;
  run_id: string;
  agent_name: string;
  event_type: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface ReportItem {
  id: string;
  experiment_id: string;
  report_type: string;
  file_path: string;
  filename: string;
  created_at: string;
}

export interface PlatformSettings {
  small_model: string;
  large_model: string;
  embedding_model: string;
  llm_mode: string;
  effective_provider_mode: ProviderMode;
  has_live_api_key: boolean;
  masked_api_key: string;
  max_upload_bytes: number;
  max_run_budget_usd: number;
  max_agent_rounds: number;
  max_agent_retries: number;
  rate_limit_requests_per_minute: number;
  require_auth: boolean;
}

export interface HealthStatus {
  status: string;
  database: string;
  redis: string;
  provider_mode: ProviderMode;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  roles: string[];
  permissions: string[];
  created_at: string;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}

export interface RoleItem {
  id: string;
  name: string;
  description: string;
  permissions: string[];
}

export interface PermissionItem {
  id: string;
  code: string;
  description: string;
}

export interface AuditLogItem {
  id: string;
  user_id?: string | null;
  action: string;
  resource: string;
  status: string;
  details: Record<string, unknown>;
  created_at: string;
}
