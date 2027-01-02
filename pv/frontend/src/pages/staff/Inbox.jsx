import { useCallback, useEffect, useState } from "react";
import api, { errMsg } from "../../api/client.js";
import { useAuth } from "../../auth/AuthContext.jsx";
import { Alert, Button, Card, PageHeader, Spinner } from "../../components/ui.jsx";
import { downloadDocument } from "../../lib/download.js";
import { roleName, stepTitle, when } from "../../lib/labels.js";

function TaskCard({ t, onDone }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function decide(decision) {
    setBusy(true); setError("");
    try { await api.post(`/tasks/${t.id}/decide`, { decision, note }); await onDone(); }
    catch (e) { setError(errMsg(e)); setBusy(false); }
  }
  return (
    <Card className="space-y-3 p-4">
      <div className="text-sm"><b>{stepTitle(t)}</b> · request <code className="rounded bg-slate-100 px-1.5">{t.request_id}</code> · {t.requester || "-"} · {t.service || "-"}</div>
      <div className="text-xs text-slate-500">Requested {when(t.requested_at)}</div>
      <p className="text-sm">{t.request_text}</p>
      {t.booking && <div className="rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-900">Lab #{t.booking.lab_id} · {t.booking.date} {t.booking.start}–{t.booking.end} · {t.booking.attendees} attendees</div>}
      {t.documents.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {t.documents.map((d) => (
            <button key={d.id} onClick={() => downloadDocument(d).catch((e) => setError(errMsg(e)))}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">⬇ {d.label}: {d.filename}</button>
          ))}
        </div>
      )}
      <input className="input" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note (required when rejecting)" aria-label="Note" />
      <Alert tone="error">{error}</Alert>
      <div className="flex gap-2">
        <Button disabled={busy} onClick={() => decide("approve")}>Approve</Button>
        <Button variant="danger" disabled={busy || note.trim().length < 3} onClick={() => decide("reject")}>Reject</Button>
      </div>
    </Card>
  );
}

export default function Inbox() {
  const { user } = useAuth();
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const load = useCallback(() => api.get("/inbox").then((r) => setItems(r.data)).catch((e) => setError(errMsg(e))), []);
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t); }, [load]);
  return (
    <>
      <PageHeader title="My Tasks" subtitle={`Steps waiting for you as ${roleName(user.role)}`} />
      <Alert tone="error">{error}</Alert>
      {!items && !error && <Spinner />}
      {items?.length === 0 && <Alert tone="ok">Nothing is waiting for you right now.</Alert>}
      <div className="space-y-4">{items?.map((t) => <TaskCard key={t.id} t={t} onDone={load} />)}</div>
    </>
  );
}
