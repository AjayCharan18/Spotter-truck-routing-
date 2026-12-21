export default function HeatmapBar({
  hour,
  setHour,
  playing,
  setPlaying,
  layer,
  setLayer,
  visible,
  setVisible,
  hours,
}) {
  const stamp = hours?.[Math.round(hour)] || null;
  return (
    <div className="pointer-events-auto rounded-2xl border border-white/10 bg-ink-950/90 p-2 shadow-panel backdrop-blur">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setVisible((value) => !value)}
          className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
            visible ? "bg-amber-400 text-ink-950" : "bg-white/10 text-slate-200"
          }`}
        >
          Heatmap {visible ? "on" : "off"}
        </button>
        {["combined", "wind", "rain", "snow"].map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setLayer(item)}
            className={`rounded-lg px-2.5 py-1 text-xs font-semibold capitalize ${
              layer === item ? "bg-sky-400/20 text-sky-100" : "bg-white/5 text-slate-300"
            }`}
          >
            {item}
          </button>
        ))}
        <button
          type="button"
          onClick={() => setPlaying((value) => !value)}
          className="ml-auto rounded-lg bg-white/10 px-3 py-1 text-xs font-semibold text-white"
        >
          {playing ? "Pause" : "Play"}
        </button>
      </div>
      <div className="mt-2 flex items-center gap-3">
        <span className="w-10 font-mono text-xs text-amber-200">+{Math.round(hour)}h</span>
        <input
          type="range"
          min="0"
          max="48"
          step="0.1"
          value={hour}
          onChange={(event) => {
            setPlaying(false);
            setHour(Number(event.target.value));
          }}
          className="w-full"
        />
        <span className="hidden min-w-[9.5rem] text-right text-[11px] text-slate-400 xl:block">
          {stamp ? new Date(stamp).toLocaleString([], { month: "short", day: "numeric", hour: "numeric" }) : "0–48h forecast"}
        </span>
      </div>
    </div>
  );
}
