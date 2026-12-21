import RiskBadge from "./RiskBadge.jsx";
import { formatDuration, formatEta } from "../lib/format.js";

function MileBar({ summary }) {
  const parts = [
    ["Low", summary.low_miles, "#34d399"],
    ["Moderate", summary.moderate_miles, "#fbbf24"],
    ["High", summary.high_miles, "#fb923c"],
    ["Severe", summary.severe_miles, "#f87171"],
    ["No Travel", summary.no_travel_miles, "#e879f9"],
  ];
  const total = parts.reduce((sum, [, miles]) => sum + miles, 0) || 1;
  return (
    <div>
      <div className="flex h-2 overflow-hidden rounded-full bg-white/10">
        {parts.map(([label, miles, color]) => (
          <div
            key={label}
            title={`${label}: ${miles.toFixed(1)} mi`}
            style={{ width: `${(miles / total) * 100}%`, background: color }}
          />
        ))}
      </div>
      <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] text-slate-300">
        {parts.map(([label, miles]) => (
          <div key={label} className="flex justify-between gap-2">
            <span>{label}</span>
            <span className="font-mono">{miles.toFixed(1)} mi</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function RoutePanel({ plan, selectedId, onSelect }) {
  if (!plan) {
    return (
      <div className="rounded-2xl border border-dashed border-white/10 p-4 text-sm text-slate-400">
        Plan a trip to compare three weather-scored routes.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {plan.recommendation.warnings?.length > 0 && (
        <div className="rounded-xl border border-fuchsia-400/40 bg-fuchsia-500/10 p-3 text-xs text-fuchsia-100">
          {plan.recommendation.warnings.map((warning) => (
            <p key={warning}>{warning}</p>
          ))}
        </div>
      )}
      <div className="rounded-xl border border-emerald-400/30 bg-emerald-400/10 p-3 text-xs leading-relaxed text-emerald-50">
        <p className="font-semibold text-emerald-200">Recommended: {plan.recommendation.route_name}</p>
        <p className="mt-1 text-emerald-50/90">{plan.recommendation.rationale}</p>
        <p className="mt-2 text-[11px] text-emerald-100/70">
          Ranked by fewest No Travel miles, then Severe, High, average risk, then travel time.
        </p>
      </div>
      {plan.routes.map((route) => {
        const selected = route.id === selectedId;
        return (
          <button
            key={route.id}
            type="button"
            onClick={() => onSelect(route.id)}
            className={`w-full rounded-2xl border p-3 text-left transition ${
              selected
                ? "border-white/30 bg-white/10"
                : "border-white/10 bg-ink-900/80 hover:bg-white/5"
            }`}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex min-w-0 flex-wrap items-center gap-2">
                  <span
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{ background: route.color }}
                  />
                  <span className="whitespace-nowrap font-semibold">{route.name}</span>
                  {route.recommended && (
                    <span className="shrink-0 rounded-full bg-emerald-400/20 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-emerald-200">
                      Recommended
                    </span>
                  )}
                </div>
                <p className="mt-1 font-mono text-xs text-slate-400">
                  {route.distance_miles.toFixed(0)} mi · {formatDuration(route.duration_seconds)} · ETA{" "}
                  {formatEta(route.arrival)}
                </p>
              </div>
              <RiskBadge level={route.summary.max_risk} compact />
            </div>
            <div className="mt-3">
              <MileBar summary={route.summary} />
            </div>
            <p className="mt-2 text-[11px] text-slate-400">
              Avg risk {route.summary.average_risk.toFixed(2)} · {route.checkpoints.length} checkpoints
            </p>
            {route.load_rule_count > 0 && (
              <p className="mt-2 inline-flex rounded-full border border-amber-400/40 bg-amber-400/15 px-2 py-0.5 text-[11px] font-semibold text-amber-100">
                ⚡ {route.load_rule_count} load-rule escalation{route.load_rule_count === 1 ? "" : "s"}
              </p>
            )}
          </button>
        );
      })}
    </div>
  );
}
