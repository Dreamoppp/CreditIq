import { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api, { getErrorMessage } from "../services/api";
import { formatPercent } from "../utils/formatters";
import { CardSkeleton, EmptyState, ErrorState } from "../components/UIStates";
import { ShapWaterfallChart } from "../components/ShapWaterfallChart";

export function ExplainabilityPage() {
  const [models, setModels] = useState([]);
  const [globalImportance, setGlobalImportance] = useState([]);
  const [assessments, setAssessments] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [explanation, setExplanation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [modRes, predRes] = await Promise.all([
        api.get("/models"),
        api.get("/predictions", { params: { page: 1, page_size: 25 } }),
      ]);
      setModels(modRes.data);
      const active = modRes.data.find((m) => m.is_active) || modRes.data[0];
      if (active) {
        const metRes = await api.get(`/models/${active.id}/metrics`);
        const testSplit = metRes.data.metrics.find((s) => s.split_name === "test") || metRes.data.metrics[0];
        setGlobalImportance(testSplit?.global_importance || []);
      }
      setAssessments(predRes.data.items || []);
      if (predRes.data.items?.length > 0) {
        const firstId = String(predRes.data.items[0].assessment_id);
        setSelectedId(firstId);
        const expRes = await api.get(`/predictions/${firstId}/explanation`);
        setExplanation(expRes.data);
      }
    } catch (err) {
      setError(getErrorMessage(err, "Unable to load SHAP explainability data."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSelectAssessment = async (id) => {
    setSelectedId(id);
    if (!id) return;
    try {
      const res = await api.get(`/predictions/${id}/explanation`);
      setExplanation(res.data);
    } catch (err) {
      setError(getErrorMessage(err, "Failed to load individual SHAP explanation."));
    }
  };

  if (loading) return <CardSkeleton count={2} />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  const activeModel = models.find((m) => m.is_active) || models[0];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">AI Explainability (SHAP)</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Global Shapley feature importance and individual probability-space prediction attribution
        </p>
      </div>

      {/* Global Feature Importance */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <h2 className="text-sm font-semibold">
            Global Feature Importance — {activeModel ? `${activeModel.model_name} v${activeModel.version}` : "Active Model"}
          </h2>
          <span className="text-xs text-slate-500">Mean |SHAP| magnitude in probability space</span>
        </div>

        {globalImportance.length === 0 ? (
          <EmptyState title="Global SHAP importance unavailable" description="Run the ML training pipeline to compute global feature importance." />
        ) : (
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={[...globalImportance].slice(0, 10).reverse().map((g) => ({
                  name: g.display_name || g.feature_name,
                  importancePp: Number((g.mean_abs_shap * 100).toFixed(2)),
                }))}
                layout="vertical"
                margin={{ left: 30, right: 24 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                <XAxis type="number" tickFormatter={(v) => `${v} pp`} tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={160} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v) => [`${v} percentage points`, "Mean |SHAP|"]} />
                <Bar dataKey="importancePp" fill="#0f2544" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Individual Prediction Explanation */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <h2 className="text-sm font-semibold">Individual Prediction Explanation</h2>
          {assessments.length > 0 && (
            <select
              value={selectedId}
              onChange={(e) => handleSelectAssessment(e.target.value)}
              className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5"
            >
              {assessments.map((a) => (
                <option key={a.assessment_id} value={a.assessment_id}>
                  {a.assessment_reference} — PD {formatPercent(a.default_probability, 1)} ({a.risk_category})
                </option>
              ))}
            </select>
          )}
        </div>

        {!explanation ? (
          <EmptyState title="No scored assessments yet" description="Create an assessment to inspect per-applicant SHAP waterfall explanations." />
        ) : (
          <div className="space-y-4">
            <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-4 text-xs text-slate-700 dark:text-slate-300">
              {explanation.summary}
            </div>
            <ShapWaterfallChart
              contributions={explanation.contributions}
              baseValue={explanation.base_value}
              predictedProb={explanation.default_probability}
              explanationScale={explanation.explanation_scale}
            />
          </div>
        )}
      </div>
    </div>
  );
}
