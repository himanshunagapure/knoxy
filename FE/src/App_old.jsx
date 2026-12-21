import { useEffect, useState } from "react";
import * as api from "./api";
import Auth from "./pages/Auth.jsx";
import Organizations from "./pages/Organizations.jsx";
import Documents from "./pages/Documents.jsx";
import Search from "./pages/Search.jsx";
import Assistant from "./pages/Assistant.jsx";
import Members from "./pages/Members.jsx";
import Health from "./pages/Health.jsx";

const PAGES = [
  { key: "orgs", label: "🏢 Organizations" },
  { key: "docs", label: "📄 Documents" },
  { key: "search", label: "🔍 Search" },
  { key: "assistant", label: "🤖 AI Assistant" },
  { key: "members", label: "👥 Members" },
  { key: "health", label: "❤️ System Health" },
];

export default function App() {
  const [sess, setSess] = useState(api.session.get());
  const [page, setPage] = useState("orgs");
  const [orgs, setOrgs] = useState([]);       // organizations remembered in this browser
  const [activeOrg, setActiveOrg] = useState(null);

async function loadOrgs(selectId) {
  try {
    const list = await api.listOrgs();
    setOrgs(list);
    // keep the current selection, or select a specific org (e.g. the one just created)
    setActiveOrg((current) =>
      list.find((o) => o.id === (selectId || current?.id)) || list[0] || null
    );
  } catch { /* ignore */ }
}

useEffect(() => {
  if (sess) loadOrgs();
}, [sess]);
  // The backend has no "list my orgs" endpoint, so we remember them locally per user.
  // const storeKey = sess ? `knoxy_orgs_${sess.user.id}` : null;
  // useEffect(() => {
  //   if (!storeKey) return;
  //   const saved = JSON.parse(localStorage.getItem(storeKey) || "[]");
  //   setOrgs(saved);
  //   setActiveOrg(saved[0] || null);
  // }, [storeKey]);

  // function saveOrgs(list) {
  //   setOrgs(list);
  //   localStorage.setItem(storeKey, JSON.stringify(list));
  // }
  // function addOrg(org) {
  //   if (orgs.some((o) => o.id === org.id)) return setActiveOrg(org);
  //   saveOrgs([...orgs, org]);
  //   setActiveOrg(org);
  // }
  // function removeOrg(id) {
  //   const list = orgs.filter((o) => o.id !== id);
  //   saveOrgs(list);
  //   if (activeOrg?.id === id) setActiveOrg(list[0] || null);
  // }

  async function handleLogout() {
    try { await api.logout(sess.refresh_token); } catch { /* ignore */ }
    api.session.clear();
    setSess(null);
    setOrgs([]);
    setActiveOrg(null);
  }

  if (!sess) return <Auth onLogin={setSess} />;

  // const ctx = { orgs, activeOrg, setActiveOrg, addOrg, removeOrg, user: sess.user, goTo: setPage };
  const ctx = { orgs, activeOrg, setActiveOrg, reloadOrgs: loadOrgs, user: sess.user, goTo: setPage };
  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="logo">Knoxy</div>
        {PAGES.map((p) => (
          <button key={p.key} className={`nav ${page === p.key ? "active" : ""}`} onClick={() => setPage(p.key)}>
            {p.label}
          </button>
        ))}
        <button className="nav" onClick={handleLogout}>🚪 Logout</button>
        <div className="user">{sess.user.email}</div>
      </aside>

      <main className="main">
        {page !== "orgs" && page !== "health" && (
          <div className="card row">
            <span className="muted">Active organization:</span>
            {orgs.length ? (
              <select value={activeOrg?.id || ""} onChange={(e) => setActiveOrg(orgs.find((o) => o.id === e.target.value))}>
                {orgs.map((o) => <option key={o.id} value={o.id}>{o.name} ({o.role})</option>)}
              </select>
            ) : (
              <span>None yet — create one in <button className="link" onClick={() => setPage("orgs")}>Organizations</button></span>
            )}
          </div>
        )}

        {page === "orgs" && <Organizations {...ctx} />}
        {page === "docs" && <Documents {...ctx} />}
        {page === "search" && <Search {...ctx} />}
        {page === "assistant" && <Assistant {...ctx} />}
        {page === "members" && <Members {...ctx} />}
        {page === "health" && <Health />}
      </main>
    </div>
  );
}
