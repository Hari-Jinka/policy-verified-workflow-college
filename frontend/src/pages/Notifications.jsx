import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errMsg } from "../api/client.js";
import { Alert, Button, Card, Empty, PageHeader, Spinner } from "../components/ui.jsx";
import { when } from "../lib/labels.js";

export default function Notifications() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const load = useCallback(() => api.get("/notifications").then((r) => setData(r.data)).catch((e) => setError(errMsg(e))), []);
  useEffect(() => { load(); }, [load]);
  async function readAll() { await api.post("/notifications/read", {}); load(); }
  return (
    <>
      <PageHeader title="Notifications" subtitle={data ? `${data.unread} unread` : ""}>
        {data?.unread > 0 && <Button variant="secondary" onClick={readAll}>Mark all as read</Button>}
      </PageHeader>
      <Alert tone="error">{error}</Alert>
      {!data && !error && <Spinner />}
      {data?.items.length === 0 && <Empty>You have no notifications.</Empty>}
      <div className="space-y-2">
        {data?.items.map((n) => (
          <Card key={n.id} className={`p-4 ${n.read ? "" : "border-brand-300 bg-brand-50/50"}`}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="font-semibold text-slate-900">{!n.read && <span className="mr-2 inline-block h-2 w-2 rounded-full bg-brand-500" />}{n.title}</div>
                {n.body && <div className="text-sm text-slate-600">{n.body}</div>}
                {n.request_id && <Link to={`/requests/${n.request_id}`} onClick={() => api.post("/notifications/read", { id: n.id })} className="text-xs font-semibold text-brand-700 hover:underline">Open request</Link>}
              </div>
              <div className="shrink-0 text-xs text-slate-400">{when(n.created_at)}</div>
            </div>
          </Card>
        ))}
      </div>
    </>
  );
}
