# 5–10 minute Loom walkthrough script

**Title:** Weather-Aware Truck Routing — Spotter assessment

**Length target:** 7–8 minutes

---

### 0:00–0:40 — What this is

“This is a dispatch tool for choosing the safest truck route. A driver or planner enters origin, destination, departure time, and load weight. The app builds three routes, samples weather at the truck’s ETA along each corridor, applies Spotter’s wind, rain, snow, and load rules, and recommends one route.”

Show the landing screen: form on the left, map in the center, route cards on the right.

### 0:40–1:40 — Inputs and demo corridors

- Click **Chicago → Denver**, then mention Seattle → Salt Lake City and Dallas → Atlanta.
- Show origin/destination autocomplete by typing a city.
- Point at departure date/time.
- Click load presets: **Light 15,000**, **Heavy 35,000**, **Max 45,000**. Say: “Load changes the wind rules. Above 30,000 lb, 45–54 mph wind is No Travel. Above 40,000 lb, 35–44 mph wind becomes Severe.”
- Toggle checkpoint interval **10 / 25 / 50 miles**.

### 1:40–3:20 — Plan a trip and read the three routes

Click **Plan safest route**. While it loads: “The backend asks OSRM for alternatives. If fewer than three come back, it adds waypoint-offset routes so we always show three distinct options.”

When results appear:

- Show three color-coded polylines and the highlighted recommended route.
- Click Route B, then Route C, then the recommended route.
- Open a checkpoint popup: mile, ETA, wind/rain/snow, risk badge, and any load-rule trigger.
- Walk one route card: distance, duration, Low/Moderate/High/Severe/No Travel miles, average risk.

### 3:20–4:40 — Recommendation logic

Read the recommendation banner. Explain the ranking order:

1. Fewest No Travel miles, with a warning if any route has them
2. Fewest Severe miles
3. Fewest High miles
4. Lowest average risk
5. Shortest travel time

If the live weather is calm, say the ranking falls through to travel time, which is expected. Optionally replan with **Max 45,000 lb** to show load-adjusted scoring.

### 4:40–5:10 — Crosswind load demo (30 seconds)

Keep **Chicago → Denver** planned. Switch weather source from **Live** to **Crosswind** and say: “This is a simulated I-80 gust-front stress test. The routes and Spotter rules are real; the weather is injected so we can see the load rules fire.”

- Click **Light 15,000**. Route A’s plains checkpoints read High or Severe, and the inspector shows the wind values.
- Click **Heavy 35,000**. The same 45–54 mph checkpoints flip to **No Travel**, amber pills read `Load rule: 48 mph + 35k lb → No Travel`, and the Recommended route switches to the safer alternate.
- Click **Max 45,000**. The 35–44 mph checkpoints escalate to **Severe** with `Load rule: 40 mph + 45k lb → Severe`.
- Scrub the heatmap and the mile-by-mile profile so the gust front is visible along the corridor.

Then switch back to **Live** before the close if you want the real forecast on screen.

### 5:10–6:30 — 48-hour heatmap

- Turn the heatmap on, switch **combined / wind / rain / snow**.
- Drag the 0–48 hour slider. Emphasize that scrubbing does not refetch: the corridor hourly grid is preloaded with the plan.
- Click **Play**, let it animate, then **Pause**.
- Mention Open-Meteo units: wind mph, rain and snow inches per hour.

### 6:30–7:30 — Engineering notes

- Stack: React + Vite frontend, Django REST backend, one production URL.
- Free APIs: Photon/Nominatim, OSRM, Open-Meteo, with caching and batched weather calls.
- Tests cover every published threshold and the ranking ties.
- Repo README has setup, API docs, and the exact rules.

### 7:30–8:00 — Close

“The goal is a driver-ready recommendation: three real routes, weather at arrival time, load-aware wind limits, and a forecast the dispatcher can scrub without waiting on the network.”
