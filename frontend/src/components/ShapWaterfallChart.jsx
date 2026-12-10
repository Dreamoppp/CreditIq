import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export function ShapWaterfallChart({ contributions = [], baseValue = 0, predictedProb = 0, explanationScale }) {
  const chartData = [...contributions]
    .slice(0, 10)
    .reverse()
    .map((c) => ({
      name: c.display_name || c.feature_name,
      valuePp: Number((c.shap_value * 100).toFixed(2)),
      featureValue: c.feature_value,
      rawShap: c.shap_value,
    }));

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600 dark:text-slate-300">
        <div className="flex items-center gap-4">
          <span>
            Baseline PD: <strong className="tabular-nums">{(baseValue * 100).toFixed(2)}%</strong>
          </span>
          <span>
            Final Predicted PD: <strong className="tabular-nums text-navy-900 dark:text-white">{(predictedProb * 100).toFixed(2)}%</strong>
          </span>
        </div>
        {explanationScale && (
          <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[11px]">
            Scale: {explanationScale}
          </span>
        )}
      </div>

      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} layout="vertical" margin={{ top: 6, right: 24, left: 20, bottom: 6 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
            <XAxis
              type="number"
              tickFormatter={(v) => `${v > 0 ? "+" : ""}${v.toFixed(1)} pp`}
              tick={{ fontSize: 11, fill: "#64748b" }}
            />
            <YAxis
              type="category"
              dataKey="name"
              width={150}
              tick={{ fontSize: 11, fill: "#334155" }}
            />
            <ReferenceLine x={0} stroke="#64748b" strokeWidth={1.2} />
            <Tooltip
              formatter={(value, _name, item) => [
                `${value > 0 ? "+" : ""}${value} percentage points (value: ${item.payload.featureValue})`,
                "SHAP Impact",
              ]}
              contentStyle={{ fontSize: "12px", borderRadius: "8px" }}
            />
            <Bar dataKey="valuePp" radius={[3, 3, 3, 3]}>
              {chartData.map((entry, idx) => (
                <Cell key={idx} fill={entry.valuePp >= 0 ? "#e11d48" : "#059669"} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="flex items-center gap-5 text-xs text-slate-500 dark:text-slate-400">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-rose-600 inline-block" /> Increases Default Risk
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-emerald-600 inline-block" /> Reduces Default Risk
        </span>
      </div>
    </div>
  );
}
