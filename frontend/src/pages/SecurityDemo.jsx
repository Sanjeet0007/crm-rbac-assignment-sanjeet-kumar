import { useState } from "react";
import { api, request } from "../api.js";

// Fires RAW API calls (bypassing every button the UI would normally hide) to show that
// the BACKEND is what enforces permissions. Great for the video walkthrough.
export default function SecurityDemo({ me, onRefreshMe }) {
  const [log, setLog] = useState([]);
  const [busy, setBusy] = useState(false);

  const add = (label, status, detail) =>
    setLog((l) => [{ id: Date.now() + Math.random(), label, status, detail }, ...l]);

  async function call(label, path, options) {
    const res = await request(path, { ...options, raw: true });
    let text = "";
    try { text = await res.text(); } catch { /* ignore */ }
    add(label, res.status, text.slice(0, 220));
    return res;
  }

  async function firstVisibleLeadId() {
    try {
      const data = await api.leads({ page: 1 });
      return data.results[0]?.id ?? null;
    } catch { return null; }
  }

  const attacks = [
    {
      label: "DELETE a lead directly",
      run: async () => {
        const id = await firstVisibleLeadId();
        if (!id) return add("DELETE a lead directly", "-", "No visible lead to try on (that is also access control).");
        await call(`DELETE /api/leads/${id}/`, `/leads/${id}/`, { method: "DELETE" });
      },
    },
    {
      label: "CREATE a lead directly",
      run: () => call("POST /api/leads/", "/leads/", { method: "POST", body: { name: "Created via API" } }),
    },
    {
      label: "EXPORT all leads directly",
      run: () => call("GET /api/leads/export/", "/leads/export/"),
    },
    {
      label: "Give MYSELF another template",
      run: () => call(`PATCH /api/team/${me.id}/`, `/team/${me.id}/`, { method: "PATCH", body: { template: 1 } }),
    },
    {
      label: "Edit a permission template",
      run: () => call("PATCH /api/templates/1/", "/templates/1/", { method: "PATCH", body: { can_delete_leads: true } }),
    },
    {
      label: "Probe lead IDs 1-60 (other users & other organisations)",
      run: async () => {
        const ids = Array.from({ length: 60 }, (_, i) => i + 1);
        const results = await Promise.all(ids.map((id) => request(`/leads/${id}/`, { raw: true }).then((r) => [id, r.status])));
        const ok = results.filter(([, s]) => s === 200).map(([id]) => id);
        const notFound = results.filter(([, s]) => s === 404).length;
        add("GET /api/leads/<id>/ for ids 1-60", `${ok.length} x 200`,
          `Readable ids: [${ok.join(", ") || "none"}]. ${notFound} returned 404 - leads you may not see (assigned to others, or another organisation) look like they do not exist.`);
      },
    },
  ];

  async function run(a) {
    setBusy(true);
    try { await a.run(); } finally { setBusy(false); }
  }

  const tone = (s) => (typeof s === "number" ? (s < 300 ? "ok" : s < 500 ? "warn" : "bad") : "warn");

  return (
    <div>
      <h2>Security demo</h2>
      <p className="muted">
        Logged in as <strong>{me.username}</strong>. These buttons send requests straight to the API, ignoring what the
        interface shows. Try them as different users: the server decides - <code>403</code> = not allowed, <code>404</code> = not yours / not visible.
      </p>
      <div className="row wrap">
        {attacks.map((a) => (
          <button key={a.label} className="btn" disabled={busy} onClick={() => run(a)}>{a.label}</button>
        ))}
        <button className="btn ghost" onClick={onRefreshMe}>↻ Refresh my permissions</button>
        <button className="btn ghost" onClick={() => setLog([])}>Clear log</button>
      </div>

      <div className="log">
        {log.length === 0 && <p className="muted">Results appear here.</p>}
        {log.map((e) => (
          <div key={e.id} className="log-item">
            <span className={`status ${tone(e.status)}`}>{e.status}</span>
            <div>
              <div><strong>{e.label}</strong></div>
              <code className="detail">{e.detail}</code>
            </div>
          </div>
        ))}
      </div>

      <details className="card">
        <summary>My effective permissions (as the backend sees them)</summary>
        <pre>{JSON.stringify(me.permissions, null, 2)}</pre>
      </details>
    </div>
  );
}
