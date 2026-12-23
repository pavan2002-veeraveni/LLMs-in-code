import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../app/App";
import { tokenStorage } from "../services/api";
import { authService } from "../services/auth.service";
import { experimentService } from "../services/experiment.service";

vi.mock("recharts", async () => {
  const actual = await vi.importActual<typeof import("recharts")>("recharts");
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
      <div style={{ width: 640, height: 240 }}>{children}</div>
    ),
  };
});

const ADMIN_USER = {
  id: "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
  email: "admin@platform.local",
  full_name: "Platform Administrator",
  is_active: true,
  roles: ["admin"],
  permissions: [
    "dashboard:read",
    "experiments:read",
    "experiments:run",
    "agents:monitor",
    "agents:cancel",
    "reports:read",
    "reports:download",
    "settings:read",
    "users:manage",
    "audit:read",
  ],
  created_at: "2026-12-23T12:00:00Z",
};

vi.mock("../services/auth.service", () => ({
  authService: {
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn().mockResolvedValue(undefined),
    getMe: vi.fn(),
    changePassword: vi.fn(),
    listUsers: vi.fn().mockResolvedValue([]),
    createUser: vi.fn(),
    updateUserRoles: vi.fn(),
    updateUserStatus: vi.fn(),
    listRoles: vi.fn().mockResolvedValue([]),
    listPermissions: vi.fn().mockResolvedValue([]),
    listAuditLogs: vi.fn().mockResolvedValue([]),
  },
}));

vi.mock("../services/experiment.service", () => ({
  experimentService: {
    getDashboardMetrics: vi.fn().mockResolvedValue({
      total_experiments: 5,
      completed_experiments: 5,
      failed_experiments: 0,
      running_experiments: 0,
      total_tokens: 142000,
      total_api_spend_usd: 0.0421,
      cache_hit_rate_pct: 55.0,
      cost_savings_usd: 0.125,
      avg_execution_duration_ms: 48.5,
    }),
    estimateTokens: vi.fn().mockResolvedValue({
      model: "gpt-4o-mini",
      encoding: "o200k_base",
      predicted_input_tokens: 28,
      max_output_tokens: 300,
      estimated_input_cost_usd: 0.0000042,
      estimated_max_output_cost_usd: 0.00018,
      estimated_total_cost_usd: 0.0001842,
    }),
    runTokenBenchmark: vi.fn().mockResolvedValue({
      run_id: "11111111-1111-1111-1111-111111111111",
      experiment_id: "22222222-2222-2222-2222-222222222222",
      status: "completed",
      provider_mode: "simulated",
      mean_error_pct: 0.85,
      within_2pct_target: true,
      total_actual_cost_usd: 0.0012,
      rows: [
        {
          prompt_label: "01_short_greeting",
          model_name: "gpt-4o-mini",
          predicted_tokens: 18,
          actual_tokens: 18,
          output_tokens: 10,
          error_pct: 0,
          actual_cost_usd: 0.000009,
        },
      ],
      discrepancy_explanation: "Framing tokens accounted.",
    }),
    listRegisteredTools: vi.fn().mockResolvedValue({ tools: [] }),
    runContextExperiment: vi.fn(),
    uploadAndRunContext: vi.fn(),
    runSamplingSweep: vi.fn(),
    runToolCalling: vi.fn(),
    runCostOptimisation: vi.fn(),
  },
}));

vi.mock("../services/agent.service", () => ({
  agentService: {
    getAgentStatus: vi.fn().mockResolvedValue([]),
    getAgentLogs: vi.fn().mockResolvedValue([]),
    listReports: vi.fn().mockResolvedValue([]),
    getReportDownloadUrl: vi.fn().mockReturnValue("/api/v1/reports/1/download"),
    downloadReport: vi.fn().mockResolvedValue(undefined),
    getSettings: vi.fn().mockResolvedValue({
      small_model: "gpt-4o-mini",
      large_model: "gpt-4o",
      embedding_model: "text-embedding-3-small",
      llm_mode: "auto",
      effective_provider_mode: "simulated",
      has_live_api_key: false,
      masked_api_key: "",
      max_upload_bytes: 10485760,
      max_run_budget_usd: 5,
      max_agent_rounds: 5,
      max_agent_retries: 2,
      rate_limit_requests_per_minute: 60,
      require_auth: true,
    }),
    getHealth: vi.fn().mockResolvedValue({
      status: "ok",
      database: "connected",
      redis: "fallback_in_memory",
      provider_mode: "simulated",
    }),
  },
}));

