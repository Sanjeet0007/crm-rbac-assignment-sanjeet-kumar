from django.contrib.auth.models import AbstractUser
from django.db import models


class Organisation(models.Model):
    name = models.CharField(max_length=120, unique=True)
    owner = models.OneToOneField(
        "crm.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="owned_organisation",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class PermissionTemplate(models.Model):
    """A reusable bundle of permissions. Stored as data, so no code change is needed to add one."""

    VISIBILITY_ASSIGNED = "assigned"
    VISIBILITY_ALL = "all"
    VISIBILITY_CHOICES = [
        (VISIBILITY_ASSIGNED, "Only leads assigned to me"),
        (VISIBILITY_ALL, "All leads in my organisation"),
    ]

    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="templates")
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)

    # Action permissions
    can_view_leads = models.BooleanField(default=False)
    can_create_leads = models.BooleanField(default=False)
    can_edit_leads = models.BooleanField(default=False)
    can_delete_leads = models.BooleanField(default=False)
    can_export_leads = models.BooleanField(default=False)
    can_assign_leads = models.BooleanField(default=False)

    lead_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=VISIBILITY_ASSIGNED)

    
    hide_email = models.BooleanField(default=False)
    hide_phone = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("organisation", "name")]
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.organisation.name})"


class User(AbstractUser):
    organisation = models.ForeignKey(Organisation, null=True, blank=True, on_delete=models.CASCADE, related_name="members")
    template = models.ForeignKey(PermissionTemplate, null=True, blank=True, on_delete=models.SET_NULL, related_name="members")

    @property
    def is_owner(self):
        return self.organisation_id is not None and self.organisation.owner_id == self.pk

    def save(self, *args, **kwargs):
        # Defence in depth: a user can never hold a template that belongs to another organisation.
        if self.template_id and self.template.organisation_id != self.organisation_id:
            raise ValueError("Template belongs to a different organisation.")
        super().save(*args, **kwargs)

    def display_name(self):
        return self.get_full_name() or self.username


class Lead(models.Model):
    STATUS_CHOICES = [
        ("new", "New"),
        ("contacted", "Contacted"),
        ("qualified", "Qualified"),
        ("won", "Won"),
        ("lost", "Lost"),
    ]

    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="leads")
    name = models.CharField(max_length=150)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    company = models.CharField(max_length=150, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="new")
    assigned_to = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_leads")
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_leads")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["organisation", "assigned_to"])]

    def __str__(self):
        return self.name
