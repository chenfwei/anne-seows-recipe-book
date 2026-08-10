# Anne Seow's Recipe Book

A private, mobile-friendly family recipe book with OCR scanning, optional AI structuring, and secure login for authorised family members only.

## Features

- Private login for family members (no public registration)
- Recipe library with search and categories
- Scan hardcopy recipes with OCR
- Optional AI-assisted structuring with human review
- Original recipe photographs preserved and served only to logged-in users
- Simple admin tools to add or disable family accounts

## Local development

### 1. Install dependencies

```powershell
cd anne-seows-recipe-book
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Configure environment variables

```powershell
copy .env.example .env
```

Edit `.env`:

```text
SECRET_KEY=your-long-random-secret
ADMIN_EMAIL=you@example.com
ADMIN_INITIAL_PASSWORD=choose-a-strong-temporary-password
OCR_API_KEY=your_ocr_space_key
AI_API_KEY=your_openai_key
```

Generate a secret key:

```powershell
.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

### 3. Start locally

```powershell
.venv\Scripts\python.exe app.py
```

Open **http://127.0.0.1:5000**

On first run, if no users exist, the administrator account is created from `ADMIN_EMAIL` and `ADMIN_INITIAL_PASSWORD`. You will be asked to change the password after first login.

## Environment variables

| Variable | Required | Purpose |
|----------|----------|---------|
| `SECRET_KEY` | Yes (production) | Signs sessions and CSRF tokens |
| `ADMIN_EMAIL` | First deploy only | Creates the first administrator |
| `ADMIN_INITIAL_PASSWORD` | First deploy only | Temporary password for first admin |
| `OCR_API_KEY` | For scanning | OCR.space API key |
| `AI_API_KEY` | Optional | OpenAI key for AI structuring |
| `DATABASE_URL` | Production | Supabase PostgreSQL connection string |
| `SUPABASE_URL` | Production storage | Your Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Production storage | Server-side storage key (keep secret) |
| `SUPABASE_STORAGE_BUCKET` | Production storage | Bucket name, e.g. `recipe-images` |
| `FLASK_ENV=production` | Production | Enables secure cookies and CSP |
| `STORAGE_BACKEND` | Optional | `local` (dev) or `supabase` (production) |

Never commit `.env`.

## Database

**Local development:** SQLite at `instance/recipes.db`

**Production:** Supabase PostgreSQL via `DATABASE_URL`

## File storage

Recipe images are stored privately:

- **Development:** `uploads/` folder (`STORAGE_BACKEND=local`)
- **Production:** Supabase Storage private bucket (`STORAGE_BACKEND=supabase`)

Images are never public. They are served only through `/recipes/<id>/image` after login.

---

## Production deployment (Render + Supabase)

**Full step-by-step guide:** see [DEPLOY_RENDER.md](DEPLOY_RENDER.md)

Quick summary:

- **Render** — free web service runs `gunicorn wsgi:app`
- **Supabase** — PostgreSQL (`DATABASE_URL`) + private Storage (`STORAGE_BACKEND=supabase`)
- **Config file** — `render.yaml` in repo root for Blueprint deploy

```text
GitHub → Render (Flask/Gunicorn) → Supabase (database + photos)
```

## Adding family members

1. Log in as administrator.
2. Go to **Users**.
3. Enter the family member's email and a temporary password.
4. Share the login URL and temporary password securely (in person or encrypted message).
5. Ask them to change their password under **Account** after first login.

## Backing up

Preserve **all** of:

1. **Database** — recipes, OCR text, AI data, users, audit log
2. **Uploaded images** — original recipe photographs in `uploads/`

Backing up only the database is not enough if images are stored separately.

### Local backup (PowerShell)

```powershell
$date = Get-Date -Format "yyyyMMdd"
Copy-Item instance\recipes.db "$env:USERPROFILE\recipe-backups\recipes-$date.db"
Copy-Item -Recurse uploads "$env:USERPROFILE\recipe-backups\uploads-$date"
```

### Production backup

- Use Supabase dashboard backups for PostgreSQL and Storage
- Or export via `pg_dump` and download storage objects periodically

## Migrate an existing database

If you already have recipes from V1–V3:

```powershell
$env:FLASK_APP = "app:app"
.venv\Scripts\flask.exe db migrate -m "V4 users and security"
.venv\Scripts\flask.exe db upgrade
```

Existing recipe rows are preserved when upgrading.

## Authentication

- **Flask-Login** for sessions (not Supabase Auth — keeps the app self-contained)
- **Flask-WTF** for CSRF protection on forms
- Passwords hashed with Werkzeug (scrypt)
- Roles: `admin` and `family_user`
- No public sign-up — administrators add family members at `/admin/users`

## Scan workflow

```text
Upload photo → OCR → Review text → (optional) AI structure → Review fields → Save draft → Edit → Save
```

OCR provider: [OCR.space](https://ocr.space/ocrapi)  
AI provider: OpenAI (`gpt-4o-mini`) — optional

API keys stay on the server only.

## Running tests

```powershell
.venv\Scripts\python.exe -m pytest tests/ -v
```

## Troubleshooting

| Problem | What to try |
|---------|-------------|
| Redirected to login | Expected — log in with a family account |
| OCR not configured | Set `OCR_API_KEY` in `.env` |
| AI button fails | Set `AI_API_KEY` or use "Use This Text" without AI |
| CSRF errors | Refresh the page and submit again |
| Cannot log in after deploy | Check `ADMIN_EMAIL` / `ADMIN_INITIAL_PASSWORD` were set before first boot |

Technical details are logged in the terminal where the app runs.

## Security limitations (V4)

- No email-based password reset yet — administrators reset passwords manually
- Rate limiting is basic (sufficient for a small family group)
- Supabase Storage bucket must stay **private** — never add public read policies
- AI/OCR accuracy depends on photo quality and external APIs

## Project structure

```text
anne-seows-recipe-book/
├── app.py                 ← routes and app factory
├── wsgi.py                ← Gunicorn entry point
├── extensions.py          ← Flask-Login, CSRF, Migrate, Limiter
├── forms.py               ← login/admin/account forms
├── models/                ← Recipe, User, AuditLog
├── services/              ← OCR, AI, storage, auth, audit
├── templates/             ← pages including login and admin
├── render.yaml            ← Render Blueprint configuration
├── runtime.txt            ← Python version for Render
├── DEPLOY_RENDER.md       ← step-by-step Render + Supabase deploy guide
├── migrations/            ← Flask-Migrate (after flask db init)
├── uploads/               ← private recipe images
└── instance/recipes.db    ← local SQLite database
```
