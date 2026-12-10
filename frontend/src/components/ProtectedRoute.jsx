import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export function ProtectedRoute({ children, allowedRoles }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 rounded-full border-2 border-navy-900 border-t-emerald-500 animate-spin" />
          <p className="text-xs text-slate-500">Verifying CreditIQ session...</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="p-8 max-w-lg mx-auto mt-10 rounded-xl border border-amber-200 bg-amber-50 dark:bg-amber-950/40 dark:border-amber-800 text-center">
        <h2 className="text-base font-semibold text-amber-900 dark:text-amber-200">Access Restricted</h2>
        <p className="mt-1 text-xs text-amber-800 dark:text-amber-300">
          Your current role (<strong>{user.role}</strong>) does not have permission to access this module.
        </p>
      </div>
    );
  }

  return children;
}
