import { useState } from "react";
import { api, setToken } from "../api.js";

const DEMO = [
  ["acme_owner", "Acme Corp - Owner (full access, manages templates)"],
  ["acme_junior", "Acme - Junior Caller (assigned leads, no create/delete/export, email hidden)"],
  ["acme_senior", "Acme - Senior Caller (assigned leads, can create)"],
  ["acme_manager", "Acme - Manager (all leads, delete, export, assign)"],
  ["globex_owner", "Globex Industries - Owner (a different organisation)"],
  ["globex_agent", "Globex - Junior Caller"],
];

export default function Login({ onLoggedIn }) {
  const [username, setUsername] = useState("acme_owner");
  const [password, setPassword] = useState("Demo@12345");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { token, me } = await api.login(username.trim(), password);
      setToken(token);
      onLoggedIn(me);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-wrap">
      <form className="card login" onSubmit={submit}>
        <h2>Mini CRM</h2>
        <p className="muted">Roles &amp; Permission Management demo</p>
        <label>Username</label>
        <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus />
        <label>Password</label>
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        {error && <div className="alert error">{error}</div>}
        <button className="btn primary" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</button>

        <div className="demo-box">
          <strong>Demo accounts</strong> <span className="muted">(password: Demo@12345)</span>
          <ul>
            {DEMO.map(([u, text]) => (
              <li key={u}>
                <button type="button" className="link" onClick={() => setUsername(u)}>{u}</button>
                <span className="muted"> - {text}</span>
              </li>
            ))}
          </ul>
        </div>
      </form>
    </div>
  );
}
