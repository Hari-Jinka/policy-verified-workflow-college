import { useCallback, useEffect, useState } from "react";
import api, { errMsg } from "../../api/client.js";
import { useAuth } from "../../auth/AuthContext.jsx";
import { Alert, Button, Card, Empty, Field, PageHeader, Pill, Spinner } from "../../components/ui.jsx";
import ReasonDialog from "../../components/ReasonDialog.jsx";
import { hasAny, when } from "../../lib/labels.js";

function Upload({ onDone }) {
  const [services, setServices] = useState([]);
  const [service, setService] = useState("lab_booking");
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState({ tone: "", text: "" });
  useEffect(() => { api.get("/services").then((r) => setServices(r.data)).catch(() => {}); }, []);
  async function submit(e) {
    e.preventDefault();
    const body = new FormData(); body.append("service", service); body.append("file", file);
    setBusy(true); setMsg({ tone: "", text: "" });
    try {
      const { data } = await api.post("/admin/policy-drafts", body);
      setMsg({ tone: "ok", text: `${data.draft.rules.length} rule(s) proposed${data.skipped.length ? `, ${data.skipped.length} candidate(s) dropped as invalid` : ""}. A reviewer must approve before anything changes.` });
      setFile(null); e.target.reset(); onDone();
    } catch (err) { setMsg({ tone: "error", text: errMsg(err) }); }
    finally { setBusy(false); }
  }
  return (
    <Card className="p-5">
      <h2 className="mb-1 font-bold">Upload a policy document</h2>
      <p className="mb-3 text-sm text-slate-500">PDF or DOCX. The language model proposes rules; they are saved as a draft and have no effect until a different person with the Policy Reviewer role approves them.</p>
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-[14rem_1fr_auto] sm:items-end">
        <Field label="Service"><select className="input" value={service} onChange={(e) => setService(e.target.value)}>{services.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></Field>
        <Field label="Document"><input className="input" type="file" accept=".pdf,.docx" required onChange={(e) => setFile(e.target.files[0])} /></Field>
        <Button type="submit" disabled={busy || !file}>{busy ? "Reading…" : "Extract rules"}</Button>
      </form>
      <Alert tone={msg.tone || "info"} className="mt-3">{msg.text}</Alert>
    </Card>
  );
}

export default function PolicyDrafts() {
  const { user } = useAuth();
  const isAdmin = hasAny(user, ["admin"]), isReviewer = hasAny(user, ["policy_reviewer"]);
  const [drafts, setDrafts] = useState(null);
  const [ask, setAsk] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const load = useCallback(() => api.get("/admin/policy-drafts").then((r) => setDrafts(r.data)).catch((e) => setError(errMsg(e))), []);
  useEffect(() => { load(); }, [load]);
  async function act(note) {
    setBusy(true); setError("");
    try { await api.post(`/admin/policy-drafts/${ask.d.id}/${ask.kind}`, { note }); setAsk(null); await load(); }
    catch (e) { setError(errMsg(e)); }
    finally { setBusy(false); }
  }
  return (
    <>
      <PageHeader title="Policy Documents" subtitle="Rules proposed from uploaded documents wait here for a reviewer" />
      <div className="space-y-5">
        {isAdmin && <Upload onDone={load} />}
        <Alert tone="error">{!ask && error}</Alert>
        {!drafts && !error && <Spinner />}
        {drafts?.length === 0 && <Empty>No drafts are waiting.</Empty>}
        {drafts?.map((d) => (
          <Card key={d.id} className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div><div className="font-bold">{d.service}</div><div className="text-xs text-slate-500">From {d.source_file} · uploaded by {d.created_by} · {when(d.created_at)}</div></div>
              <Pill tone="warn" dot>Draft</Pill>
            </div>
            <ul className="mt-3 space-y-2">
              {d.rules.map((r) => (
                <li key={r.id} className="rounded-xl bg-slate-50 p-3 text-sm"><code className="font-bold">{r.id}</code> <Pill tone="info">{r.type}</Pill> {r.message}
                  {r.evidence && <div className="mt-1 text-xs italic text-slate-500">“{r.evidence}”</div>}</li>
              ))}
            </ul>
            {isReviewer ? (
              d.created_by === user.name ? <p className="mt-3 text-sm text-amber-700">You uploaded this draft, so someone else must review it.</p> :
              <div className="mt-4 flex gap-2"><Button onClick={() => { setError(""); setAsk({ d, kind: "publish" }); }}>Approve and publish</Button><Button variant="danger" onClick={() => { setError(""); setAsk({ d, kind: "reject" }); }}>Reject</Button></div>
            ) : <p className="mt-3 text-sm text-slate-500">Waiting for a Policy Reviewer. Admins cannot approve policies.</p>}
          </Card>
        ))}
      </div>
      <ReasonDialog open={!!ask} title={ask?.kind === "publish" ? "Publish these rules?" : "Reject this draft?"} label="Note" confirmLabel={ask?.kind === "publish" ? "Publish" : "Reject"}
        tone={ask?.kind === "publish" ? "primary" : "danger-solid"} busy={busy} error={error} onConfirm={act} onCancel={() => setAsk(null)}>
        <p>{ask?.kind === "publish" ? "A new active version of the rules is created and applies to the next request." : "The draft is kept for the record but never takes effect."}</p>
      </ReasonDialog>
    </>
  );
}
