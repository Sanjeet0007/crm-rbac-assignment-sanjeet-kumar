"""Creates two independent demo organisations with owners, permission templates, users and leads.

Run:  python manage.py seed_demo          (safe to run again - it updates instead of duplicating)
      python manage.py seed_demo --reset  (wipes CRM data first)
"""
from itertools import cycle

from django.core.management.base import BaseCommand
from django.db import transaction

from crm.models import Lead, Organisation, PermissionTemplate, User

DEMO_PASSWORD = "Demo@12345"

TEMPLATES = {
    "Junior Caller": dict(
        description="Works only on assigned leads. Cannot create, delete or export. Email is hidden.",
        can_view_leads=True, can_create_leads=False, can_edit_leads=True,
        can_delete_leads=False, can_export_leads=False, can_assign_leads=False,
        lead_visibility="assigned", hide_email=True, hide_phone=False,
    ),
    "Senior Caller": dict(
        description="Assigned leads only, but may also create new leads.",
        can_view_leads=True, can_create_leads=True, can_edit_leads=True,
        can_delete_leads=False, can_export_leads=False, can_assign_leads=False,
        lead_visibility="assigned", hide_email=False, hide_phone=False,
    ),
    "Manager": dict(
        description="Sees every lead; can delete, export and assign.",
        can_view_leads=True, can_create_leads=True, can_edit_leads=True,
        can_delete_leads=True, can_export_leads=True, can_assign_leads=True,
        lead_visibility="all", hide_email=False, hide_phone=False,
    ),
}

ORGS = [
    {
        "name": "Acme Corp",
        "owner": ("acme_owner", "Asha", "Kapoor"),
        "members": [
            ("acme_junior", "Priya", "Singh", "Junior Caller"),
            ("acme_senior", "Rahul", "Verma", "Senior Caller"),
            ("acme_manager", "Meera", "Nair", "Manager"),
        ],
        "lead_count": 24,
    },
    {
        "name": "Globex Industries",
        "owner": ("globex_owner", "Gaurav", "Mehta"),
        "members": [("globex_agent", "Sam", "Daniels", "Junior Caller")],
        "lead_count": 10,
    },
]

FIRST = ["Aarav", "Diya", "Kabir", "Ishita", "Vihaan", "Ananya", "Arjun", "Saanvi", "Reyansh", "Kiara", "Dev", "Myra"]
LAST = ["Sharma", "Gupta", "Iyer", "Reddy", "Khan", "Joshi", "Bose", "Malhotra", "Chopra", "Patel"]
COMPANIES = ["Zenith Tech", "BlueOrbit", "Pixel Labs", "GreenLeaf Foods", "Nimbus Cloud", "Orion Logistics", "Sunrise Retail"]
STATUSES = ["new", "contacted", "qualified", "won", "lost"]


class Command(BaseCommand):
    help = "Seed demo organisations, templates, users and leads."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing CRM data first.")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            Lead.objects.all().delete()
            User.objects.filter(organisation__isnull=False).delete()
            PermissionTemplate.objects.all().delete()
            Organisation.objects.all().delete()

        for org_def in ORGS:
            org, _ = Organisation.objects.get_or_create(name=org_def["name"])

            templates = {}
            for name, fields in TEMPLATES.items():
                templates[name], _ = PermissionTemplate.objects.update_or_create(
                    organisation=org, name=name, defaults=fields
                )

            username, first, last = org_def["owner"]
            owner = self._user(org, username, first, last, template=None)
            org.owner = owner
            org.save(update_fields=["owner"])

            members = [owner]
            for username, first, last, tpl in org_def["members"]:
                members.append(self._user(org, username, first, last, template=templates[tpl]))

            if not Lead.objects.filter(organisation=org).exists():
                assignees = cycle([m for m in members[1:]] + [None])
                for i in range(org_def["lead_count"]):
                    f, l = FIRST[i % len(FIRST)], LAST[(i * 3) % len(LAST)]
                    Lead.objects.create(
                        organisation=org,
                        name=f"{f} {l}",
                        email=f"{f.lower()}.{l.lower()}@example.com",
                        phone=f"+91 98{i:02d}0 {10000 + i * 137:05d}",
                        company=COMPANIES[i % len(COMPANIES)],
                        status=STATUSES[i % len(STATUSES)],
                        assigned_to=next(assignees),
                        created_by=owner,
                    )
            self.stdout.write(self.style.SUCCESS(f"Seeded {org.name}"))

        self.stdout.write("\nDemo logins (password for all: %s)" % DEMO_PASSWORD)
        for org_def in ORGS:
            self.stdout.write(f"  {org_def['name']}")
            self.stdout.write(f"    {org_def['owner'][0]:14} owner")
            for m in org_def["members"]:
                self.stdout.write(f"    {m[0]:14} {m[3]}")

    def _user(self, org, username, first, last, template):
        user, _ = User.objects.get_or_create(username=username, defaults={"organisation": org})
        user.organisation = org
        user.first_name, user.last_name = first, last
        user.email = f"{username}@example.com"
        user.template = template
        user.set_password(DEMO_PASSWORD)
        user.save()
        return user
