import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import api, { errMsg } from "../../api/client.js";
import { Alert, Button, Card, Field, PageHeader, Pill, Spinner } from "../../components/ui.jsx";
import { hoursSummary, today } from "../../lib/labels.js";

const tomorrow = () => new Date(Date.now() + 86400000).toISOString().slice(0, 10);
const SLOT = { free: "border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100", booked: "border-rose-200 bg-rose-50 text-rose-400 line-through", closed: "border-slate-200 bg-slate-100 text-slate-400" };

export default function BookLab() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [labs, setLabs] = useState(null);
  const [f, setF] = useState({ lab_id: params.get("lab") || "", date: tomorrow(), start: "", end: "", attendees: 20, purpose: "" });
  const [avail, setAvail] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [violations, setViolations] = useState([]);

  useEffect(() => { api.get("/labs").then((r) => { setLabs(r.data); if (!f.lab_id && r.data[0]) setF((x) => ({ ...x, lab_id: String(r.data[0].id) })); }).catch((e) => setError(errMsg(e))); }, []); // eslint-disable-line
  useEffect(() => {
    if (!f.lab_id || !f.date) return;
    setAvail(null);
    api.get(`/labs/${f.lab_id}/availability`, { params: { date: f.date } }).then((r) => setAvail(r.data)).catch(() => setAvail({ slots: [], closures: [] }));
    setF((x) => ({ ...x, start: "", end: "" }));
  }, [f.lab_id, f.date]);

  const lab = labs?.find((l) => String(l.id) === String(f.lab_id));
  const slots = avail?.slots || [];
  const startOptions = slots.filter((s) => s.status === "free");
  const endOptions = useMemo(() => {
    if (!f.start) return [];
    const out = [];
    for (const s of slots) { if (s.start < f.start) continue; if (s.status !== "free") break; out.push(s.end); }
    return out;
  }, [slots, f.start]);

  function pick(s) {
    if (s.status !== "free") return;
    setF((x) => ({ ...x, start: s.start, end: s.end }));
  }
  async function submit(e) {
    e.preventDefault();
    setBusy(true); setError(""); setViolations([]);
    try {
      const { data } = await api.post("/bookings", { ...f, lab_id: Number(f.lab_id), attendees: Number(f.attendees) });
      navigate(`/requests/${data.request_id}`);
    } catch (err) {
      setViolations(err.response?.data?.error?.violations || []);
      setError(errMsg(err)); setBusy(false);
    }
  }
  if (!labs && !error) return <Spinner />;
  return (
    <>
      <PageHeader title="Book a Lab" subtitle="Pick a lab and a free time. The booking is checked automatically, then routed to the approvers." />
      {labs?.length === 0 && <Alert tone="warn">No laboratories are set up yet. Ask an admin or lab in-charge to add them.</Alert>}
      <div className="grid gap-5 lg:grid-cols-[1fr_1fr]">
        <Card className="p-5">
          <form onSubmit={submit} className="space-y-4">
            <Field label="Laboratory">
              <select className="input" required value={f.lab_id} onChange={(e) => setF({ ...f, lab_id: e.target.value })}>
                {labs?.map((l) => <option key={l.id} value={l.id}>{l.code} · {l.name} ({l.capacity} seats)</option>)}
              </select>
            </Field>
            {lab && <div className="-mt-2 text-xs text-slate-500">🕘 {hoursSummary(lab.schedule)}{lab.facilities.length ? ` · ${lab.facilities.join(", ")}` : ""}</div>}
            <Field label="Date"><input className="input" type="date" required min={today()} value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Start"><select className="input" required value={f.start} onChange={(e) => setF({ ...f, start: e.target.value, end: "" })}>
                <option value="">Choose…</option>{startOptions.map((s) => <option key={s.start}>{s.start}</option>)}</select></Field>
              <Field label="End"><select className="input" required value={f.end} onChange={(e) => setF({ ...f, end: e.target.value })} disabled={!f.start}>
                <option value="">Choose…</option>{endOptions.map((t) => <option key={t}>{t}</option>)}</select></Field>
            </div>
            <Field label={`Number of attendees${lab ? ` (capacity ${lab.capacity})` : ""}`}>
              <input className="input" type="number" min={1} max={lab?.capacity || 1000} required value={f.attendees} onChange={(e) => setF({ ...f, attendees: e.target.value })} /></Field>
            <Field label="Purpose"><textarea className="input h-20" required minLength={3} maxLength={500} placeholder="For example: Data structures practical, batch B" value={f.purpose} onChange={(e) => setF({ ...f, purpose: e.target.value })} /></Field>
            {violations.length > 0 ? (
              <Alert tone="error"><b>This booking cannot be requested:</b><ul className="mt-1 list-disc pl-5">{violations.map((v, i) => <li key={i}><code>{v.rule}</code> {v.message}</li>)}</ul></Alert>
            ) : <Alert tone="error">{error}</Alert>}
            <Button type="submit" disabled={busy || !f.start || !f.end} className="w-full">{busy ? "Sending…" : "Request booking"}</Button>
          </form>
        </Card>
        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between"><h2 className="font-bold text-slate-900">Availability on {f.date}</h2>
            <div className="flex gap-1.5"><Pill tone="ok">Free</Pill><Pill tone="bad">Booked</Pill><Pill>Closed</Pill></div></div>
          {!avail ? <Spinner /> : avail.closures.length > 0 ? <Alert tone="warn">Closed: {avail.closures.map((c) => c.reason).join("; ")}</Alert>
            : slots.length === 0 ? <Alert tone="warn">The lab has no opening hours on this day.</Alert>
            : <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
                {slots.map((s) => (
                  <button key={s.start} type="button" disabled={s.status !== "free"} onClick={() => pick(s)}
                    className={`rounded-lg border px-2 py-1.5 text-xs font-semibold transition ${SLOT[s.status]} ${f.start === s.start ? "ring-2 ring-brand-500" : ""}`}>{s.start}</button>
                ))}
              </div>}
          <p className="mt-3 text-xs text-slate-500">Click a free slot to start a booking, then change the end time if you need longer. Other requests awaiting approval do not block a slot; the first one approved gets it.</p>
        </Card>
      </div>
    </>
  );
}
