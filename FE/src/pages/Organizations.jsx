import { useState } from "react";
import * as api from "../api";
import { Msg, Badge, useAction, fmtDate } from "../components.jsx";

export default function Organizations({ orgs, activeOrg, setActiveOrg, reloadOrgs, user }) {
  const [name, setName] = useState("");
  const create = useAction();

  async function handleCreate(e) {
    e.preventDefault();
    const org = await create.run(() => api.createOrg(name), "Organization created — you are its admin.");
    if (org) {
      setName("");
      reloadOrgs(org.id); // reload the list from the backend and select the new org
    }
  }

  return (
    <>
      <h2>Organizations</h2>
      <p className="muted">Logged in as {user.email}. Every organization is a separate tenant — data is fully isolated.</p>

      <div className="card">
        <h3>Create a new organization</h3>
        <Msg error={create.error} ok={create.ok} />
        <form className="row" onSubmit={handleCreate}>
          <input className="grow" placeholder="Organization name" value={name} onChange={(e) => setName(e.target.value)} minLength={2} required />
          <button disabled={create.loading}>Create</button>
        </form>
      </div>

      <div className="card">
        <h3>Your organizations</h3>
        {orgs.length === 0 ? <p className="muted">No organizations yet.</p> : (
          <table>
            <thead><tr><th>Name</th><th>Slug</th><th>Your role</th><th>Created</th><th></th></tr></thead>
            <tbody>
              {orgs.map((o) => (
                <tr key={o.id}>
                  <td>{o.name} {activeOrg?.id === o.id && <span className="badge ready">active</span>}</td>
                  <td className="muted">{o.slug}</td>
                  <td><Badge value={o.role} /></td>
                  <td className="muted">{fmtDate(o.created_at)}</td>
                  <td><button className="small ghost" onClick={() => setActiveOrg(o)}>Use</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}