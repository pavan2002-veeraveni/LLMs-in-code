import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { LoadingState } from "../common/StatusStates";

interface ProtectedRouteProps {
  children: React.ReactNode;
  requiredPermission?: string;
  requiredRole?: string;
}

export function ProtectedRoute({
  children,
  requiredPermission,
  requiredRole,
}: ProtectedRouteProps) {
  const { isAuthenticated, loading, hasPermission, hasRole, user } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 p-6">
        <LoadingState label="Verifying authentication session..." />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  const missingPermission = requiredPermission && !hasPermission(requiredPermission);
  const missingRole = requiredRole && !hasRole(requiredRole);

  if (missingPermission || missingRole) {
    return (
      <div className="mx-auto max-w-xl rounded-xl border border-rose-500/40 bg-rose-950/30 p-8 text-center">
        <ShieldAlert className="mx-auto mb-3 h-10 w-10 text-rose-400" />
        <h2 className="text-lg font-bold text-white">Access Denied (403)</h2>
        <p className="mt-2 text-sm text-rose-200">
          Your current roles ({user?.roles.join(", ") || "none"}) do not grant access to this resource.
        </p>
        {requiredPermission && (
          <p className="mt-1 font-mono text-xs text-rose-300">
            Required permission: {requiredPermission}
          </p>
        )}
        {requiredRole && (
          <p className="mt-1 font-mono text-xs text-rose-300">
            Required role: {requiredRole}
          </p>
        )}
      </div>
    );
  }

  return <>{children}</>;
}
