import { useState } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, Download, Loader2, ShieldAlert } from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import {
  HOME_OWNERSHIP_OPTIONS,
  LOAN_PURPOSES,
  formatCurrency,
  formatDateTime,
  formatPercent,
  humanizeLabel,
} from "../utils/formatters";
import { RiskBadge } from "../components/UIStates";
import { ShapWaterfallChart } from "../components/ShapWaterfallChart";

const INITIAL_FORM = {
  external_ref: "",
  annual_income: "72000",
  employment_duration_years: "4.5",
  home_ownership: "mortgage",
  loan_amount: "18000",
  loan_tenure_months: "36",
  interest_rate: "11.5",
  loan_purpose: "debt_consolidation",
  existing_debt: "14500",
  debt_to_income_ratio: "",
  credit_utilization: "0.38",
  credit_history_years: "8.0",
  missed_payments_count: "0",
  previous_defaults_count: "0",
};

const STEPS = [
  "Income & Employment",
  "Loan Terms",
  "Credit Profile",
  "Review & Evaluate",
];

export function RiskAssessmentPage() {
  const { addToast } = useToast();
  const [step, setStep] = useState(0);
  const [form, setForm] = useState(INITIAL_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);

  const updateField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = {
        external_ref: form.external_ref.trim() || null,
        annual_income: Number(form.annual_income),
        employment_duration_years: form.employment_duration_years === "" ? null : Number(form.employment_duration_years),
        home_ownership: form.home_ownership,
        loan_amount: Number(form.loan_amount),
        loan_tenure_months: Number(form.loan_tenure_months),
        interest_rate: Number(form.interest_rate),
        loan_purpose: form.loan_purpose,
        existing_debt: Number(form.existing_debt),
        debt_to_income_ratio: form.debt_to_income_ratio === "" ? null : Number(form.debt_to_income_ratio),
        credit_utilization: form.credit_utilization === "" ? null : Number(form.credit_utilization),
        credit_history_years: Number(form.credit_history_years),
        missed_payments_count: Number(form.missed_payments_count),
        previous_defaults_count: Number(form.previous_defaults_count),
      };
      const res = await api.post("/predictions", payload);
      setResult(res.data);
      addToast(`Assessment ${res.data.assessment_reference} completed.`, "success");
    } catch (err) {
      addToast(getErrorMessage(err, "Assessment validation or inference failed."), "error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!result) return;
    try {
      const res = await api.get(`/reports/${result.assessment_id}`, { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: "application/pdf" }));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", `${result.assessment_reference}_report.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      addToast(getErrorMessage(err, "Failed to download PDF report."), "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Applicant Risk Assessment</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Multi-step credit risk scoring aligned strictly with the trained model feature schema
          </p>
        </div>
        {result && (
          <button
            type="button"
            onClick={() => {
              setResult(null);
              setStep(0);
            }}
            className="text-xs font-medium px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            Start New Assessment
          </button>
        )}
      </div>

      {!result ? (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
          {/* Stepper */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-6">
            {STEPS.map((label, idx) => (
              <button
                key={label}
                type="button"
                onClick={() => setStep(idx)}
                className={`text-left px-3 py-2 rounded-lg border text-xs transition ${
                  step === idx
                    ? "border-navy-900 bg-navy-900 text-white dark:border-emerald-500 dark:bg-emerald-950/60"
                    : idx < step
                    ? "border-emerald-200 bg-emerald-50/70 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-300"
                    : "border-slate-200 dark:border-slate-800 text-slate-500"
                }`}
              >
                <span className="block text-[10px] uppercase opacity-75">Step {idx + 1}</span>
                <span className="font-semibold">{label}</span>
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            {step === 0 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium mb-1">Applicant Reference ID (Optional)</label>
                  <input
                    type="text"
                    value={form.external_ref}
                    onChange={(e) => updateField("external_ref", e.target.value)}
                    placeholder="APP-2026-001"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Annual Income ($ USD) *</label>
                  <input
                    type="number"
                    required
                    min="1000"
                    max="10000000"
                    step="100"
                    value={form.annual_income}
                    onChange={(e) => updateField("annual_income", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Employment Duration (Years)</label>
                  <input
                    type="number"
                    min="0"
                    max="60"
                    step="0.1"
                    value={form.employment_duration_years}
                    onChange={(e) => updateField("employment_duration_years", e.target.value)}
                    placeholder="Leave blank to use pipeline median imputation"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Home Ownership *</label>
                  <select
                    value={form.home_ownership}
                    onChange={(e) => updateField("home_ownership", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  >
                    {HOME_OWNERSHIP_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>{o.label}</option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            {step === 1 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium mb-1">Requested Loan Amount ($ USD) *</label>
                  <input
                    type="number"
                    required
                    min="500"
                    max="2000000"
                    step="100"
                    value={form.loan_amount}
                    onChange={(e) => updateField("loan_amount", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Loan Tenure (Months) *</label>
                  <input
                    type="number"
                    required
                    min="6"
                    max="360"
                    value={form.loan_tenure_months}
                    onChange={(e) => updateField("loan_tenure_months", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Interest Rate (APR %) *</label>
                  <input
                    type="number"
                    required
                    min="1"
                    max="45"
                    step="0.05"
                    value={form.interest_rate}
                    onChange={(e) => updateField("interest_rate", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Loan Purpose *</label>
                  <select
                    value={form.loan_purpose}
                    onChange={(e) => updateField("loan_purpose", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  >
                    {LOAN_PURPOSES.map((p) => (
                      <option key={p.value} value={p.value}>{p.label}</option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            {step === 2 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-medium mb-1">Existing Debt ($ USD) *</label>
                  <input
                    type="number"
                    required
                    min="0"
                    step="100"
                    value={form.existing_debt}
                    onChange={(e) => updateField("existing_debt", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Debt-to-Income Ratio (0–5, optional)</label>
                  <input
                    type="number"
                    min="0"
                    max="5"
                    step="0.01"
                    value={form.debt_to_income_ratio}
                    onChange={(e) => updateField("debt_to_income_ratio", e.target.value)}
                    placeholder="Auto-computed if blank"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Credit Utilization (0.00–1.00)</label>
                  <input
                    type="number"
                    min="0"
                    max="1"
                    step="0.01"
                    value={form.credit_utilization}
                    onChange={(e) => updateField("credit_utilization", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Credit History Duration (Years) *</label>
                  <input
                    type="number"
                    required
                    min="0"
                    max="70"
                    step="0.5"
                    value={form.credit_history_years}
                    onChange={(e) => updateField("credit_history_years", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Previous Missed Payments *</label>
                  <input
                    type="number"
                    required
                    min="0"
                    max="50"
                    value={form.missed_payments_count}
                    onChange={(e) => updateField("missed_payments_count", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Previous Defaults *</label>
                  <input
                    type="number"
                    required
                    min="0"
                    max="20"
                    value={form.previous_defaults_count}
                    onChange={(e) => updateField("previous_defaults_count", e.target.value)}
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  />
                </div>
              </div>
            )}

            {step === 3 && (
              <div className="space-y-4">
                <div className="rounded-lg bg-slate-50 dark:bg-slate-800/50 p-4 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div>
                    <span className="text-slate-500 block">Annual Income</span>
                    <strong>{formatCurrency(form.annual_income)}</strong>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Requested Loan</span>
                    <strong>{formatCurrency(form.loan_amount)} ({form.loan_tenure_months} mo)</strong>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Interest Rate / Purpose</span>
                    <strong>{form.interest_rate}% · {humanizeLabel(form.loan_purpose)}</strong>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Credit Signals</span>
                    <strong>Util {form.credit_utilization || "Impute"} · Missed {form.missed_payments_count} · Defaults {form.previous_defaults_count}</strong>
                  </div>
                </div>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Submitting will evaluate this profile using the active checksum-verified ML model, compute SHAP feature contributions, and persist an auditable assessment record.
                </p>
              </div>
            )}

            <div className="flex items-center justify-between pt-4 border-t border-slate-200 dark:border-slate-800">
              <button
                type="button"
                disabled={step === 0}
                onClick={() => setStep((s) => Math.max(0, s - 1))}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium disabled:opacity-40"
              >
                <ArrowLeft className="w-3.5 h-3.5" /> Previous
              </button>

              {step < STEPS.length - 1 ? (
                <button
                  type="button"
                  onClick={() => setStep((s) => Math.min(STEPS.length - 1, s + 1))}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-medium"
                >
                  Next <ArrowRight className="w-3.5 h-3.5" />
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold disabled:opacity-60"
                >
                  {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}
                  {submitting ? "Scoring & Computing SHAP..." : "Run Credit Risk Assessment"}
                </button>
              )}
            </div>
          </form>
        </div>
      ) : (
        <div className="space-y-5">
          {/* Result Header Card */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-5 border-b border-slate-200 dark:border-slate-800">
              <div>
                <div className="flex items-center gap-2.5">
                  <span className="font-mono text-sm font-bold text-navy-900 dark:text-emerald-400">
                    {result.assessment_reference}
                  </span>
                  <RiskBadge category={result.risk_category} />
                  <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[11px] font-medium">
                    Review: {humanizeLabel(result.human_review_status)}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-1">
                  Evaluated {formatDateTime(result.predicted_at)} · Model: <strong>{result.model_name} v{result.model_version}</strong> ({result.model_algorithm}) · Latency {result.latency_ms} ms
                </p>
              </div>
              <button
                type="button"
                onClick={handleDownloadPdf}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-medium"
              >
                <Download className="w-3.5 h-3.5" /> Download PDF Report
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 pt-5">
              <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-4">
                <p className="text-xs text-slate-500 uppercase font-medium">Estimated Default Probability</p>
                <p className="mt-1 text-3xl font-bold text-slate-900 dark:text-white tabular-nums">
                  {formatPercent(result.default_probability, 2)}
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  Configured cutoffs: Low &lt; {formatPercent(result.threshold_low, 0)}, High ≥ {formatPercent(result.threshold_high, 0)}
                </p>
              </div>

              <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-4 space-y-1.5 text-xs">
                <p className="text-slate-500 uppercase font-medium mb-1">Computed Financial Ratios</p>
                <div className="flex justify-between">
                  <span>Loan-to-Income:</span>
                  <strong className="tabular-nums">{result.computed_ratios?.loan_to_income_ratio}x</strong>
                </div>
                <div className="flex justify-between">
                  <span>Est. Monthly Installment:</span>
                  <strong className="tabular-nums">{formatCurrency(result.computed_ratios?.monthly_installment_estimate)}</strong>
                </div>
                <div className="flex justify-between">
                  <span>Payment-to-Monthly-Income:</span>
                  <strong className="tabular-nums">{formatPercent(result.computed_ratios?.payment_to_monthly_income, 1)}</strong>
                </div>
                <div className="flex justify-between">
                  <span>Computed Total DTI:</span>
                  <strong className="tabular-nums">{formatPercent(result.computed_ratios?.computed_total_dti, 1)}</strong>
                </div>
              </div>

              <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-4 text-xs space-y-1.5">
                <p className="text-slate-500 uppercase font-medium mb-1">Explanation Summary</p>
                <p className="text-slate-700 dark:text-slate-300 leading-relaxed">
                  {result.explanation_summary}
                </p>
              </div>
            </div>
          </div>

          {/* SHAP Visualization */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6">
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
              Top Contributing Risk Factors (SHAP Waterfall)
            </h2>
            <ShapWaterfallChart
              contributions={result.top_risk_factors}
              baseValue={result.top_risk_factors?.[0]?.base_value ?? 0}
              predictedProb={result.default_probability}
              explanationScale={result.explanation_scale}
            />
          </div>

          {/* Limitations */}
          <div className="rounded-xl border border-amber-200 dark:border-amber-900 bg-amber-50/70 dark:bg-amber-950/30 p-4 text-xs text-amber-900 dark:text-amber-200 flex items-start gap-2.5">
            <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <p className="font-semibold">Model Limitations & Decision-Support Notice</p>
              <p>{result.model_limitations}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
