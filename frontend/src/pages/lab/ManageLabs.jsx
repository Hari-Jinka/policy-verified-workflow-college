import { useCallback, useEffect, useState } from "react";
import api, { errMsg } from "../../api/client.js";
import { useAuth } from "../../auth/AuthContext.jsx";
import { Alert, Button, Card, Empty, Field, PageHeader, Pill, Spinner, Tabs } from "../../components/ui.jsx";
import { BookingList } from "../faculty/Bookings.jsx";
import { DAYS, hasAny, hoursSummary, today } from "../../lib/labels.js";

const emptyForm = () => ({ id: null, code: "", name: "", department_id: "", location: "", capacity: 30, max_booking_minutes: "", description: "",
  incharge_user_id: "", facilities: "", active: true, days: DAYS.map((_, i) => ({ on: i < 5, open: "09:00", close: "17:00" })) });

function toForm(l) {
  const days = DAYS.map((_, i) => { const w = l.schedule.find((x) => x.weekday === i); return { on: !!w, open: w?.open_time || "09:00", close: w?.close_time || "17:00" }; });
  return { id: l.id, code: l.code, name: l.name, department_id: l.department_id ?? "", location: l.location || "", capacity: l.capacity,
    max_booking_minutes: l.max_booking_minutes ?? "", description: l.description || "", incharge_user_id: l.incharge_user_id ?? "",
    facilities: l.facilities.join("\n"), active: !!l.active, days };
}

