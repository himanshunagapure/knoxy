import { useState } from "react";
import * as api from "../api";
import { Msg, useAction, fmtDate } from "../components.jsx";

const LIMIT = 5;

export default function Search({ activeOrg }) {
  const [q, setQ] = useState("");
  const [lastQ, setLastQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [result, setResult] = useState(null);
  const a = useAction();

  async function doSearch(query, off) {
    const r = await a.run(() => api.searchDocs(activeOrg.id, query, LIMIT, off));
    if (r) { setResult(r); setLastQ(query); setOffset(off); }
  }

  if (!activeOrg) return <p className="muted">Select or create an organization first.</p>;

  return (
    <>
      <h2>Keyword Search</h2>
      <p className="muted">Full-text search (PostgreSQL) across the content of all ready documents in this organization.</p>
      <div className="card">
        <form className="row" onSubmit={(e) => { e.preventDefault(); doSearch(q, 0); }}>
          <input className="grow" placeholder="Search (min 2 characters)…" value={q} onChange={(e) => setQ(e.target.value)} minLength={2} required />
          <button disabled={a.loading}>{a.loading ? "Searching..." : "Search"}</button>
        </form>
      </div>

      <Msg error={a.error} />

      {result && (
        <div className="card">
          <h3>{result.total} result(s) for “{result.query}”</h3>
          {result.items.map((r) => (
            <div key={r.document_id} style={{ padding: "10px 0", borderBottom: "1px solid #e5e7eb" }}>
              <strong>{r.title}</strong>{" "}
              <span className="badge">{r.file_type}</span> <span className="badge">v{r.version}</span>{" "}
              <span className="muted">rank {r.rank.toFixed(3)} · {fmtDate(r.created_at)}</span>
              {/* the snippet may contain <b> highlight tags from PostgreSQL ts_headline */}
              <div className="snippet" dangerouslySetInnerHTML={{ __html: safeSnippet(r.snippet) }} />
            </div>
          ))}
          {result.items.length === 0 && <p className="muted">Nothing found.</p>}
          <div className="row" style={{ marginTop: 12, justifyContent: "flex-end" }}>
            <button className="ghost small" disabled={offset === 0} onClick={() => doSearch(lastQ, offset - LIMIT)}>← Prev</button>
            <button className="ghost small" disabled={!result.has_next} onClick={() => doSearch(lastQ, offset + LIMIT)}>Next →</button>
          </div>
        </div>
      )}
    </>
  );
}

// Escape everything, then re-allow only <b> / <mark> highlight tags.
function safeSnippet(s = "") {
  return s
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/&lt;(\/?)(b|mark)&gt;/g, "<$1$2>");
}
