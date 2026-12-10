import { AlertTriangle, Inbox, RefreshCw, ShieldAlert } from "lucide-react";
import { riskBadgeClass } from "../utils/formatters";

export function RiskBadge({ category }) {
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${riskBadgeClass(category)}`}>
      {category} Risk
    </span>
  );
}

export function KpiCard({ title, value, subtitle, icon: Icon, accent = "navy" }) {
  const iconTone =
    accent === "emerald"
      ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-400"
      : accent === "rose"
      ? "bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-400"
      : accent === "amber"
      ? "bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-400"
      : "bg-navy-50 text-navy-800 dark:bg-navy-900 dark:text-navy-200";

  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
            {title}
          </p>
          <p className="mt-1.5 text-2xl font-semibold text-slate-900 dark:text-white tabular-nums">
            {value}
          </p>
          {subtitle && (
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>
          )}
        </div>
        {Icon && (
          <div className={`p-2 rounded-lg ${iconTone}`}>
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
    </div>
  );
}

export function CardSkeleton({ count = 4 }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {Array.from({ length: count }).map((_, i) => (
        <div
          key={i}
          className="h-28 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 animate-pulse"
        >
          <div className="h-3 w-24 bg-slate-200 dark:bg-slate-800 rounded" />
          <div className="mt-4 h-7 w-32 bg-slate-200 dark:bg-slate-800 rounded" />
          <div className="mt-2 h-3 w-20 bg-slate-100 dark:bg-slate-800/70 rounded" />
        </div>
      ))}
    </div>
  );
}

export function TableSkeleton({ rows = 6 }) {
  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 space-y-3 animate-pulse">
      <div className="h-4 w-48 bg-slate-200 dark:bg-slate-800 rounded" />
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-10 bg-slate-100 dark:bg-slate-800/60 rounded" />
      ))}
    </div>
  );
}

export function EmptyState({ title = "No records found", description, action }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 bg-white/60 dark:bg-slate-900/50 p-10 text-center">
      <Inbox className="w-10 h-10 mx-auto text-slate-400" />
      <h3 className="mt-3 text-sm font-semibold text-slate-900 dark:text-white">{title}</h3>
      {description && (
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">{description}</p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ message = "Failed to load data.", onRetry }) {
  return (
    <div className="rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50/70 dark:bg-rose-950/30 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div className="flex items-start gap-3">
        <AlertTriangle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
        <div>
          <h3 className="text-sm font-semibold text-rose-900 dark:text-rose-200">Unable to load view</h3>
          <p className="text-xs text-rose-700 dark:text-rose-300 mt-0.5">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-white dark:bg-slate-900 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-200 hover:bg-rose-100/50"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Retry
        </button>
      )}
    </div>
  );
}

export function EducationalBanner() {
  return (
    <div className="rounded-lg border border-navy-200 dark:border-navy-800 bg-navy-50/70 dark:bg-navy-950/60 px-3.5 py-2 flex items-center gap-2.5 text-xs text-navy-900 dark:text-navy-200">
      <ShieldAlert className="w-4 h-4 text-emerald-600 shrink-0" />
      <span>
        <strong>Educational Decision-Support Platform:</strong> Predictions reflect statistical patterns on synthetic/public credit data and must never autonomously approve or reject real loan applicants.
      </span>
    </div>
  );
}
