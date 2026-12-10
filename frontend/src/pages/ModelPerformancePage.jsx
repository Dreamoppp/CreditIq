import { useCallback, useEffect, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api, { getErrorMessage } from "../services/api";
import { CardSkeleton, ErrorState } from "../components/UIStates";

const MODEL_COLORS = ["#0f2544", "#10b981", "#d97706"];

export function ModelPerformancePage() {
  const [models, setModels] = useState([]);
  const [detailsMap, setDetailsMap] = useState({});
  const [split, setSplit] = useState("test");
  const [selectedModelId, setSelectedModelId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/models");
      setModels(res.data);
      const metricResponses = await Promise.all(res.data.map((m) => api.get(`/models/${m.id}/metrics`)));
      const map = {};
      metricResponses.forEach((mr) => {
        map[mr.data.model.id] = mr.data.metrics;
      });
      setDetailsMap(map);
      if (res.data.length > 0) setSelectedModelId(res.data[0].id);
    } catch (err) {
      setError(getErrorMessage(err, "Unable to load model evaluation metrics."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  if (loading) return <CardSkeleton count={3} />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  const getSplitMetric = (modelId) => {
    const splits = detailsMap[modelId] || [];
    return splits.find((s) => s.split_name === split) || splits[0];
  };

  // Build overlaid ROC points by merging along index or individual series
  const activeMetric = selectedModelId ? getSplitMetric(selectedModelId) : null;
  const cm = activeMetric?.confusion_matrix;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Model Evaluation & Comparison</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Actual validation & isolated holdout test metrics across candidate credit risk algorithms
          </p>
        </div>

        <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setSplit("validation")}
            className={`px-3 py-1.5 rounded-md font-medium ${split === "validation" ? "bg-navy-900 text-white" : "text-slate-600 dark:text-slate-300"}`}
          >
            Validation Split
          </button>
          <button
            type="button"
            onClick={() => setSplit("test")}
            className={`px-3 py-1.5 rounded-md font-medium ${split === "test" ? "bg-navy-900 text-white" : "text-slate-600 dark:text-slate-300"}`}
          >
            Isolated Test Split
          </button>
        </div>
      </div>

      {/* Comparison Table */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Model</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">ROC-AUC</th>
                <th className="px-4 py-2.5">PR-AUC</th>
                <th className="px-4 py-2.5">Brier Score</th>
                <th className="px-4 py-2.5">Accuracy</th>
                <th className="px-4 py-2.5">Precision</th>
                <th className="px-4 py-2.5">Recall</th>
                <th className="px-4 py-2.5">F1-Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {models.map((m) => {
                const met = getSplitMetric(m.id);
                return (
                  <tr
                    key={m.id}
                    onClick={() => setSelectedModelId(m.id)}
                    className={`cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/40 ${
                      selectedModelId === m.id ? "bg-navy-50/50 dark:bg-slate-800/70" : ""
                    }`}
                  >
                    <td className="px-4 py-2.5 font-semibold">{m.model_name} v{m.version}</td>
                    <td className="px-4 py-2.5">
                      <span className={m.is_active ? "text-emerald-600 font-semibold" : "text-slate-500"}>
                        {m.is_active ? "Champion" : m.status}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 tabular-nums font-semibold">{met?.roc_auc?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 tabular-nums">{met?.pr_auc?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 tabular-nums">{met?.brier_score?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 tabular-nums">{met?.accuracy?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 tabular-nums">{met?.precision?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 tabular-nums">{met?.recall?.toFixed(4)}</td>
                    <td className="px-4 py-2.5 tabular-nums">{met?.f1_score?.toFixed(4)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Diagnostic Curves for Selected Model + Multi-Model Calibration */}
      {activeMetric && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold mb-3">ROC Curve ({split})</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={activeMetric.roc_curve?.points || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="x" type="number" domain={[0, 1]} tick={{ fontSize: 10 }} />
                  <YAxis dataKey="y" type="number" domain={[0, 1]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="y" stroke={MODEL_COLORS[0]} dot={false} strokeWidth={2} name="TPR" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold mb-3">Precision-Recall Curve ({split})</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={activeMetric.pr_curve?.points || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="x" type="number" domain={[0, 1]} tick={{ fontSize: 10 }} />
                  <YAxis dataKey="y" type="number" domain={[0, 1]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="y" stroke={MODEL_COLORS[1]} dot={false} strokeWidth={2} name="Precision" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold mb-3">Calibration Curve ({split})</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={activeMetric.calibration_curve?.points || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="mean_predicted" type="number" domain={[0, 1]} tick={{ fontSize: 10 }} />
                  <YAxis dataKey="fraction_positive" type="number" domain={[0, 1]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="fraction_positive" stroke={MODEL_COLORS[1]} strokeWidth={2} name="Observed Fraction" />
                  <Line type="monotone" dataKey="mean_predicted" stroke="#94a3b8" strokeDasharray="4 4" dot={false} name="Ideal" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* Confusion Matrix */}
      {cm && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 max-w-md">
          <h2 className="text-sm font-semibold mb-3">
            Confusion Matrix (Threshold = {cm.threshold})
          </h2>
          <div className="grid grid-cols-2 gap-3 text-center text-xs">
            <div className="rounded-lg bg-emerald-50 dark:bg-emerald-950/40 p-3 border border-emerald-200 dark:border-emerald-800">
              <span className="block text-slate-500">True Negative (TN)</span>
              <strong className="text-lg tabular-nums">{cm.tn}</strong>
            </div>
            <div className="rounded-lg bg-amber-50 dark:bg-amber-950/40 p-3 border border-amber-200 dark:border-amber-800">
              <span className="block text-slate-500">False Positive (FP)</span>
              <strong className="text-lg tabular-nums">{cm.fp}</strong>
            </div>
            <div className="rounded-lg bg-rose-50 dark:bg-rose-950/40 p-3 border border-rose-200 dark:border-rose-800">
              <span className="block text-slate-500">False Negative (FN)</span>
              <strong className="text-lg tabular-nums">{cm.fn}</strong>
            </div>
            <div className="rounded-lg bg-navy-50 dark:bg-navy-900/60 p-3 border border-navy-200 dark:border-navy-700">
              <span className="block text-slate-500">True Positive (TP)</span>
              <strong className="text-lg tabular-nums">{cm.tp}</strong>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
