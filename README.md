# CollabDocs

CollabDocs is a Django REST Framework backend for collaborative documents. This
Person 1 implementation provides user registration and JWT authentication,
workspace management, and role-based workspace membership. The documents,
comments, and tags apps remain separate integration points.

## Technology

- Python 3.13+
- Django 6.1
- Django REST Framework
- SimpleJWT
- PostgreSQL (SQLite is used only when `DB_NAME` is not configured)

## Setup

Install PostgreSQL and create a database and user, then from the repository
root run these Windows PowerShell commands:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set a private `SECRET_KEY`, `DEBUG=False` for deployments, and
the PostgreSQL database credentials. The application reads `SECRET_KEY`,
`DEBUG`, `ALLOWED_HOSTS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and
`DB_PORT` from that file. If `DB_NAME` is absent, settings use the local
`db.sqlite3` database for development and tests. Never commit `.env`.

Apply migrations and run the development server:

```powershell
python manage.py migrate
python manage.py runserver
```

Run checks and tests:

```powershell
python manage.py check
python manage.py test
```

## Authentication

Register an account with `POST /api/users/`:

```json
{
  "username": "alex",
  "email": "alex@example.com",
  "first_name": "Alex",
  "last_name": "Example",
  "password": "a-strong-password"
}
```

Passwords are hashed by Django and never returned. Email uniqueness is
case-insensitive. Obtain JWT access and refresh tokens with `POST /api/login/`:

```json
{
  "username": "alex",
  "password": "a-strong-password"
}
```

Send the access token on protected requests:

```text
Authorization: Bearer <access>
```

Refresh an access token with `POST /api/token/refresh/` and
`{"refresh": "<refresh>"}`. `GET /api/users/me/` retrieves the current profile;
`PATCH /api/users/me/` updates its email, first name, and/or last name.

## API endpoints

All routes below are prefixed with `/api`.

| Method | Route | Access / purpose |
|---|---|---|
| POST | `/users/` | Public registration |
| POST | `/login/` | Public JWT login |
| POST | `/token/refresh/` | Public JWT refresh |
| GET, PATCH | `/users/me/` | Authenticated current-user profile |
| GET, POST | `/workspaces/` | List accessible workspaces / create one |
| GET, PUT, PATCH, DELETE | `/workspaces/{id}/` | Read or administer a workspace |
| POST | `/workspaces/{id}/members/` | Admin adds an editor or viewer |
| GET | `/workspaces/{id}/members/list/` | Any member lists workspace members |
| DELETE | `/workspaces/{id}/members/{user_id}/` | Admin removes a non-owner member |

Workspace list filters can be combined:

- `name`: case-insensitive substring, e.g. `?name=research`
- `is_active`: `true` or `false`
- `created_after`: inclusive ISO-8601 datetime
- `created_before`: inclusive ISO-8601 datetime

Workspace names must contain at least three non-whitespace characters.
Clients cannot set the workspace owner. Creating a workspace also creates its
owner's ADMIN membership in the same database transaction. If either insert
fails, neither record is persisted.

Adding a member accepts a user UUID and a role:

```json
{
  "user_id": "00000000-0000-0000-0000-000000000000",
  "role": "editor"
}
```

Roles accepted by this endpoint are `editor` and `viewer`. The owner is made
`admin` automatically and cannot be removed. Duplicate memberships return
HTTP 409.

### Workspace role permissions

| Operation | ADMIN | EDITOR | VIEWER |
|---|---:|---:|---:|
| View workspace and members | Yes | Yes | Yes |
| Update or delete workspace | Yes | No | No |
| Add or remove members | Yes | No | No |
| Promote self or another user to ADMIN through the API | No | No | No |

Non-members cannot access workspace details. Workspace lists only include
workspaces owned by or joined by the authenticated user. `IsWorkspaceMember`
and `IsWorkspaceAdmin` are reusable in other apps, including document
permissions.

## Integrating other apps

Use the configured user model reference in foreign keys rather than directly
importing Django's default user:

```python
from django.conf import settings
from django.db import models

owner = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    on_delete=models.CASCADE,
)
```

For code that needs the User model at runtime, use
`django.contrib.auth.get_user_model()`. Other modules can import
`Workspace` and `WorkspaceMember` from `workspaces.models`. Workspace membership
uses the `workspace_memberships` reverse relation on a user and the `members`
reverse relation on a workspace.

## Postman

Import `postman_collection.json` into Postman. Set `base_url` to
`http://127.0.0.1:8000`; use the collection's login request to save token
variables. Registration and workspace creation save generated `user_id` and
`workspace_id` values for subsequent requests.
