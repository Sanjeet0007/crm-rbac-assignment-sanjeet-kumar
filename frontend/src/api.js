// Tiny fetch wrapper. All authorisation decisions are made by the Django backend;
// this file only attaches the token and turns errors into readable messages.
const BASE = "/api";

export function getToken() {
  return localStorage.getItem("token");
}
export function setToken(token) {
  if (token) localStorage.setItem("token", token);
  else localStorage.removeItem("token");
}

export class ApiError extends Error {
  constructor(status, data) {
    super(errorMessage(data) || `Request failed (${status})`);
    this.status = status;
    this.data = data;
  }
}

// DRF returns {detail: "..."} or {field: ["msg"]} or ["msg"] - flatten them all.
export function errorMessage(data) {
  if (!data) return "";
  if (typeof data === "string") return data;
  if (Array.isArray(data)) return data.map(errorMessage).join(" ");
  if (data.detail) return String(data.detail);
  return Object.entries(data)
    .map(([k, v]) => `${k === "non_field_errors" ? "" : k + ": "}${errorMessage(v)}`)
    .join(" | ");
}

export async function request(path, { method = "GET", body, raw = false } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Token ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const res = await fetch(BASE + path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (raw) return res; // caller handles it (CSV download, security demo)
  if (res.status === 204) return null;
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* empty body */
  }
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

export const api = {
  login: (username, password) => request("/auth/login/", { method: "POST", body: { username, password } }),
  logout: () => request("/auth/logout/", { method: "POST" }),
  me: () => request("/auth/me/"),

  leads: (params) => request(`/leads/?${new URLSearchParams(params)}`),
  createLead: (body) => request("/leads/", { method: "POST", body }),
  updateLead: (id, body) => request(`/leads/${id}/`, { method: "PATCH", body }),
  deleteLead: (id) => request(`/leads/${id}/`, { method: "DELETE" }),
  assignLead: (id, userId) => request(`/leads/${id}/assign/`, { method: "POST", body: { assigned_to: userId } }),
  exportLeads: (params) => request(`/leads/export/?${new URLSearchParams(params)}`, { raw: true }),

  templates: () => request("/templates/"),
  createTemplate: (body) => request("/templates/", { method: "POST", body }),
  updateTemplate: (id, body) => request(`/templates/${id}/`, { method: "PATCH", body }),
  deleteTemplate: (id) => request(`/templates/${id}/`, { method: "DELETE" }),

  team: () => request("/team/"),
  setMemberTemplate: (id, templateId) => request(`/team/${id}/`, { method: "PATCH", body: { template: templateId } }),
};



