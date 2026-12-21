# Weather-Aware Truck Routing

Spotter AI full-stack assessment: a React + Django dispatch tool that scores three truck routes with live weather, load-based wind rules, and a 48-hour corridor heatmap.

## Architecture

```
frontend/   React + Vite + Tailwind + Leaflet
backend/    Django + Django REST Framework
```

The browser talks only to `/api/...`. Django geocodes places, asks OSRM for routes, samples checkpoints, fetches Open-Meteo hourly forecasts, applies the risk/load rules, and ranks the routes. In production Django (WhiteNoise + Gunicorn) serves the built React bundle and the API from one origin.

External services (no API keys):

- **Photon** (`photon.komoot.io`) for autocomplete, with **Nominatim** fallback
- **OSRM** (`router.project-osrm.org`) for driving routes, with a second public OSRM mirror
- **Open-Meteo** (`api.open-meteo.com`) for hourly wind (mph), rain (in/hr), and snowfall (in/hr)

If OSRM returns fewer than three alternatives, the backend requests via-point routes offset perpendicular to the corridor until three distinct options exist.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health/` | Liveness |
| `GET` | `/api/suggest/?q=` | Place autocomplete |
| `GET` | `/api/geocode/?q=` | Single-place geocode |
| `POST` | `/api/plan/` | Full route + weather plan |

`POST /api/plan/` body:

```json
{
  "origin": { "label": "Chicago, IL", "lat": 41.8781, "lon": -87.6298 },
  "destination": { "label": "Denver, CO", "lat": 39.7392, "lon": -104.9903 },
  "departure": "2026-12-20T18:00:00Z",
  "load_lbs": 35000,
  "interval_miles": 25
}
```

`origin` / `destination` may also be place-name strings. `interval_miles` must be `10`, `25`, or `50`. `weather_mode` defaults to `live` (Open-Meteo). `crosswind` and `blizzard` are simulated stress tests that still run through the same Spotter risk, load, and ranking engine.

The response includes three routes (geometry, checkpoints with ETA and weather, mile-by-risk summary), a recommendation object, and a preloaded 0–48 hour heatmap grid so the slider never refetches.

## Risk rules

| Condition | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind | `<25 mph` | `25–34` | `35–44` | `45–54` | `≥55 mph` |
| Rain | `<0.10 in/hr` | `0.10–0.25` | `0.25–0.50` | `0.50–1.00` | `>1.00` |
| Snow | `<0.5 in/hr` | `0.5–1.0` | `1.0–2.0` | `2.0–3.0` | `>3.0` |

Shared rain/snow edges take the higher class (`0.25` → High, `0.50` → Severe, `1.0` snow → High, `2.0` snow → Severe). Rain `1.00` and snow `3.0` stay Severe because No Travel is strictly greater.

**Load rules**

- Wind `≥55 mph` → **No Travel** for any load
- Wind `45–54 mph` and load `>30,000 lb` → **No Travel**
- Wind `35–44 mph` and load `>40,000 lb` → **Severe**

Checkpoint overall risk is the worst of wind, rain, snow, and load-adjusted wind.

**Route recommendation** (priority order)

1. Fewest No Travel miles (any No Travel segment is flagged)
2. Fewest Severe miles
3. Fewest High miles
4. Lowest average risk score
5. Shortest travel time

The PDF lists Severe / High / average risk / time. No Travel is ranked first because it is worse than Severe. Average risk is the distance-weighted mean of segment scores (`Low=1` … `No Travel=5`). Each segment takes the worse risk of its two checkpoint endpoints.

## Local setup

Requirements: Python 3.12+, Node 20+.

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
npm --prefix frontend install

# terminal 1 — API
cd backend
python3 manage.py migrate
python3 manage.py runserver 8000

# terminal 2 — UI
cd frontend
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/api` to Django.

### Production (one URL)

```bash
npm --prefix frontend run build
cd backend
python3 manage.py migrate
gunicorn config.wsgi:application --bind 0.0.0.0:8000
```

Open `http://127.0.0.1:8000`. Django serves the React build and `/api`.

A Node entrypoint is also available for hosts that expect `npm start`:

```bash
npm run build
npm start
```

That process launches Gunicorn and serves the same UI + `/api` on `$PORT`. Hosted deploys serve the built React files and route `/api/*` to the Django app.

### Tests

```bash
cd backend
python3 -m pytest -q
```

Coverage includes every wind/rain/snow boundary, load-rule edges (`30,000` vs `30,001`, `40,000` vs `40,001`, `35–44`, `45–54`, `≥55`), checkpoint spacing and ETA interpolation, and ranking ties.

## Using the app

1. Click a demo corridor or type an origin and destination.
2. Leave **Live** selected for the real Open-Meteo forecast, or switch to **Crosswind** / **Blizzard** for a labeled simulated stress test.
3. Set departure, load (Light 15,000 / Heavy 35,000 / Max 45,000), and checkpoint interval.
4. Compare the three color-coded routes, click a route to focus it, and click checkpoints for ETA, risk detail, and any load-rule badge.
5. Hover or click the mile-by-mile profile to highlight a checkpoint, then scrub or play the 0–48 hour heatmap (combined / wind / rain / snow). The hourly corridor grid is fetched once with the plan.
