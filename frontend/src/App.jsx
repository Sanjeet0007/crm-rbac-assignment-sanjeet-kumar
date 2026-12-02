import { useEffect, useState } from "react";
import { api, getToken, setToken } from "./api.js";
import Login from "./pages/Login.jsx";
import Leads from "./pages/Leads.jsx";
import Templates from "./pages/Templates.jsx";
import Team from "./pages/Team.jsx";
import SecurityDemo from "./pages/SecurityDemo.jsx";

export default function App() {
  const [me, setMe] = useState(null);
  const [booting, setBooting] = useState(!!getToken());
  const [tab, setTab] = useState("leads");


  useEffect(() => {
    if (!getToken()) return;
    api.me().then(setMe).catch(() => setToken(null)).finally(() => setBooting(false));
  }, []);

  async function refreshMe() {
    try {
      setMe(await api.me());
    } catch (err) {
      if (err.status === 401) { setToken(null); setMe(null); }
    }
  }


  useEffect(() => {
    if (me) refreshMe();
  }, [tab]);

  async function logout() {
    try { await api.logout(); } catch { /* ignore */ }
    setToken(null);
    setMe(null);
    setTab("leads");
  }

  if (booting) return <div className="center muted">Loading...</div>;
  if (!me) return <Login onLoggedIn={(m) => { setMe(m); setTab("leads"); }} />;

  const tabs = [
    { id: "leads", label: "Leads", show: true },
    { id: "templates", label: "Permission templates", show: me.is_owner },
    { id: "team", label: "Team", show: me.is_owner },
    { id: "security", label: "Security demo", show: true },
  ].filter((t) => t.show);

  return (
    <div>
      <header className="topbar">
        <div>
          <strong>{me.organisation.name}</strong>
          <span className="muted"> · Mini CRM</span>
        </div>
        <nav>
          {tabs.map((t) => (
            <button key={t.id} className={`tab ${tab === t.id ? "active" : ""}`} onClick={() => setTab(t.id)}>
              {t.label}
            </button>
          ))}
        </nav>
        <div className="who">
          <div>
            {me.full_name} <span className="badge">{me.is_owner ? "Owner" : me.template || "No template"}</span>
          </div>
          <button className="btn ghost" onClick={logout}>Sign out</button>
        </div>
      </header>

      <main className="container">
        {tab === "leads" && <Leads me={me} />}
        {tab === "templates" && me.is_owner && <Templates />}
        {tab === "team" && me.is_owner && <Team />}
        {tab === "security" && <SecurityDemo me={me} onRefreshMe={refreshMe} />}
      </main>
    </div>
  );
}
