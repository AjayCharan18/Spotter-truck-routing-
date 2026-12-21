async function parse(response) {
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || `Request failed (${response.status})`);
  }
  return payload;
}

export async function suggestPlaces(query) {
  const response = await fetch(`/api/suggest/?q=${encodeURIComponent(query)}`);
  const payload = await parse(response);
  return payload.results || [];
}

export async function planTrip(body) {
  const response = await fetch("/api/plan/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return parse(response);
}
