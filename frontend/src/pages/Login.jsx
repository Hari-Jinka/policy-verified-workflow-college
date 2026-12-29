import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import api, { errMsg } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import { homeFor } from "../auth/ProtectedRoute.jsx";
import { Alert, Button, Card, Field, Tabs } from "../components/ui.jsx";

export default function Login({ appName }) {
  const { login } = useAuth();
  const navigate = useNavigate();
  const from = useLocation().state?.from?.pathname;
  const [tab, setTab] = useState("Log in");
  const [f, setF] = useState({ username: "", password: "", name: "", roll_no: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true); setError(""); setDone("");
    try {
      if (tab === "Log in") {
        const user = await login(f.username, f.password);
        navigate(from && from !== "/login" ? from : homeFor(user.role), { replace: true });
      } else {
        await api.post("/auth/register", { username: f.username, name: f.name, password: f.password, roll_no: f.roll_no || null });
        setDone("Account created. You can log in now.");
        setTab("Log in");
        setF({ ...f, password: "" });
      }
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen place-items-center bg-gradient-to-br from-brand-50 via-white to-slate-100 p-4">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <img src="/logo.svg" alt="" className="mx-auto mb-3 h-14 w-14" />
          <h1 className="text-2xl font-bold text-slate-900">{appName}</h1>
          <p className="mt-1 text-sm text-slate-500">Policy-Verified AI Workflow Generation for College Administrative Services</p>
        </div>
        <Card className="p-6">
          <Tabs tabs={["Log in", "New student account"]} value={tab} onChange={(t) => { setTab(t); setError(""); setDone(""); }} />
          <form onSubmit={submit} className="mt-5 space-y-4">
            {tab !== "Log in" && (
              <>
                <Field label="Full name"><input className="input" value={f.name} onChange={set("name")} required minLength={2} autoComplete="name" /></Field>
                <Field label="Roll number (optional)"><input className="input" value={f.roll_no} onChange={set("roll_no")} /></Field>
              </>
            )}
            <Field label={tab === "Log in" ? "Username" : "Choose a username"}>
              <input className="input" value={f.username} onChange={set("username")} required minLength={3} autoComplete="username" autoFocus />
            </Field>
            <Field label={tab === "Log in" ? "Password" : "Choose a password (at least 8 characters)"}>
              <input className="input" type="password" value={f.password} onChange={set("password")} required minLength={tab === "Log in" ? 1 : 8} autoComplete={tab === "Log in" ? "current-password" : "new-password"} />
            </Field>
            <Alert tone="error">{error}</Alert>
            <Alert tone="ok">{done}</Alert>
            <Button type="submit" disabled={busy} className="w-full">{busy ? "Please wait…" : tab === "Log in" ? "Log in" : "Create account"}</Button>
            {tab !== "Log in" && <p className="text-xs text-slate-500">Faculty, office staff, approvers and admins get their accounts from the administrator.</p>}
          </form>
        </Card>
      </div>
    </div>
  );
}
