import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function Team() {
  const [members, setMembers] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(null);

  const load = () =>
    Promise.all([api.team(), api.templates()])
      .then(([m, t]) => { setMembers(m); setTemplates(t); })
      .catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  async function change(member, value) {
    try {
      setError("");
      await api.setMemberTemplate(member.id, value ? Number(value) : null);
      setSaved(member.id);
      setTimeout(() => setSaved(null), 1500);
      load();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div>
      <h2>Team</h2>
      <p className="muted">Assign a permission template to each team member. Members without a template cannot access any leads.</p>
      {error && <div className="alert error">{error}</div>}
      <div className="table-wrap">
        <table>
          <thead><tr><th>Name</th><th>Username</th><th>Role / template</th></tr></thead>
          <tbody>
            {members.map((m) => (
              <tr key={m.id}>
                <td>{m.full_name}</td>
                <td className="muted">{m.username}</td>
                <td>
                  {m.is_owner ? (
                    <span className="badge">Owner - full access</span>
                  ) : (
                    <>
                      <select value={m.template || ""} onChange={(e) => change(m, e.target.value)}>
                        <option value="">No template (no access)</option>
                        {templates.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                      </select>
                      {saved === m.id && <span className="saved"> ✓ saved</span>}
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
