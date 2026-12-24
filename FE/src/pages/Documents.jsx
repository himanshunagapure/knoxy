import { useEffect, useRef, useState } from "react";
import * as api from "../api";
import { Msg, Badge, Modal, useAction, fmtDate } from "../components.jsx";

const LIMIT = 5;

// Pipeline stages shown next to each document.
const STEP_LABELS = {
  not_started: "not started", queued: "queued", processing: "processing",
  completed: "done", failed: "failed", disabled: "off", unknown: "?",
};
const AI_LABELS = { ready: "Ready", ready_without_graph: "Ready (graph pending)", not_ready: "Not ready", unknown: "?" };

const graphLabel = (d) =>
  d.graph_status === "processing" && d.graph_chunks_total > 0
    ? `processing ${d.graph_chunks_done}/${d.graph_chunks_total}`
    : STEP_LABELS[d.graph_status] ?? d.graph_status;

// Still moving through the pipeline? A just-uploaded document has no job record yet.
function isBusy(d) {
  const running = ["queued", "processing"];
  const recent = Date.now() - new Date(d.created_at).getTime() < 5 * 60 * 1000;
  return (
    d.status === "pending" || d.status === "processing" ||
    running.includes(d.embedding_status) || running.includes(d.graph_status) ||
    (recent && (d.embedding_status === "not_started" || d.graph_status === "not_started"))
  );
}

