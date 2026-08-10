# Deploy Anne Seow's Recipe Book on Render + Supabase

This guide deploys the **exact existing app** using:

- **Render** — free web service (runs Gunicorn)
- **Supabase** — free PostgreSQL + private Storage bucket

No architectural changes are required beyond setting environment variables.

---

## Architecture

```text
GitHub (private repo)
        ↓
Render free web service  →  Gunicorn  →  wsgi:app
        ↓                              ↓
   HTTPS URL                    Supabase PostgreSQL
                                Supabase Storage (private bucket)
```

---

## Part A — Supabase setup (do this first)

Supabase gives you **two things** this app needs in production:

1. **PostgreSQL** — stores recipes, users, OCR text, audit log  
2. **Storage** — stores recipe photo files (private bucket)

You will copy **four values** from Supabase and paste them into Render later:

| Copy from Supabase | Render variable name |
|--------------------|----------------------|
| Session pooler database URI | `DATABASE_URL` |
| Project URL | `SUPABASE_URL` |
| service_role API key | `SUPABASE_SERVICE_ROLE_KEY` |
| Bucket name (you choose) | `SUPABASE_STORAGE_BUCKET` → use `recipe-images` |

Keep a notepad or password manager open while you work.

---

### A1. Create a Supabase project

1. Open [https://supabase.com/dashboard](https://supabase.com/dashboard) and sign in (or create a free account).
2. Click the green **New project** button.
3. Fill in:
   - **Name:** anything you like, e.g. `anne-recipe-book`
   - **Database password:** choose a **strong password** and **save it somewhere safe** — you need it in the next step
   - **Region:** pick one close to you (e.g. **Southeast Asia (Singapore)**)
4. Click **Create new project**.
5. Wait 1–2 minutes until the dashboard shows your project (not “Setting up project…”).

---

### A2. Get `DATABASE_URL` (PostgreSQL connection string)

This tells the Flask app how to connect to Supabase’s database.

1. In the **left sidebar**, click the **gear icon** → **Project Settings**.
2. Click **Database** in the settings menu.
3. Scroll to **Connection string**.
4. Set the dropdowns:
   - **Type:** `URI`
   - **Method:** `Session pooler` (not “Direct connection”)
5. Click **Copy** (or select and copy the full string).

   It will look similar to:

   ```text
   postgresql://postgres.abcdefghijklmnop:[YOUR-PASSWORD]@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres
   ```

6. **Replace `[YOUR-PASSWORD]`** with the database password you chose in A1.
   - If your password contains special characters (`@`, `#`, `!`, etc.), URL-encode them, or change the password in Supabase to letters and numbers only to avoid encoding issues.
7. Paste the finished string into your notepad. Label it **`DATABASE_URL`**.

> The app adds `sslmode=require` automatically — you do not need to append it yourself.

---

### A3. Create the private Storage bucket (`recipe-images`)

This is where uploaded recipe photos are stored. The bucket must stay **private**.

1. In the **left sidebar**, click **Storage**.
2. Click **New bucket**.
3. **Name:** `recipe-images` (use this exact name — it must match `SUPABASE_STORAGE_BUCKET` on Render).
4. **Public bucket:** leave **OFF** / unchecked.
5. Click **Create bucket**.

You should see `recipe-images` in the bucket list. **Do not** make it public and **do not** add a “public read” policy — the app reads photos server-side only.

Write down: **`SUPABASE_STORAGE_BUCKET` = `recipe-images`**

---

### A4. Get `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`

These let the app upload and download photos from the private bucket.

#### Option 1 — Connect dialog (easiest)

1. From your project **Home** dashboard, click the green **Connect** button (top of the page).
2. Copy **Project URL** → label it **`SUPABASE_URL`**
   ```text
   https://abcdefghijklmnop.supabase.co
   ```
3. In the same dialog, find the **secret** / server-side key and copy it → label it **`SUPABASE_SERVICE_ROLE_KEY`**

#### Option 2 — Project Settings (if you don’t see Connect)

1. Click the **gear icon** (bottom-left) → **Project Settings**.
2. Open **General** (not Database).
3. Under **Project URL** or **API Settings**, copy the URL → **`SUPABASE_URL`**
4. Open **API Keys** in the settings sidebar (Supabase renamed this — it is **not** labelled “API” anymore).
5. Choose one of these tabs:
   - **Legacy API Keys** → copy the **`service_role`** key (long JWT starting with `eyJ…`), **or**
   - **API Keys** → under **Secret keys**, copy a key starting with `sb_secret_…` (newer format; also works)
6. Label the copied key **`SUPABASE_SERVICE_ROLE_KEY`**.

   ⚠️ Use a **secret** / **service_role** key — **not** the publishable or `anon` key.

   ⚠️ **Never** put this key in Git, in the browser, or in client-side code. Only Render’s server-side env vars should have it.

---

### A5. Checklist before moving to Render

You should now have **four Supabase values** saved:

- [ ] `DATABASE_URL` — full Session pooler URI with your real password
- [ ] `SUPABASE_URL` — `https://….supabase.co`
- [ ] `SUPABASE_SERVICE_ROLE_KEY` — long secret key (service_role)
- [ ] `SUPABASE_STORAGE_BUCKET` — `recipe-images`

You do **not** need to create tables manually. On first deploy, the app creates them automatically in PostgreSQL.

---

## Part B — Prepare secrets locally (before Render)

Generate a Flask secret key:

```powershell
cd C:\Users\chenf\Projects\anne-seows-recipe-book
.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Save these values in a password manager (you will paste them into Render):

| Variable | Example / source |
|----------|------------------|
| `SECRET_KEY` | output from command above |
| `DATABASE_URL` | Supabase Session pooler URI (Part A2) |
| `SUPABASE_URL` | Supabase Project URL (Part A4) |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service_role key (Part A4) |
| `ADMIN_EMAIL` | your email address |
| `ADMIN_INITIAL_PASSWORD` | strong temporary password |
| `OCR_API_KEY` | your OCR.space key |
| `AI_API_KEY` | optional OpenAI key |

---

## Part C — Push to a private GitHub repository

If you have not pushed yet:

```powershell
cd C:\Users\chenf\Projects\anne-seows-recipe-book
git status
git add render.yaml runtime.txt DEPLOY_RENDER.md
git commit -m "Add Render deployment configuration"
```

Create a **private** repository on GitHub named e.g. `anne-seows-recipe-book`, then:

```powershell
git remote add origin https://github.com/YOUR_USERNAME/anne-seows-recipe-book.git
git branch -M main
git push -u origin main
```

If GitHub asks for credentials:
- **Username:** your GitHub username
- **Password:** a **Personal Access Token** (not your GitHub password)
  - Create one at [https://github.com/settings/tokens](https://github.com/settings/tokens) with **repo** scope.

Or use GitHub CLI:

```powershell
gh auth login
git push -u origin main
```

---

## Part D — Connect GitHub to Render

### D1. Create a Render account

1. Go to [https://render.com](https://render.com).
2. Sign up and connect your **GitHub** account when prompted.
3. Authorize Render to access your repositories.

### D2. Deploy from Blueprint (recommended)

1. In Render dashboard: **New +** → **Blueprint**.
2. Connect your private repository `anne-seows-recipe-book`.
3. Render detects `render.yaml` and shows the web service configuration.
4. Click **Apply**.

### D2 alternative — Manual web service

If you prefer not to use the Blueprint:

1. **New +** → **Web Service**.
2. Connect repository `anne-seows-recipe-book`.
3. Settings:

   | Setting | Value |
   |---------|--------|
   | **Name** | `anne-seows-recipe-book` |
   | **Region** | Singapore (or nearest to you) |
   | **Branch** | `main` |
   | **Runtime** | Python 3 |
   | **Build Command** | `pip install -r requirements.txt` |
   | **Start Command** | `gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120` |
   | **Plan** | Free |

4. Click **Create Web Service** (do not deploy yet — set env vars first).

---

## Part E — Set environment variables on Render

In your Render web service: **Environment** → **Add Environment Variable**

Add **every** variable below before the first successful deploy:

### Required

| Key | Value |
|-----|--------|
| `FLASK_ENV` | `production` |
| `STORAGE_BACKEND` | `supabase` |
| `SUPABASE_STORAGE_BUCKET` | `recipe-images` |
| `SECRET_KEY` | your generated secret key |
| `DATABASE_URL` | Supabase Session pooler URI |
| `SUPABASE_URL` | `https://xxxx.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service_role key |
| `ADMIN_EMAIL` | your admin email |
| `ADMIN_INITIAL_PASSWORD` | strong temporary password |
| `OCR_API_KEY` | your OCR.space API key |

### Optional

| Key | Value |
|-----|--------|
| `AI_API_KEY` | OpenAI key (only if using Structure with AI) |

> Variables marked `sync: false` in `render.yaml` must be entered manually in the Render dashboard.

Click **Save Changes**. Render will redeploy automatically.

---

## Part F — First deploy and verify

1. Wait for the Render build to complete (watch **Logs** tab).
2. Look for: `Build successful` and Gunicorn listening on a port.
3. Open your Render URL, e.g. `https://anne-seows-recipe-book.onrender.com`.
4. You should see the **login page**.
5. Log in with `ADMIN_EMAIL` / `ADMIN_INITIAL_PASSWORD`.
6. Go to **Account** → change your password immediately.
7. Go to **Users** → add family members.

### Smoke test checklist

- [ ] Login works
- [ ] Recipe list loads
- [ ] Add a recipe with a photo
- [ ] Photo displays on recipe detail page (served via `/recipes/<id>/image`)
- [ ] Scan Recipe → OCR works
- [ ] Logout works; recipe pages redirect to login

---

## Part G — Free tier behaviour to expect

| Behaviour | What it means |
|-----------|----------------|
| **Cold starts** | After ~15 minutes idle, first visit may take 30–60 seconds |
| **Ephemeral disk** | Local `uploads/` on Render is not persistent — that is why `STORAGE_BACKEND=supabase` is required |
| **HTTPS** | Provided automatically by Render |
| **Supabase pause** | Inactive Supabase projects may pause; they wake on first request |

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Build fails on `psycopg2` | Ensure `requirements.txt` includes `psycopg2-binary` (already present) |
| `Could not connect to database` | Check `DATABASE_URL` uses Session pooler URI with correct password |
| `Supabase storage requires...` | Set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` |
| OCR fails | Set `OCR_API_KEY`; check Render logs |
| Admin login fails | Ensure `ADMIN_EMAIL` / `ADMIN_INITIAL_PASSWORD` were set **before** first boot; if DB already has users, reset via Supabase SQL or redeploy with fresh DB |
| 502 on cold start | Wait 30–60 seconds and refresh (free tier spin-up) |

View logs: Render dashboard → your service → **Logs**.

---

## Backup reminder

Back up both:

1. **Supabase PostgreSQL** — database with recipes, users, OCR text
2. **Supabase Storage** — `recipe-images` bucket with original photos

Both are in your Supabase project dashboard.
