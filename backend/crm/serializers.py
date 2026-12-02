from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from .models import Lead, PermissionTemplate, User
from .permissions import request_permissions


# ---------- tenant-scoped relation fields ----------
# The choices a client may submit are limited to the caller's own organisation, so an id from
# another organisation is rejected as "invalid" (it does not even reveal that it exists).
class OrgUserField(serializers.PrimaryKeyRelatedField):
    def get_queryset(self):
        request = self.context["request"]
        return User.objects.filter(organisation_id=request.user.organisation_id, is_active=True)


class OrgTemplateField(serializers.PrimaryKeyRelatedField):
    def get_queryset(self):
        request = self.context["request"]
        return PermissionTemplate.objects.filter(organisation_id=request.user.organisation_id)


# ---------- leads ----------
class LeadSerializer(serializers.ModelSerializer):
    assigned_to = OrgUserField(required=False, allow_null=True)
    assigned_to_name = serializers.SerializerMethodField()

    class Meta:
        model = Lead
        fields = [
            "id", "name", "email", "phone", "company", "status",
            "assigned_to", "assigned_to_name", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_assigned_to_name(self, obj):
        return obj.assigned_to.display_name() if obj.assigned_to else None

    def _perms(self):
        return request_permissions(self.context["request"])

    def to_representation(self, instance):
        data = super().to_representation(instance)
        perms = self._perms()
        # Field-level permissions: the value never leaves the server for users who may not see it.
        if perms["hide_email"]:
            data["email"] = None
        if perms["hide_phone"]:
            data["phone"] = None
        return data

    def validate(self, attrs):
        perms = self._perms()
        if "assigned_to" in attrs and not perms["can_assign_leads"]:
            raise PermissionDenied("You do not have permission to assign leads.")
        if self.instance is not None:  # editing: do not allow overwriting values you cannot see
            for field, flag in (("email", "hide_email"), ("phone", "hide_phone")):
                if field in attrs and perms[flag]:
                    raise PermissionDenied(f"You do not have permission to change the {field} field.")
        return attrs


class AssignSerializer(serializers.Serializer):
    assigned_to = OrgUserField(allow_null=True)


# ---------- permission templates ----------
class PermissionTemplateSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = PermissionTemplate
        fields = [
            "id", "name", "description",
            "can_view_leads", "can_create_leads", "can_edit_leads",
            "can_delete_leads", "can_export_leads", "can_assign_leads",
            "lead_visibility", "hide_email", "hide_phone",
            "member_count", "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]

    def get_member_count(self, obj):
        return obj.members.count()

    def validate_name(self, value):
        value = value.strip()
        org_id = self.context["request"].user.organisation_id
        clash = PermissionTemplate.objects.filter(organisation_id=org_id, name__iexact=value)
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("You already have a template with this name.")
        return value

    def validate(self, attrs):
        # Sensible rule: every action that works on a lead needs the "view" permission too.
        merged = {k: attrs.get(k, getattr(self.instance, k, False)) for k in (
            "can_view_leads", "can_edit_leads", "can_delete_leads", "can_export_leads", "can_assign_leads")}
        if not merged["can_view_leads"] and any(
            merged[k] for k in ("can_edit_leads", "can_delete_leads", "can_export_leads", "can_assign_leads")
        ):
            raise serializers.ValidationError(
                "Edit, delete, export and assign require 'View leads' to be enabled."
            )
        return attrs


# ---------- team ----------
class TeamMemberSerializer(serializers.ModelSerializer):
    """Full view for the owner. The ONLY writable field is `template`."""

    template = OrgTemplateField(allow_null=True, required=False)
    template_name = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "full_name", "email", "is_owner", "template", "template_name"]
        read_only_fields = ["id", "username", "email"]

    def get_template_name(self, obj):
        return obj.template.name if obj.template else None

    def get_full_name(self, obj):
        return obj.display_name()

    def get_is_owner(self, obj):
        return obj.is_owner

    def validate(self, attrs):
        if self.instance is not None and self.instance.is_owner:
            raise serializers.ValidationError("The owner always has full access; a template cannot be assigned.")
        return attrs


class MemberBriefSerializer(serializers.ModelSerializer):
    """Minimal view for non-owners who may assign leads (just enough for a dropdown)."""

    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "full_name"]

    def get_full_name(self, obj):
        return obj.display_name()
