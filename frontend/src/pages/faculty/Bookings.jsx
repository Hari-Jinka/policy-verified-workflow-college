import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errMsg } from "../../api/client.js";
import { Alert, Button, Card, Empty, PageHeader, Pill, Spinner, Tabs } from "../../components/ui.jsx";
import ReasonDialog from "../../components/ReasonDialog.jsx";
import { today } from "../../lib/labels.js";

export function BookingList({ scope, canCancel = true }) {
  const [rows, setRows] = useState(null);
  const [ask, setAsk] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const load = useCallback(() => api.get("/bookings", { params: { scope } }).then((r) => setRows(r.data)).catch((e) => setError(errMsg(e))), [scope]);
  useEffect(() => { load(); }, [load]);
  async function cancel(reason) {
    setBusy(true); setError("");
    try { await api.post(`/bookings/${ask.id}/cancel`, { reason }); setAsk(null); await load(); }
    catch (e) { setError(errMsg(e)); }
    finally { setBusy(false); }
  }
  if (!rows) return error ? <Alert tone="error">{error}</Alert> : <Spinner />;
  if (!rows.length) return <Empty>No bookings yet.</Empty>;
  return (
    <>
      <div className="space-y-3">
        {rows.map((b) => (
          <Card key={b.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
            <div>
              <div className="font-bold text-slate-900">{b.lab_name} <span className="text-xs font-semibold text-slate-400">{b.lab_code}</span></div>
              <div className="text-sm text-slate-600">{b.booking_date} · {b.start_time}–{b.end_time} · {b.attendees} attendees</div>
              <div className="text-xs text-slate-500">{b.purpose}{scope === "managed" ? ` · ${b.booked_by}` : ""} · <Link className="text-brand-700 hover:underline" to={`/requests/${b.request_id}`}>request</Link></div>
              {b.cancel_reason && <div className="text-xs text-rose-600">Cancelled: {b.cancel_reason}</div>}
            </div>
            <div className="flex items-center gap-2">
              <Pill tone={b.status === "confirmed" ? "ok" : "plain"} dot>{b.status === "confirmed" ? "Confirmed" : "Cancelled"}</Pill>
              {canCancel && b.status === "confirmed" && b.booking_date >= today() && <Button variant="danger" onClick={() => { setError(""); setAsk(b); }}>Cancel</Button>}
            </div>
          </Card>
        ))}
      </div>
      <ReasonDialog open={!!ask} title="Cancel this booking?" confirmLabel="Cancel booking" busy={busy} error={error} onConfirm={cancel} onCancel={() => setAsk(null)}>
        <p>{ask?.lab_name} on <b>{ask?.booking_date}</b>, {ask?.start_time}–{ask?.end_time}. The time is released for others and the person who booked is notified.</p>
      </ReasonDialog>
    </>
  );
}

export default function Bookings() {
  const [tab, setTab] = useState("Upcoming and past");
  return (
    <>
      <PageHeader title="My Bookings" subtitle="Confirmed and cancelled laboratory bookings" />
      <Tabs tabs={["Upcoming and past"]} value={tab} onChange={setTab} />
      <div className="mt-5"><BookingList scope="mine" /></div>
    </>
  );
}
