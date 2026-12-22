import { useState } from "react";
import * as api from "../api";
import { Msg, useAction } from "../components.jsx";

export default function Assistant({ activeOrg }) {
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState([]); // newest first
  const [useGraph, setUseGraph] = useState(true);
  const a = useAction();

  async function ask(e) {
    e.preventDefault();
    const r = await a.run(() => api.askAssistant(activeOrg.id, question, useGraph));
    if (r) { setHistory([{ ...r, useGraph }, ...history]); setQuestion(""); }
  }

  if (!activeOrg) return <p className="muted">Select or create an organization first.</p>;

  return (
    <>
      <h2>AI Knowledge Assistant</h2>
      <p className="muted">
        RAG pipeline: hybrid retrieval (keyword + vector + knowledge graph) → rank fusion → reranker → LLM answer with citations.
        Answers are based only on your organization's documents.
      </p>

      <div className="card">
        <Msg error={a.error} />
        <form className="row" onSubmit={ask}>
          <input className="grow" placeholder="Ask a question about your documents…" value={question} onChange={(e) => setQuestion(e.target.value)} minLength={2} maxLength={2000} required />
          <label>
            <input type="checkbox" checked={useGraph} onChange={(e) => setUseGraph(e.target.checked)} /> Use knowledge graph
          </label>
          <button disabled={a.loading}>{a.loading ? "Thinking..." : "Ask"}</button>
        </form>
      </div>

      {history.map((r, i) => (
        <div className="card" key={i}>
          <p className="muted" style={{ margin: 0 }}>Question</p>
          <h3>{r.question}</h3>
          <div className="answer">{r.answer}</div>

          <div className="row" style={{ marginTop: 12 }}>
            <span className={`badge ${r.citation_valid ? "ready" : "failed"}`}>
              {r.citation_valid ? "citations valid" : "invalid citations"}
            </span>
            <span className="badge">graph {r.useGraph ? "on" : "off"}</span>
            <span className="badge">coverage {(r.citation_coverage * 100).toFixed(0)}%</span>
            <span className="badge">retrieved {r.retrieved_count}</span>
            <span className="badge">relevant {r.relevant_count}</span>
          </div>

          {r.graph_facts?.length > 0 && (
            <>
              <h3 style={{ marginTop: 16 }}>Graph connections given to the model</h3>
              <ul>
                {r.graph_facts.map((f, j) => (
                  <li key={j}>
                    {f.source} <span className="tag">{f.relation.replaceAll("_", " ").toLowerCase()}</span> {f.target} [{f.citation_id}]
                  </li>
                ))}
              </ul>
            </>
          )}

          {r.sources.length > 0 && (
            <>
              <h3 style={{ marginTop: 16 }}>Sources</h3>
              <table>
                <thead><tr><th>ID</th><th>Document</th><th>Ver.</th><th>Chunk</th><th>Score</th><th>Found by</th></tr></thead>
                <tbody>
                  {r.sources.map((s) => (
                    <tr key={s.citation_id}>
                      <td><b>[{s.citation_id}]</b></td>
                      <td>{s.title}</td>
                      <td>v{s.version}</td>
                      <td>#{s.chunk_index}</td>
                      <td>{s.reranker_score.toFixed(3)}</td>
                      <td>{s.retrieval_sources.map((x) => <span key={x} className="tag">{x}</span>)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      ))}
    </>
  );
}
