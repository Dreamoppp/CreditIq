import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertOctagon,
  CheckCircle2,
  Cpu,
  DollarSign,
  FileCheck2,
  Layers,
  TrendingUp,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api, { getErrorMessage } from "../services/api";
import { formatCurrency, formatDateTime, formatPercent, humanizeLabel } from "../utils/formatters";
import { CardSkeleton, EmptyState, ErrorState, KpiCard, RiskBadge, TableSkeleton } from "../components/UIStates";

const RISK_COLORS = { Low: "#059669", Medium: "#d97706", High: "#e11d48" };

export function OverviewPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [days, setDays] = useState("");
  const [riskFilter, setRiskFilter] = useState("all");

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = {};
      if (days) params.days = days;
      if (riskFilter !== "all") params.risk_category = riskFilter;
      const res = await api.get("/dashboard/overview", { params });
      setData(res.data);
    } catch (err) {
      setError(getErrorMessage(err, "Unable to load executive dashboard."));
    } finally {
      setLoading(false);
    }
  }, [days, riskFilter]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  if (loading && !data) {
    return (
      <div className="space-y-5">
        <CardSkeleton count={4} />
        <TableSkeleton rows={5} />
      </div>
    );
  }

  if (error) {
    return <ErrorState message={error} onRetry={loadOverview} />;
  }

  const kpis = data?.kpis || {};
  const activeModel = data?.active_model;
  const sysHealth = data?.system_health || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Executive Risk Overview</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Real-time database-backed credit risk portfolio telemetry and active model health
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={days}
            onChange={(e) => setDays(e.target.value)}
            aria-label="Date range filter"
            className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5"
          >
            <option value="">All Time</option>
            <option value="7">Last 7 Days</option>
            <option value="30">Last 30 Days</option>
            <option value="90">Last 90 Days</option>
          </select>

          <select
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value)}
            aria-label="Risk category filter"
            className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5"
          >
            <option value="all">All Risk Tiers</option>
            <option value="Low">Low Risk</option>
            <option value="Medium">Medium Risk</option>
            <option value="High">High Risk</option>
          </select>

          <Link
            to="/assessment"
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-medium"
          >
            <FileCheck2 className="w-3.5 h-3.5" /> New Assessment
          </Link>
        </div>
      </div>

      {/* Primary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          title="Total Assessments"
          value={(kpis.total_assessments ?? 0).toLocaleString()}
          subtitle={`Low: ${kpis.low_risk_count ?? 0} | Med: ${kpis.medium_risk_count ?? 0}`}
          icon={Layers}
        />
        <KpiCard
          title="Average Predicted PD"
          value={formatPercent(kpis.average_predicted_pd ?? 0, 2)}
          subtitle="Mean calibrated probability"
          icon={TrendingUp}
          accent="emerald"
        />
        <KpiCard
          title="High-Risk Applicants"
          value={(kpis.high_risk_count ?? 0).toLocaleString()}
          subtitle="Flagged for human review"
          icon={AlertOctagon}
          accent="rose"
        />
        <KpiCard
          title="Assessed Loan Exposure"
          value={formatCurrency(kpis.assessed_loan_exposure ?? 0)}
          subtitle="Cumulative requested volume"
          icon={DollarSign}
        />
      </div>

      {/* Model & System Status Strip */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-navy-50 text-navy-900 dark:bg-navy-900 dark:text-emerald-400">
              <Cpu className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Active Champion Model</p>
              <p className="text-sm font-semibold text-slate-900 dark:text-white">
                {activeModel ? `${activeModel.model_name} v${activeModel.version}` : "No model active"}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {activeModel ? activeModel.algorithm : "Train & register an ML artifact"}
              </p>
            </div>
          </div>
          <Link to="/models" className="text-xs font-medium text-emerald-600 dark:text-emerald-400 hover:underline">
            Registry →
          </Link>
        </div>

        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-400">
              <Activity className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Platform System Health</p>
              <p className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                {humanizeLabel(sysHealth.status || "unknown")}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                DB: {sysHealth.database} | Rate Limiter: {sysHealth.rate_limiter_backend}
              </p>
            </div>
          </div>
          <Link to="/monitoring" className="text-xs font-medium text-emerald-600 dark:text-emerald-400 hover:underline">
            Drift →
          </Link>
        </div>
      </div>

      {/* Charts */}
      {kpis.total_assessments === 0 ? (
        <EmptyState
          title="No risk assessments recorded yet"
          description="Run an applicant risk assessment or upload a batch CSV file to populate real-time portfolio trends and risk distributions."
          action={
            <Link
              to="/assessment"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800"
            >
              Run First Assessment
            </Link>
          }
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
              Risk Category Distribution
            </h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.risk_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="category" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip
                    formatter={(val, name) =>
                      name === "exposure" ? [formatCurrency(val), "Loan Exposure"] : [val, "Applicants"]
                    }
                  />
                  <Bar dataKey="count" name="Applicants" radius={[6, 6, 0, 0]}>
                    {data.risk_distribution.map((entry) => (
                      <Cell key={entry.category} fill={RISK_COLORS[entry.category] || "#1e3a5f"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
              Monthly Assessment Volume & Mean PD
            </h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.monthly_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="assessments"
                    stroke="#0f2544"
                    fill="#d9e2ec"
                    strokeWidth={2}
                    name="Assessments"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* Recent Assessments Table */}
      {data?.recent_assessments?.length > 0 && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Recent Assessments</h2>
            <Link to="/history" className="text-xs font-medium text-emerald-600 dark:text-emerald-400 hover:underline">
              View All →
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 uppercase">
                <tr>
                  <th className="px-4 py-2.5">Reference</th>
                  <th className="px-4 py-2.5">Purpose</th>
                  <th className="px-4 py-2.5">Loan Amount</th>
                  <th className="px-4 py-2.5">Predicted PD</th>
                  <th className="px-4 py-2.5">Risk Tier</th>
                  <th className="px-4 py-2.5">Model</th>
                  <th className="px-4 py-2.5">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.recent_assessments.map((row) => (
                  <tr key={row.assessment_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-mono font-medium text-navy-900 dark:text-emerald-300">
                      {row.assessment_reference}
                    </td>
                    <td className="px-4 py-2.5">{humanizeLabel(row.loan_purpose)}</td>
                    <td className="px-4 py-2.5 tabular-nums">{formatCurrency(row.loan_amount)}</td>
                    <td className="px-4 py-2.5 tabular-nums font-semibold">
                      {formatPercent(row.default_probability, 2)}
                    </td>
                    <td className="px-4 py-2.5">
                      <RiskBadge category={row.risk_category} />
                    </td>
                    <td className="px-4 py-2.5 text-slate-500">{row.model_version}</td>
                    <td className="px-4 py-2.5 text-slate-500">{formatDateTime(row.predicted_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
