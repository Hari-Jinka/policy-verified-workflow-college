import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api/client.js";
import { useAuth } from "../../auth/AuthContext.jsx";
import RequestForm from "../../components/RequestForm.jsx";
import { Card, Stat, StatusPill } from "../../components/ui.jsx";
import { STAGE_LABEL, when } from "../../lib/labels.js";

const hello = () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; };

export default function Overview() {
  const { user } = useAuth();
  const [rows, setRows] = useState(null);
  useEffect(() => { api.get("/my-requests", { params: { limit: 200 } }).then((r) => setRows(r.data)).catch(() => setRows([])); }, []);
  const n = (f) => (rows ? rows.filter(f).length : null);
  return (
    <div className="space-y-6">
      <div className="gradient-animated relative overflow-hidden rounded-3xl bg-gradient-to-r from-brand-700 via-sky-600 to-violet-600 p-7 text-white shadow-lift">
        <div className="pointer-events-none absolute -right-10 -top-10 h-48 w-48 animate-float rounded-full bg-white/15 blur-2xl" />
        <div className="pointer-events-none absolute bottom-0 right-1/3 h-32 w-32 animate-float-slow rounded-full bg-fuchsia-300/20 blur-2xl" />
        <div className="relative">
          <div className="inline-block origin-[70%_70%] animate-wave text-4xl" aria-hidden>👋</div>
          <h1 className="mt-1 text-2xl font-extrabold sm:text-3xl">{hello()}, {user.name}!</h1>
          <p className="mt-1 max-w-xl text-sm text-white/85">Describe what you need in simple language. We draft the steps and check them against college rules.</p>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="My requests" value={n(() => true)} />
        <Stat label="In progress" value={n((r) => r.stage === "in_progress" || r.status === "queued" || r.status === "running")} tone="info" />
        <Stat label="Completed" value={n((r) => r.stage === "completed")} tone="ok" />
        <Stat label="Need attention" value={n((r) => r.stage === "rejected" || r.status === "referred" || r.status === "failed")} tone="bad" />
      </div>
      <RequestForm />
      <section>
        <div className="mb-2 flex items-center justify-between"><h2 className="text-lg font-bold">Recent requests</h2><Link to="/requests" className="text-sm font-semibold text-brand-700 hover:underline">See all →</Link></div>
        <Card className="divide-y divide-slate-100 overflow-hidden">
          {rows === null && <div className="p-4 text-sm text-slate-500">Loading…</div>}
          {rows?.length === 0 && <div className="p-4 text-sm text-slate-500">No requests yet. Write your first one above.</div>}
          {rows?.slice(0, 5).map((r) => (
            <Link key={r.id} to={`/requests/${r.id}`} className="flex items-center justify-between gap-3 p-3.5 transition hover:bg-brand-50/60">
              <div className="min-w-0"><div className="truncate text-sm font-medium">{r.text}</div><div className="text-xs text-slate-500">{r.id} · {when(r.created_at)}</div></div>
              <StatusPill status={r.status} label={STAGE_LABEL[r.stage]} />
            </Link>
          ))}
        </Card>
      </section>
    </div>
  );
}
