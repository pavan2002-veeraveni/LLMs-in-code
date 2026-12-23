import { apiClient } from "./api";
import type {
  AgentLogItem,
  AgentRunStatusItem,
  HealthStatus,
  PlatformSettings,
  ReportItem,
} from "../types/api";

export const agentService = {
  async getAgentStatus(): Promise<AgentRunStatusItem[]> {
    const { data } = await apiClient.get<{ runs: AgentRunStatusItem[] }>("/agents/status");
    return data.runs;
  },

  async getAgentLogs(runId: string): Promise<AgentLogItem[]> {
    const { data } = await apiClient.get<{ logs: AgentLogItem[] }>(`/agents/${runId}/logs`);
    return data.logs;
  },

  async cancelRun(runId: string): Promise<void> {
    await apiClient.post(`/agents/${runId}/cancel`);
  },

  async listReports(): Promise<ReportItem[]> {
    const { data } = await apiClient.get<{ reports: ReportItem[] }>("/reports");
    return data.reports;
  },

  getReportDownloadUrl(reportId: string): string {
    const base = import.meta.env.VITE_API_BASE_URL || "/api/v1";
    return `${base}/reports/${reportId}/download`;
  },

  async downloadReport(reportId: string, filename: string): Promise<void> {
    const res = await apiClient.get<Blob>(`/reports/${reportId}/download`, {
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(res.data);
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", filename);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },

  async getSettings(): Promise<PlatformSettings> {
    const { data } = await apiClient.get<PlatformSettings>("/settings");
    return data;
  },

  async getHealth(): Promise<HealthStatus> {
    const { data } = await apiClient.get<HealthStatus>("/health");
    return data;
  },
};
