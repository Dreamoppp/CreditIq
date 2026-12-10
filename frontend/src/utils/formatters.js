export const formatCurrency = (val) => {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "$0";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(Number(val));
};

export const formatPercent = (val, digits = 1) => {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  return `${(Number(val) * 100).toFixed(digits)}%`;
};

export const formatDateTime = (iso) => {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
};

export const humanizeLabel = (str) => {
  if (!str) return "—";
  return String(str)
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
};

export const riskBadgeClass = (category) => {
  switch (category) {
    case "Low":
      return "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800";
    case "Medium":
      return "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800";
    case "High":
      return "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800";
    default:
      return "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700";
  }
};

export const LOAN_PURPOSES = [
  { value: "debt_consolidation", label: "Debt Consolidation" },
  { value: "home_improvement", label: "Home Improvement" },
  { value: "small_business", label: "Small Business" },
  { value: "education", label: "Education" },
  { value: "auto", label: "Auto Financing" },
  { value: "medical", label: "Medical" },
  { value: "personal", label: "Personal" },
];

export const HOME_OWNERSHIP_OPTIONS = [
  { value: "rent", label: "Rent" },
  { value: "mortgage", label: "Mortgage" },
  { value: "own", label: "Own Outright" },
  { value: "other", label: "Other" },
];
