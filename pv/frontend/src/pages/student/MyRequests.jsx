import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import api, { errMsg } from "../../api/client.js";
import { Alert, Card, ConfirmDialog, DeleteButton, Empty, PageHeader, Spinner, StatusPill } from "../../components/ui.jsx";
import { STAGE_LABEL, serviceStyle, when } from "../../lib/labels.js";

export default function MyRequests() {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  const [ask, setAsk] = useState(null); // the request waiting for "are you sure?"
  const [busy, setBusy] = useState(false);
  const [dlgError, setDlgError] = useState("");
  const [notice, setNotice] = useState("");
  const load = useCallback(() => api.get("/my-requests").then((r) => setRows(r.data)).catch((e) => setError(errMsg(e))), []);
  useEffect(() => { load(); }, [load]);

  const working = useRef(false); // ignores a second click while the first delete is still running
  async function remove() {
    if (working.current || !ask) return;
    working.current = true; setBusy(true); setDlgError("");
    const id = ask.id;
    try {
      await api.delete(`/requests/${id}`);
      setNotice(`Deleted ${id}.`); setAsk(null); await load();
    } catch (e) {
      if (e.response?.status === 404) { setNotice(`${id} was already deleted.`); setAsk(null); await load(); } // already gone: nothing left to do
      else setDlgError(errMsg(e));
    } finally { working.current = false; setBusy(false); }
  }
  return (
    <>
      <PageHeader title="My Requests" subtitle="Everything you have submitted, with live progress" />
      <Alert tone="error">{error}</Alert>
      <Alert tone="ok" className="mb-3">{notice}</Alert>
      {!rows && !error && <Spinner />}
      {rows?.length === 0 && <Empty>No requests yet. Use <Link to="/new" className="font-semibold text-brand-700">New Request</Link> to create one.</Empty>}
      {rows?.length > 0 && (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-gradient-to-r from-slate-50 to-brand-50/60 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Request</th><th className="px-4 py-3">Service</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Date</th><th className="px-4 py-3" /></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((r) => (
                <tr key={r.id} className="transition hover:bg-brand-50/50">
                  <td className="max-w-md px-4 py-3"><Link to={`/requests/${r.id}`} className="font-semibold text-brand-700 hover:underline">{r.id}</Link><div className="truncate text-xs text-slate-500">{r.text}</div></td>
                  <td className="px-4 py-3">{r.service ? <span className="whitespace-nowrap">{serviceStyle(r.service).emoji} {r.service.replace(/_/g, " ")}</span> : "-"}</td>
                  <td className="px-4 py-3"><StatusPill status={r.status} label={STAGE_LABEL[r.stage]} /></td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-500">{when(r.created_at)}</td>
                  <td className="px-4 py-3 text-right"><DeleteButton label="Delete" disabled={r.status === "queued" || r.status === "running"} onClick={() => { setDlgError(""); setAsk(r); }} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      <ConfirmDialog open={!!ask} title="Delete this request?" confirmLabel="Delete request" busy={busy} error={dlgError} onConfirm={remove} onCancel={() => setAsk(null)}>
        <p><b>{ask?.id}</b>: {ask?.text}</p>
        <p>This removes the request, its steps, history and uploaded files. It cannot be undone.</p>
      </ConfirmDialog>
    </>
  );
}
