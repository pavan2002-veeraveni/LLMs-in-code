import { Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "../components/auth/ProtectedRoute";
import { AppShell } from "../components/layout/AppShell";
import { AccessControl } from "../pages/AccessControl";
import { AgentMonitor } from "../pages/AgentMonitor";
import { ContextExperiments } from "../pages/ContextExperiments";
import { CostOptimisation } from "../pages/CostOptimisation";
import { Dashboard } from "../pages/Dashboard";
import { Login } from "../pages/Login";
import { Register } from "../pages/Register";
import { Reports } from "../pages/Reports";
import { SamplingStudy } from "../pages/SamplingStudy";
import { Settings } from "../pages/Settings";
import { TokenAccounting } from "../pages/TokenAccounting";
import { ToolCalling } from "../pages/ToolCalling";

export function AppRouter() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route
        path="/*"
        element={
          <ProtectedRoute>
            <AppShell>
              <Routes>
                <Route
                  path="/"
                  element={
                    <ProtectedRoute requiredPermission="dashboard:read">
                      <Dashboard />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/tokens"
                  element={
                    <ProtectedRoute requiredPermission="experiments:read">
                      <TokenAccounting />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/context"
                  element={
                    <ProtectedRoute requiredPermission="experiments:read">
                      <ContextExperiments />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/sampling"
                  element={
                    <ProtectedRoute requiredPermission="experiments:read">
                      <SamplingStudy />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/tools"
                  element={
                    <ProtectedRoute requiredPermission="experiments:read">
                      <ToolCalling />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/optimisation"
                  element={
                    <ProtectedRoute requiredPermission="experiments:read">
                      <CostOptimisation />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/agents"
                  element={
                    <ProtectedRoute requiredPermission="agents:monitor">
                      <AgentMonitor />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/reports"
                  element={
                    <ProtectedRoute requiredPermission="reports:read">
                      <Reports />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/settings"
                  element={
                    <ProtectedRoute requiredPermission="settings:read">
                      <Settings />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/access-control"
                  element={
                    <ProtectedRoute requiredPermission="users:manage">
                      <AccessControl />
                    </ProtectedRoute>
                  }
                />
              </Routes>
            </AppShell>
          </ProtectedRoute>
        }
      />
    </Routes>
  );
}
