import { useCallback, useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { formatCurrency, formatDateTime, formatPercent } from "../utils/formatters";
import { EmptyState, ErrorState, RiskBadge, TableSkeleton } from "../components/UIStates";

export function ReportsPage() {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/predictions", { params: { page: 1, page_size: 30 } });
      setItems(res.data.items || []);
    } catch (err) {
      setError(getErrorMessage(err, "Unable to load reportable assessments."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const downloadPdf = async (id, ref) => {
    try {
      const res = await api.get(`/reports/${id}`, { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: "application/pdf" }));
      const a = document.createElement("a");
      a.href = url;
      a.setAttribute("download", `${ref}_report.pdf`);
      document.body.appendChild(a);
      a.click();
      a.remove();
      addToast(`Exported PDF report for ${ref}`, "success");
    } catch (err) {
      addToast(getErrorMessage(err, "Failed to generate PDF report."), "error");
    }
  };

  const downloadCsv = async () => {
    try {
      const res = await api.get("/predictions/export/csv", { responseType: "blob" });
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

  if (loading) return <TableSkeleton rows={6} />;
  if (error) return <ErrorState message={error} onRetry={loadReports} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Assessment Reports Center</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Generate auditable PDF risk dossiers (including SHAP explanations and limitations) or bulk CSV exports
          </p>
        </div>
        <button
          type="button"
          onClick={downloadCsv}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 text-white text-xs font-medium hover:bg-navy-800"
        >
          <Download className="w-3.5 h-3.5" /> Export All Assessments (CSV)
        </button>
      </div>

      {items.length === 0 ? (
        <EmptyState title="No reports available" description="Run an applicant assessment first to generate downloadable PDF reports." />
      ) : (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Assessment Ref</th>
                  <th className="px-4 py-2.5">Loan Amount</th>
                  <th className="px-4 py-2.5">Predicted PD</th>
                  <th className="px-4 py-2.5">Risk Tier</th>
                  <th className="px-4 py-2.5">Model Version</th>
                  <th className="px-4 py-2.5">Evaluated</th>
                  <th className="px-4 py-2.5">Report</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {items.map((item) => (
                  <tr key={item.assessment_id}>
                    <td className="px-4 py-2.5 font-mono font-medium">{item.assessment_reference}</td>
                    <td className="px-4 py-2.5 tabular-nums">{formatCurrency(item.loan_amount)}</td>
                    <td className="px-4 py-2.5 tabular-nums font-semibold">{formatPercent(item.default_probability, 2)}</td>
                    <td className="px-4 py-2.5"><RiskBadge category={item.risk_category} /></td>
                    <td className="px-4 py-2.5">{item.model_name} v{item.model_version}</td>
                    <td className="px-4 py-2.5 text-slate-500">{formatDateTime(item.predicted_at)}</td>
                    <td className="px-4 py-2.5">
                      <button
                        type="button"
                        onClick={() => downloadPdf(item.assessment_id, item.assessment_reference)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800 font-medium hover:bg-emerald-100"
                      >
                        <FileText className="w-3.5 h-3.5" /> PDF Report
                      </button>
                    </td>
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
