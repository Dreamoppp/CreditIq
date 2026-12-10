import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, PlayCircle } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { formatDateTime, formatPercent } from "../utils/formatters";
import { CardSkeleton, EmptyState, ErrorState, KpiCard } from "../components/UIStates";

export function DriftMonitoringPage() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const canTrigger = user?.role === "Administrator" || user?.role === "Risk Analyst";

  const [data, setData] = useState(null);
  const [windowDays, setWindowDays] = useState(30);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const loadDrift = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/monitoring/drift", { params: { window_days: windowDays } });
      setData(res.data);
    } catch (err) {
      setError(getErrorMessage(err, "Unable to load drift diagnostics."));
    } finally {
      setLoading(false);
    }
  }, [windowDays]);

  useEffect(() => {
    loadDrift();
  }, [loadDrift]);

  const handleRunSnapshot = async () => {
    setRunning(true);
    try {
      await api.post("/monitoring/drift/run", null, { params: { window_days: windowDays } });
      addToast("Drift snapshot computed and persisted.", "success");
      await loadDrift();
    } catch (err) {
      addToast(getErrorMessage(err, "Failed to record drift snapshot."), "error");
    } finally {
      setRunning(false);
    }
  };

  if (loading && !data) return <CardSkeleton count={4} />;
  if (error) return <ErrorState message={error} onRetry={loadDrift} />;

  const rep = data?.latest_report;
  const ops = data?.operational_metrics || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Drift & Inference Monitoring</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Population Stability Index (PSI), missing feature telemetry, latency, and outcome-verified performance
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={windowDays}
            onChange={(e) => setWindowDays(Number(e.target.value))}
            className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5"
          >
            <option value={7}>Last 7 Days</option>
            <option value={30}>Last 30 Days</option>
            <option value={90}>Last 90 Days</option>
          </select>
          {canTrigger && (
            <button
              type="button"
              disabled={running}
              onClick={handleRunSnapshot}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800 disabled:opacity-50"
            >
              <PlayCircle className="w-3.5 h-3.5" /> {running ? "Running..." : "Store Drift Snapshot"}
            </button>
          )}
        </div>
      </div>

      {rep?.alert_triggered && (
        <div
          className={`rounded-xl border p-4 flex items-start gap-3 text-xs ${
            rep.alert_level === "critical"
              ? "border-rose-300 bg-rose-50 text-rose-900 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200"
              : "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          }`}
        >
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <div>
            <strong>Drift Alert ({rep.alert_level.toUpperCase()}):</strong> One or more input features or predicted probabilities exceeded configured PSI thresholds.
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard title="Overall Input PSI" value={rep?.overall_psi?.toFixed(4) ?? "0.0000"} subtitle={`Sample n=${rep?.sample_size ?? 0}`} icon={Activity} />
        <KpiCard title="Prediction Prob PSI" value={rep?.prediction_psi?.toFixed(4) ?? "0.0000"} subtitle={`Alert level: ${rep?.alert_level ?? "none"}`} accent="amber" />
        <KpiCard title="Missing Feature Rate" value={formatPercent(rep?.missing_feature_rate ?? 0, 2)} subtitle="Across scored requests" />
        <KpiCard
          title="Avg Inference Latency"
          value={`${ops.avg_inference_latency_ms ?? 0} ms`}
          subtitle={`${ops.total_predictions_served ?? 0} predictions served`}
          accent="emerald"
        />
      </div>

      {/* Real-world outcome performance panel */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <h2 className="text-sm font-semibold mb-2">Real-World Outcome Performance</h2>
        <p className="text-xs text-slate-600 dark:text-slate-300">{rep?.real_world_status_message}</p>
        {rep?.real_world_metrics_available && rep?.real_world_metrics && (
          <div className="mt-3 grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs bg-slate-50 dark:bg-slate-800/60 p-3 rounded-lg">
            <div><span className="text-slate-500 block">ROC-AUC</span><strong>{rep.real_world_metrics.roc_auc}</strong></div>
            <div><span className="text-slate-500 block">Precision</span><strong>{rep.real_world_metrics.precision}</strong></div>
            <div><span className="text-slate-500 block">Recall</span><strong>{rep.real_world_metrics.recall}</strong></div>
            <div><span className="text-slate-500 block">F1-Score</span><strong>{rep.real_world_metrics.f1_score}</strong></div>
            <div><span className="text-slate-500 block">Brier Score</span><strong>{rep.real_world_metrics.brier_score}</strong></div>
          </div>
        )}
      </div>

      {rep?.features?.length > 0 ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold mb-4">Feature-Level Population Stability Index (PSI)</h2>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={rep.features} layout="vertical" margin={{ left: 30, right: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="display_name" width={150} tick={{ fontSize: 10 }} />
                  <ReferenceLine x={0.1} stroke="#d97706" strokeDasharray="3 3" />
                  <ReferenceLine x={0.25} stroke="#e11d48" strokeDasharray="3 3" />
                  <Tooltip />
                  <Bar dataKey="psi" radius={[0, 4, 4, 0]}>
                    {rep.features.map((f, idx) => (
                      <Cell
                        key={idx}
                        fill={f.status === "critical" ? "#e11d48" : f.status === "warning" ? "#d97706" : "#10b981"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold mb-4">Stored Drift History</h2>
            {data.history.length === 0 ? (
              <EmptyState title="No saved drift snapshots" description="Click 'Store Drift Snapshot' above to persist a monitoring checkpoint." />
            ) : (
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.history}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="created_at" tickFormatter={(v) => formatDateTime(v)} tick={{ fontSize: 9 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="overall_psi" stroke="#0f2544" strokeWidth={2} name="Overall PSI" />
                    <Line type="monotone" dataKey="prediction_psi" stroke="#10b981" strokeWidth={2} name="Prediction PSI" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>
      ) : (
        <EmptyState
          title="Insufficient scored volume for PSI computation"
          description="Score at least 5 assessments to compute reliable feature and prediction PSI distributions against the training baseline."
        />
      )}
    </div>
  );
}
