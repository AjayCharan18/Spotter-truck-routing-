import PlaceInput from "./PlaceInput.jsx";
import { DEMO_CORRIDORS, LOAD_PRESETS, WEATHER_MODES } from "../lib/format.js";

export default function TripForm({
  form,
  setForm,
  onSubmit,
  loading,
}) {
  const update = (patch) => setForm((current) => ({ ...current, ...patch }));

  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <div className="sticky top-0 z-10 -mx-1 bg-ink-950/95 px-1 pb-2 pt-0.5 backdrop-blur">
        <p className="mb-2 text-xs font-semibold uppercase tracking-[0.16em] text-slate-400">
          Weather source
        </p>
        <div className="grid grid-cols-3 gap-1 rounded-xl border border-white/10 bg-ink-900 p-1">
          {WEATHER_MODES.map((mode) => (
            <button
              key={mode.id}
              type="button"
              onClick={() => update({ weatherMode: mode.id })}
              className={`rounded-lg px-2 py-1.5 text-xs font-semibold ${
                form.weatherMode === mode.id
                  ? "bg-amber-400 text-ink-950"
                  : "text-slate-300 hover:bg-white/5"
              }`}
            >
              {mode.label}
            </button>
          ))}
        </div>
        {form.weatherMode !== "live" && (
          <p className="mt-2 rounded-lg border border-amber-400/30 bg-amber-400/10 px-2.5 py-1.5 text-[11px] text-amber-100">
            Simulated stress-test scenario. Live Weather stays the default and uses the real Open-Meteo forecast.
          </p>
        )}
      </div>

      <div>
        <p className="mb-2 text-xs font-semibold uppercase tracking-[0.16em] text-slate-400">
          Demo corridors
        </p>
        <div className="flex flex-wrap gap-2">
          {DEMO_CORRIDORS.map((corridor) => (
            <button
              key={corridor.id}
              type="button"
              onClick={() =>
                update({ origin: corridor.origin, destination: corridor.destination })
              }
              className="rounded-full border border-amber-400/30 bg-amber-400/10 px-3 py-1 text-xs font-medium text-amber-200 hover:bg-amber-400/20"
            >
              {corridor.label}
            </button>
          ))}
        </div>
      </div>

      <PlaceInput
        label="Origin"
        value={form.origin}
        placeholder="City or street address"
        onChange={(origin) => update({ origin })}
      />
      <PlaceInput
        label="Destination"
        value={form.destination}
        placeholder="City or street address"
        onChange={(destination) => update({ destination })}
      />

      <label className="block">
        <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.16em] text-slate-400">
          Departure
        </span>
        <input
          type="datetime-local"
          value={form.departure}
          onChange={(event) => update({ departure: event.target.value })}
          className="w-full rounded-xl border border-white/10 bg-ink-900 px-3 py-2.5 text-sm text-white outline-none ring-amber-400/40 focus:ring-2"
        />
      </label>

      <div>
        <div className="mb-1.5 flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-400">
            Load weight
          </span>
          <span className="font-mono text-sm text-amber-200">
            {Number(form.loadLbs).toLocaleString()} lb
          </span>
        </div>
        <input
          type="number"
          min="1"
          max="80000"
          value={form.loadLbs}
          onChange={(event) => update({ loadLbs: event.target.value })}
          className="mb-2 w-full rounded-xl border border-white/10 bg-ink-900 px-3 py-2.5 text-sm text-white outline-none ring-amber-400/40 focus:ring-2"
        />
        <div className="grid grid-cols-3 gap-2">
          {LOAD_PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => update({ loadLbs: preset.lbs })}
              className={`rounded-lg border px-2 py-1.5 text-xs font-semibold ${
                Number(form.loadLbs) === preset.lbs
                  ? "border-amber-300 bg-amber-400/20 text-amber-100"
                  : "border-white/10 bg-white/5 text-slate-300 hover:bg-white/10"
              }`}
            >
              {preset.label}
              <span className="mt-0.5 block font-mono text-[10px] font-normal text-slate-400">
                {preset.lbs.toLocaleString()} lb
              </span>
            </button>
          ))}
        </div>
      </div>

      <div>
        <p className="mb-1.5 text-xs font-semibold uppercase tracking-[0.16em] text-slate-400">
          Checkpoint interval
        </p>
        <div className="grid grid-cols-3 gap-2">
          {[10, 25, 50].map((miles) => (
            <button
              key={miles}
              type="button"
              onClick={() => update({ intervalMiles: miles })}
              className={`rounded-lg border px-2 py-2 text-sm font-semibold ${
                form.intervalMiles === miles
                  ? "border-sky-300 bg-sky-400/20 text-sky-100"
                  : "border-white/10 bg-white/5 text-slate-300 hover:bg-white/10"
              }`}
            >
              {miles} mi
            </button>
          ))}
        </div>
      </div>

      <button
        type="submit"
        disabled={loading}
        className="w-full rounded-xl bg-amber-400 px-4 py-3 text-sm font-bold text-ink-950 shadow-lg shadow-amber-400/20 transition hover:bg-amber-300 disabled:cursor-wait disabled:opacity-70"
      >
        {loading ? "Sampling routes and weather…" : "Plan safest route"}
      </button>
    </form>
  );
}
