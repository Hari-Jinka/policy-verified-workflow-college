# React web UI (frontend/)

Stack: React 18, Vite, Tailwind CSS, React Router v6 (protected routes by role), Axios (one shared client with the login token).
This is the project's only web UI (the earlier Streamlit prototype was removed). It talks to the FastAPI backend.

## Run (two terminals, plus Node.js 18+)
1. API: `uvicorn src.api.main:app --reload`
2. Web:
   ```
   cd frontend
   npm install        # first time only
   npm run dev
   ```
   Open http://localhost:5173. In development Vite forwards `/api` to `http://127.0.0.1:8000`, so no extra setup.

## Screens and who sees them
| Route | Roles |
|---|---|
| /login (log in, student sign-up) | everyone |
| / , /new, /requests, /requests/:id, /help | student, faculty |
| /tasks | office, class advisor, HOD, dean, warden, lab in-charge |
| /review | office, admin |
| /admin/policies, /admin/people | admin |
| /policies | everyone logged in |

## Deploying
`npm run build` makes `frontend/dist` (static files). Host it anywhere and build with
`VITE_API_URL=https://your-api/api/v1`. On the API set `CORS_ORIGINS=https://your-site` (comma separated).
