import { useEffect, useMemo, useRef } from "react";
import {
  CircleMarker,
  MapContainer,
  Marker,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from "react-leaflet";
import L from "leaflet";
import RiskBadge from "./RiskBadge.jsx";
import { RISK_COLORS, formatEta, lerp } from "../lib/format.js";

function FitBounds({ routes }) {
  const map = useMap();
  useEffect(() => {
    if (!routes?.length) return;
    const bounds = L.latLngBounds([]);
    routes.forEach((route) => {
      route.geometry.forEach(([lat, lon]) => bounds.extend([lat, lon]));
    });
    if (bounds.isValid()) {
      map.invalidateSize();
      map.fitBounds(bounds.pad(0.18), {
        animate: true,
        paddingTopLeft: [24, 36],
        paddingBottomRight: [24, 168],
      });
    }
  }, [map, routes]);
  return null;
}

function SyncCheckpointPopup({ checkpointId, markerRefs }) {
  useEffect(() => {
    Object.entries(markerRefs.current).forEach(([id, marker]) => {
      if (!marker) return;
      if (checkpointId && id === checkpointId) marker.openPopup();
      else marker.closePopup();
    });
  }, [checkpointId, markerRefs]);
  return null;
}

function FocusCheckpoint({ checkpoint }) {
  const map = useMap();
  useEffect(() => {
    if (!checkpoint) return;
    map.panInside([checkpoint.lat, checkpoint.lon], {
      animate: true,
      paddingTopLeft: [36, 48],
      paddingBottomRight: [36, 180],
    });
  }, [map, checkpoint]);
  return null;
}

function sampleSeries(series, index) {
  if (!Array.isArray(series) || !series.length) return 0;
  const value = Number(series[Math.min(index, series.length - 1)]);
  return Number.isFinite(value) ? value : 0;
}

function heatColor(layer, point, hour) {
  const clamped = Math.min(48, Math.max(0, Number.isFinite(hour) ? hour : 0));
  const i0 = Math.floor(clamped);
  const i1 = Math.min(48, i0 + 1);
  const t = clamped - i0;
  if (layer === "wind") {
    const value = lerp(sampleSeries(point.wind_mph, i0), sampleSeries(point.wind_mph, i1), t);
    const intensity = Math.min(1, value / 60);
    return { intensity, color: windPalette(value) };
  }
  if (layer === "rain") {
    const value = lerp(sampleSeries(point.rain_in, i0), sampleSeries(point.rain_in, i1), t);
    return { intensity: Math.min(1, value / 1.1), color: rainPalette(value) };
  }
  if (layer === "snow") {
    const value = lerp(sampleSeries(point.snow_in, i0), sampleSeries(point.snow_in, i1), t);
    return { intensity: Math.min(1, value / 3.2), color: snowPalette(value) };
  }
  const score = lerp(sampleSeries(point.risk_score, i0), sampleSeries(point.risk_score, i1), t);
  const level =
    score < 1.5 ? "Low" : score < 2.5 ? "Moderate" : score < 3.5 ? "High" : score < 4.5 ? "Severe" : "No Travel";
  return { intensity: Math.min(1, (score - 0.6) / 4.4), color: RISK_COLORS[level] };
}

function windPalette(mph) {
  if (mph < 25) return "#34d399";
  if (mph < 35) return "#fbbf24";
  if (mph < 45) return "#fb923c";
  if (mph < 55) return "#f87171";
  return "#e879f9";
}
function rainPalette(value) {
  if (value < 0.1) return "#38bdf8";
  if (value < 0.25) return "#fbbf24";
  if (value < 0.5) return "#fb923c";
  if (value <= 1) return "#f87171";
  return "#e879f9";
}
function snowPalette(value) {
  if (value < 0.5) return "#bae6fd";
  if (value < 1) return "#fbbf24";
  if (value < 2) return "#fb923c";
  if (value <= 3) return "#f87171";
  return "#e879f9";
}

function HeatCanvas({ points, hour, layer, visible }) {
  const map = useMap();
  const canvasRef = useRef(null);
  const frame = useRef(0);

  useEffect(() => {
    if (!map.getPane("heatmap")) {
      map.createPane("heatmap");
      map.getPane("heatmap").style.zIndex = 350;
      map.getPane("heatmap").style.pointerEvents = "none";
    }
    const canvas = L.DomUtil.create("canvas", "corridor-heat");
    canvas.style.position = "absolute";
    canvas.style.pointerEvents = "none";
    map.getPane("heatmap").appendChild(canvas);
    canvasRef.current = canvas;

    const resize = () => {
      const size = map.getSize();
      canvas.width = size.x;
      canvas.height = size.y;
      canvas.style.width = `${size.x}px`;
      canvas.style.height = `${size.y}px`;
    };

    const draw = () => {
      const ctx = canvas.getContext("2d");
      const size = map.getSize();
      const topLeft = map.containerPointToLayerPoint([0, 0]);
      L.DomUtil.setPosition(canvas, topLeft);
      ctx.clearRect(0, 0, size.x, size.y);
      if (!visible || !points?.length) return;
      ctx.globalCompositeOperation = "lighter";
      for (const point of points) {
        if (!Number.isFinite(point.lat) || !Number.isFinite(point.lon)) continue;
        const { intensity, color } = heatColor(layer, point, hour);
        if (!Number.isFinite(intensity) || intensity < 0.04) continue;
        const pixel = map.latLngToContainerPoint([point.lat, point.lon]);
        const radius = 18 + intensity * 28;
        if (![pixel.x, pixel.y, radius].every(Number.isFinite) || radius <= 0) continue;
        const gradient = ctx.createRadialGradient(pixel.x, pixel.y, 1, pixel.x, pixel.y, radius);
        gradient.addColorStop(0, hexAlpha(color, 0.20 + intensity * 0.42));
        gradient.addColorStop(0.55, hexAlpha(color, 0.10 + intensity * 0.16));
        gradient.addColorStop(1, hexAlpha(color, 0));
        ctx.fillStyle = gradient;
        ctx.beginPath();
        ctx.arc(pixel.x, pixel.y, radius, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalCompositeOperation = "source-over";
    };

    const schedule = () => {
      cancelAnimationFrame(frame.current);
      frame.current = requestAnimationFrame(draw);
    };

    resize();
    schedule();
    map.on("move zoom resize viewreset", schedule);
    map.on("moveend zoomend", schedule);
    window.addEventListener("resize", resize);
    return () => {
      cancelAnimationFrame(frame.current);
      map.off("move zoom resize viewreset", schedule);
      map.off("moveend zoomend", schedule);
      window.removeEventListener("resize", resize);
      canvas.remove();
    };
  }, [map, points, hour, layer, visible]);

  return null;
}

function pinIcon(label, color) {
  return L.divIcon({
    className: "route-pin",
    html: `<div class="route-pin-wrap"><div class="route-pin-dot" style="background:${color};box-shadow:0 0 0 4px ${color}55">${label}</div><div class="route-pin-stem" style="background:${color}"></div></div>`,
    iconSize: [28, 40],
    iconAnchor: [14, 40],
  });
}

function hexAlpha(hex, alpha) {
  const value = hex.replace("#", "");
  const r = parseInt(value.slice(0, 2), 16);
  const g = parseInt(value.slice(2, 4), 16);
  const b = parseInt(value.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}

export default function MapView({
  plan,
  selectedId,
  onSelectRoute,
  selectedCheckpoint,
  onSelectCheckpoint,
  onHoverCheckpoint,
  focusCheckpointId,
  hour,
  layer,
  heatmapVisible,
}) {
  const focusCheckpoint =
    plan?.routes
      .flatMap((route) => route.checkpoints)
      .find((checkpoint) => checkpoint.id === focusCheckpointId) || null;
  const markerRefs = useRef({});
  const selected = plan?.routes.find((route) => route.id === selectedId) || plan?.routes[0];
  const center = useMemo(() => {
    if (plan?.origin) return [plan.origin.lat, plan.origin.lon];
    return [39.5, -98.35];
  }, [plan]);

  return (
    <MapContainer
      center={center}
      zoom={5}
      className="h-full w-full"
      zoomControl
      preferCanvas
    >
      <TileLayer
        attribution="Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ"
        url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}"
      />
      <TileLayer
        attribution="Roads &copy; Esri"
        url="https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}"
        opacity={0.55}
      />
      <TileLayer
        attribution="Labels &copy; Esri"
        url="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}"
      />
      {plan && <FitBounds routes={plan.routes} />}
      {focusCheckpoint && <FocusCheckpoint checkpoint={focusCheckpoint} />}
      <SyncCheckpointPopup checkpointId={focusCheckpointId} markerRefs={markerRefs} />
      {plan?.origin && (
        <Marker position={[plan.origin.lat, plan.origin.lon]} icon={pinIcon("A", "#34d399")} />
      )}
      {plan?.destination && (
        <Marker position={[plan.destination.lat, plan.destination.lon]} icon={pinIcon("B", "#f5b942")} />
      )}
      {plan && (
        <HeatCanvas
          points={plan.heatmap.points}
          hour={hour}
          layer={layer}
          visible={heatmapVisible}
        />
      )}
      {plan?.routes.map((route) => {
        const active = route.id === selected?.id;
        return (
          <Polyline
            key={`${route.id}-glow`}
            positions={route.geometry}
            pathOptions={{
              color: route.color,
              weight: active ? 14 : 8,
              opacity: active ? 0.28 : 0.12,
            }}
          />
        );
      })}
      {plan?.routes.map((route) => {
        const active = route.id === selected?.id;
        return (
          <Polyline
            key={route.id}
            positions={route.geometry}
            pathOptions={{
              color: route.color,
              weight: active ? 6 : 4,
              opacity: active ? 0.95 : 0.72,
            }}
            eventHandlers={{ click: () => onSelectRoute(route.id) }}
          />
        );
      })}
      {selected?.checkpoints.map((checkpoint) => (
        <CircleMarker
          key={checkpoint.id}
          ref={(instance) => {
            if (instance) markerRefs.current[checkpoint.id] = instance;
            else delete markerRefs.current[checkpoint.id];
          }}
          center={[checkpoint.lat, checkpoint.lon]}
          radius={selectedCheckpoint?.id === checkpoint.id ? 8 : 5.5}
          pathOptions={{
            color: "#0b1220",
            weight: 1,
            fillColor: RISK_COLORS[checkpoint.overall_risk],
            fillOpacity: 0.95,
          }}
          eventHandlers={{
            click: () => onSelectCheckpoint(checkpoint),
            mouseover: () => onHoverCheckpoint?.(checkpoint),
          }}
        >
          <Popup className="dispatch-popup">
            <div className="min-w-[200px] text-slate-100">
              <div className="mb-1 flex items-center justify-between gap-2">
                <strong>Mile {checkpoint.mile.toFixed(0)}</strong>
                <RiskBadge level={checkpoint.overall_risk} compact />
              </div>
              <p className="text-xs text-slate-300">ETA {formatEta(checkpoint.eta)}</p>
              <p className="mt-1 text-xs text-slate-200">
                Wind {checkpoint.wind_mph} mph · Rain {checkpoint.rain_in} in/hr · Snow{" "}
                {checkpoint.snow_in} in/hr
              </p>
              {checkpoint.load_rule_applied && (
                <p className="mt-2 inline-flex rounded-full border border-amber-300/50 bg-amber-400/15 px-2 py-0.5 text-[11px] font-semibold text-amber-100">
                  {checkpoint.load_rule_applied}
                </p>
              )}
            </div>
          </Popup>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}
