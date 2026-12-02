# CRM Roles & Permission Management System

A small multi-tenant CRM where **each organisation designs its own permission templates** (no code changes needed) and assigns them to team members. Built to demonstrate backend-enforced RBAC, tenant isolation and record-level access.

**Stack:** Python 3 · Django 5 · Django REST Framework · MySQL 8 · React 18 (Vite)
*(Stack note: the brief prefers Node/TypeScript/PostgreSQL. I chose Django + DRF + MySQL because it is the stack I'm strongest in, and its ORM, auth and test tooling let me spend my time on the permission design, which is the point of the assignment.)*

---

## 1. What it does

| Requirement | How it is met |
|---|---|
| Multi-tenant organisations | `Organisation` table; every user, template and lead carries an organisation. |
| Owner + team members | `Organisation.owner` (OneToOne). Owner has full access and manages templates & team. |
| Configurable permission templates | `PermissionTemplate` rows created/edited/deleted by the owner in the UI (or API). |
| Assign templates to users | Team page → `PATCH /api/team/<id>/` (owner only, template must be in the same org). |
| Changes apply on next request | Permissions are read from the DB on **every** request. Nothing cached. |
| Lead module | List + search + filter + paginate, create, edit, delete, assign, CSV export. |
| Record-level access | `lead_visibility = assigned | all`, enforced in one queryset (`LeadViewSet.get_queryset`). |
| Field-level permissions (bonus) | `hide_email`, `hide_phone` - masked server-side, not searchable, left out of CSV. |
| Automated tests (bonus) | 21 API tests in `backend/crm/tests.py`. |

## 2. Run it locally

### Prerequisites
Python 3.10+, Node 18+, MySQL 8 running locally.

### Backend
```bash
# 1) create the database
mysql -u root -p -e "CREATE DATABASE crm_rbac CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

# 2) install and configure
cd backend
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # Windows: copy .env.example .env   -> then put your MySQL password in .env

# 3) create tables + demo data
python manage.py makemigrations crm  # generates crm/migrations/0001_initial.py  (commit this file!)
python manage.py migrate
python manage.py seed_demo

# 4) start the API on http://127.0.0.1:8000
python manage.py runserver
```
No MySQL handy? Set `DB_ENGINE=sqlite` in `.env` to try it instantly.

### Frontend (second terminal)
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173  (proxies /api to Django)
```

### Demo logins - password for all: `Demo@12345`
| Organisation | Username | Template | What to notice |
|---|---|---|---|
| Acme Corp | `acme_owner` | Owner | Full access; sees *Permission templates* and *Team* tabs |
| Acme Corp | `acme_junior` | Junior Caller | Assigned leads only, no create/delete/export, **email hidden** |
| Acme Corp | `acme_senior` | Senior Caller | Assigned leads only, can create |
| Acme Corp | `acme_manager` | Manager | All leads, delete, export, assign |
| Globex Industries | `globex_owner` | Owner | A completely separate tenant |
| Globex Industries | `globex_agent` | Junior Caller | Cannot see anything from Acme |

### Tests
```bash
cd backend
python manage.py test                     # MySQL (user needs rights to create test_crm_rbac)
DB_ENGINE=sqlite python manage.py test    # Windows PowerShell:  $env:DB_ENGINE="sqlite"; python manage.py test
```

## 3. Architecture

```
React (Vite)  ──fetch + Token header──▶  Django REST API  ──ORM──▶  MySQL
  hides buttons (UX only)                 DECIDES everything
```
* `backend/crm/models.py` - Organisation, PermissionTemplate, User, Lead.
* `backend/crm/permissions.py` - **the permission engine** (`get_permissions`) + DRF permission classes.
* `backend/crm/views.py` - API. `LeadViewSet.get_queryset` is the single choke-point for tenant + record-level filtering.
* `backend/crm/serializers.py` - validation, tenant-scoped relation fields, field-level masking.
* `frontend/src/pages` - Leads, Templates (with a comparison matrix), Team, Security demo.

### Data model
```
Organisation 1─* User            (User.organisation)
Organisation 1─1 User            (Organisation.owner)
Organisation 1─* PermissionTemplate
PermissionTemplate 1─* User      (User.template, SET NULL on delete)
Organisation 1─* Lead *─1 User   (Lead.assigned_to)
```
Permissions are **typed boolean columns** on the template (not a JSON blob or free-text codes): the database enforces the shape, the admin screen is trivial, and a migration is needed only when a *new kind* of permission is invented, never for a new *template*.

### Permission resolution (per request)
```
owner                      → everything, all leads
member with template       → exactly what the template says
member without template    → nothing
```

## 4. API

| Method & path | Who | Notes |
|---|---|---|
| `POST /api/auth/login/` | anyone | returns `{token, me}` |
| `GET /api/auth/me/` · `POST /api/auth/logout/` | logged in | `me` includes effective permissions |
| `GET /api/leads/?search=&status=&page=` | `can_view_leads` | scoped by org + visibility |
| `POST /api/leads/` | `can_create_leads` | org & creator set by server; auto-assigned to creator when visibility is *assigned* |
| `GET/PATCH/PUT /api/leads/<id>/` | view / `can_edit_leads` | `404` if not visible to you |
| `DELETE /api/leads/<id>/` | `can_delete_leads` | |
| `POST /api/leads/<id>/assign/` | `can_assign_leads` | body `{assigned_to: <user id>|null}` - same org only |
| `GET /api/leads/export/` | `can_export_leads` | CSV; same visibility/search/field masks as the list |
| `GET/POST /api/templates/`, `GET/PATCH/DELETE /api/templates/<id>/` | owner | delete blocked (`409`) while in use |
| `GET /api/team/` | owner (full) · `can_assign_leads` (id + name only) | |
| `PATCH /api/team/<id>/` | owner | only `template` is writable |

## 5. Security checklist - how each requirement is satisfied

| Requirement | Implementation | Test |
|---|---|---|
| Enforced on backend, not just hidden in the UI | `LeadPermission` maps each action to a permission; unknown actions are denied. | `test_junior_is_blocked_from_unauthorised_actions` |
| No cross-organisation access | Every queryset filters `organisation_id = request.user.organisation_id`. IDs from other orgs return **404** (not 403) so existence doesn't leak. | `test_cross_tenant_access_is_impossible` |
| Cross-tenant references | `OrgUserField` / `OrgTemplateField` only accept objects from the caller's organisation. `User.save()` also refuses a foreign template. | `test_cannot_assign_lead_to_user_of_another_org`, `test_cannot_assign_foreign_template` |
| No self-escalation | Templates and team endpoints are owner-only; `is_owner`/`organisation` are never writable through the API. | `test_user_cannot_grant_themselves_permissions` |
| Client can't choose organisation | `organisation` and `created_by` are set by the server in `perform_create`. | - |
| Hidden fields can't leak by side-channels | Masked in output, excluded from search, excluded from CSV, can't be overwritten blind. | `test_hidden_fields_are_masked_and_not_searchable` |
| CSV formula injection | Cells starting with `= + - @` are prefixed with `'` (phone numbers are left intact). | `test_export_respects_...` |
| Secrets | `.env` is git-ignored; `.env.example` is committed. | - |

## 6. Research → decisions (summary)
I studied Zoho CRM, Salesforce, HubSpot, Pipedrive and TeleCRM. The recurring pattern: **separate "what can you do" (actions) from "which records can you see" (visibility)**, and keep both as configuration.

| Finding | Where it influenced this project |
|---|---|
| Pipedrive: *permission sets* = what you can **do**, *visibility groups* = what you can **see** | Template has action booleans **and** a separate `lead_visibility` |
| HubSpot: View / Edit / Delete scoped to *All* vs *own* records; separate Export permission | Same shape; export is its own permission |
| Salesforce: restrictive default, then open up (org-wide defaults, sharing rules) | No template = no access; visibility defaults to *assigned* |
| Salesforce & Zoho: field-level security is part of the model | `hide_email` / `hide_phone` |
| TeleCRM: template edits apply to everyone using it; every action is auditable | Live template lookup; audit log listed as a next step |
| Zoho: hierarchy-based visibility (roles/subordinates) | Out of scope; listed as a next step |

(Full write-up is in the separate research document.)

## 7. Decisions & trade-offs
* **Row-level multi-tenancy (shared schema + `organisation_id`)** rather than schema-per-tenant or database-per-tenant: simplest to run and reason about; isolation relies on discipline, which is why every queryset goes through one tenant-filtered base query and is covered by tests.
* **One template per user** (like Pipedrive). Salesforce-style *stacking* of several permission sets is more flexible but harder to explain and audit.
* **Token auth in `localStorage`** for simplicity. Trade-off: readable by injected JavaScript (XSS). In production I'd use httpOnly cookies + CSRF or short-lived tokens.
* **404 vs 403:** an object you may not see is `404`; an *action* you may not perform on something you can see is `403`.
* **Template validity rule:** edit/delete/export/assign require *View leads* - otherwise they'd be meaningless combinations.

## 8. Known limitations / next steps
Token expiry & rate-limiting on login · audit log of permission changes and exports · hierarchy-based visibility ("my team's leads") · invitations/registration · several roles per user · deploy behind HTTPS.

## 9. Challenges, learnings & AI usage

### Research
I looked at how Zoho CRM, Salesforce, HubSpot, Pipedrive and TeleCRM handle access control. The main finding was that mature CRMs separate **what a user can do** (actions) from **which records they can see** (visibility). 

### Design challenges
- **Tenant isolation:** every query is built from a base queryset filtered by the user's organisation. The organisation comes from the logged-in user, never from request data. I return 404 (not 403) for records a user may not see, so existence isn't leaked.
- **Hidden fields leaking through side channels:** hiding email/phone in the API response wasn't enough, because users could still find a hidden phone number through search or CSV export. Hidden fields are now excluded from output, search and export, and can't be overwritten blind.
- **Creating a lead with "assigned only" visibility:** a creator would not see their own new lead, so it is auto-assigned to them when they can't assign leads.
- **Export consistency:** export reuses the list view's queryset, so it follows the same visibility, search and field masks. Cells that could run as spreadsheet formulas are neutralised.
- **Owner vs organisation relationship:** Organisation and User reference each other, so the owner link is nullable and the owner flag is derived rather than stored on the user.
- [ADD: any real problem you hit yourself, for example a setup, MySQL, migration or test issue, and how you solved it.]

### AI usage
I used Claude (Anthropic) for [ADD what you used it for: research, planning the data model, generating the initial backend/frontend code, tests, README]. I did not accept the output blindly. I [ADD what you actually did: read every file, ran the tests, changed X because Y, rejected Z]. For example, [ADD one concrete suggestion you questioned or changed, and why].

### What I verified myself
- I ran the automated tests (`python manage.py test`) and [ADD result].
- I tested as different users and confirmed that permissions differ, that editing a template changes access on the next request, and that direct API calls are blocked.

### Learnings
Backend enforcement matters more than hiding buttons; row-level tenant filtering is only safe if every query goes through one tenant-filtered base queryset; and visibility rules must be tested across every surface (list, detail, search, export).

