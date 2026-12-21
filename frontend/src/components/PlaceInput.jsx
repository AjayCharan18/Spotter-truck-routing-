import { useEffect, useRef, useState } from "react";
import { suggestPlaces } from "../api.js";

export default function PlaceInput({ label, value, onChange, placeholder }) {
  const [query, setQuery] = useState(value?.label || "");
  const [open, setOpen] = useState(false);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const timer = useRef(null);

  useEffect(() => {
    setQuery(value?.label || "");
  }, [value?.label]);

  useEffect(() => {
    if (!query || query === value?.label || query.trim().length < 2) {
      setResults([]);
      return undefined;
    }
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      setLoading(true);
      try {
        const hits = await suggestPlaces(query.trim());
        setResults(hits);
        setOpen(true);
      } catch {
        setResults([]);
      } finally {
        setLoading(false);
      }
    }, 220);
    return () => clearTimeout(timer.current);
  }, [query, value?.label]);

  return (
    <label className="block">
      <span className="mb-1.5 block text-xs font-semibold uppercase tracking-[0.16em] text-slate-400">
        {label}
      </span>
      <div className="relative">
        <input
          value={query}
          placeholder={placeholder}
          onChange={(event) => {
            setQuery(event.target.value);
            onChange({ label: event.target.value });
          }}
          onFocus={() => results.length && setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
          className="w-full rounded-xl border border-white/10 bg-ink-900 px-3 py-2.5 text-sm text-white outline-none ring-amber-400/40 placeholder:text-slate-500 focus:ring-2"
        />
        {loading && (
          <span className="absolute right-3 top-2.5 text-[11px] text-slate-400">Searching…</span>
        )}
        {open && results.length > 0 && (
          <ul className="absolute z-20 mt-1 max-h-56 w-full overflow-auto rounded-xl border border-white/10 bg-ink-800 py-1 shadow-panel">
            {results.map((hit) => (
              <li key={`${hit.lat}-${hit.lon}-${hit.label}`}>
                <button
                  type="button"
                  className="w-full px-3 py-2 text-left text-sm text-slate-100 hover:bg-white/5"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => {
                    onChange(hit);
                    setQuery(hit.label);
                    setOpen(false);
                  }}
                >
                  {hit.label}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </label>
  );
}
