import { RISK_COLORS } from "../lib/format.js";

const LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"];

export default function RiskLegend() {
  return (
    <div className="pointer-events-none absolute right-3 top-3 z-[500] rounded-xl border border-white/10 bg-ink-950/85 px-3 py-2 shadow-panel backdrop-blur">
      <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-400">
        Risk legend
      </p>
      <ul className="space-y-1">
        {LEVELS.map((level) => (
          <li key={level} className="flex items-center gap-2 text-[11px] text-slate-200">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ background: RISK_COLORS[level] }}
            />
            {level}
          </li>
        ))}
      </ul>
    </div>
  );
}
