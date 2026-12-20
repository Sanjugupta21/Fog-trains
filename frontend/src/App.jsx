import { useState } from "react";
import "./App.css";

const API_URL = import.meta.env.VITE_API_URL || "";

const toMins = (hhmm) => {
  const [h, m] = hhmm.split(":").map(Number);
  return h * 60 + m;
};

export default function App() {
  const [form, setForm] = useState({
    train_a: "12301",
    train_b: "12459",
    last_station: "CNB",
    interchange: "NDLS",
    destination: "ASR",
    current_time: "10:00",
    train_b_dep: "16:15",
    platform_buffer: "15",
  });
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const onSubmit = async (e) => {
    e.preventDefault();
    if (!API_URL) {
      setError(
        "VITE_API_URL is not set. Add it in frontend/.env locally or in AWS Amplify environment variables."
      );
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);
    try {
      const res = await fetch(API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          train_a: form.train_a.trim(),
          train_b: form.train_b.trim(),
          last_station: form.last_station.trim().toUpperCase(),
          interchange: form.interchange.trim().toUpperCase(),
          destination: form.destination.trim().toUpperCase(),
          current_mins: toMins(form.current_time),
          train_b_dep_mins: toMins(form.train_b_dep),
          platform_buffer: Number(form.platform_buffer),
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.error || `Request failed (${res.status})`);
      }
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const options = result?.next_train_options || [];

  return (
    <div className="page">
      <video
        className="bg-video"
        autoPlay
        loop
        muted
        playsInline
        preload="auto"
        aria-hidden="true"
      >
        <source src="/train-site-background.mp4" type="video/mp4" />
      </video>
      <div className="bg-overlay" />

      <div className="container">
        <h1>Fog Mode</h1>
        <p className="subtitle">
          Check your train transfer probability using historical corridor times.
        </p>

        <form onSubmit={onSubmit} className="trip-form">
          <label>
            Current Train (A)
            <input value={form.train_a} onChange={set("train_a")} required />
          </label>
          <label>
            Connecting Train (B)
            <input value={form.train_b} onChange={set("train_b")} required />
          </label>
          <label>
            Last Seen Station (e.g. CNB)
            <input value={form.last_station} onChange={set("last_station")} required />
          </label>
          <label>
            Interchange Station (e.g. NDLS)
            <input value={form.interchange} onChange={set("interchange")} required />
          </label>
          <label>
            Final Destination (e.g. ASR)
            <input value={form.destination} onChange={set("destination")} required />
          </label>
          <label>
            Current Time
            <input type="time" value={form.current_time} onChange={set("current_time")} required />
          </label>
          <label>
            Train B Departure
            <input type="time" value={form.train_b_dep} onChange={set("train_b_dep")} required />
          </label>
          <label>
            Platform Walk Buffer (mins)
            <input type="number" min="0" value={form.platform_buffer} onChange={set("platform_buffer")} required />
          </label>
          <button type="submit" disabled={loading}>
            {loading ? "Calculating..." : "Check Catch Probability"}
          </button>
        </form>

        {error && <p className="error">{error}</p>}

        {result && (
          <div className="result-card">
            <h2>Catch Probability: {result.catch_probability_percent}%</h2>
            <p>
              Based on {result.based_on_past_runs} historical runs | Est. Arrival:{" "}
              <strong>{result.estimated_arrival}</strong>
            </p>
            <h3>Next Train Options</h3>
            <ul>
              {options.length === 0 ? (
                <li>No later trains found in schedule.</li>
              ) : (
                options.map((t) => (
                  <li key={t.train_no}>
                    Train {t.train_no} — Departs {t.departure}
                  </li>
                ))
              )}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
