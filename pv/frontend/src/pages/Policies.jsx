import { useEffect, useState } from "react";
import api, { errMsg } from "../api/client.js";
import { Alert, Card, Empty, PageHeader, Spinner, Tabs } from "../components/ui.jsx";
import { when } from "../lib/labels.js";

export default function Policies() {
  const [tab, setTab] = useState("Current rules");
  const [pols, setPols] = useState(null);
  const [news, setNews] = useState(null);
  const [pick, setPick] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/policies").then((r) => { setPols(r.data); setPick(r.data[0]?.service || ""); }).catch((e) => setError(errMsg(e)));
    api.get("/announcements").then((r) => setNews(r.data)).catch(() => setNews([]));
  }, []);
  const p = pols?.find((x) => x.service === pick);

  return (
    <>
      <PageHeader title="Policies & Updates" subtitle="The rules every request is checked against, and what changed recently" />
      <Alert tone="error">{error}</Alert>
      <Tabs tabs={["Current rules", "What's new"]} value={tab} onChange={setTab} />
      <div className="mt-5">
        {tab === "Current rules" && (!pols ? <Spinner /> : (
          <div className="space-y-4">
            <select className="input max-w-sm" value={pick} onChange={(e) => setPick(e.target.value)} aria-label="Service">
              {pols.map((x) => <option key={x.service} value={x.service}>{x.name}</option>)}
            </select>
            {p && <p className="text-sm text-slate-500">{p.description}</p>}
            {p && !p.has_rules && <Alert tone="warn">No rules are published for this service yet. Requests for it are sent to an officer for manual handling.</Alert>}
            {p?.has_rules && (
              <Card className="overflow-hidden">
                <div className="border-b border-slate-200 px-4 py-3 text-sm"><b>Version {p.version}</b>{p.updated_at && ` · last updated ${p.updated_at.slice(0, 10)}`}{p.note && ` · ${p.note}`}</div>
                <ul className="divide-y divide-slate-100">
                  {p.rules.map((r) => <li key={r.id} className="flex gap-3 px-4 py-3 text-sm"><code className="h-fit rounded bg-brand-50 px-2 py-0.5 text-xs font-bold text-brand-700">{r.id}</code><span>{r.message}</span></li>)}
                </ul>
              </Card>
            )}
          </div>
        ))}
        {tab === "What's new" && (!news ? <Spinner /> : news.length === 0 ? <Empty>Nothing new yet.</Empty> : (
          <div className="space-y-3">
            {news.map((a, i) => (
              <Card key={i} className="p-4">
                <div className="font-semibold">{a.kind === "policy" ? "📜" : "📣"} {a.title}</div>
                <div className="text-xs text-slate-500">{when(a.created_at).slice(0, 10)} · {a.created_by}</div>
                {a.body && <p className="mt-2 text-sm">{a.body}</p>}
              </Card>
            ))}
          </div>
        ))}
      </div>
    </>
  );
}
