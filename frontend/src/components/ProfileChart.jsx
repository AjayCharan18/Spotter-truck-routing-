import { RISK_COLORS } from "../lib/format.js";

const RISK_ORDER = ["Low", "Moderate", "High", "Severe", "No Travel"];

export default function ProfileChart({
  route,
  selectedCheckpoint,
  onSelectCheckpoint,
  onHoverCheckpoint,
  collapsed,
  onToggle,
}) {
  if (!route) return null;
  const checkpoints = route.checkpoints || [];
  if (!checkpoints.length) return null;
  const maxMile = Math.max(route.distance_miles || 1, checkpoints.at(-1)?.mile || 1);
  const width = 640;
  const height = 92;
  const pad = { l: 28, r: 10, t: 10, b: 18 };
  const innerW = width - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;
  const maxWind = Math.max(55, ...checkpoints.map((cp) => cp.wind_mph), 1);
  const maxPrecip = Math.max(1, ...checkpoints.map((cp) => cp.rain_in + cp.snow_in), 0.2);

  const xFor = (mile) => pad.l + (mile / maxMile) * innerW;
  const yWind = (value) => pad.t + innerH - (value / maxWind) * innerH;
  const windPath = checkpoints
    .map((cp, index) => `${index === 0 ? "M" : "L"} ${xFor(cp.mile).toFixed(1)} ${yWind(cp.wind_mph).toFixed(1)}`)
    .join(" ");

  const nearestAt = (event) => {
    const svg = event.currentTarget;
    const point = svg.createSVGPoint();
    point.x = event.clientX;
    point.y = event.clientY;
    const cursor = point.matrixTransform(svg.getScreenCTM().inverse());
    const mile = ((cursor.x - pad.l) / innerW) * maxMile;
    return checkpoints.reduce((best, cp) =>
      Math.abs(cp.mile - mile) < Math.abs(best.mile - mile) ? cp : best
    );
  };

  return (
    <div className="pointer-events-auto rounded-2xl border border-white/10 bg-ink-950/92 px-3 py-1.5 shadow-panel backdrop-blur">
      <div className="mb-0.5 flex items-center justify-between gap-3">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-slate-400">
          Mile-by-mile profile · {route.name}
        </p>
        <div className="flex items-center gap-3 text-[10px] text-slate-400">
          <span className="inline-flex items-center gap-1">
            <span className="h-0.5 w-3 bg-amber-300" /> Wind
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-1.5 bg-sky-400" /> Precip
          </span>
          <button
            type="button"
            onClick={onToggle}
            className="rounded-md bg-white/5 px-2 py-0.5 text-[11px] text-slate-300"
          >
            {collapsed ? "Show" : "Hide"}
          </button>
        </div>
      </div>
      {!collapsed && (
        <svg
          viewBox={`0 0 ${width} ${height}`}
          preserveAspectRatio="none"
          className="h-[68px] w-full cursor-pointer"
          onMouseMove={(event) => onHoverCheckpoint?.(nearestAt(event))}
          onClick={(event) => onSelectCheckpoint(nearestAt(event))}
        >
          {checkpoints.slice(0, -1).map((cp, index) => {
            const next = checkpoints[index + 1];
            const risk =
              RISK_ORDER.indexOf(next.overall_risk) > RISK_ORDER.indexOf(cp.overall_risk)
                ? next.overall_risk
                : cp.overall_risk;
            return (
              <rect
                key={`${cp.id}-band`}
                x={xFor(cp.mile)}
                y={pad.t}
                width={Math.max(1, xFor(next.mile) - xFor(cp.mile))}
                height={innerH}
                fill={RISK_COLORS[risk]}
                opacity="0.16"
              />
            );
          })}
          {checkpoints.map((cp) => {
            const precip = cp.rain_in + cp.snow_in;
            const barH = (precip / maxPrecip) * innerH;
            const snowDominant = cp.snow_in >= cp.rain_in && cp.snow_in > 0;
            return (
              <rect
                key={`${cp.id}-precip`}
                x={xFor(cp.mile) - 2}
                y={pad.t + innerH - barH}
                width="4"
                height={barH}
                fill={snowDominant ? "#bae6fd" : "#38bdf8"}
                opacity="0.75"
              />
            );
          })}
          <path d={windPath} fill="none" stroke="#f5b942" strokeWidth="2" />
          {checkpoints.map((cp) => {
            const active = selectedCheckpoint?.id === cp.id;
            return (
              <circle
                key={cp.id}
                cx={xFor(cp.mile)}
                cy={yWind(cp.wind_mph)}
                r={active ? 4.5 : 3}
                fill={RISK_COLORS[cp.overall_risk]}
                stroke={active ? "#fff" : "transparent"}
                className="cursor-pointer"
              >
                <title>
                  Mile {cp.mile.toFixed(0)} · {cp.wind_mph} mph · {cp.overall_risk}
                </title>
              </circle>
            );
          })}
          <text x={pad.l} y={height - 4} fill="#94a3b8" fontSize="10">
            0 mi
          </text>
          <text x={width - pad.r} y={height - 4} fill="#94a3b8" fontSize="10" textAnchor="end">
            {Math.round(maxMile)} mi
          </text>
          <text x={4} y={pad.t + 8} fill="#f5b942" fontSize="10">
            mph
          </text>
        </svg>
      )}
    </div>
  );
}
