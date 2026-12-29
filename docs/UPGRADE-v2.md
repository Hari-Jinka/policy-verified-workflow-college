> **Note:** the Streamlit screens described below were replaced by the React site in `frontend/` (see REACT-UI.md). The API, database and rules parts of this guide still apply.

# Upgrade v2: logins, uploads, step tracking, versioned policies, PostgreSQL

## 1. Install
1. Extract the zip into the project folder (Replace all).
2. Delete `ui/views/officer_rules.py` (replaced by the Policies page).
3. `pip install -r requirements.txt`
4. `python -m pytest`  -> 80 passed

## 2. Main database (PostgreSQL, free cloud: Neon)
1. Go to neon.tech, sign up, create a project (name: workflow-college).
2. Copy the connection string (starts with `postgresql://`).
3. In `.env` add one line (no quotes):  `DATABASE_URL=postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require`
4. Start the API. The terminal shows `[startup] database=postgresql+psycopg://...`. Tables are created automatically.
5. Teammates put the SAME DATABASE_URL in their own `.env`; then everyone shares one live database.
Never commit `.env`. With DATABASE_URL empty the app uses a local SQLite file instead.

## 3. First start
- The API prints the admin login once: `FIRST RUN: admin account created. username=admin password=...`. Save it.
  (Or set BOOTSTRAP_ADMIN_PASSWORD in `.env` before the first start.)
- Optional demo data (NOT for a real deployment): `python -m src.storage.seed`
  creates accounts student1, student2, faculty1, office1, advisor1, hod1, dean1, warden1, lab1, admin1
  (all with password demo12345) and a few requests.

## 4. Roles
student (self sign-up) | faculty, office, class_advisor, hod, dean, warden, lab_incharge, admin (created by the admin in Notices & Users)

## 5. Try the whole flow
student1: New Request -> Make-up examination -> upload makeup_form + supporting_document -> Submit to the office
office1 -> My Tasks -> Approve | advisor1 -> Approve | hod1 -> Approve | student1 -> My Requests shows Completed
admin1 -> Policy Manager -> change a rule -> publish -> new requests use it immediately.
