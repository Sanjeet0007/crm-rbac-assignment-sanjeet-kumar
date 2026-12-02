import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "../api.js";
import Modal from "../components/Modal.jsx";
import { STATUSES } from "../permissions.js";

const EMPTY = { name: "", email: "", phone: "", company: "", status: "new", assigned_to: "" };

export default function Leads({ me }) {
  const perms = me.permissions;
  const [data, setData] = useState({ results: [], count: 0 });
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [team, setTeam] = useState([]);
  const [editing, setEditing] = useState(null); // null | {} (new) | lead
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    if (!perms.can_view_leads) return;
    setLoading(true);
    try {
      setError("");
      setData(await api.leads({ page, search, status }));
    } catch (err) {
      if (err.status === 404 && page > 1) setPage(1); // page vanished after a delete
      else setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [page, search, status, perms.can_view_leads]);

  // debounce typing in the search box
  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  // people you can assign leads to
  useEffect(() => {
    if (perms.can_assign_leads) api.team().then(setTeam).catch(() => setTeam([]));
  }, [perms.can_assign_leads]);

  async function remove(lead) {
    if (!window.confirm(`Delete lead "${lead.name}"?`)) return;
    try { await api.deleteLead(lead.id); load(); } catch (err) { setError(err.message); }
  }

  async function assign(lead, value) {
    try { await api.assignLead(lead.id, value ? Number(value) : null); load(); } catch (err) { setError(err.message); }
  }

  async function exportCsv() {
    try {
      const res = await api.exportLeads({ search, status });
      if (!res.ok) throw new Error(errorMessage(await res.json().catch(() => null)) || "Export failed");
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = "leads.csv";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    }
  }

  const pages = Math.max(1, Math.ceil(data.count / 10));
  const visibilityText = perms.lead_visibility === "all" ? "all leads in your organisation" : "only leads assigned to you";

  return (
    <div>
      <div className="row space">
        <div>
          <h2>Leads</h2>
          {perms.can_view_leads && <p className="muted">You can see <strong>{visibilityText}</strong>.</p>}
        </div>
        <div className="row">
          {perms.can_export_leads && <button className="btn" onClick={exportCsv}>⬇ Export CSV</button>}
          {perms.can_create_leads && <button className="btn primary" onClick={() => setEditing({})}>+ New lead</button>}
        </div>
      </div>

      {error && <div className="alert error">{error}</div>}

      {!perms.can_view_leads ? (
        <div className="card">Your permission template does not allow viewing leads.</div>
      ) : (
        <>
          <div className="row filters">
            <input placeholder="Search name, company, email, phone..." value={search}
                   onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
            <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
              <option value="">All statuses</option>
              {STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
            </select>
            <span className="muted">{data.count} lead(s){loading ? " · loading..." : ""}</span>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Name</th><th>Email</th><th>Phone</th><th>Company</th><th>Status</th><th>Assigned to</th><th></th>
                </tr>
              </thead>
              <tbody>
                {data.results.length === 0 && (
                  <tr><td colSpan="7" className="muted center-text">No leads to show.</td></tr>
                )}
                {data.results.map((l) => (
                  <tr key={l.id}>
                    <td>{l.name}</td>
                    <td>{l.email === null ? <span className="hidden-field">🔒 hidden</span> : l.email}</td>
                    <td>{l.phone === null ? <span className="hidden-field">🔒 hidden</span> : l.phone}</td>
                    <td>{l.company}</td>
                    <td><span className={`pill ${l.status}`}>{l.status}</span></td>
                    <td>
                      {perms.can_assign_leads ? (
                        <select value={l.assigned_to || ""} onChange={(e) => assign(l, e.target.value)}>
                          <option value="">Unassigned</option>
                          {team.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
                        </select>
                      ) : (l.assigned_to_name || <span className="muted">Unassigned</span>)}
                    </td>
                    <td className="actions">
                      {perms.can_edit_leads && <button className="btn small" onClick={() => setEditing(l)}>Edit</button>}
                      {perms.can_delete_leads && <button className="btn small danger" onClick={() => remove(l)}>Delete</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="row pager">
            <button className="btn small" disabled={page <= 1} onClick={() => setPage(page - 1)}>← Prev</button>
            <span>Page {page} of {pages}</span>
            <button className="btn small" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next →</button>
          </div>
        </>
      )}

      {editing && (
        <LeadForm
          lead={editing}
          perms={perms}
          team={team}
          onClose={() => setEditing(null)}
          onSaved={() => { setEditing(null); load(); }}
        />
      )}
    </div>
  );
}

function LeadForm({ lead, perms, team, onClose, onSaved }) {
  const isNew = !lead.id;
  const [form, setForm] = useState({ ...EMPTY, ...lead, assigned_to: lead.assigned_to || "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  // When editing, hidden fields come back as null and may not be changed, so they are not sent.
  const showEmail = isNew || !perms.hide_email;
  const showPhone = isNew || !perms.hide_phone;

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const body = { name: form.name, company: form.company, status: form.status };
    if (showEmail) body.email = form.email || "";
    if (showPhone) body.phone = form.phone || "";
    if (perms.can_assign_leads) body.assigned_to = form.assigned_to ? Number(form.assigned_to) : null;
    try {
      if (isNew) await api.createLead(body);
      else await api.updateLead(lead.id, body);
      onSaved();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal title={isNew ? "New lead" : "Edit lead"} onClose={onClose}>
      <form onSubmit={submit} className="form">
        <label>Name *</label>
        <input required value={form.name} onChange={set("name")} />
        {showEmail && (<><label>Email</label><input type="email" value={form.email || ""} onChange={set("email")} /></>)}
        {showPhone && (<><label>Phone</label><input value={form.phone || ""} onChange={set("phone")} /></>)}
        <label>Company</label>
        <input value={form.company} onChange={set("company")} />
        <label>Status</label>
        <select value={form.status} onChange={set("status")}>
          {STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
        </select>
        {perms.can_assign_leads && (
          <>
            <label>Assigned to</label>
            <select value={form.assigned_to} onChange={set("assigned_to")}>
              <option value="">Unassigned</option>
              {team.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
            </select>
          </>
        )}
        {isNew && !perms.can_assign_leads && perms.lead_visibility === "assigned" && (
          <p className="muted">This lead will be assigned to you automatically.</p>
        )}
        {error && <div className="alert error">{error}</div>}
        <div className="row end">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={busy}>{busy ? "Saving..." : "Save"}</button>
        </div>
      </form>
    </Modal>
  );
}