export default function Documents({ activeOrg }) {
  const orgId = activeOrg?.id;
  const canUpload = activeOrg?.role !== "viewer";
  
  // list state
  const [mode, setMode] = useState("page"); // "page" (offset) or "cursor"
  const [docs, setDocs] = useState([]);
  const [total, setTotal] = useState(null);
  const [offset, setOffset] = useState(0);
  const [cursors, setCursors] = useState([null]); // stack of cursors for cursor mode
  const [nextCursor, setNextCursor] = useState(null);
  const [hasNext, setHasNext] = useState(false);
  const [status, setStatus] = useState("");
  const [fileType, setFileType] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortOrder, setSortOrder] = useState("desc");

  // upload state
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");

  const [selected, setSelected] = useState(null); // document opened in modal
  const list = useAction();
  const upload = useAction();

  // quiet = background refresh: no loading state, errors ignored.
  async function load(quiet = false) {
    if (!orgId) return;
    const base = { limit: LIMIT, status, file_type: fileType };
    const call = mode === "page"
      ? () => api.listDocuments(orgId, { ...base, offset, sort_by: sortBy, sort_order: sortOrder })
      : () => api.listDocumentsCursor(orgId, { ...base, cursor: cursors[cursors.length - 1] });
    let r;
    if (quiet) {
      try { r = await call(); } catch { return; }
    } else {
      r = await list.run(call);
    }
    if (!r) return;
    setDocs(r.items);
    if (mode === "page") { setTotal(r.total); setHasNext(r.has_next); }
    else { setNextCursor(r.next_cursor); setHasNext(r.has_more); setTotal(null); }
  }

  // Refresh every 4 seconds while any document on this page is still being processed.
  const loadRef = useRef(load);
  loadRef.current = load;
  const busy = docs.some(isBusy);
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(() => loadRef.current(true), 4000);
    return () => clearInterval(timer);
  }, [busy]);

  useEffect(() => { load(); /* eslint-disable-next-line */ }, [orgId, mode, offset, cursors, status, fileType, sortBy, sortOrder]);

  // go back to first page when filters change
  function resetPaging() { setOffset(0); setCursors([null]); }

  async function handleUpload(e) {
    e.preventDefault();
    const doc = await upload.run(() => api.uploadDocument(orgId, file, title), "Uploaded! Background workers will now process it (ingestion, then embedding and knowledge graph; this page refreshes by itself).");
    if (doc) { setFile(null); setTitle(""); e.target.reset(); resetPaging(); load(); }
  }

  async function handleDelete(d) {
    if (!confirm(`Delete "${d.title}"?`)) return;
    const r = await list.run(() => api.deleteDocument(orgId, d.id), "Document deleted.");
    if (r !== undefined) load();
  }

  if (!orgId) return <p className="muted">Select or create an organization first.</p>;

  return (
    <>
      <h2>Documents</h2>
      {canUpload ? (
      <div className="card">
        <h3>Upload a document</h3>
        <p className="muted">Allowed types: PDF, DOCX, TXT. Requires editor or admin role. Sends a unique Idempotency-Key, so double-clicks never create duplicates.</p>
        <Msg error={upload.error} ok={upload.ok} />
        <form className="row" onSubmit={handleUpload}>
          <input type="file" accept=".pdf,.docx,.txt" onChange={(e) => setFile(e.target.files[0])} required />
          <input className="grow" placeholder="Title (optional)" value={title} onChange={(e) => setTitle(e.target.value)} />
          <button disabled={upload.loading || !file}>{upload.loading ? "Uploading..." : "Upload"}</button>
        </form>
      </div>
      ) : (
        <div className="msg error">Your role is viewer — you can read and search, but not upload.</div>
      )}
      <div className="card">
        <div className="row" style={{ marginBottom: 12 }}>
          <select value={mode} onChange={(e) => { setMode(e.target.value); resetPaging(); }}>
            <option value="page">Offset pagination</option>
            <option value="cursor">Cursor pagination</option>
          </select>
          <select value={status} onChange={(e) => { setStatus(e.target.value); resetPaging(); }}>
            <option value="">All statuses</option>
            {["pending", "processing", "ready", "failed"].map((s) => <option key={s}>{s}</option>)}
          </select>
          <select value={fileType} onChange={(e) => { setFileType(e.target.value); resetPaging(); }}>
            <option value="">All types</option>
            {["pdf", "docx", "txt"].map((s) => <option key={s}>{s}</option>)}
          </select>
          {mode === "page" && (
            <>
              <select value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
                {["created_at", "title", "status", "file_type", "version"].map((s) => <option key={s}>{s}</option>)}
              </select>
              <select value={sortOrder} onChange={(e) => setSortOrder(e.target.value)}>
                <option value="desc">Descending</option>
                <option value="asc">Ascending</option>
              </select>
            </>
          )}
          <button className="ghost" onClick={() => load()}>↻ Refresh</button>
        </div>

        <Msg error={list.error} ok={list.ok} />

        <table>
          <thead><tr><th>Title</th><th>Type</th><th>Ingestion</th><th>Embedding</th><th>Graph</th><th>AI assistant</th><th>Ver.</th><th>Created</th><th></th></tr></thead>
          <tbody>
            {docs.map((d) => (
              <tr key={d.id}>
                <td>{d.title}</td>
                <td>{d.file_type}</td>
                <td><Badge value={d.status} /></td>
                <td><Badge value={d.embedding_status} label={STEP_LABELS[d.embedding_status]} /></td>
                <td><Badge value={d.graph_status} label={graphLabel(d)} /></td>
                <td><Badge value={d.ai_assistant} label={AI_LABELS[d.ai_assistant]} /></td>
                <td>v{d.version}</td>
                <td className="muted">{fmtDate(d.created_at)}</td>
                <td className="row">
                  <button className="small ghost" onClick={() => setSelected(d)}>Details</button>
                  <button className="small danger" onClick={() => handleDelete(d)}>Delete</button>
                </td>
              </tr>
            ))}
            {docs.length === 0 && <tr><td colSpan="9" className="muted">No documents found.</td></tr>}
          </tbody>
        </table>

        <div className="row" style={{ marginTop: 12, justifyContent: "space-between" }}>
          <span className="muted">
            {mode === "page" ? `Showing ${docs.length ? offset + 1 : 0}–${offset + docs.length} of ${total ?? "?"}` : `Page ${cursors.length}`}
          </span>
          <div className="row">
            <button className="ghost small"
              disabled={mode === "page" ? offset === 0 : cursors.length === 1}
              onClick={() => mode === "page" ? setOffset(offset - LIMIT) : setCursors(cursors.slice(0, -1))}>← Prev</button>
            <button className="ghost small" disabled={!hasNext}
              onClick={() => mode === "page" ? setOffset(offset + LIMIT) : setCursors([...cursors, nextCursor])}>Next →</button>
          </div>
        </div>
      </div>

      {selected && (
        <DocumentDetails orgId={orgId} doc={selected}
          onClose={() => setSelected(null)}
          onChanged={(updated) => { setSelected(updated); load(); }} />
      )}
    </>
  );
}

