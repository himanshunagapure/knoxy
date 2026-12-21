import { useState } from "react";
import * as api from "../api";
import { Msg, useAction } from "../components.jsx";

export default function Auth({ onLogin }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { error, ok, loading, run, setOk } = useAction();

  async function submit(e) {
    e.preventDefault();
    if (mode === "register") {
      const user = await run(() => api.register(email, password));
      if (user) { setMode("login"); setOk("Account created! Please log in."); }
    } else {
      const data = await run(() => api.login(email, password));
      if (data) {
        api.session.set(data);
        onLogin(data);
      }
    }
  }

  return (
    <div className="auth-wrap">
      <form className="card auth-card" onSubmit={submit}>
        <h1>Knoxy</h1>
        <p className="muted">Multi-tenant Knowledge Management</p>
        <h3>{mode === "login" ? "Log in" : "Create account"}</h3>
        <Msg error={error} ok={ok} />
        <div className="field">
          <label>Email</label>
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </div>
        <div className="field">
          <label>Password {mode === "register" && "(min 8 characters)"}</label>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} minLength={mode === "register" ? 8 : 1} required />
        </div>
        <button disabled={loading} style={{ width: "100%" }}>
          {loading ? "Please wait..." : mode === "login" ? "Log in" : "Register"}
        </button>
        <p className="muted" style={{ textAlign: "center" }}>
          {mode === "login" ? "No account? " : "Already registered? "}
          <button type="button" className="link" onClick={() => setMode(mode === "login" ? "register" : "login")}>
            {mode === "login" ? "Register" : "Log in"}
          </button>
        </p>
      </form>
    </div>
  );
}
