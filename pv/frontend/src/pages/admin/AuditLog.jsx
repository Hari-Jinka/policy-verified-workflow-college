import { useEffect, useState } from "react";
import api, { errMsg } from "../../api/client.js";
import { Alert, Card, PageHeader, Spinner } from "../../components/ui.jsx";
import { when } from "../../lib/labels.js";

export default function AuditLog() {
  const [rows, setRows] = useState(null);
  const [q, setQ] = useState("");
  const [error, setError] = useState("");
  useEffect(() => { api.get("/admin/audit", { params: { limit: 500 } }).then((r) => setRows(r.data)).catch((e) => setError(errMsg(e))); }, []);
  const shown = (rows || []).filter((r) => !q || `${r.action} ${r.actor} ${r.detail} ${r.entity_id}`.toLowerCase().includes(q.toLowerCase()));
  return (
    <>
      <PageHeader title="Audit Log" subtitle="Who did what and when. Entries can be added but never changed.">
        <input className="input w-60" placeholder="Filter…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Filter" />
      </PageHeader>
      <Alert tone="error">{error}</Alert>
      {!rows && !error && <Spinner />}
      {rows && (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Time (UTC)</th><th className="px-4 py-3">Who</th><th className="px-4 py-3">Action</th><th className="px-4 py-3">Entity</th><th className="px-4 py-3">Detail</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {shown.map((r) => (
                <tr key={r.id}><td className="whitespace-nowrap px-4 py-2 text-xs text-slate-500">{when(r.ts)}</td><td className="px-4 py-2">{r.actor}</td>
                  <td className="px-4 py-2"><code className="rounded bg-slate-100 px-1.5 text-xs">{r.action}</code></td><td className="px-4 py-2 text-xs">{r.entity} {r.entity_id}</td><td className="px-4 py-2 text-slate-600">{r.detail}</td></tr>
              ))}
              {shown.length === 0 && <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-500">Nothing to show.</td></tr>}
            </tbody>
          </table>
        </Card>
      )}
    </>
  );
}