// ---------- Modal: rename, tags and versions of one document ----------
function DocumentDetails({ orgId, doc, onClose, onChanged }) {
  const [title, setTitle] = useState(doc.title);
  const [docTags, setDocTags] = useState([]);
  const [allTags, setAllTags] = useState([]);
  const [versions, setVersions] = useState([]);
  const [newTag, setNewTag] = useState("");
  const [pickTag, setPickTag] = useState("");
  const [vPath, setVPath] = useState("");
  const [vSize, setVSize] = useState("");
  const a = useAction();

  async function refresh() {
    const [dt, at, v] = await Promise.all([
      api.listDocTags(orgId, doc.id).catch(() => []),
      api.listTags(orgId).catch(() => []),
      api.listVersions(orgId, doc.id).catch(() => []),
    ]);
    setDocTags(dt); setAllTags(at); setVersions(v);
  }
  useEffect(() => { refresh(); /* eslint-disable-next-line */ }, [doc.id]);

  const rename = async () => {
    const d = await a.run(() => api.renameDocument(orgId, doc.id, title), "Title updated.");
    if (d) onChanged(d);
  };
  const makeTag = async () => {
    const t = await a.run(() => api.createTag(orgId, newTag), "Tag created.");
    if (t) { setNewTag(""); refresh(); }
  };
  const attach = async () => {
    await a.run(() => api.attachTag(orgId, doc.id, pickTag), "Tag attached.");
    refresh();
  };
  const detach = async (id) => { await a.run(() => api.detachTag(orgId, doc.id, id), "Tag removed."); refresh(); };
  const addVersion = async () => {
    const v = await a.run(() => api.createVersion(orgId, doc.id, vPath, Number(vSize)), "New version created.");
    if (v) { setVPath(""); setVSize(""); refresh(); onChanged({ ...doc, version: v.version }); }
  };

  const available = allTags.filter((t) => !docTags.some((d) => d.id === t.id));

  return (
    <Modal title="Document details" onClose={onClose}>
      <Msg error={a.error} ok={a.ok} />
      <p className="muted">
        ID: {doc.id}<br />Type: {doc.file_type}<br />
        Ingestion: <Badge value={doc.status} /> · Embedding: <Badge value={doc.embedding_status} label={STEP_LABELS[doc.embedding_status]} /> · Graph: <Badge value={doc.graph_status} label={graphLabel(doc)} /> · AI assistant: <Badge value={doc.ai_assistant} label={AI_LABELS[doc.ai_assistant]} />
      </p>

      <h3>Rename</h3>
      <div className="row" style={{ marginBottom: 16 }}>
        <input className="grow" value={title} onChange={(e) => setTitle(e.target.value)} />
        <button onClick={rename} disabled={!title.trim()}>Save</button>
      </div>

      <h3>Tags</h3>
      <div style={{ marginBottom: 8 }}>
        {docTags.length === 0 && <span className="muted">No tags attached.</span>}
        {docTags.map((t) => (
          <span key={t.id} className="tag">{t.name} <button className="link" onClick={() => detach(t.id)}>✕</button></span>
        ))}
      </div>
      <div className="row" style={{ marginBottom: 8 }}>
        <select className="grow" value={pickTag} onChange={(e) => setPickTag(e.target.value)}>
          <option value="">Attach an existing tag…</option>
          {available.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select>
        <button className="ghost" disabled={!pickTag} onClick={attach}>Attach</button>
      </div>
      <div className="row" style={{ marginBottom: 16 }}>
        <input className="grow" placeholder="Create a new organization tag" value={newTag} onChange={(e) => setNewTag(e.target.value)} />
        <button className="ghost" disabled={!newTag.trim()} onClick={makeTag}>Create tag</button>
      </div>

      <h3>Version history</h3>
      <table>
        <thead><tr><th>Ver.</th><th>Path</th><th>Size</th><th>Created</th></tr></thead>
        <tbody>
          {versions.map((v) => (
            <tr key={v.id}><td>v{v.version}</td><td className="muted">{v.storage_path}</td><td>{v.size_bytes} B</td><td className="muted">{fmtDate(v.created_at)}</td></tr>
          ))}
          {versions.length === 0 && <tr><td colSpan="4" className="muted">No versions.</td></tr>}
        </tbody>
      </table>
      <div className="row" style={{ marginTop: 10 }}>
        <input className="grow" placeholder="Storage path" value={vPath} onChange={(e) => setVPath(e.target.value)} />
        <input style={{ width: 110 }} type="number" min="1" placeholder="Size (bytes)" value={vSize} onChange={(e) => setVSize(e.target.value)} />
        <button className="ghost" disabled={!vPath || !vSize} onClick={addVersion}>Add version</button>
      </div>
    </Modal>
  );
}
