import { useCallback, useEffect, useState } from "react";
import { Download, Eye, FileText, Search, X } from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { formatCurrency, formatDateTime, formatPercent, humanizeLabel } from "../utils/formatters";
import { EmptyState, ErrorState, RiskBadge, TableSkeleton } from "../components/UIStates";
import { ShapWaterfallChart } from "../components/ShapWaterfallChart";

export function AssessmentHistoryPage() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const canEdit = user?.role === "Administrator" || user?.role === "Risk Analyst";

  const [data, setData] = useState(null);
  const [models, setModels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filters, setFilters] = useState({
    search: "",
    risk_category: "all",
    model_version_id: "",
    date_from: "",
    date_to: "",
    sort_by: "predicted_at",
    sort_dir: "desc",
    page: 1,
  });

  const [detail, setDetail] = useState(null);
  const [noteRec, setNoteRec] = useState("reviewed_low_concern");
  const [noteText, setNoteText] = useState("");
  const [savingNote, setSavingNote] = useState(false);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { ...filters, page_size: 15 };
      if (!params.search) delete params.search;
      if (params.risk_category === "all") delete params.risk_category;
      if (!params.model_version_id) delete params.model_version_id;
      if (!params.date_from) delete params.date_from;
      if (!params.date_to) delete params.date_to;
      const [histRes, modRes] = await Promise.all([
        api.get("/predictions", { params }),
        api.get("/models"),
      ]);
      setData(histRes.data);
      setModels(modRes.data);
    } catch (err) {
      setError(getErrorMessage(err, "Unable to load assessment history."));
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const openDetail = async (id) => {
    try {
      const res = await api.get(`/predictions/${id}`);
      setDetail(res.data);
    } catch (err) {
      addToast(getErrorMessage(err, "Failed to load assessment detail."), "error");
    }
  };

  const handleDownloadPdf = async (id, ref) => {
    try {
      const res = await api.get(`/reports/${id}`, { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: "application/pdf" }));
      const a = document.createElement("a");
      a.href = url;
      a.setAttribute("download", `${ref}_report.pdf`);
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      addToast(getErrorMessage(err, "PDF export failed."), "error");
    }
  };

  const handleExportCsv = async () => {
    try {
      const params = {};
      if (filters.risk_category !== "all") params.risk_category = filters.risk_category;
      const res = await api.get("/predictions/export/csv", { params, responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: "text/csv" }));
      const a = document.createElement("a");
      a.href = url;
      a.setAttribute("download", "creditiq_assessments_export.csv");
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      addToast(getErrorMessage(err, "CSV export failed."), "error");
    }
  };

  const submitReviewNote = async (e) => {
    e.preventDefault();
    if (!detail || !noteText.trim()) return;
    setSavingNote(true);
    try {
      await api.post(`/predictions/${detail.assessment_id}/notes`, {
        decision_recommendation: noteRec,
        note_text: noteText,
      });
      addToast("Human review note saved.", "success");
      setNoteText("");
      await openDetail(detail.assessment_id);
      await loadHistory();
    } catch (err) {
      addToast(getErrorMessage(err, "Failed to save review note."), "error");
    } finally {
      setSavingNote(false);
    }
  };

  const recordOutcome = async (label) => {
    if (!detail) return;
    try {
      await api.patch(`/predictions/${detail.assessment_id}/outcome`, {
        observed_default_label: label,
      });
      addToast("Observed outcome label recorded.", "success");
      await openDetail(detail.assessment_id);
      await loadHistory();
    } catch (err) {
      addToast(getErrorMessage(err, "Failed to update outcome."), "error");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Assessment History</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Search, filter, review human notes, and export assessment reports
          </p>
        </div>
        <button
          type="button"
          onClick={handleExportCsv}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800"
        >
          <Download className="w-3.5 h-3.5" /> Export CSV
        </button>
      </div>

      {/* Filters */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search reference or purpose..."
            value={filters.search}
            onChange={(e) => setFilters((f) => ({ ...f, search: e.target.value, page: 1 }))}
            className="w-full pl-9 pr-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
          />
        </div>
        <select
          value={filters.risk_category}
          onChange={(e) => setFilters((f) => ({ ...f, risk_category: e.target.value, page: 1 }))}
          className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5"
        >
          <option value="all">All Risk Categories</option>
          <option value="Low">Low Risk</option>
          <option value="Medium">Medium Risk</option>
          <option value="High">High Risk</option>
        </select>
        <select
          value={filters.model_version_id}
          onChange={(e) => setFilters((f) => ({ ...f, model_version_id: e.target.value, page: 1 }))}
          className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5"
        >
          <option value="">All Model Versions</option>
          {models.map((m) => (
            <option key={m.id} value={m.id}>{m.model_name} v{m.version}</option>
          ))}
        </select>
        <input
          type="date"
          value={filters.date_from}
          onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value, page: 1 }))}
          aria-label="Date from"
          className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5"
        />
        <input
          type="date"
          value={filters.date_to}
          onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value, page: 1 }))}
          aria-label="Date to"
          className="text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5"
        />
      </div>

      {loading && !data ? (
        <TableSkeleton rows={6} />
      ) : error ? (
        <ErrorState message={error} onRetry={loadHistory} />
      ) : data?.items?.length === 0 ? (
        <EmptyState title="No assessments match these filters" description="Try clearing search criteria or score a new applicant." />
      ) : (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Reference</th>
                  <th className="px-4 py-2.5">Loan Amount</th>
                  <th className="px-4 py-2.5">Purpose</th>
                  <th className="px-4 py-2.5">Predicted PD</th>
                  <th className="px-4 py-2.5">Risk Tier</th>
                  <th className="px-4 py-2.5">Review Status</th>
                  <th className="px-4 py-2.5">Model</th>
                  <th className="px-4 py-2.5">Date</th>
                  <th className="px-4 py-2.5">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.items.map((item) => (
                  <tr key={item.assessment_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-mono font-medium">{item.assessment_reference}</td>
                    <td className="px-4 py-2.5 tabular-nums">{formatCurrency(item.loan_amount)}</td>
                    <td className="px-4 py-2.5">{humanizeLabel(item.loan_purpose)}</td>
                    <td className="px-4 py-2.5 tabular-nums font-semibold">{formatPercent(item.default_probability, 2)}</td>
                    <td className="px-4 py-2.5"><RiskBadge category={item.risk_category} /></td>
                    <td className="px-4 py-2.5">{humanizeLabel(item.human_review_status)}</td>
                    <td className="px-4 py-2.5 text-slate-500">{item.model_name} v{item.model_version}</td>
                    <td className="px-4 py-2.5 text-slate-500">{formatDateTime(item.predicted_at)}</td>
                    <td className="px-4 py-2.5 flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => openDetail(item.assessment_id)}
                        className="inline-flex items-center gap-1 text-navy-800 dark:text-emerald-400 font-medium hover:underline"
                      >
                        <Eye className="w-3.5 h-3.5" /> View
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDownloadPdf(item.assessment_id, item.assessment_reference)}
                        className="inline-flex items-center gap-1 text-slate-600 dark:text-slate-300 hover:underline"
                      >
                        <FileText className="w-3.5 h-3.5" /> PDF
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="px-4 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
            <span>Showing page {data.page} of {data.total_pages} ({data.total} total)</span>
            <div className="space-x-2">
              <button
                type="button"
                disabled={data.page <= 1}
                onClick={() => setFilters((f) => ({ ...f, page: f.page - 1 }))}
                className="px-3 py-1 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={data.page >= data.total_pages}
                onClick={() => setFilters((f) => ({ ...f, page: f.page + 1 }))}
                className="px-3 py-1 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Detail Modal */}
      {detail && (
        <div className="fixed inset-0 z-50 bg-slate-950/60 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl max-w-3xl w-full max-h-[90vh] overflow-y-auto p-6 space-y-5 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
              <div className="flex items-center gap-2.5">
                <h2 className="text-base font-bold font-mono">{detail.assessment_reference}</h2>
                <RiskBadge category={detail.prediction.risk_category} />
              </div>
              <button type="button" onClick={() => setDetail(null)} aria-label="Close modal">
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs bg-slate-50 dark:bg-slate-800/60 p-4 rounded-lg">
              <div><span className="text-slate-500 block">Predicted PD</span><strong>{formatPercent(detail.prediction.default_probability, 2)}</strong></div>
              <div><span className="text-slate-500 block">Annual Income</span><strong>{formatCurrency(detail.applicant.annual_income)}</strong></div>
              <div><span className="text-slate-500 block">Loan Amount</span><strong>{formatCurrency(detail.applicant.loan_amount)}</strong></div>
              <div><span className="text-slate-500 block">DTI / Utilization</span><strong>{formatPercent(detail.applicant.debt_to_income_ratio, 1)} / {formatPercent(detail.applicant.credit_utilization, 0)}</strong></div>
            </div>

            <ShapWaterfallChart
              contributions={detail.prediction.top_risk_factors}
              baseValue={detail.prediction.top_risk_factors?.[0]?.base_value ?? 0}
              predictedProb={detail.prediction.default_probability}
              explanationScale={detail.prediction.explanation_scale}
            />

            {canEdit && (
              <div className="border-t border-slate-200 dark:border-slate-800 pt-4 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span>
                    Verified Observed Outcome: <strong>{detail.observed_default_label === null ? "Not yet recorded" : detail.observed_default_label === 1 ? "Defaulted (1)" : "Repaid (0)"}</strong>
                  </span>
                  <div className="space-x-2">
                    <button type="button" onClick={() => recordOutcome(0)} className="px-2.5 py-1 rounded border border-emerald-300 text-emerald-700 hover:bg-emerald-50">
                      Mark Repaid (0)
                    </button>
                    <button type="button" onClick={() => recordOutcome(1)} className="px-2.5 py-1 rounded border border-rose-300 text-rose-700 hover:bg-rose-50">
                      Mark Defaulted (1)
                    </button>
                  </div>
                </div>

                <form onSubmit={submitReviewNote} className="space-y-2.5">
                  <label className="block text-xs font-semibold">Add Human Review Note</label>
                  <select
                    value={noteRec}
                    onChange={(e) => setNoteRec(e.target.value)}
                    className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5 text-xs"
                  >
                    <option value="reviewed_low_concern">Reviewed — Low Concern</option>
                    <option value="additional_verification">Requires Additional Verification</option>
                    <option value="escalate_senior_review">Escalate for Senior Risk Review</option>
                    <option value="pending_review">Keep Pending Review</option>
                  </select>
                  <textarea
                    rows={2}
                    required
                    value={noteText}
                    onChange={(e) => setNoteText(e.target.value)}
                    placeholder="Document analyst rationale and compensating factors..."
                    className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs"
                  />
                  <button
                    type="submit"
                    disabled={savingNote}
                    className="px-4 py-1.5 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800"
                  >
                    {savingNote ? "Saving..." : "Save Review Note"}
                  </button>
                </form>
              </div>
            )}

            {detail.review_notes?.length > 0 && (
              <div className="space-y-2 text-xs">
                <h3 className="font-semibold">Audit Trail of Review Notes</h3>
                {detail.review_notes.map((n) => (
                  <div key={n.id} className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                    <div className="flex justify-between text-slate-500 mb-1">
                      <span><strong>{n.author_email}</strong> · {humanizeLabel(n.decision_recommendation)}</span>
                      <span>{formatDateTime(n.created_at)}</span>
                    </div>
                    <p>{n.note_text}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
