import { useCallback, useEffect, useState } from "react";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { CardSkeleton, ErrorState } from "../components/UIStates";

export function SettingsPage() {
  const { user, refreshProfile } = useAuth();
  const { addToast } = useToast();
  const isAdmin = user?.role === "Administrator";

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const [settings, setSettings] = useState([]);
  const [users, setUsers] = useState([]);
  const [newUser, setNewUser] = useState({ full_name: "", email: "", password: "", role_name: "Risk Analyst" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [lowMax, setLowMax] = useState("0.25");
  const [medMax, setMedMax] = useState("0.60");
  const [psiWarn, setPsiWarn] = useState("0.10");
  const [psiCrit, setPsiCrit] = useState("0.25");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const reqs = [api.get("/settings")];
      if (isAdmin) reqs.push(api.get("/users"));
      const [setRes, usrRes] = await Promise.all(reqs);
      setSettings(setRes.data);
      const risk = setRes.data.find((s) => s.key === "risk_thresholds")?.value;
      if (risk) {
        setLowMax(String(risk.low_risk_max ?? 0.25));
        setMedMax(String(risk.medium_risk_max ?? 0.60));
      }
      const drift = setRes.data.find((s) => s.key === "drift_thresholds")?.value;
      if (drift) {
        setPsiWarn(String(drift.psi_warning ?? 0.10));
        setPsiCrit(String(drift.psi_critical ?? 0.25));
      }
      if (usrRes) setUsers(usrRes.data);
    } catch (err) {
      setError(getErrorMessage(err, "Unable to load settings."));
    } finally {
      setLoading(false);
    }
  }, [isAdmin]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleProfileSave = async (e) => {
    e.preventDefault();
    try {
      const payload = { full_name: fullName };
      if (newPassword) {
        payload.current_password = currentPassword;
        payload.new_password = newPassword;
      }
      await api.patch("/auth/me", payload);
      await refreshProfile();
      setCurrentPassword("");
      setNewPassword("");
      addToast("Profile updated.", "success");
    } catch (err) {
      addToast(getErrorMessage(err, "Failed to update profile."), "error");
    }
  };

  const handleSaveThresholds = async (e) => {
    e.preventDefault();
    try {
      await api.patch("/settings/risk_thresholds", {
        value: { low_risk_max: Number(lowMax), medium_risk_max: Number(medMax) },
      });
      await api.patch("/settings/drift_thresholds", {
        value: { psi_warning: Number(psiWarn), psi_critical: Number(psiCrit), missing_rate_alert: 0.05 },
      });
      addToast("Risk and drift thresholds updated.", "success");
      await loadData();
    } catch (err) {
      addToast(getErrorMessage(err, "Failed to update configuration."), "error");
    }
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    try {
      await api.post("/users", newUser);
      addToast(`User ${newUser.email} created.`, "success");
      setNewUser({ full_name: "", email: "", password: "", role_name: "Risk Analyst" });
      await loadData();
    } catch (err) {
      addToast(getErrorMessage(err, "User creation failed."), "error");
    }
  };

  const handleRoleChange = async (userId, roleName) => {
    try {
      await api.patch(`/users/${userId}/role`, { role_name: roleName });
      addToast("User role updated.", "success");
      await loadData();
    } catch (err) {
      addToast(getErrorMessage(err, "Role change failed."), "error");
    }
  };

  const handleToggleActive = async (userId, currentActive) => {
    try {
      await api.patch(`/users/${userId}/status`, { is_active: !currentActive });
      addToast("User status updated.", "success");
      await loadData();
    } catch (err) {
      addToast(getErrorMessage(err, "Status update failed."), "error");
    }
  };

  if (loading) return <CardSkeleton count={2} />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Platform Settings & Administration</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Manage your user profile, configurable risk/drift thresholds, and role-based access control
        </p>
      </div>

      {/* Profile Management */}
      <form onSubmit={handleProfileSave} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
        <h2 className="text-sm font-semibold">My Account Profile ({user?.role})</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="block font-medium mb-1">Full Name</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">Current Password (for password change)</label>
            <input
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">New Password (optional)</label>
            <input
              type="password"
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2"
            />
          </div>
        </div>
        <button type="submit" className="px-4 py-2 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800">
          Save Profile
        </button>
      </form>

      {/* Risk & Drift Thresholds */}
      <form onSubmit={handleSaveThresholds} className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold">Risk & Drift Threshold Configuration</h2>
          {!isAdmin && <span className="text-xs text-slate-400">Read-only (Administrator required to edit)</span>}
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
          <div>
            <label className="block font-medium mb-1">Low Risk Max PD</label>
            <input
              type="number"
              step="0.01"
              min="0.05"
              max="0.85"
              disabled={!isAdmin}
              value={lowMax}
              onChange={(e) => setLowMax(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 disabled:opacity-60"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">Medium Risk Max PD</label>
            <input
              type="number"
              step="0.01"
              min="0.10"
              max="0.95"
              disabled={!isAdmin}
              value={medMax}
              onChange={(e) => setMedMax(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 disabled:opacity-60"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">Drift PSI Warning</label>
            <input
              type="number"
              step="0.01"
              disabled={!isAdmin}
              value={psiWarn}
              onChange={(e) => setPsiWarn(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 disabled:opacity-60"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">Drift PSI Critical</label>
            <input
              type="number"
              step="0.01"
              disabled={!isAdmin}
              value={psiCrit}
              onChange={(e) => setPsiCrit(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 disabled:opacity-60"
            />
          </div>
        </div>
        {isAdmin && (
          <button type="submit" className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700">
            Update Thresholds
          </button>
        )}
      </form>

      {/* Admin User & Role Management */}
      {isAdmin && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
          <h2 className="text-sm font-semibold">User & Role Management</h2>

          <form onSubmit={handleCreateUser} className="grid grid-cols-1 sm:grid-cols-5 gap-2.5 text-xs">
            <input
              type="text"
              required
              placeholder="Full Name"
              value={newUser.full_name}
              onChange={(e) => setNewUser((u) => ({ ...u, full_name: e.target.value }))}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5"
            />
            <input
              type="email"
              required
              placeholder="Email"
              value={newUser.email}
              onChange={(e) => setNewUser((u) => ({ ...u, email: e.target.value }))}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5"
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="Password (8+ chars)"
              value={newUser.password}
              onChange={(e) => setNewUser((u) => ({ ...u, password: e.target.value }))}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5"
            />
            <select
              value={newUser.role_name}
              onChange={(e) => setNewUser((u) => ({ ...u, role_name: e.target.value }))}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5"
            >
              <option value="Risk Analyst">Risk Analyst</option>
              <option value="Auditor">Auditor</option>
              <option value="Administrator">Administrator</option>
            </select>
            <button type="submit" className="rounded-lg bg-navy-900 text-white font-medium px-3 py-1.5 hover:bg-navy-800">
              Provision User
            </button>
          </form>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500">
                <tr>
                  <th className="px-3 py-2">Name</th>
                  <th className="px-3 py-2">Email</th>
                  <th className="px-3 py-2">Role</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-3 py-2 font-medium">{u.full_name}</td>
                    <td className="px-3 py-2">{u.email}</td>
                    <td className="px-3 py-2">
                      <select
                        value={u.role}
                        onChange={(e) => handleRoleChange(u.id, e.target.value)}
                        className="rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2 py-1"
                      >
                        <option value="Administrator">Administrator</option>
                        <option value="Risk Analyst">Risk Analyst</option>
                        <option value="Auditor">Auditor</option>
                      </select>
                    </td>
                    <td className="px-3 py-2">
                      <span className={u.is_active ? "text-emerald-600 font-semibold" : "text-rose-600 font-semibold"}>
                        {u.is_active ? "Active" : "Deactivated"}
                      </span>
                    </td>
                    <td className="px-3 py-2">
                      <button
                        type="button"
                        disabled={u.id === user.id}
                        onClick={() => handleToggleActive(u.id, u.is_active)}
                        className="text-navy-800 dark:text-emerald-400 hover:underline disabled:opacity-40"
                      >
                        {u.is_active ? "Deactivate" : "Reactivate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* System Settings Reference */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <h2 className="text-sm font-semibold mb-3">Active Governance Parameters</h2>
        <div className="space-y-2 text-xs">
          {settings.map((s) => (
            <div key={s.key} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg bg-slate-50 dark:bg-slate-800/50 p-3">
              <div>
                <strong className="font-mono">{s.key}</strong>
                <p className="text-slate-500">{s.description}</p>
              </div>
              <code className="font-mono text-[11px] bg-white dark:bg-slate-950 px-2.5 py-1 rounded border border-slate-200 dark:border-slate-700">
                {JSON.stringify(s.value)}
              </code>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
