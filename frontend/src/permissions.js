// Display labels for the permission switches (the backend owns the real rules).
export const ACTION_PERMISSIONS = [
  { key: "can_view_leads", label: "View leads" },
  { key: "can_create_leads", label: "Create leads" },
  { key: "can_edit_leads", label: "Edit leads" },
  { key: "can_delete_leads", label: "Delete leads" },
  { key: "can_export_leads", label: "Export leads (CSV)" },
  { key: "can_assign_leads", label: "Assign leads" },
];

export const FIELD_PERMISSIONS = [
  { key: "hide_email", label: "Hide email address" },
  { key: "hide_phone", label: "Hide phone number" },
];

export const VISIBILITY_OPTIONS = [
  { value: "assigned", label: "Assigned (only leads assigned to the user)" },
  { value: "all", label: "All (every lead in the organisation)" },
];

export const STATUSES = [
  { value: "new", label: "New" },
  { value: "contacted", label: "Contacted" },
  { value: "qualified", label: "Qualified" },
  { value: "won", label: "Won" },
  { value: "lost", label: "Lost" },
];
