from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Lead, Organisation, PermissionTemplate, User


@admin.register(User)
class CrmUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("CRM", {"fields": ("organisation", "template")}),)
    list_display = ("username", "organisation", "template", "is_staff")


admin.site.register(Organisation)
admin.site.register(PermissionTemplate)
admin.site.register(Lead)
