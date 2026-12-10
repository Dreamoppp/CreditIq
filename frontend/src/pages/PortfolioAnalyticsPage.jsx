import { useCallback, useEffect, useState } from "react";
import { Download } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { LOAN_PURPOSES, formatCurrency, formatPercent, humanizeLabel } from "../utils/formatters";
import { CardSkeleton, EmptyState, ErrorState, KpiCard, RiskBadge } from "../components/UIStates";

const RISK_COLORS = { Low: "#059669", Medium: "#d97706", High: "#e11d48" };

export function PortfolioAnalyticsPage() {
  const { addToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filters, setFilters] = useState({
    risk_category: "all",
    loan_purpose: "all",
    sort_by: "predicted_at",
    sort_dir: "desc",
    page: 1,
  });

  const loadPortfolio = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { ...filters, page_size: 12 };
      if (params.risk_category === "all") delete params.risk_category;
      if (params.loan_purpose === "all") delete params.loan_purpose;
      const res = await api.get("/analytics/portfolio", { params });
      setData(res.data);
    } catch (err) {
      setError(getErrorMessage(err, "Failed to load portfolio analytics."));
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    loadPortfolio();
  }, [loadPortfolio]);

  const handleExportCsv = async () => {
    try {
      const params = {};
      if (filters.risk_category !== "all") params.risk_category = filters.risk_category;
      if (filters.loan_purpose !== "all") params.loan_purpose = filters.loan_purpose;
      const res = await api.get("/analytics/portfolio/export", { params, responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: "text/csv" }));
      const a = document.createElement("a");
      a.href = url;
      a.setAttribute("download", "creditiq_portfolio_analytics.csv");
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      addToast(getErrorMessage(err, "Export failed."), "error");
    }
  };

  if (loading && !data) return <CardSkeleton count={4} />;
  if (error) return <ErrorState message={error} onRetry={loadPortfolio} />;

  const s = data?.summary || {};
  const conc = data?.concentration || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Portfolio Analytics</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Exposure concentration, risk distributions, and distinction between predicted PD and observed historical outcomes
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={filters.risk_category}
            onChange={(e) => setFilters((f) => ({ ...f, risk_category: e.target.value, page: 1 }))}
            className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5"
          >
            <option value="all">All Risk Tiers</option>
            <option value="Low">Low Risk</option>
            <option value="Medium">Medium Risk</option>
            <option value="High">High Risk</option>
          </select>

          <select
            value={filters.loan_purpose}
            onChange={(e) => setFilters((f) => ({ ...f, loan_purpose: e.target.value, page: 1 }))}
            className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5"
          >
            <option value="all">All Purposes</option>
            {LOAN_PURPOSES.map((p) => (
              <option key={p.value} value={p.value}>{p.label}</option>
            ))}
          </select>

          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </button>
        </div>
      </div>

      {/* Summary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard title="Portfolio Records" value={(s.total_records ?? 0).toLocaleString()} subtitle={`Avg DTI: ${formatPercent(s.avg_dti ?? 0, 1)}`} />
        <KpiCard title="Total Loan Exposure" value={formatCurrency(s.total_exposure ?? 0)} subtitle={`Top 10% Loans: ${conc.top_10_pct_loans_exposure_share_pct ?? 0}% share`} />
        <KpiCard title="Avg Predicted PD" value={formatPercent(s.avg_predicted_pd ?? 0, 2)} subtitle="Prospective model estimate" accent="emerald" />
        <KpiCard
          title="Observed Default Rate"
          value={s.observed_historical_default_rate !== null ? formatPercent(s.observed_historical_default_rate, 2) : "Unavailable"}
          subtitle={`${s.observed_outcomes_count ?? 0} verified outcome labels`}
          accent="amber"
        />
      </div>

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-4 py-2.5 text-xs text-slate-600 dark:text-slate-300">
        <strong>Metric Separation Notice:</strong> {s.metric_distinction_note}
      </div>

      {s.total_records === 0 ? (
        <EmptyState title="No matching portfolio records" description="Adjust your filters or run assessments to populate portfolio distributions." />
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <h2 className="text-sm font-semibold mb-4">Loan Exposure by Risk Category</h2>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.risk_category_breakdown}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="category" tick={{ fontSize: 12 }} />
                    <YAxis tickFormatter={(v) => `$${Math.round(v / 1000)}k`} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val) => [formatCurrency(val), "Exposure"]} />
                    <Bar dataKey="exposure" radius={[6, 6, 0, 0]}>
                      {data.risk_category_breakdown.map((entry) => (
                        <Cell key={entry.category} fill={RISK_COLORS[entry.category] || "#1e3a5f"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <h2 className="text-sm font-semibold mb-4">Default Probability Distribution</h2>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.default_probability_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="bucket" tick={{ fontSize: 10 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Assessments" fill="#0f2544" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <h2 className="text-sm font-semibold mb-4">Income & DTI Distributions</h2>
              <div className="grid grid-cols-2 gap-3 h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.income_distribution}>
                    <XAxis dataKey="bucket" tick={{ fontSize: 9 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Income Tier" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.dti_distribution}>
                    <XAxis dataKey="bucket" tick={{ fontSize: 9 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="DTI Tier" fill="#486581" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <h2 className="text-sm font-semibold mb-4">Predicted PD vs Observed Default Trend</h2>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.risk_trends}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                    <YAxis tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v) => (v !== null ? formatPercent(v, 2) : "Unavailable")} />
                    <Legend />
                    <Line type="monotone" dataKey="avg_predicted_pd" stroke="#0f2544" strokeWidth={2} name="Predicted PD" />
                    <Line type="monotone" dataKey="observed_default_rate" stroke="#10b981" strokeWidth={2} name="Observed Default Rate" connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Purpose Segmentation + Concentration */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <h2 className="text-sm font-semibold">Loan Purpose Segmentation & Concentration</h2>
              <span className="text-xs text-slate-500">
                Purpose HHI: <strong>{conc.purpose_hhi}</strong> · Top Purpose: <strong>{humanizeLabel(conc.top_purpose)}</strong> ({conc.top_purpose_exposure_share_pct}%)
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-800 text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Purpose</th>
                    <th className="px-3 py-2">Count</th>
                    <th className="px-3 py-2">Total Exposure</th>
                    <th className="px-3 py-2">Exposure Share</th>
                    <th className="px-3 py-2">Avg Predicted PD</th>
                    <th className="px-3 py-2">Observed Default Rate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.purpose_segmentation.map((p) => (
                    <tr key={p.loan_purpose}>
                      <td className="px-3 py-2 font-medium">{humanizeLabel(p.loan_purpose)}</td>
                      <td className="px-3 py-2 tabular-nums">{p.count}</td>
                      <td className="px-3 py-2 tabular-nums">{formatCurrency(p.exposure)}</td>
                      <td className="px-3 py-2 tabular-nums">{p.exposure_share_pct}%</td>
                      <td className="px-3 py-2 tabular-nums">{formatPercent(p.avg_predicted_pd, 2)}</td>
                      <td className="px-3 py-2 tabular-nums">
                        {p.observed_default_rate !== null ? formatPercent(p.observed_default_rate, 2) : "Unavailable"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Paginated Portfolio Records Table */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <h2 className="text-sm font-semibold">Portfolio Assessment Records</h2>
              <div className="flex items-center gap-2 text-xs">
                <span>Sort:</span>
                <select
                  value={filters.sort_by}
                  onChange={(e) => setFilters((f) => ({ ...f, sort_by: e.target.value }))}
                  className="rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2 py-1"
                >
                  <option value="predicted_at">Date</option>
                  <option value="loan_amount">Loan Amount</option>
                  <option value="predicted_default_probability">Predicted PD</option>
                  <option value="debt_to_income_ratio">DTI</option>
                </select>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5">Reference</th>
                    <th className="px-4 py-2.5">Income</th>
                    <th className="px-4 py-2.5">Loan Amount</th>
                    <th className="px-4 py-2.5">DTI</th>
                    <th className="px-4 py-2.5">Purpose</th>
                    <th className="px-4 py-2.5">Predicted PD</th>
                    <th className="px-4 py-2.5">Risk Tier</th>
                    <th className="px-4 py-2.5">Observed Outcome</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.table.items.map((r) => (
                    <tr key={r.assessment_id}>
                      <td className="px-4 py-2.5 font-mono font-medium">{r.assessment_reference}</td>
                      <td className="px-4 py-2.5 tabular-nums">{formatCurrency(r.annual_income)}</td>
                      <td className="px-4 py-2.5 tabular-nums">{formatCurrency(r.loan_amount)}</td>
                      <td className="px-4 py-2.5 tabular-nums">{formatPercent(r.debt_to_income_ratio, 1)}</td>
                      <td className="px-4 py-2.5">{humanizeLabel(r.loan_purpose)}</td>
                      <td className="px-4 py-2.5 tabular-nums font-semibold">{formatPercent(r.predicted_default_probability, 2)}</td>
                      <td className="px-4 py-2.5"><RiskBadge category={r.risk_category} /></td>
                      <td className="px-4 py-2.5">
                        {r.observed_default_label === null ? "Unlabeled" : r.observed_default_label === 1 ? "Defaulted (1)" : "Repaid (0)"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="px-5 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
              <span>Page {data.table.page} of {data.table.total_pages}</span>
              <div className="space-x-2">
                <button
                  type="button"
                  disabled={data.table.page <= 1}
                  onClick={() => setFilters((f) => ({ ...f, page: f.page - 1 }))}
                  className="px-3 py-1 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40"
                >
                  Prev
                </button>
                <button
                  type="button"
                  disabled={data.table.page >= data.table.total_pages}
                  onClick={() => setFilters((f) => ({ ...f, page: f.page + 1 }))}
                  className="px-3 py-1 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
