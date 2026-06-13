# Group ATS — Applicant Tracking System

One app for the whole group (BSC · Metfraa · Crayon). Candidates apply via a
public per-company link; HR moves them through the pipeline; every change is
mirrored to a PDF + master Excel on OneDrive. HR users see only their own
company; super admins see everything and manage users.

---

## What's inside

```
ats/
  main.py            FastAPI app (all routes)
  config.py          companies, pipeline state machine, sources, settings
  form_fields.json   <-- the candidate form (THE SWAP POINT for your real form)
  models.py          Company, User, Candidate, StageHistory
  database.py        SQLAlchemy engine/session
  auth.py            bcrypt + JWT cookie login, role guards
  onedrive.py        Microsoft Graph (OneDrive) upload, app-only creds
  pdf_gen.py         branded candidate PDF (reportlab)
  excel_log.py       per-company master Excel -> OneDrive
  schemas.py         request bodies
  scripts/init_db.py create tables + seed companies + super admin
  templates/         login, dashboard, candidates, candidate_detail, apply, admin_users
  static/img/        << drop your logos here >>
```

---

## 1. Setup (Windows CMD)

```cmd
cd C:\Projects\ats
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` — at minimum set a real `SECRET_KEY` and the super-admin email/password.
For local testing you can leave `DATABASE_URL` as SQLite and leave the GRAPH_* blank.

Drop the logo PNGs into `static\img\`:
`Group_Logo_With_BG.png`, `BSC.png`, `Metfraa.png`, `CRS.png`.

## 2. Create the database + admin

```cmd
python -m scripts.init_db
```

## 3. Run

```cmd
uvicorn main:app --reload --port 8000
```

Open http://localhost:8000 and log in with the super-admin from `.env`.

- Dashboard: http://localhost:8000/
- Public apply links:
  - http://localhost:8000/apply/BSC
  - http://localhost:8000/apply/METFRAA
  - http://localhost:8000/apply/CRAYON

---

## Swapping in your real form

Send me the Google Form + current application form. Editing is a config change
only — replace the entries in `form_fields.json`. Each field:

```json
{ "key": "machine_field_name", "label": "What the candidate sees",
  "type": "text|email|tel|number|textarea", "required": true,
  "core": "name|email|phone|position",   // optional: maps to an indexed column
  "group": "Section heading" }
```

The public form, the candidate PDF, the Excel columns, and the manual-add form
all rebuild from this file automatically. No model/schema changes needed.

---

## OneDrive (Microsoft Graph) setup

Uses **app-only** (client credentials). In Azure AD, on the app registration:
1. API permissions → Microsoft Graph → **Application** → `Files.ReadWrite.All`
   (and `Sites.ReadWrite.All` if storing on SharePoint). **Grant admin consent.**
2. Put `GRAPH_TENANT_ID`, `GRAPH_CLIENT_ID`, `GRAPH_CLIENT_SECRET` in `.env`.
3. `GRAPH_DRIVE_USER` is the mailbox whose OneDrive holds the files
   (default `info@bharatsteels.in`).

Files land under `OneDrive / ATS / {COMPANY} / {YEAR} / ...` and
`ATS / {COMPANY} / ATS_Master_{COMPANY}.xlsx`. Sync is best-effort and
fire-and-forget, so a Graph hiccup never blocks the UI.

> Note: app permission must be **granted in the Azure portal** even after it's
> added to the manifest — same lesson as the other portals.

---

## Production (Render)

1. Create a Postgres DB on **Neon or Supabase** (Render free Postgres expires).
2. Set the env vars from `.env` in the Render dashboard (use the Neon/Supabase
   `DATABASE_URL`).
3. Build command: `pip install -r requirements.txt`
   Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. First deploy: run `python -m scripts.init_db` once (Render shell or a one-off job).
5. Set `PUBLIC_BASE_URL` to the live URL so apply-link copy is correct.

Deploy with the usual one-push:

```cmd
push.bat first ATS deploy
```

---

## Pipeline (as specified)

Application Received *(+source)* → Screening *(Selected / Not Selected)* →
Interest Confirmation *(Interested / Not Interested)* → Interview Scheduled
*(date / mode / interviewer)* → Interview Completed *(Result: Selected / Rejected)*
→ Offer / Joining *(Joining / Not Joining)* → **Joined** *(+ date of joining)*.

Lost branches are terminal: Rejected (Screening), Not Interested,
Rejected (Interview), Did Not Join — each reopenable. Edit the flow in
`config.py` → `PIPELINE`.
