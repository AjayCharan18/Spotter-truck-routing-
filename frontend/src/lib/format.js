export const RISK_COLORS = {
  Low: "#34d399",
  Moderate: "#fbbf24",
  High: "#fb923c",
  Severe: "#f87171",
  "No Travel": "#e879f9",
};

export const DEMO_CORRIDORS = [
  {
    id: "chi-den",
    label: "Chicago → Denver",
    origin: { label: "Chicago, Illinois, United States", lat: 41.8781, lon: -87.6298 },
    destination: { label: "Denver, Colorado, United States", lat: 39.7392, lon: -104.9903 },
  },
  {
    id: "sea-slc",
    label: "Seattle → Salt Lake City",
    origin: { label: "Seattle, Washington, United States", lat: 47.6062, lon: -122.3321 },
    destination: { label: "Salt Lake City, Utah, United States", lat: 40.7608, lon: -111.891 },
  },
  {
    id: "dal-atl",
    label: "Dallas → Atlanta",
    origin: { label: "Dallas, Texas, United States", lat: 32.7767, lon: -96.797 },
    destination: { label: "Atlanta, Georgia, United States", lat: 33.749, lon: -84.388 },
  },
];

export const WEATHER_MODES = [
  { id: "live", label: "Live" },
  { id: "crosswind", label: "Crosswind" },
  { id: "blizzard", label: "Blizzard" },
];

export const LOAD_PRESETS = [
  { id: "light", label: "Light", lbs: 15000 },
  { id: "heavy", label: "Heavy", lbs: 35000 },
  { id: "max", label: "Max", lbs: 45000 },
];

export function defaultDepartureLocal() {
  const date = new Date();
  date.setMinutes(0, 0, 0);
  date.setHours(date.getHours() + 1);
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function localInputToIso(value) {
  const date = new Date(value);
  return date.toISOString();
}

export function formatEta(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function formatDuration(seconds) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.round((seconds % 3600) / 60);
  return `${hours}h ${minutes}m`;
}

export function lerp(a, b, t) {
  return a + (b - a) * t;
}
