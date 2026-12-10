import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, RotateCcw, ShieldCheck } from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { formatDateTime } from "../utils/formatters";
import { ErrorState, TableSkeleton } from "../components/UIStates";

export function ModelRegistryPage() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const isAdmin = user?.role === "Administrator";

  const [models, setModels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState(null);

  const loadModels = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/models");
      setModels(res.data);
    } catch (err) {
      setError(getErrorMessage(err, "Unable to fetch model registry."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadModels();
  }, [loadModels]);

  const handleAction = async (modelId, endpoint) => {
    setBusyId(modelId);
    try {
      const res = await api.post(`/models/${modelId}/${endpoint}`);
      addToast(res.data.message, "success");
      await loadModels();
    } catch (err) {
      addToast(getErrorMessage(err, "Model lifecycle action failed."), "error");
    } finally {
      setBusyId(null);
    }
  };

  if (loading) return <TableSkeleton rows={4} />;
  if (error) return <ErrorState message={error} onRetry={loadModels} />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Model Registry</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Checksum-verified ML model lineage, champion/challenger status, and administrator rollback controls
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4">
        {models.map((m) => (
          <div
            key={m.id}
            className={`rounded-xl border p-5 bg-white dark:bg-slate-900 space-y-3 ${
              m.is_active
                ? "border-emerald-400 dark:border-emerald-700 ring-1 ring-emerald-500/30"
                : "border-slate-200 dark:border-slate-800"
            }`}
          >
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2.5">
                  <h2 className="text-base font-bold text-slate-900 dark:text-white">
                    {m.model_name} <span className="font-mono text-xs text-slate-500">v{m.version}</span>
                  </h2>
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold uppercase ${
                      m.is_active
                        ? "bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800"
                        : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                    }`}
                  >
                    {m.is_active ? "Active Champion" : m.status}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  Algorithm: <strong>{m.algorithm}</strong> · Dataset: {m.dataset_name} v{m.dataset_version} ({m.dataset_license})
                </p>
              </div>

              {isAdmin && !m.is_active && (
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={busyId === m.id}
                    onClick={() => handleAction(m.id, "activate")}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-medium disabled:opacity-50"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Activate Champion
                  </button>
                  <button
                    type="button"
                    disabled={busyId === m.id}
                    onClick={() => handleAction(m.id, "rollback")}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
                  >
                    <RotateCcw className="w-3.5 h-3.5" /> Rollback Here
                  </button>
                </div>
              )}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs bg-slate-50 dark:bg-slate-800/50 rounded-lg p-3">
              <div><span className="text-slate-500 block">Validation ROC-AUC</span><strong>{m.validation_roc_auc?.toFixed(4) ?? "—"}</strong></div>
              <div><span className="text-slate-500 block">Isolated Test ROC-AUC</span><strong>{m.test_roc_auc?.toFixed(4) ?? "—"}</strong></div>
              <div><span className="text-slate-500 block">Isolated Test PR-AUC</span><strong>{m.test_pr_auc?.toFixed(4) ?? "—"}</strong></div>
              <div><span className="text-slate-500 block">Test Brier Score</span><strong>{m.test_brier_score?.toFixed(4) ?? "—"}</strong></div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
              <span className="inline-flex items-center gap-1 font-mono">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                SHA-256: {m.artifact_checksum_sha256.slice(0, 24)}...
              </span>
              <span>
                Trained: {formatDateTime(m.trained_at)}
                {m.activated_at ? ` · Activated: ${formatDateTime(m.activated_at)}` : ""}
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
