import { useEffect, useState } from "react";
import { api } from "../api.js";
import Modal from "../components/Modal.jsx";
import { ACTION_PERMISSIONS, FIELD_PERMISSIONS, VISIBILITY_OPTIONS } from "../permissions.js";

const BLANK = {
  name: "", description: "",
  can_view_leads: true, can_create_leads: false, can_edit_leads: false,
  can_delete_leads: false, can_export_leads: false, can_assign_leads: false,
  lead_visibility: "assigned", hide_email: false, hide_phone: false,
};

export default function Templates() {
  const [templates, setTemplates] = useState([]);
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState("");

  const load = () => api.templates().then(setTemplates).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  async function remove(t) {
    if (!window.confirm(`Delete template "${t.name}"?`)) return;
    try { setError(""); await api.deleteTemplate(t.id); load(); } catch (e) { setError(e.message); }
  }

  return (
    <div>
      <div className="row space">
        <div>
          <h2>Permission templates</h2>
          <p className="muted">Create reusable permission bundles and assign them on the Team tab. Changes apply to everyone using the template on their next request.</p>
        </div>
        <button className="btn primary" onClick={() => setEditing({ ...BLANK })}>+ New template</button>
      </div>
      {error && <div className="alert error">{error}</div>}

      <div className="table-wrap">
        <table className="matrix">
          <thead>
            <tr>
              <th>Permission</th>
              {templates.map((t) => (
                <th key={t.id}>
                  {t.name}<div className="muted small-text">{t.member_count} user(s)</div>
                  <div className="row">
                    <button className="btn small" onClick={() => setEditing(t)}>Edit</button>
                    <button className="btn small danger" onClick={() => remove(t)}>Delete</button>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ACTION_PERMISSIONS.map((p) => (
              <tr key={p.key}>
                <td>{p.label}</td>
                {templates.map((t) => <td key={t.id} className={t[p.key] ? "yes" : "no"}>{t[p.key] ? "Yes" : "No"}</td>)}
              </tr>
            ))}
            <tr>
              <td>Lead visibility</td>
              {templates.map((t) => <td key={t.id}><strong>{t.lead_visibility === "all" ? "All" : "Assigned"}</strong></td>)}
            </tr>
            {FIELD_PERMISSIONS.map((p) => (
              <tr key={p.key}>
                <td>{p.label}</td>
                {templates.map((t) => <td key={t.id} className={t[p.key] ? "no" : "yes"}>{t[p.key] ? "Hidden" : "Visible"}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
        {templates.length === 0 && <p className="muted" style={{ padding: 16 }}>No templates yet - create your first one.</p>}
      </div>

      {editing && <TemplateForm template={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); load(); }} />}
    </div>
  );
}

function TemplateForm({ template, onClose, onSaved }) {
  const isNew = !template.id;
  const [form, setForm] = useState({ ...template });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function toggle(key) {
    const next = { ...form, [key]: !form[key] };
    // Keep the UI consistent with the backend rule: anything that acts on a lead needs "view".
    if (key === "can_view_leads" && !next.can_view_leads) {
      next.can_edit_leads = next.can_delete_leads = next.can_export_leads = next.can_assign_leads = false;
    }
    setForm(next);
  }

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const body = { ...form };
    delete body.id; delete body.member_count; delete body.updated_at;
    try {
      if (isNew) await api.createTemplate(body);
      else await api.updateTemplate(template.id, body);
      onSaved();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal title={isNew ? "New permission template" : `Edit "${template.name}"`} onClose={onClose}>
      <form onSubmit={submit} className="form">
        <label>Template name *</label>
        <input required maxLength={100} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <label>Description</label>
        <input maxLength={255} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />

        <fieldset>
          <legend>Lead actions</legend>
          {ACTION_PERMISSIONS.map((p) => (
            <label key={p.key} className="check">
              <input type="checkbox" checked={!!form[p.key]} onChange={() => toggle(p.key)}
                     disabled={p.key !== "can_view_leads" && p.key !== "can_create_leads" && !form.can_view_leads} />
              {p.label}
            </label>
          ))}
        </fieldset>

        <fieldset>
          <legend>Record-level access</legend>
          <select value={form.lead_visibility} onChange={(e) => setForm({ ...form, lead_visibility: e.target.value })}>
            {VISIBILITY_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </fieldset>

        <fieldset>
          <legend>Field-level permissions</legend>
          {FIELD_PERMISSIONS.map((p) => (
            <label key={p.key} className="check">
              <input type="checkbox" checked={!!form[p.key]} onChange={() => toggle(p.key)} />
              {p.label}
            </label>
          ))}
        </fieldset>

        {error && <div className="alert error">{error}</div>}
        <div className="row end">
          <button type="button" className="btn" onClick={onClose}>Cancel</button>
          <button className="btn primary" disabled={busy}>{busy ? "Saving..." : "Save template"}</button>
        </div>
      </form>
    </Modal>
  );
}
