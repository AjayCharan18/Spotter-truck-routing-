import { RISK_COLORS } from "../lib/format.js";

export default function RiskBadge({ level, compact = false }) {
  const color = RISK_COLORS[level] || "#94a3b8";
  return (
    <span
      className={`inline-flex items-center rounded-full font-semibold tracking-wide ${
        compact ? "px-2 py-0.5 text-[10px]" : "px-2.5 py-1 text-xs"
      }`}
      style={{ background: `${color}22`, color, border: `1px solid ${color}66` }}
    >
      {level}
    </span>
  );
}
