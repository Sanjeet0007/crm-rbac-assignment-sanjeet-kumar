import csv
import re

from django.contrib.auth import authenticate
from django.db.models import Q
from django.http import HttpResponse
from rest_framework import mixins, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Lead, PermissionTemplate, User
from .permissions import CanListTeam, IsOrgOwner, LeadPermission, get_permissions, request_permissions
from .serializers import (
    AssignSerializer,
    LeadSerializer,
    MemberBriefSerializer,
    PermissionTemplateSerializer,
    TeamMemberSerializer,
)


# ---------------------------------------------------------------- auth
def me_payload(user):
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.display_name(),
        "organisation": {"id": user.organisation_id, "name": user.organisation.name},
        "is_owner": user.is_owner,
        "template": user.template.name if user.template else None,
        "permissions": get_permissions(user),
    }


class LoginView(APIView):
    authentication_classes = []  # a stale/invalid token header must not block logging in
    permission_classes = [AllowAny]

    def post(self, request):
        user = authenticate(username=request.data.get("username", ""), password=request.data.get("password", ""))
        if user is None or not user.is_active:
            return Response({"detail": "Invalid username or password."}, status=status.HTTP_401_UNAUTHORIZED)
        if user.organisation_id is None:
            return Response({"detail": "This account does not belong to an organisation."}, status=status.HTTP_403_FORBIDDEN)
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "me": me_payload(user)})


class LogoutView(APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request):
        if request.user.organisation_id is None:
            return Response({"detail": "No organisation."}, status=status.HTTP_403_FORBIDDEN)
        return Response(me_payload(request.user))


# ---------------------------------------------------------------- leads
_PHONE_LIKE = re.compile(r"[+\-]?[\d\s().\-]+")


def csv_safe(value):
    """Neutralise CSV/Excel formula injection (a cell starting with = + - @ is executed as a formula)."""
    text = "" if value is None else str(value)
    if text and not _PHONE_LIKE.fullmatch(text) and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


class LeadViewSet(viewsets.ModelViewSet):
    serializer_class = LeadSerializer
    permission_classes = [IsAuthenticated, LeadPermission]

    # ---- record-level access lives here: this is the ONLY queryset the whole viewset uses ----
    def get_queryset(self):
        user = self.request.user
        perms = request_permissions(self.request)
        qs = Lead.objects.filter(organisation_id=user.organisation_id).select_related("assigned_to")  # tenant wall
        if not perms["can_view_leads"]:
            return qs.none()
        if perms["lead_visibility"] == "assigned":
            qs = qs.filter(assigned_to=user)
        return qs

    def filter_queryset(self, queryset):
        if self.action not in ("list", "export"):
            return queryset
        perms = request_permissions(self.request)
        params = self.request.query_params
        term = params.get("search", "").strip()
        if term:
            cond = Q(name__icontains=term) | Q(company__icontains=term)
            # Never let search reveal a hidden field (e.g. searching a phone number you may not see).
            if not perms["hide_email"]:
                cond |= Q(email__icontains=term)
            if not perms["hide_phone"]:
                cond |= Q(phone__icontains=term)
            queryset = queryset.filter(cond)
        lead_status = params.get("status", "").strip()
        if lead_status:
            queryset = queryset.filter(status=lead_status)
        return queryset

    def perform_create(self, serializer):
        user = self.request.user
        perms = request_permissions(self.request)
        extra = {"organisation": user.organisation, "created_by": user}  # never taken from client input
        if "assigned_to" not in serializer.validated_data and perms["lead_visibility"] == "assigned":
            extra["assigned_to"] = user  # otherwise the creator could not see their own new lead
        serializer.save(**extra)

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        lead = self.get_object()  # visibility + tenant scoped, so you cannot assign what you cannot see
        body = AssignSerializer(data=request.data, context=self.get_serializer_context())
        body.is_valid(raise_exception=True)
        lead.assigned_to = body.validated_data["assigned_to"]
        lead.save(update_fields=["assigned_to", "updated_at"])
        return Response(self.get_serializer(lead).data)

    @action(detail=False, methods=["get"])
    def export(self, request):
        perms = request_permissions(request)
        leads = self.filter_queryset(self.get_queryset())  # same visibility + search as the list view
        columns = [("ID", lambda l: l.id), ("Name", lambda l: l.name)]
        if not perms["hide_email"]:
            columns.append(("Email", lambda l: l.email))
        if not perms["hide_phone"]:
            columns.append(("Phone", lambda l: l.phone))
        columns += [
            ("Company", lambda l: l.company),
            ("Status", lambda l: l.get_status_display()),
            ("Assigned to", lambda l: l.assigned_to.display_name() if l.assigned_to else ""),
            ("Created at", lambda l: l.created_at.strftime("%Y-%m-%d %H:%M")),
        ]
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="leads.csv"'
        writer = csv.writer(response)
        writer.writerow([name for name, _ in columns])
        for lead in leads:
            writer.writerow([csv_safe(getter(lead)) for _, getter in columns])
        return response


# ---------------------------------------------------------------- permission templates (owner only)
class PermissionTemplateViewSet(viewsets.ModelViewSet):
    serializer_class = PermissionTemplateSerializer
    permission_classes = [IsAuthenticated, IsOrgOwner]
    pagination_class = None

    def get_queryset(self):
        return PermissionTemplate.objects.filter(organisation_id=self.request.user.organisation_id)

    def perform_create(self, serializer):
        serializer.save(organisation=self.request.user.organisation)

    def destroy(self, request, *args, **kwargs):
        template = self.get_object()
        if template.members.exists():
            return Response(
                {"detail": "This template is assigned to team members. Reassign them first."},
                status=status.HTTP_409_CONFLICT,
            )
        return super().destroy(request, *args, **kwargs)


# ---------------------------------------------------------------- team
class TeamViewSet(mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    pagination_class = None

    def get_permissions(self):
        if self.action == "list":
            return [IsAuthenticated(), CanListTeam()]
        return [IsAuthenticated(), IsOrgOwner()]  # changing anyone's template: owner only

    def get_queryset(self):
        return (
            User.objects.filter(organisation_id=self.request.user.organisation_id, is_active=True)
            .select_related("template", "organisation")
            .order_by("id")
        )

    def get_serializer_class(self):
        if self.action == "list" and not self.request.user.is_owner:
            return MemberBriefSerializer
        return TeamMemberSerializer
