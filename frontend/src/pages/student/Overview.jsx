import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api/client.js";
import { useAuth } from "../../auth/AuthContext.jsx";
import RequestForm from "../../components/RequestForm.jsx";
import { Card, StatusPill } from "../../components/ui.jsx";
import { STAGE_LABEL, when } from "../../lib/labels.js";

export default function Overview() {
  const { user } = useAuth();
  const [rows, setRows] = useState(null);
  useEffect(() => { api.get("/my-requests", { params: { limit: 5 } }).then((r) => setRows(r.data)).catch(() => setRows([])); }, []);
  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-gradient-to-r from-brand-700 to-brand-500 p-6 text-white shadow-card">
        <div className="text-3xl" aria-hidden>🎓</div>
        <h1 className="mt-1 text-2xl font-bold">Welcome, {user.name}!</h1>
        <p className="mt-1 text-sm text-brand-50">Create your request in simple language. We'll handle the rest.</p>
      </div>
      <RequestForm />
      <section>
        <div className="mb-2 flex items-center justify-between"><h2 className="text-lg font-bold">Recent requests</h2><Link to="/requests" className="text-sm font-semibold text-brand-700 hover:underline">See all</Link></div>
        <Card className="divide-y divide-slate-100">
          {rows === null && <div className="p-4 text-sm text-slate-500">Loading…</div>}
          {rows?.length === 0 && <div className="p-4 text-sm text-slate-500">No requests yet. Write your first one above.</div>}
          {rows?.map((r) => (
            <Link key={r.id} to={`/requests/${r.id}`} className="flex items-center justify-between gap-3 p-3 hover:bg-slate-50">
              <div className="min-w-0"><div className="truncate text-sm font-medium">{r.text}</div><div className="text-xs text-slate-500">{r.id} · {when(r.created_at)}</div></div>
              <StatusPill status={r.status} label={STAGE_LABEL[r.stage]} />
            </Link>
          ))}
        </Card>
      </section>
    </div>
  );
}
