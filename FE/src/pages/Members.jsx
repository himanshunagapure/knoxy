import { useEffect, useState } from "react";
import * as api from "../api";
import { Msg, Badge, useAction } from "../components.jsx";

const ROLES = ["admin", "editor", "viewer"];

export default function Members({ activeOrg, user }) {
  const orgId = activeOrg?.id;
  const [members, setMembers] = useState([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("viewer");
  const a = useAction();
  const isAdmin = activeOrg?.role === "admin";

  async function load() {
    if (!orgId) return;
    const r = await a.run(() => api.listMembers(orgId));
    if (r) setMembers(r);
  }
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [orgId]);

  async function add(e) {
    e.preventDefault();
    const r = await a.run(() => api.addMember(orgId, email, role), "Member added.");
    if (r) { setEmail(""); load(); }
  }
  async function change(userId, newRole) {
    await a.run(() => api.changeRole(orgId, userId, newRole), "Role updated.");
    load();
  }
  async function remove(m) {
    if (!confirm(`Remove ${m.email}?`)) return;
    await a.run(() => api.removeMember(orgId, m.user_id), "Member removed.");
    load();
  }

  if (!orgId) return <p className="muted">Select or create an organization first.</p>;

  return (
    <>
      <h2>Members & Roles</h2>
      <p className="muted">
        Role-based access control. <b>Admin</b>: everything · <b>Editor</b>: read, upload, edit · <b>Viewer</b>: read & search only.
        The backend also protects the last remaining admin.
      </p>

    {isAdmin ? (
      <div className="card">
        <h3>Add a member</h3>
        <p className="muted">The person must already have registered an account.</p>
        <form className="row" onSubmit={add}>
          <input className="grow" type="email" placeholder="user@example.com" value={email} onChange={(e) => setEmail(e.target.value)} required />
          <select value={role} onChange={(e) => setRole(e.target.value)}>
            {ROLES.map((r) => <option key={r}>{r}</option>)}
          </select>
          <button disabled={a.loading}>Add</button>
        </form>
      </div>
      ) : (
      <div className="msg error">Only admins can manage members.</div>
    )}

      <div className="card">
        <Msg error={a.error} ok={a.ok} />
        <table>
          <thead><tr><th>Email</th><th>Role</th><th>Change role</th><th></th></tr></thead>
          <tbody>
            {members.map((m) => (
              <tr key={m.user_id}>
                <td>{m.email} {m.user_id === user.id && <span className="muted">(you)</span>}</td>
                <td><Badge value={m.role} /></td>
                <td>
                  <select value={m.role} disabled={!isAdmin} onChange={(e) => change(m.user_id, e.target.value)}>
                    {ROLES.map((r) => <option key={r}>{r}</option>)}
                  </select>
                </td>
                <td><button className="small danger" disabled={!isAdmin} onClick={() => remove(m)}>Remove</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
