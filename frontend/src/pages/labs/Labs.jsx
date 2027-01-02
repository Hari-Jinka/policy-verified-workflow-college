import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errMsg } from "../../api/client.js";
import { useAuth } from "../../auth/AuthContext.jsx";
import { Alert, Card, Empty, PageHeader, Pill, Spinner } from "../../components/ui.jsx";
import { hasAny, hoursSummary } from "../../lib/labels.js";

export default function Labs() {
  const { user } = useAuth();
  const [labs, setLabs] = useState(null);
  const [depts, setDepts] = useState([]);
  const [dept, setDept] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    api.get("/labs").then((r) => setLabs(r.data)).catch((e) => setError(errMsg(e)));
    api.get("/departments").then((r) => setDepts(r.data)).catch(() => {});
  }, []);
  const shown = (labs || []).filter((l) => !dept || String(l.department_id) === dept);
  return (
    <>
      <PageHeader title="Lab Catalogue" subtitle="Every laboratory that can be booked, with capacity, facilities and opening hours">
        {depts.length > 0 && (
          <select className="input w-56" value={dept} onChange={(e) => setDept(e.target.value)} aria-label="Department">
            <option value="">All departments</option>
            {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        )}
      </PageHeader>
      <Alert tone="error">{error}</Alert>
      {!labs && !error && <Spinner />}
      {labs && shown.length === 0 && <Empty>No laboratories yet. An admin or lab in-charge can add them under Manage Labs.</Empty>}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {shown.map((l) => (
          <Card key={l.id} hover className="flex flex-col p-5">
            <div className="flex items-start justify-between gap-2">
              <div><div className="text-xs font-bold uppercase tracking-wider text-brand-600">{l.code}</div><h2 className="text-lg font-bold text-slate-900">{l.name}</h2></div>
              <Pill tone="info">{l.capacity} seats</Pill>
            </div>
            <div className="mt-1 text-xs text-slate-500">{[l.department_name, l.location].filter(Boolean).join(" · ")}</div>
            {l.description && <p className="mt-2 text-sm text-slate-600">{l.description}</p>}
            {l.facilities.length > 0 && <div className="mt-3 flex flex-wrap gap-1.5">{l.facilities.map((f) => <Pill key={f} tone="violet">{f}</Pill>)}</div>}
            <div className="mt-3 text-xs text-slate-500">🕘 {hoursSummary(l.schedule)}</div>
            {l.incharge_name && <div className="mt-1 text-xs text-slate-500">In-charge: {l.incharge_name}</div>}
            {l.closures.length > 0 && <div className="mt-2 rounded-lg bg-amber-50 px-3 py-1.5 text-xs text-amber-800">Closed {l.closures[0].start_date}{l.closures[0].end_date !== l.closures[0].start_date ? ` to ${l.closures[0].end_date}` : ""}: {l.closures[0].reason}</div>}
            {hasAny(user, ["faculty"]) && <Link to={`/book?lab=${l.id}`} className="mt-auto pt-4"><span className="inline-block rounded-xl bg-gradient-to-r from-brand-500 to-sky-500 px-4 py-2 text-sm font-semibold text-white shadow-md transition hover:shadow-lg">Book this lab</span></Link>}
          </Card>
        ))}
      </div>
    </>
  );
}
