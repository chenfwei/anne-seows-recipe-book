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
cd mums-recipe-book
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
| `DATABASE_URL` | Production | PostgreSQL connection string |
| `FLASK_ENV=production` | Production | Enables secure cookies and CSP |
| `STORAGE_BACKEND` | Optional | `local` (default) |

Never commit `.env`.

## Database

**Local development:** SQLite at `instance/recipes.db`

**Production:** PostgreSQL via `DATABASE_URL`

### Migrate an existing database

If you already have recipes from V1–V3:

```powershell
$env:FLASK_APP = "app:app"
.venv\Scripts\flask.exe db init
.venv\Scripts\flask.exe db migrate -m "V4 users and security"
.venv\Scripts\flask.exe db upgrade
```

Existing recipe rows are preserved. New tables (`users`, `audit_logs`) and columns are added without deleting recipe data.

The app also runs a small legacy migration on startup for older SQLite files missing OCR/AI columns.

## Authentication

- **Flask-Login** for sessions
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

## File storage

Recipe images are stored privately:

- **Development:** `uploads/` (not web-accessible)
- **Production:** same local folder on Render for V4; storage is abstracted in `services/storage_service.py` for future S3 support

Images are served only through `/recipes/<id>/image` after login.

## Production deployment (Render)

[Render](https://render.com) is a straightforward choice for a small Flask app.

### Steps

1. Push this project to a private GitHub repository.
2. Create a **Web Service** on Render connected to the repo.
3. Settings:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
4. Add a **PostgreSQL** database on Render and copy its **Internal Database URL** to `DATABASE_URL`.
5. Set environment variables in Render:
   - `SECRET_KEY`
   - `FLASK_ENV=production`
   - `ADMIN_EMAIL`
   - `ADMIN_INITIAL_PASSWORD`
   - `OCR_API_KEY`
   - `AI_API_KEY` (optional)
   - `DATABASE_URL`
6. Deploy. HTTPS is provided automatically by Render.
7. Log in as administrator and change your password under **Account**.
8. Add family members under **Users**.

### Important for production

- Use HTTPS only (Render handles this)
- Change the administrator password immediately after first login
- Remove or rotate `ADMIN_INITIAL_PASSWORD` from Render env vars after setup if desired
- Back up both the PostgreSQL database and uploaded images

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

- Export PostgreSQL regularly from Render or your host's backup tools
- Copy `uploads/` to cloud storage if using local disk on the server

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
- Local disk storage on Render may be ephemeral — plan backups; consider S3 in a future version
- AI/OCR accuracy depends on photo quality and external APIs

## Project structure

```text
mums-recipe-book/
├── app.py                 ← routes and app factory
├── wsgi.py                ← Gunicorn entry point
├── extensions.py          ← Flask-Login, CSRF, Migrate, Limiter
├── forms.py               ← login/admin/account forms
├── models/                ← Recipe, User, AuditLog
├── services/              ← OCR, AI, storage, auth, audit
├── templates/             ← pages including login and admin
├── migrations/            ← Flask-Migrate (after flask db init)
├── uploads/               ← private recipe images
└── instance/recipes.db    ← local SQLite database
```
