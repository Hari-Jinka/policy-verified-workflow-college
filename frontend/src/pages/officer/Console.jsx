import { useCallback, useEffect, useRef, useState } from "react";
import api, { errMsg } from "../../api/client.js";
import { Rounds, Violations } from "../../components/RequestResult.jsx";
import { useAuth } from "../../auth/AuthContext.jsx";
import { Alert, Button, Card, ConfirmDialog, DeleteButton, Empty, PageHeader, Pill, Spinner, Stat, StatusPill, Tabs } from "../../components/ui.jsx";
import { when } from "../../lib/labels.js";

const BUCKETS = { Referred: "referred", Pending: "pending", Verified: "verified", Resolved: "resolved", All: "all" };

function Detail({ rid, onChanged }) {
  const { user } = useAuth();
  const [ask, setAsk] = useState(false);
  const [delError, setDelError] = useState("");
  const [t, setT] = useState(null);
  const [res, setRes] = useState(null);
  const [tab, setTab] = useState("Overview");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [a, b] = await Promise.all([api.get(`/requests/${rid}/trace`), api.get(`/requests/${rid}`)]);
      setT(a.data); setRes(b.data); setError("");
    } catch (e) { setError(errMsg(e)); }
  }, [rid]);
  useEffect(() => { setT(null); setRes(null); setNote(""); setTab("Overview"); load(); }, [rid, load]);

  async function act(kind) {
    setBusy(true); setError("");
    try { await api.post(`/requests/${rid}/${kind}`, { note }); await load(); onChanged(); }
    catch (e) { setError(errMsg(e)); }
    finally { setBusy(false); }
  }
  const working = useRef(false);
  async function remove() {
    if (working.current) return;
    working.current = true; setBusy(true); setDelError("");
    try { await api.delete(`/requests/${rid}`); setAsk(false); onChanged(); }
    catch (e) {
      if (e.response?.status === 404) { setAsk(false); onChanged(); } // already gone
      else setDelError(errMsg(e));
    } finally { working.current = false; setBusy(false); }
  }
  if (error && !t) return <Alert tone="error">{error}</Alert>;
  if (!t || !res) return <Spinner />;
  const last = t.rounds[t.rounds.length - 1];
  const needsDecision = ["referred", "failed"].includes(res.status) && !res.decision;

  return (
    <Card className="p-4">
      <h2 className="mb-3 text-lg font-bold">Request Details — {rid}</h2>
      <div className="grid gap-4 2xl:grid-cols-[minmax(0,1fr)_16rem]">
        <div>
          <Tabs tabs={["Overview", "Violations", "Workflow Trace", "Audit Log"]} value={tab} onChange={setTab} />
          <div className="mt-4 space-y-3 text-sm">
            {tab === "Overview" && (
              <>
                <div className="space-y-1">
                  <div><b>Student:</b> {t.requester || "-"}</div>
                  <div><b>Service:</b> {t.service || "not identified"}</div>
                  <div><b>Requested on:</b> {when(t.created_at)} UTC</div>
                  <div><b>Status:</b> <StatusPill status={res.status} /></div>
                </div>
                <p><b>Request text:</b> {t.text}</p>
                {res.reason && <p className="text-xs text-slate-500">System reason: {res.reason}</p>}
                {last && <Violations items={last.violations} />}
              </>
            )}
            {tab === "Violations" && <Rounds rounds={t.rounds} />}
            {tab === "Workflow Trace" && (
              t.rounds.length === 0 ? <p className="text-slate-500">No rounds recorded.</p> : t.rounds.map((r) => (
                <details key={r.round} className="rounded-lg border border-slate-200">
                  <summary className="cursor-pointer px-3 py-2 font-semibold">Raw model output, round {r.round}</summary>
                  <pre className="overflow-x-auto border-t border-slate-200 bg-slate-50 p-3 text-xs">{r.raw || ""}</pre>
                </details>
              ))
            )}
            {tab === "Audit Log" && (
              <ul className="space-y-1">{t.audit.map((a, i) => <li key={i}><code className="text-xs text-slate-500">{(a.time || "").slice(0, 19).replace("T", " ")}</code> {a.event}</li>)}</ul>
            )}
          </div>
        </div>
        <aside className="space-y-3 border-slate-200 2xl:border-l 2xl:pl-4">
          <div className="text-sm font-bold">Applicable Rules {t.rules && <Pill tone="plain">{t.rules.version}</Pill>}</div>
          {t.rules ? t.rules.rules.map((r) => (
            <div key={r.id} className="rounded-lg bg-slate-50 p-2 text-xs"><b className="mr-1 text-brand-700">{r.id}</b>{r.message}</div>
          )) : <p className="text-xs text-slate-500">No rules defined for this service.</p>}
          <hr />
          {res.decision && <Alert tone="ok">{res.decision.type[0].toUpperCase() + res.decision.type.slice(1)} by {res.decision.by}: {res.decision.note}</Alert>}
          {needsDecision && (
            <div className="space-y-2">
              <input className="input" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} placeholder="Officer note (required)" aria-label="Officer note" />
              <Alert tone="error">{error}</Alert>
              <Button className="w-full" disabled={busy || note.trim().length < 3 || !t.rounds.length} onClick={() => act("approve")}
                title="Releases the last draft to the student, marked as NOT auto-verified.">Approve &amp; Release</Button>
              <Button variant="secondary" className="w-full" disabled={busy || note.trim().length < 3} onClick={() => act("resolve")}
                title="You handled it outside the system. Nothing is released.">Resolve Manually</Button>
            </div>
          )}
          {!res.decision && !needsDecision && <p className="text-xs text-slate-500">No action needed.</p>}
          {user.role === "admin" && <><hr /><DeleteButton label="Delete this request" className="w-full justify-center border-red-200" onClick={() => { setDelError(""); setAsk(true); }} /></>}
        </aside>
      </div>
      <ConfirmDialog open={ask} title="Delete this request?" confirmLabel="Delete request" busy={busy} error={delError} onConfirm={remove} onCancel={() => setAsk(false)}>
        <p>Request <b>{rid}</b> from {t.requester || "unknown"} will be removed with its steps, history and uploaded files. It cannot be undone.</p>
      </ConfirmDialog>
    </Card>
  );
}

