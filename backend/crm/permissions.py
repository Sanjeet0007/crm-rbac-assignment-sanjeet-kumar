"""
Permission engine - the single place where "what may this user do?" is decided.

  owner            -> everything, all leads
  member+template  -> exactly what the template says
  member, no template / user without organisation -> nothing

The template is read from the database on EVERY request (nothing is cached between
requests), so editing a template changes access on the user's very next request.
"""
from rest_framework.permissions import BasePermission

ACTION_KEYS = [
    "can_view_leads",
    "can_create_leads",
    "can_edit_leads",
    "can_delete_leads",
    "can_export_leads",
    "can_assign_leads",
]
FIELD_KEYS = ["hide_email", "hide_phone"]

NO_ACCESS = {**{k: False for k in ACTION_KEYS}, "lead_visibility": "assigned", **{k: False for k in FIELD_KEYS}}
OWNER_ACCESS = {**{k: True for k in ACTION_KEYS}, "lead_visibility": "all", **{k: False for k in FIELD_KEYS}}


def get_permissions(user):
    if not user or not user.is_authenticated or user.organisation_id is None:
        return dict(NO_ACCESS)
    if user.is_owner:
        return dict(OWNER_ACCESS)
    template = user.template  # fresh DB read for this request's user object
    if template is None:
        return dict(NO_ACCESS)
    result = {k: getattr(template, k) for k in ACTION_KEYS + FIELD_KEYS}
    result["lead_visibility"] = template.lead_visibility
    return result


def request_permissions(request):
    """Compute once per request and reuse."""
    if not hasattr(request, "_crm_permissions"):
        request._crm_permissions = get_permissions(request.user)
    return request._crm_permissions


class IsOrgOwner(BasePermission):
    message = "Only the organisation owner can do this."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.organisation_id and user.is_owner)


class CanListTeam(BasePermission):
    """Owners manage the team; members who may assign leads can list teammates to pick from."""

    message = "You are not allowed to list team members."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.organisation_id):
            return False
        return user.is_owner or request_permissions(request)["can_assign_leads"]


class LeadPermission(BasePermission):
    """Maps each LeadViewSet action to the permission it needs. Unknown actions are denied."""

    message = "Your permission template does not allow this action."
    ACTION_TO_PERMISSION = {
        "list": "can_view_leads",
        "retrieve": "can_view_leads",
        "create": "can_create_leads",
        "update": "can_edit_leads",
        "partial_update": "can_edit_leads",
        "destroy": "can_delete_leads",
        "export": "can_export_leads",
        "assign": "can_assign_leads",
    }

    def has_permission(self, request, view):
        needed = self.ACTION_TO_PERMISSION.get(getattr(view, "action", None))
        if needed is None:
            return False  # deny by default
        return bool(request_permissions(request).get(needed))
