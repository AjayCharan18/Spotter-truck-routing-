import { useEffect, useMemo, useRef, useState } from "react";
import { planTrip } from "./api.js";
import HeatmapBar from "./components/HeatmapBar.jsx";
import MapView from "./components/MapView.jsx";
import ProfileChart from "./components/ProfileChart.jsx";
import RiskBadge from "./components/RiskBadge.jsx";
import RiskLegend from "./components/RiskLegend.jsx";
import RoutePanel from "./components/RoutePanel.jsx";
import TripForm from "./components/TripForm.jsx";
import {
  DEMO_CORRIDORS,
  defaultDepartureLocal,
  formatEta,
  localInputToIso,
} from "./lib/format.js";

const INITIAL_FORM = {
  origin: DEMO_CORRIDORS[0].origin,
  destination: DEMO_CORRIDORS[0].destination,
  departure: defaultDepartureLocal(),
  loadLbs: 35000,
  intervalMiles: 25,
  weatherMode: "live",
};

export default function App() {
  const [form, setForm] = useState(INITIAL_FORM);
  const [plan, setPlan] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selectedId, setSelectedId] = useState(null);
  const [checkpoint, setCheckpoint] = useState(null);
  const [hour, setHour] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [layer, setLayer] = useState("combined");
  const [heatmapVisible, setHeatmapVisible] = useState(true);
  const [chartCollapsed, setChartCollapsed] = useState(false);
  const [focusCheckpointId, setFocusCheckpointId] = useState(null);
  const planRef = useRef(null);

  const selectedRoute = useMemo(
    () => plan?.routes.find((route) => route.id === selectedId) || plan?.routes[0],
    [plan, selectedId]
  );

  useEffect(() => {
    if (!playing) return undefined;
    let frame;
    let last = performance.now();
    const tick = (now) => {
      const delta = (now - last) / 1000;
      last = now;
      setHour((current) => {
        const next = current + delta * 4;
        if (next >= 48) {
          setPlaying(false);
          return 48;
        }
        return next;
      });
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing]);

  async function handlePlan() {
    setLoading(true);
    setError("");
    setPlaying(false);
    setHour(0);
    try {
      if (!form.origin?.lat || !form.destination?.lat) {
        throw new Error("Pick an origin and destination from the suggestions, or use a demo corridor.");
      }
      const payload = await planTrip({
        origin: form.origin,
        destination: form.destination,
        departure: localInputToIso(form.departure),
        load_lbs: Number(form.loadLbs),
        interval_miles: Number(form.intervalMiles),
        weather_mode: form.weatherMode,
      });
      setPlan(payload);
      planRef.current = payload;
      setSelectedId(payload.recommendation.route_id);
      setCheckpoint(payload.routes.find((route) => route.id === payload.recommendation.route_id)?.checkpoints[0] || null);
      setFocusCheckpointId(null);
    } catch (err) {
      setError(err.message || "Could not plan this trip.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!planRef.current) return undefined;
    const timer = setTimeout(() => {
      handlePlan();
    }, 280);
    return () => clearTimeout(timer);
    // Replan after the first successful plan when load or weather mode changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [form.loadLbs, form.weatherMode]);

  return (
    <div className="flex min-h-full flex-col bg-ink-950 text-slate-100 lg:h-dvh lg:max-h-dvh lg:overflow-hidden">
      <header className="flex shrink-0 items-center justify-between border-b border-white/10 px-4 py-2.5 md:px-6">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-amber-300">
            Spotter dispatch
          </p>
          <h1 className="text-lg font-semibold md:text-xl">Weather-aware truck routing</h1>
        </div>
        <p className="hidden max-w-md text-right text-xs text-slate-400 md:block">
          Three live routes, checkpoint ETAs, load-adjusted wind rules, and a 48-hour corridor heatmap.
        </p>
      </header>

      <div className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[320px_minmax(0,1fr)_312px] lg:grid-rows-1 lg:overflow-hidden">
        <aside className="scrollbar-thin min-h-0 overflow-y-auto border-b border-white/10 bg-ink-950 p-3 lg:border-b-0 lg:border-r">
          <TripForm form={form} setForm={setForm} onSubmit={handlePlan} loading={loading} />
          {error && (
            <p className="mt-3 rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-100">
              {error}
            </p>
          )}
          {checkpoint && (
            <div className="mt-3 rounded-2xl border border-white/10 bg-ink-900 p-3">
              <div className="flex items-center justify-between">
                <p className="text-sm font-semibold">Checkpoint mile {checkpoint.mile.toFixed(0)}</p>
                <RiskBadge level={checkpoint.overall_risk} />
              </div>
              <p className="mt-1 text-xs text-slate-400">ETA {formatEta(checkpoint.eta)}</p>
              <dl className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
                <div className="rounded-lg bg-white/5 p-2">
                  <dt className="text-slate-400">Wind</dt>
                  <dd className="font-mono text-sm">{checkpoint.wind_mph} mph</dd>
                  <dd className="mt-1"><RiskBadge level={checkpoint.wind_risk} compact /></dd>
                </div>
                <div className="rounded-lg bg-white/5 p-2">
                  <dt className="text-slate-400">Rain</dt>
                  <dd className="font-mono text-sm">{checkpoint.rain_in} in/h</dd>
                  <dd className="mt-1"><RiskBadge level={checkpoint.rain_risk} compact /></dd>
                </div>
                <div className="rounded-lg bg-white/5 p-2">
                  <dt className="text-slate-400">Snow</dt>
                  <dd className="font-mono text-sm">{checkpoint.snow_in} in/h</dd>
                  <dd className="mt-1"><RiskBadge level={checkpoint.snow_risk} compact /></dd>
                </div>
              </dl>
              {checkpoint.load_rule_applied && (
                <p className="mt-3 inline-flex rounded-full border border-amber-300/50 bg-amber-400/15 px-2.5 py-1 text-xs font-semibold text-amber-100">
                  {checkpoint.load_rule_applied}
                </p>
              )}
            </div>
          )}
        </aside>

        <main className="relative h-[70vh] min-h-[420px] overflow-hidden lg:h-auto lg:min-h-0">
          <MapView
            plan={plan}
            selectedId={selectedRoute?.id}
            onSelectRoute={(id) => {
              setSelectedId(id);
              const route = plan?.routes.find((item) => item.id === id);
              setCheckpoint(route?.checkpoints[0] || null);
              setFocusCheckpointId(null);
            }}
            selectedCheckpoint={checkpoint}
            onSelectCheckpoint={(next) => {
              setCheckpoint(next);
              setFocusCheckpointId(next?.id || null);
            }}
            onHoverCheckpoint={setCheckpoint}
            focusCheckpointId={focusCheckpointId}
            hour={hour}
            layer={layer}
            heatmapVisible={heatmapVisible}
          />
          <RiskLegend />
          {plan?.weather_source?.simulated && (
            <div className="pointer-events-none absolute left-14 top-3 z-[500] rounded-full border border-amber-400/40 bg-ink-950/85 px-3 py-1 text-[11px] font-semibold text-amber-100">
              Simulated scenario · {plan.weather_source.label}
            </div>
          )}
          <div className="pointer-events-none absolute inset-x-3 bottom-2 z-[500] space-y-1.5">
            <ProfileChart
              route={selectedRoute}
              selectedCheckpoint={checkpoint}
              onSelectCheckpoint={(next) => {
                setCheckpoint(next);
                setFocusCheckpointId(next?.id || null);
              }}
              onHoverCheckpoint={setCheckpoint}
              collapsed={chartCollapsed}
              onToggle={() => setChartCollapsed((value) => !value)}
            />
            <HeatmapBar
              hour={hour}
              setHour={setHour}
              playing={playing}
              setPlaying={setPlaying}
              layer={layer}
              setLayer={setLayer}
              visible={heatmapVisible}
              setVisible={setHeatmapVisible}
              hours={plan?.heatmap?.hours}
            />
          </div>
          {loading && (
            <div className="absolute inset-0 z-[600] flex items-center justify-center bg-ink-950/45 backdrop-blur-[2px]">
              <div className="rounded-2xl border border-white/10 bg-ink-900 px-5 py-4 text-sm">
                Building 3 routes and sampling corridor weather…
              </div>
            </div>
          )}
        </main>

        <aside className="scrollbar-thin min-h-0 overflow-y-auto border-t border-white/10 p-3 lg:border-l lg:border-t-0">
          <RoutePanel
            plan={plan}
            selectedId={selectedRoute?.id}
            onSelect={(id) => {
              setSelectedId(id);
              const route = plan?.routes.find((item) => item.id === id);
              setCheckpoint(route?.checkpoints[0] || null);
              setFocusCheckpointId(null);
            }}
          />
        </aside>
      </div>
    </div>
  );
}
