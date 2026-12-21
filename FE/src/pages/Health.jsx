import { useEffect, useState } from "react";
import * as api from "../api";
import { Badge } from "../components.jsx";

export default function Health() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  async function check() {
    setLoading(true);
    try {
      const [health, ready, qdrant] = await Promise.all([
        api.getHealth().catch(() => null),
        api.getReady().catch(() => null),
        api.getQdrant().catch(() => null),
      ]);
      setData({ health, ready, qdrant });
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => { check(); }, []);

  const rows = [];
  if (data) {
    rows.push(["API", data.health ? "connected" : "unavailable"]);
    Object.entries(data.ready?.dependencies || {}).forEach(([k, v]) => rows.push([k, v]));
    rows.push(["qdrant (vector DB)", data.qdrant?.status || "unavailable"]);
  }

  return (
    <>
      <h2>System Health</h2>
      <p className="muted">Live status of the API and every service it depends on.</p>
      <div className="card">
        <button className="ghost" onClick={check} disabled={loading}>{loading ? "Checking..." : "↻ Re-check"}</button>
        <table style={{ marginTop: 12 }}>
          <thead><tr><th>Service</th><th>Status</th></tr></thead>
          <tbody>
            {rows.map(([name, status]) => (
              <tr key={name}><td>{name}</td><td><Badge value={status} /></td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