function LabEditor({ form, setForm, depts, incharges, isAdmin, onSave, onCancel, busy }) {
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const setDay = (i, patch) => setForm({ ...form, days: form.days.map((d, j) => (j === i ? { ...d, ...patch } : d)) });
  return (
    <Card className="space-y-4 p-5">
      <h2 className="text-lg font-bold">{form.id ? `Edit ${form.code}` : "New laboratory"}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Code"><input className="input" disabled={!!form.id} required value={form.code} onChange={set("code")} /></Field>
        <Field label="Name"><input className="input" required minLength={2} value={form.name} onChange={set("name")} /></Field>
        <Field label="Department"><select className="input" value={form.department_id} onChange={set("department_id")}><option value="">None</option>{depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></Field>
        <Field label="Location"><input className="input" value={form.location} onChange={set("location")} /></Field>
        <Field label="Capacity (seats)"><input className="input" type="number" min={1} required value={form.capacity} onChange={set("capacity")} /></Field>
        <Field label="Longest booking (minutes, blank = no limit)"><input className="input" type="number" min={5} value={form.max_booking_minutes} onChange={set("max_booking_minutes")} /></Field>
        {isAdmin && <Field label="Lab in-charge"><select className="input" value={form.incharge_user_id} onChange={set("incharge_user_id")}><option value="">Not assigned</option>{incharges.map((u) => <option key={u.id} value={u.id}>{u.name} ({u.username})</option>)}</select></Field>}
        {form.id && <label className="flex items-center gap-2 pt-6 text-sm"><input type="checkbox" className="h-4 w-4 accent-brand-600" checked={form.active} onChange={set("active")} /> Open for booking</label>}
      </div>
      <Field label="Description"><textarea className="input h-16" value={form.description} onChange={set("description")} /></Field>
      <Field label="Facilities (one per line)"><textarea className="input h-24" value={form.facilities} onChange={set("facilities")} /></Field>
      <div>
        <div className="label">Opening hours</div>
        <div className="space-y-1.5">
          {form.days.map((d, i) => (
            <div key={i} className="flex flex-wrap items-center gap-3 text-sm">
              <label className="flex w-20 items-center gap-2"><input type="checkbox" className="h-4 w-4 accent-brand-600" checked={d.on} onChange={(e) => setDay(i, { on: e.target.checked })} />{DAYS[i]}</label>
              {d.on ? <><input className="input w-32" type="time" value={d.open} onChange={(e) => setDay(i, { open: e.target.value })} /><span>to</span><input className="input w-32" type="time" value={d.close} onChange={(e) => setDay(i, { close: e.target.value })} /></> : <span className="text-slate-400">Closed</span>}
            </div>
          ))}
        </div>
      </div>
      <div className="flex gap-2"><Button onClick={onSave} disabled={busy}>{busy ? "Saving…" : "Save laboratory"}</Button><Button variant="secondary" onClick={onCancel}>Cancel</Button></div>
    </Card>
  );
}

function LabsTab({ isAdmin }) {
  const [labs, setLabs] = useState(null);
  const [depts, setDepts] = useState([]);
  const [incharges, setIncharges] = useState([]);
  const [form, setForm] = useState(null);
  const [msg, setMsg] = useState({ tone: "", text: "" });
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api.get("/labs", { params: { include_inactive: true } }).then((r) => setLabs(r.data)).catch((e) => setMsg({ tone: "error", text: errMsg(e) })), []);
  useEffect(() => {
    load();
    api.get("/departments").then((r) => setDepts(r.data)).catch(() => {});
    if (isAdmin) api.get("/admin/users").then((r) => setIncharges(r.data.filter((u) => u.roles.includes("lab_incharge") && u.active))).catch(() => {});
  }, [load, isAdmin]);

  async function save() {
    const schedule = form.days.map((d, i) => (d.on ? { weekday: i, open_time: d.open, close_time: d.close } : null)).filter(Boolean);
    const body = { name: form.name, department_id: form.department_id ? Number(form.department_id) : null, location: form.location || null,
      capacity: Number(form.capacity), description: form.description || null, max_booking_minutes: form.max_booking_minutes ? Number(form.max_booking_minutes) : null,
      facilities: form.facilities.split("\n").map((x) => x.trim()).filter(Boolean), schedule };
    if (isAdmin) body.incharge_user_id = form.incharge_user_id ? Number(form.incharge_user_id) : null;
    setBusy(true); setMsg({ tone: "", text: "" });
    try {
      if (form.id) await api.put(`/labs/${form.id}`, { ...body, active: form.active });
      else await api.post("/labs", { ...body, code: form.code });
      setForm(null); setMsg({ tone: "ok", text: "Saved." }); load();
    } catch (e) { setMsg({ tone: "error", text: errMsg(e) }); }
    finally { setBusy(false); }
  }
  if (form) return <><Alert tone={msg.tone || "info"} className="mb-3">{msg.text}</Alert><LabEditor form={form} setForm={setForm} depts={depts} incharges={incharges} isAdmin={isAdmin} onSave={save} onCancel={() => setForm(null)} busy={busy} /></>;
  return (
    <div className="space-y-4">
      <Alert tone={msg.tone || "info"}>{msg.text}</Alert>
      <Button onClick={() => setForm(emptyForm())}>+ New laboratory</Button>
      {!labs ? <Spinner /> : labs.length === 0 ? <Empty>No laboratories yet. Add the first one.</Empty> : (
        <div className="grid gap-3 md:grid-cols-2">
          {labs.map((l) => (
            <Card key={l.id} className="p-4">
              <div className="flex items-start justify-between gap-2">
                <div><div className="text-xs font-bold uppercase text-brand-600">{l.code}</div><div className="font-bold">{l.name}</div></div>
                <div className="flex gap-1.5">{!l.active && <Pill tone="bad">Closed for booking</Pill>}<Pill tone="info">{l.capacity} seats</Pill></div>
              </div>
              <div className="mt-1 text-xs text-slate-500">{hoursSummary(l.schedule)}</div>
              <div className="mt-1 text-xs text-slate-500">{l.incharge_name ? `In-charge: ${l.incharge_name}` : "No in-charge assigned"}</div>
              <Button variant="secondary" className="mt-3" onClick={() => { setMsg({ tone: "", text: "" }); setForm(toForm(l)); }}>Edit</Button>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

function ClosuresTab({ isAdmin }) {
  const [labs, setLabs] = useState(null);
  const [f, setF] = useState({ lab_id: "", start_date: today(), end_date: today(), reason: "", cancel_affected: false });
  const [msg, setMsg] = useState({ tone: "", text: "" });
  const load = useCallback(() => api.get("/labs", { params: { include_inactive: true } }).then((r) => setLabs(r.data)), []);
  useEffect(() => { load().catch((e) => setMsg({ tone: "error", text: errMsg(e) })); }, [load]);
  const mine = (labs || []).filter((l) => isAdmin || l.closures !== undefined);
  const closures = Object.values(Object.fromEntries((labs || []).flatMap((l) => l.closures.map((c) => [c.id, { ...c, lab: l.name }]))));
  async function add(e) {
    e.preventDefault();
    try {
      const { data } = await api.post("/closures", { ...f, lab_id: f.lab_id ? Number(f.lab_id) : null });
      setMsg({ tone: "ok", text: data.affected_bookings.length ? `Closure added. ${data.affected_bookings.length} confirmed booking(s) fall in it${data.cancelled ? " and were cancelled" : "; review them under Bookings"}.` : "Closure added." });
      setF({ ...f, reason: "" }); load();
    } catch (err) { setMsg({ tone: "error", text: errMsg(err) }); }
  }
  async function remove(id) { try { await api.delete(`/closures/${id}`); load(); } catch (err) { setMsg({ tone: "error", text: errMsg(err) }); } }
  return (
    <div className="grid gap-5 lg:grid-cols-[20rem_1fr]">
      <Card className="p-4">
        <h2 className="mb-3 font-bold">Close a lab (maintenance, holiday, exam)</h2>
        <form onSubmit={add} className="space-y-3">
          <Field label="Laboratory"><select className="input" required={!isAdmin} value={f.lab_id} onChange={(e) => setF({ ...f, lab_id: e.target.value })}>
            {isAdmin && <option value="">All laboratories</option>}{mine.map((l) => <option key={l.id} value={l.id}>{l.code} · {l.name}</option>)}</select></Field>
          <div className="grid grid-cols-2 gap-2">
            <Field label="From"><input className="input" type="date" required value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} /></Field>
            <Field label="To"><input className="input" type="date" required value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></Field>
          </div>
          <Field label="Reason"><input className="input" required minLength={3} maxLength={200} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></Field>
          <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-0.5 h-4 w-4 accent-rose-600" checked={f.cancel_affected} onChange={(e) => setF({ ...f, cancel_affected: e.target.checked })} /> Also cancel confirmed bookings in this period (they are notified)</label>
          <Alert tone={msg.tone || "info"}>{msg.text}</Alert>
          <Button type="submit" className="w-full">Add closure</Button>
        </form>
      </Card>
      <div className="space-y-2">
        <h2 className="font-bold">Upcoming closures</h2>
        {!labs ? <Spinner /> : closures.length === 0 ? <Empty>No closures are planned.</Empty> : closures.map((c) => (
          <Card key={c.id} className="flex items-center justify-between gap-3 p-3 text-sm">
            <div><b>{c.lab_id ? c.lab : "All laboratories"}</b> · {c.start_date}{c.end_date !== c.start_date ? ` to ${c.end_date}` : ""}<div className="text-xs text-slate-500">{c.reason}</div></div>
            <Button variant="danger" onClick={() => remove(c.id)}>Remove</Button>
          </Card>
        ))}
      </div>
    </div>
  );
}

function DepartmentsTab() {
  const [rows, setRows] = useState(null);
  const [f, setF] = useState({ code: "", name: "" });
  const [msg, setMsg] = useState({ tone: "", text: "" });
  const load = useCallback(() => api.get("/departments").then((r) => setRows(r.data)), []);
  useEffect(() => { load(); }, [load]);
  async function add(e) {
    e.preventDefault();
    try { await api.post("/admin/departments", f); setF({ code: "", name: "" }); setMsg({ tone: "ok", text: "Department added." }); load(); }
    catch (err) { setMsg({ tone: "error", text: errMsg(err) }); }
  }
  return (
    <div className="grid gap-5 lg:grid-cols-[20rem_1fr]">
      <Card className="p-4"><form onSubmit={add} className="space-y-3">
        <Field label="Code"><input className="input" required value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></Field>
        <Field label="Name"><input className="input" required minLength={2} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Alert tone={msg.tone || "info"}>{msg.text}</Alert><Button type="submit" className="w-full">Add department</Button></form></Card>
      <div className="space-y-2">{!rows ? <Spinner /> : rows.length === 0 ? <Empty>No departments yet.</Empty> : rows.map((d) => <Card key={d.id} className="p-3 text-sm"><b>{d.code}</b> · {d.name}</Card>)}</div>
    </div>
  );
}

export default function ManageLabs() {
  const { user } = useAuth();
  const isAdmin = hasAny(user, ["admin"]);
  const tabs = ["Labs", "Closures", "Bookings", ...(isAdmin ? ["Departments"] : [])];
  const [tab, setTab] = useState("Labs");
  return (
    <>
      <PageHeader title="Manage Labs" subtitle="Capacity, facilities, opening hours, closures and bookings. Nothing here is built into the software." />
      <Tabs tabs={tabs} value={tab} onChange={setTab} />
      <div className="mt-5">
        {tab === "Labs" && <LabsTab isAdmin={isAdmin} />}
        {tab === "Closures" && <ClosuresTab isAdmin={isAdmin} />}
        {tab === "Bookings" && <BookingList scope="managed" />}
        {tab === "Departments" && <DepartmentsTab />}
      </div>
    </>
  );
}
