"""Run with:  python manage.py test           (needs MySQL privileges to create a test database)
         or:  DB_ENGINE=sqlite python manage.py test      (Windows PowerShell: $env:DB_ENGINE="sqlite")
"""
from rest_framework.test import APIClient, APITestCase

from .models import Lead, Organisation, PermissionTemplate, User

PASSWORD = "Test@12345"


class RbacTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a = Organisation.objects.create(name="Org A")
        cls.org_b = Organisation.objects.create(name="Org B")

        def tpl(org, name, **kw):
            return PermissionTemplate.objects.create(organisation=org, name=name, **kw)

        cls.junior_tpl = tpl(cls.org_a, "Junior", can_view_leads=True, can_edit_leads=True, lead_visibility="assigned")
        cls.manager_tpl = tpl(
            cls.org_a, "Manager", can_view_leads=True, can_create_leads=True, can_edit_leads=True,
            can_delete_leads=True, can_export_leads=True, can_assign_leads=True, lead_visibility="all",
        )
        cls.b_tpl = tpl(cls.org_b, "B-Template", can_view_leads=True, lead_visibility="all")

        def user(name, org, template=None):
            return User.objects.create_user(username=name, password=PASSWORD, organisation=org, template=template)

        cls.owner_a = user("owner_a", cls.org_a)
        cls.junior = user("junior", cls.org_a, cls.junior_tpl)
        cls.manager = user("manager", cls.org_a, cls.manager_tpl)
        cls.owner_b = user("owner_b", cls.org_b)
        cls.org_a.owner = cls.owner_a
        cls.org_a.save()
        cls.org_b.owner = cls.owner_b
        cls.org_b.save()

        cls.lead_junior = Lead.objects.create(organisation=cls.org_a, name="Mine", email="mine@x.com", phone="+91 99999 11111", assigned_to=cls.junior)
        cls.lead_other = Lead.objects.create(organisation=cls.org_a, name="Someone Else", assigned_to=cls.manager)
        cls.lead_unassigned = Lead.objects.create(organisation=cls.org_a, name="Nobody")
        cls.lead_b = Lead.objects.create(organisation=cls.org_b, name="Other Tenant", assigned_to=cls.owner_b)

    # helper: log in through the real endpoint so a fresh user object is loaded on each request
    def login(self, username):
        client = APIClient()
        res = client.post("/api/auth/login/", {"username": username, "password": PASSWORD}, format="json")
        self.assertEqual(res.status_code, 200, res.content)
        client.credentials(HTTP_AUTHORIZATION="Token " + res.data["token"])
        return client

    # ---- authentication
    def test_unauthenticated_requests_are_rejected(self):
        self.assertEqual(APIClient().get("/api/leads/").status_code, 401)

    def test_bad_login(self):
        res = APIClient().post("/api/auth/login/", {"username": "junior", "password": "wrong"}, format="json")
        self.assertEqual(res.status_code, 401)

    # ---- record-level access
    def test_assigned_visibility_vs_all_visibility(self):
        junior_ids = {r["id"] for r in self.login("junior").get("/api/leads/").data["results"]}
        self.assertEqual(junior_ids, {self.lead_junior.id})
        manager_ids = {r["id"] for r in self.login("manager").get("/api/leads/").data["results"]}
        self.assertEqual(manager_ids, {self.lead_junior.id, self.lead_other.id, self.lead_unassigned.id})

    def test_junior_cannot_open_lead_that_is_not_assigned(self):
        self.assertEqual(self.login("junior").get(f"/api/leads/{self.lead_other.id}/").status_code, 404)

    # ---- tenant isolation
    def test_cross_tenant_access_is_impossible(self):
        for who in ("manager", "owner_a"):
            c = self.login(who)
            self.assertEqual(c.get(f"/api/leads/{self.lead_b.id}/").status_code, 404)
            self.assertEqual(c.patch(f"/api/leads/{self.lead_b.id}/", {"name": "hacked"}, format="json").status_code, 404)
            self.assertEqual(c.delete(f"/api/leads/{self.lead_b.id}/").status_code, 404)
            ids = {r["id"] for r in c.get("/api/leads/").data["results"]}
            self.assertNotIn(self.lead_b.id, ids)
        self.lead_b.refresh_from_db()
        self.assertEqual(self.lead_b.name, "Other Tenant")

    def test_cannot_assign_lead_to_user_of_another_org(self):
        res = self.login("manager").post(f"/api/leads/{self.lead_other.id}/assign/", {"assigned_to": self.owner_b.id}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_cannot_assign_foreign_template(self):
        res = self.login("owner_a").patch(f"/api/team/{self.junior.id}/", {"template": self.b_tpl.id}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_owner_cannot_touch_other_org_templates_or_users(self):
        c = self.login("owner_a")
        self.assertEqual(c.get(f"/api/templates/{self.b_tpl.id}/").status_code, 404)
        self.assertEqual(c.patch(f"/api/team/{self.owner_b.id}/", {"template": self.junior_tpl.id}, format="json").status_code, 404)

    # ---- action permissions (direct API calls, no UI involved)
    def test_junior_is_blocked_from_unauthorised_actions(self):
        c = self.login("junior")
        self.assertEqual(c.post("/api/leads/", {"name": "x"}, format="json").status_code, 403)
        self.assertEqual(c.delete(f"/api/leads/{self.lead_junior.id}/").status_code, 403)
        self.assertEqual(c.get("/api/leads/export/").status_code, 403)
        self.assertEqual(c.post(f"/api/leads/{self.lead_junior.id}/assign/", {"assigned_to": self.manager.id}, format="json").status_code, 403)
        self.assertEqual(c.patch(f"/api/leads/{self.lead_junior.id}/", {"name": "Edited"}, format="json").status_code, 200)

    def test_cannot_set_assignee_via_edit_without_assign_permission(self):
        res = self.login("junior").patch(f"/api/leads/{self.lead_junior.id}/", {"assigned_to": self.manager.id}, format="json")
        self.assertEqual(res.status_code, 403)

    # ---- privilege escalation
    def test_user_cannot_grant_themselves_permissions(self):
        c = self.login("junior")
        self.assertEqual(c.patch(f"/api/team/{self.junior.id}/", {"template": self.manager_tpl.id}, format="json").status_code, 403)
        self.assertEqual(c.patch(f"/api/templates/{self.junior_tpl.id}/", {"can_delete_leads": True}, format="json").status_code, 403)
        self.assertEqual(c.post("/api/templates/", {"name": "God"}, format="json").status_code, 403)
        self.assertEqual(c.get("/api/templates/").status_code, 403)
        self.junior.refresh_from_db()
        self.assertEqual(self.junior.template_id, self.junior_tpl.id)

    def test_manager_cannot_manage_templates(self):
        self.assertEqual(self.login("manager").get("/api/templates/").status_code, 403)

    # ---- templates are live
    def test_template_change_applies_on_next_request(self):
        junior = self.login("junior")
        self.assertEqual(junior.post("/api/leads/", {"name": "New"}, format="json").status_code, 403)
        owner = self.login("owner_a")
        res = owner.patch(f"/api/templates/{self.junior_tpl.id}/", {"can_create_leads": True}, format="json")
        self.assertEqual(res.status_code, 200, res.content)
        created = junior.post("/api/leads/", {"name": "New"}, format="json")  # same token, same client
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(created.data["assigned_to"], self.junior.id)  # auto-assigned so the creator can see it

    def test_switching_template_changes_visibility(self):
        owner = self.login("owner_a")
        owner.patch(f"/api/team/{self.junior.id}/", {"template": self.manager_tpl.id}, format="json")
        self.assertEqual(len(self.login("junior").get("/api/leads/").data["results"]), 3)

    def test_user_without_template_has_no_access(self):
        self.login("owner_a").patch(f"/api/team/{self.junior.id}/", {"template": None}, format="json")
        self.assertEqual(self.login("junior").get("/api/leads/").status_code, 403)

    def test_template_validation_and_in_use_protection(self):
        owner = self.login("owner_a")
        bad = owner.post("/api/templates/", {"name": "Broken", "can_delete_leads": True, "can_view_leads": False}, format="json")
        self.assertEqual(bad.status_code, 400)
        dup = owner.post("/api/templates/", {"name": "junior"}, format="json")
        self.assertEqual(dup.status_code, 400)
        self.assertEqual(owner.delete(f"/api/templates/{self.junior_tpl.id}/").status_code, 409)
        ok = owner.post("/api/templates/", {"name": "Intern", "can_view_leads": True}, format="json")
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(owner.delete(f"/api/templates/{ok.data['id']}/").status_code, 204)

    # ---- team endpoint
    def test_team_list_access(self):
        self.assertEqual(self.login("junior").get("/api/team/").status_code, 403)
        brief = self.login("manager").get("/api/team/")  # manager may assign -> brief list only
        self.assertEqual(brief.status_code, 200)
        self.assertEqual(set(brief.data[0].keys()), {"id", "full_name"})
        self.assertEqual(len(self.login("owner_a").get("/api/team/").data), 3)

    def test_owner_template_cannot_be_changed(self):
        res = self.login("owner_a").patch(f"/api/team/{self.owner_a.id}/", {"template": self.junior_tpl.id}, format="json")
        self.assertEqual(res.status_code, 400)

    # ---- field-level permissions
    def test_hidden_fields_are_masked_and_not_searchable(self):
        self.junior_tpl.hide_phone = True
        self.junior_tpl.save()
        c = self.login("junior")
        row = c.get("/api/leads/").data["results"][0]
        self.assertIsNone(row["phone"])
        self.assertEqual(row["email"], "mine@x.com")
        self.assertEqual(len(c.get("/api/leads/?search=99999").data["results"]), 0)  # cannot probe the hidden phone
        self.assertEqual(c.patch(f"/api/leads/{self.lead_junior.id}/", {"phone": "1"}, format="json").status_code, 403)

    # ---- export
    def test_export_respects_visibility_hidden_fields_and_formula_injection(self):
        Lead.objects.create(organisation=self.org_a, name="=HYPERLINK(\"http://evil\")", phone="+91 98765 43210", assigned_to=self.manager)
        self.manager_tpl.hide_email = True
        self.manager_tpl.save()
        res = self.login("manager").get("/api/leads/export/")
        self.assertEqual(res.status_code, 200)
        body = res["Content-Type"] + res.content.decode()
        self.assertIn("text/csv", body)
        self.assertNotIn("Email", body)
        self.assertNotIn("Other Tenant", body)
        self.assertIn("'=HYPERLINK", body)
        self.assertIn("+91 98765 43210", body)  # real phone numbers are not mangled

    def test_search_and_pagination_shape(self):
        res = self.login("manager").get("/api/leads/?search=nobody")
        self.assertEqual(res.data["count"], 1)
