import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errMsg } from "../../api/client.js";
import { Alert, Card, Empty, PageHeader, Spinner, StatusPill } from "../../components/ui.jsx";
import { STAGE_LABEL, when } from "../../lib/labels.js";

export default function MyRequests() {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { api.get("/my-requests").then((r) => setRows(r.data)).catch((e) => setError(errMsg(e))); }, []);
  return (
    <>
      <PageHeader title="My Requests" subtitle="Everything you have submitted, with live progress" />
      <Alert tone="error">{error}</Alert>
      {!rows && !error && <Spinner />}
      {rows?.length === 0 && <Empty>No requests yet. Use <Link to="/new" className="font-semibold text-brand-700">New Request</Link> to create one.</Empty>}
      {rows?.length > 0 && (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-4 py-2">Request</th><th className="px-4 py-2">Service</th><th className="px-4 py-2">Status</th><th className="px-4 py-2">Date</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50">
                  <td className="max-w-md px-4 py-3"><Link to={`/requests/${r.id}`} className="font-semibold text-brand-700 hover:underline">{r.id}</Link><div className="truncate text-xs text-slate-500">{r.text}</div></td>
                  <td className="px-4 py-3">{r.service || "-"}</td>
                  <td className="px-4 py-3"><StatusPill status={r.status} label={STAGE_LABEL[r.stage]} /></td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-500">{when(r.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </>
  );
}
