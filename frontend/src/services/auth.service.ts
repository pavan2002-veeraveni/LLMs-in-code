import { apiClient, tokenStorage } from "./api";
import type {
  AuditLogItem,
  PermissionItem,
  RoleItem,
  TokenPairResponse,
  UserProfile,
} from "../types/api";

export const authService = {
  async register(payload: {
    email: string;
    password: string;
    full_name: string;
  }): Promise<TokenPairResponse> {
    const { data } = await apiClient.post<TokenPairResponse>("/auth/register", payload);
    tokenStorage.setTokens(data.access_token, data.refresh_token);
    return data;
  },

  async login(payload: { email: string; password: string }): Promise<TokenPairResponse> {
    const { data } = await apiClient.post<TokenPairResponse>("/auth/login", payload);
    tokenStorage.setTokens(data.access_token, data.refresh_token);
    return data;
  },

  async logout(): Promise<void> {
    const refreshToken = tokenStorage.getRefreshToken();
    try {
      await apiClient.post("/auth/logout", { refresh_token: refreshToken });
    } finally {
      tokenStorage.clear();
    }
  },

  async getMe(): Promise<UserProfile> {
    const { data } = await apiClient.get<UserProfile>("/auth/me");
    return data;
  },

  async changePassword(payload: {
    current_password: string;
    new_password: string;
  }): Promise<void> {
    await apiClient.post("/auth/change-password", payload);
  },

  // Admin RBAC management
  async listUsers(): Promise<UserProfile[]> {
    const { data } = await apiClient.get<UserProfile[]>("/admin/users");
    return data;
  },

  async createUser(payload: {
    email: string;
    password: string;
    full_name: string;
    roles: string[];
  }): Promise<UserProfile> {
    const { data } = await apiClient.post<UserProfile>("/admin/users", payload);
    return data;
  },

  async updateUserRoles(userId: string, roles: string[]): Promise<UserProfile> {
    const { data } = await apiClient.patch<UserProfile>(`/admin/users/${userId}/roles`, {
      roles,
    });
    return data;
  },

  async updateUserStatus(userId: string, is_active: boolean): Promise<UserProfile> {
    const { data } = await apiClient.patch<UserProfile>(`/admin/users/${userId}/status`, {
      is_active,
    });
    return data;
  },

  async listRoles(): Promise<RoleItem[]> {
    const { data } = await apiClient.get<RoleItem[]>("/admin/roles");
    return data;
  },

  async listPermissions(): Promise<PermissionItem[]> {
    const { data } = await apiClient.get<PermissionItem[]>("/admin/permissions");
    return data;
  },

  async listAuditLogs(limit = 100): Promise<AuditLogItem[]> {
    const { data } = await apiClient.get<AuditLogItem[]>(`/admin/audit-logs?limit=${limit}`);
    return data;
  },
};