describe("Agentic LLM Platform Frontend (with Auth & RBAC)", () => {
  beforeEach(() => {
    tokenStorage.clear();
    window.history.pushState({}, "", "/");
    vi.clearAllMocks();
  });

  it("redirects unauthenticated user to Sign In screen", async () => {
    render(<App />);
    expect(await screen.findByText("Sign in to Agentic Platform")).toBeInTheDocument();
  });

  it("renders Dashboard with backend metrics when authenticated", async () => {
    tokenStorage.setTokens("mock-access", "mock-refresh");
    vi.mocked(authService.getMe).mockResolvedValueOnce(ADMIN_USER);

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("Engineering Overview Dashboard")).toBeInTheDocument();
      expect(screen.getByText("142,000")).toBeInTheDocument();
      expect(screen.getByText("55%")).toBeInTheDocument();
      expect(screen.getByText("Access Control")).toBeInTheDocument();
    });
  });

  it("hides Access Control link for viewer role and disables Run Experiment button", async () => {
    tokenStorage.setTokens("mock-access", "mock-refresh");
    vi.mocked(authService.getMe).mockResolvedValueOnce({
      ...ADMIN_USER,
      email: "viewer@platform.local",
      roles: ["viewer"],
      permissions: ["dashboard:read", "experiments:read", "agents:monitor", "reports:read"],
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("Engineering Overview Dashboard")).toBeInTheDocument();
    });
    expect(screen.queryByText("Access Control")).not.toBeInTheDocument();

    fireEvent.click(screen.getByText("Token Accounting"));
    expect(await screen.findByText("Module 1: Token Accounting & Cost Estimation")).toBeInTheDocument();
    expect(screen.getByText("Run Experiment")).toBeDisabled();
    expect(screen.getByText(/Read-only role/i)).toBeInTheDocument();
  });

  it("allows admin to run Token Accounting estimate and benchmark and visit Access Control", async () => {
    tokenStorage.setTokens("mock-access", "mock-refresh");
    vi.mocked(authService.getMe).mockResolvedValueOnce(ADMIN_USER);

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("Access Control")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Token Accounting"));
    expect(await screen.findByText("Module 1: Token Accounting & Cost Estimation")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Estimate Cost"));
    await waitFor(() => {
      expect(screen.getByText("o200k_base")).toBeInTheDocument();
      expect(screen.getByText("28")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Run Experiment"));
    await waitFor(() => {
      expect(screen.getByText("0.85%")).toBeInTheDocument();
      expect(screen.getByText("01_short_greeting")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Access Control"));
    expect(await screen.findByText("Access Control & RBAC Console")).toBeInTheDocument();
    expect(screen.getByText("Role-Permission Matrix")).toBeInTheDocument();
  });

  it("handles API errors cleanly on Dashboard", async () => {
    tokenStorage.setTokens("mock-access", "mock-refresh");
    vi.mocked(authService.getMe).mockResolvedValueOnce(ADMIN_USER);
    vi.mocked(experimentService.getDashboardMetrics).mockRejectedValueOnce(new Error("Network down"));

    render(<App />);
    expect(await screen.findByText("Network down")).toBeInTheDocument();
  });

  it("validates password mismatch on Settings page", async () => {
    tokenStorage.setTokens("mock-access", "mock-refresh");
    vi.mocked(authService.getMe).mockResolvedValueOnce(ADMIN_USER);

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("Settings")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Settings"));
    expect(await screen.findByText("Account Security — Change Password")).toBeInTheDocument();

    fireEvent.change(screen.getByPlaceholderText("Current password"), { target: { value: "OldPass123!" } });
    fireEvent.change(screen.getByPlaceholderText("New password (min 8 chars)"), { target: { value: "NewPass123!" } });
    fireEvent.change(screen.getByPlaceholderText("Confirm new password"), { target: { value: "Different123!" } });
    fireEvent.click(screen.getByText("Update Password"));

    expect(await screen.findByText("New passwords do not match.")).toBeInTheDocument();
  });
});
