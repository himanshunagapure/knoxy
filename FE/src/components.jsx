import { useState } from "react";

// Shows an error or success message
export function Msg({ error, ok }) {
  if (error) return <div className="msg error">{error}</div>;
  if (ok) return <div className="msg ok">{ok}</div>;
  return null;
}

export const Badge = ({ value, label }) => <span className={`badge ${value}`}>{label ?? value}</span>;

export function Modal({ title, onClose, children }) {
  return (
    <div className="modal-bg" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
          <h2 style={{ margin: 0 }}>{title}</h2>
          <button className="ghost small" onClick={onClose}>Close</button>
        </div>
        {children}
      </div>
    </div>
  );
}

// Small hook: runs an async action and tracks error / success / loading
export function useAction() {
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [loading, setLoading] = useState(false);

  async function run(fn, successText = "") {
    setError(""); setOk(""); setLoading(true);
    try {
      const result = await fn();
      if (successText) setOk(successText);
      return result;
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }
  return { error, ok, loading, run, setError, setOk };
}

export const fmtDate = (d) => (d ? new Date(d).toLocaleString() : "-");