export default function Console() {
  const [stats, setStats] = useState(null);
  const [bucket, setBucket] = useState("Referred");
  const [q, setQ] = useState("");
  const [rows, setRows] = useState(null);
  const [rid, setRid] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [s, r] = await Promise.all([api.get("/stats"), api.get("/requests", { params: { bucket: BUCKETS[bucket], ...(q ? { q } : {}) } })]);
      setStats(s.data); setRows(r.data); setError("");
      setRid((cur) => (cur && r.data.some((x) => x.id === cur) ? cur : r.data[0]?.id || null));
    } catch (e) { setError(errMsg(e)); }
  }, [bucket, q]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);

  return (
    <>
      <PageHeader title="Review Console" subtitle="Requests that need a human decision" />
      <Alert tone="error">{error}</Alert>
      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Total Requests" value={stats?.total} tone="info" />
        <Stat label="Verified" value={stats?.verified} tone="ok" />
        <Stat label="Pending Review" value={stats?.pending} tone="warn" />
        <Stat label="Referred" value={stats?.referred} tone="bad" />
      </div>
      <div className="grid gap-5 lg:grid-cols-[22rem_minmax(0,1fr)]">
        <div className="space-y-3">
          <Tabs fill tabs={Object.keys(BUCKETS)} value={bucket} onChange={setBucket} />
          <input className="input" placeholder="Search by request ID or name…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search" />
          {!rows ? <Spinner /> : rows.length === 0 ? <Empty>Nothing here.</Empty> : (
            <Card className="max-h-[32rem] divide-y divide-slate-100 overflow-y-auto">
              {rows.map((r) => (
                <button key={r.id} onClick={() => setRid(r.id)} className={`block w-full border-l-4 px-3 py-2.5 text-left transition hover:bg-slate-50 ${rid === r.id ? "border-brand-500 bg-brand-50" : "border-transparent"}`}>
                  <div className="flex items-center justify-between gap-2"><span className="text-sm font-semibold">{r.id}</span><StatusPill status={r.status} /></div>
                  <div className="truncate text-xs text-slate-500">{r.requester || "-"} · {when(r.created_at).slice(5, 10)}</div>
                </button>
              ))}
            </Card>
          )}
        </div>
        <div>{rid ? <Detail rid={rid} onChanged={load} /> : <Empty>Select a request to see its details.</Empty>}</div>
      </div>
    </>
  );
}
