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

  const steps = [
    { n: "1", t: "AI drafts", d: "Your request in plain words becomes a step-by-step plan.", c: "from-sky-400 to-indigo-500" },
    { n: "2", t: "Rules decide", d: "A deterministic checker verifies every step against college policy.", c: "from-emerald-400 to-teal-500" },
    { n: "3", t: "Humans stay in charge", d: "Anything unclear goes to an officer. Nothing wrong is released.", c: "from-amber-400 to-rose-500" },
  ];
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <section className="gradient-animated relative hidden overflow-hidden bg-gradient-to-br from-ink-950 via-brand-800 to-violet-800 p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="pointer-events-none absolute -left-10 top-20 h-72 w-72 animate-float rounded-full bg-brand-400/30 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-10 right-0 h-80 w-80 animate-float-slow rounded-full bg-fuchsia-500/25 blur-3xl" />
        <div className="pointer-events-none absolute right-24 top-10 h-40 w-40 animate-float-slow rounded-full bg-sky-400/25 blur-3xl" />
        <div className="relative flex items-center gap-3">
          <img src="/logo.svg" alt="" className="h-12 w-12 rounded-full ring-2 ring-white/30" />
          <span className="text-lg font-bold tracking-tight">{appName}</span>
        </div>
        <div className="relative max-w-lg">
          <h2 className="text-4xl font-extrabold leading-tight">Smart workflows.<br /><span className="bg-gradient-to-r from-brand-200 via-sky-200 to-fuchsia-200 bg-clip-text text-transparent">Verified by policy.</span></h2>
          <p className="mt-4 text-base text-slate-200">The AI proposes. A rule checker decides. You get a plan the college can stand behind.</p>
          <ul className="mt-8 space-y-4">
            {steps.map((s, i) => (
              <li key={s.n} style={{ animationDelay: `${150 + i * 120}ms` }} className="flex animate-fade-up items-start gap-4 rounded-2xl bg-white/10 p-4 ring-1 ring-white/15 backdrop-blur transition hover:bg-white/15">
                <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br text-sm font-extrabold shadow-lg ${s.c}`}>{s.n}</span>
                <div><div className="font-semibold">{s.t}</div><div className="text-sm text-slate-300">{s.d}</div></div>
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-slate-300">Policy-Verified AI Workflow Generation for College Administrative Services</p>
      </section>

      <section className="page-bg grid place-items-center bg-slate-50 p-4 sm:p-8">
        <div className="w-full max-w-md animate-fade-up">
          <div className="mb-6 text-center lg:hidden">
            <img src="/logo.svg" alt="" className="mx-auto mb-3 h-14 w-14" />
            <h1 className="text-gradient text-2xl font-extrabold">{appName}</h1>
            <p className="mt-1 text-sm text-slate-500">Smart workflows, verified by policy</p>
          </div>
          <div className="mb-5 hidden lg:block">
            <h1 className="text-3xl font-extrabold text-slate-900">Welcome back <span className="inline-block origin-[70%_70%] animate-wave" aria-hidden>👋</span></h1>
            <p className="mt-1 text-sm text-slate-500">Log in to submit or manage requests.</p>
          </div>
          <Card className="p-6 shadow-xl">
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
              <Button type="submit" disabled={busy} className="w-full py-3">{busy ? "Please wait…" : tab === "Log in" ? "Log in" : "Create account"}</Button>
              {tab !== "Log in" && <p className="text-xs text-slate-500">Faculty, office staff, approvers and admins get their accounts from the administrator.</p>}
            </form>
          </Card>
        </div>
      </section>
    </div>
  );
}
