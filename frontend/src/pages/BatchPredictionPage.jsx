import { useCallback, useEffect, useState } from "react";
import { Download, FileSpreadsheet, Loader2, Upload } from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { formatDateTime, formatPercent } from "../utils/formatters";
import { EmptyState, RiskBadge } from "../components/UIStates";

export function BatchPredictionPage() {
  const { addToast } = useToast();
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [previewing, setPreviewing] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [jobs, setJobs] = useState([]);
  const [selectedJobDetail, setSelectedJobDetail] = useState(null);

  const loadJobs = useCallback(async () => {
    try {
      const res = await api.get("/batches");
      setJobs(res.data);
    } catch {
      // handled gracefully
    }
  }, []);

  useEffect(() => {
    loadJobs();
  }, [loadJobs]);

  const loadJobDetail = useCallback(async (jobId) => {
    try {
      const res = await api.get(`/batches/${jobId}`);
      setSelectedJobDetail(res.data);
    } catch (err) {
      addToast(getErrorMessage(err, "Unable to fetch batch details."), "error");
    }
  }, [addToast]);

  // Poll active jobs
  useEffect(() => {
    const active = jobs.find((j) => j.status === "queued" || j.status === "processing");
    if (!active) return;
    const timer = setInterval(() => {
      loadJobs();
      if (selectedJobDetail?.job?.id === active.id) {
        loadJobDetail(active.id);
      }
    }, 1500);
    return () => clearInterval(timer);
  }, [jobs, selectedJobDetail, loadJobs, loadJobDetail]);

  const handleFileChange = async (e) => {
    const picked = e.target.files?.[0];
    if (!picked) return;
    setFile(picked);
    setPreview(null);
    setPreviewing(true);
    try {
      const formData = new FormData();
      formData.append("file", picked);
      const res = await api.post("/batches/preview", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setPreview(res.data);
    } catch (err) {
      addToast(getErrorMessage(err, "Failed to validate CSV file."), "error");
    } finally {
      setPreviewing(false);
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await api.post("/batches", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      addToast(`Batch job ${res.data.job_reference} queued for processing.`, "success");
      setFile(null);
      setPreview(null);
      await loadJobs();
      await loadJobDetail(res.data.id);
    } catch (err) {
      addToast(getErrorMessage(err, "Batch upload failed."), "error");
    } finally {
      setUploading(false);
    }
  };

  const handleDownloadCsv = async (jobId, jobRef, type = "download") => {
    try {
      const res = await api.get(`/batches/${jobId}/${type}`, { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: "text/csv" }));
      const a = document.createElement("a");
      a.href = url;
      a.setAttribute("download", `${jobRef}_${type === "errors" ? "failed_rows" : "results"}.csv`);
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      addToast(getErrorMessage(err, "Download failed."), "error");
    }
  };

  const downloadSampleTemplate = () => {
    const header =
      "external_ref,annual_income,employment_duration_years,loan_amount,loan_tenure_months,interest_rate,existing_debt,debt_to_income_ratio,credit_utilization,credit_history_years,missed_payments_count,previous_defaults_count,loan_purpose,home_ownership\n";
    const sample =
      "SYN-001,85000,6.5,20000,36,9.5,12000,0.24,0.28,11.0,0,0,debt_consolidation,mortgage\n" +
      "SYN-002,38000,1.2,15000,48,21.5,18000,0.58,0.84,3.0,3,1,small_business,rent\n";
    const blob = new Blob([header + sample], { type: "text/csv" });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.setAttribute("download", "creditiq_batch_template.csv");
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Batch Risk Prediction</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Upload CSV files of synthetic or authorized applicant profiles for schema validation and background scoring
          </p>
        </div>
        <button
          type="button"
          onClick={downloadSampleTemplate}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          <Download className="w-3.5 h-3.5" /> Download CSV Template
        </button>
      </div>

      {/* Upload Box */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
        <label className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 dark:border-slate-700 p-8 cursor-pointer hover:border-emerald-500 transition">
          <Upload className="w-8 h-8 text-navy-700 dark:text-emerald-400" />
          <span className="mt-2 text-sm font-medium text-slate-700 dark:text-slate-200">
            {file ? file.name : "Choose a CSV file to validate and preview"}
          </span>
          <span className="mt-1 text-xs text-slate-400">
            Max 5 MB · UTF-8 CSV matching applicant feature contract
          </span>
          <input type="file" accept=".csv" onChange={handleFileChange} className="hidden" />
        </label>

        {previewing && (
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <Loader2 className="w-4 h-4 animate-spin" /> Validating CSV schema and rows...
          </div>
        )}

        {preview && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 p-4 text-xs">
              <div className="flex flex-wrap gap-4">
                <span>Total Rows: <strong>{preview.total_rows}</strong></span>
                <span className="text-emerald-600">Valid: <strong>{preview.valid_rows}</strong></span>
                <span className="text-rose-600">Invalid: <strong>{preview.invalid_rows}</strong></span>
              </div>
              <button
                type="button"
                disabled={preview.missing_columns.length > 0 || preview.valid_rows === 0 || uploading}
                onClick={handleUpload}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-medium disabled:opacity-50"
              >
                {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileSpreadsheet className="w-4 h-4" />}
                {uploading ? "Uploading..." : `Score ${preview.valid_rows} Valid Rows`}
              </button>
            </div>

            {preview.missing_columns.length > 0 && (
              <div className="rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 p-3 text-xs text-rose-700 dark:text-rose-300">
                Missing required columns: <strong>{preview.missing_columns.join(", ")}</strong>
              </div>
            )}

            <div className="overflow-x-auto max-h-64 border border-slate-200 dark:border-slate-800 rounded-lg">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-800 text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Row</th>
                    <th className="px-3 py-2">Validation</th>
                    <th className="px-3 py-2">Income</th>
                    <th className="px-3 py-2">Loan</th>
                    <th className="px-3 py-2">Purpose</th>
                    <th className="px-3 py-2">Diagnostics</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {preview.preview_rows.map((r) => (
                    <tr key={r.row_number}>
                      <td className="px-3 py-2 font-mono">{r.row_number}</td>
                      <td className="px-3 py-2">
                        <span className={r.valid ? "text-emerald-600 font-semibold" : "text-rose-600 font-semibold"}>
                          {r.valid ? "Valid" : "Invalid"}
                        </span>
                      </td>
                      <td className="px-3 py-2">{r.payload.annual_income}</td>
                      <td className="px-3 py-2">{r.payload.loan_amount}</td>
                      <td className="px-3 py-2">{r.payload.loan_purpose}</td>
                      <td className="px-3 py-2 text-rose-600">{r.errors.join("; ") || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Selected Batch Detail */}
      {selectedJobDetail && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
                Batch Job: <span className="font-mono">{selectedJobDetail.job.job_reference}</span>
              </h2>
              <p className="text-xs text-slate-500">
                Status: <strong>{selectedJobDetail.job.status}</strong> · Processed {selectedJobDetail.job.processed_rows}/{selectedJobDetail.job.total_rows} · Failed {selectedJobDetail.job.failed_rows}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {selectedJobDetail.job.processed_rows > 0 && (
                <button
                  type="button"
                  onClick={() => handleDownloadCsv(selectedJobDetail.job.id, selectedJobDetail.job.job_reference, "download")}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-navy-900 text-white text-xs font-medium"
                >
                  <Download className="w-3.5 h-3.5" /> Results CSV
                </button>
              )}
              {selectedJobDetail.job.failed_rows > 0 && (
                <button
                  type="button"
                  onClick={() => handleDownloadCsv(selectedJobDetail.job.id, selectedJobDetail.job.job_reference, "errors")}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-rose-300 text-rose-700 text-xs font-medium"
                >
                  <Download className="w-3.5 h-3.5" /> Failed Rows CSV
                </button>
              )}
            </div>
          </div>

          {selectedJobDetail.results_preview.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-800 text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Assessment Ref</th>
                    <th className="px-3 py-2">External Ref</th>
                    <th className="px-3 py-2">Purpose</th>
                    <th className="px-3 py-2">Predicted PD</th>
                    <th className="px-3 py-2">Risk Tier</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {selectedJobDetail.results_preview.map((item) => (
                    <tr key={item.assessment_id}>
                      <td className="px-3 py-2 font-mono">{item.assessment_reference}</td>
                      <td className="px-3 py-2">{item.external_ref || "—"}</td>
                      <td className="px-3 py-2">{item.loan_purpose}</td>
                      <td className="px-3 py-2 tabular-nums font-semibold">{formatPercent(item.default_probability, 2)}</td>
                      <td className="px-3 py-2"><RiskBadge category={item.risk_category} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Batch History */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">Batch Assessment History</h2>
        </div>
        {jobs.length === 0 ? (
          <div className="p-6">
            <EmptyState title="No batch jobs yet" description="Upload a CSV file above to execute batch credit risk predictions." />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Job Reference</th>
                  <th className="px-4 py-2.5">Filename</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Processed / Total</th>
                  <th className="px-4 py-2.5">Failed</th>
                  <th className="px-4 py-2.5">Uploaded</th>
                  <th className="px-4 py-2.5">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {jobs.map((j) => (
                  <tr key={j.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-mono font-medium">{j.job_reference}</td>
                    <td className="px-4 py-2.5">{j.filename}</td>
                    <td className="px-4 py-2.5 font-medium">{j.status}</td>
                    <td className="px-4 py-2.5 tabular-nums">{j.processed_rows} / {j.total_rows}</td>
                    <td className="px-4 py-2.5 tabular-nums text-rose-600">{j.failed_rows}</td>
                    <td className="px-4 py-2.5 text-slate-500">{formatDateTime(j.created_at)}</td>
                    <td className="px-4 py-2.5 space-x-2">
                      <button
                        type="button"
                        onClick={() => loadJobDetail(j.id)}
                        className="text-navy-800 dark:text-emerald-400 font-medium hover:underline"
                      >
                        Inspect
                      </button>
                      {j.processed_rows > 0 && (
                        <button
                          type="button"
                          onClick={() => handleDownloadCsv(j.id, j.job_reference, "download")}
                          className="text-emerald-600 font-medium hover:underline"
                        >
                          CSV
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
