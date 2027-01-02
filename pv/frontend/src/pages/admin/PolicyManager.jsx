import { useCallback, useEffect, useState } from "react";
import yaml from "js-yaml";
import api, { errMsg } from "../../api/client.js";
import { Alert, Button, Card, Details, Empty, PageHeader, Pill, Spinner } from "../../components/ui.jsx";
import { when } from "../../lib/labels.js";

export default function PolicyManager() {
  const [services, setServices] = useState([]);
  const [svc, setSvc] = useState("");
  const [hist, setHist] = useState(null);
  const [cat, setCat] = useState(null);
  const [text, setText] = useState("");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState({ tone: "", text: "" });

  useEffect(() => {
    api.get("/services").then((r) => { setServices(r.data); setSvc(r.data[0]?.id || ""); });
    api.get("/catalogue").then((r) => setCat(r.data)).catch(() => {});
  }, []);

  const load = useCallback(async () => {
    if (!svc) return;
    setHist(null);
    try {
      const { data } = await api.get(`/admin/policies/${svc}`);
      setHist(data);
      const active = data.find((h) => h.status === "active");
      setText(active ? yaml.dump(active.rules, { lineWidth: 100, noRefs: true }) : "- id: NEW-01\n  type: required_approvals\n  approvers: [hod]\n  message: approval from hod is required\n");
      setNote("");
    } catch (e) { setMsg({ tone: "error", text: errMsg(e) }); setHist([]); }
  }, [svc]);
  useEffect(() => { setMsg({ tone: "", text: "" }); load(); }, [load]);

  async function publish() {
    let rules;
    try { rules = yaml.load(text); } catch (e) { return setMsg({ tone: "error", text: `That is not valid YAML: ${e.message}` }); }
    if (!Array.isArray(rules)) return setMsg({ tone: "error", text: "The rules must be a list (each rule starts with “- id: …”)." });
    try {
      const { data } = await api.post("/admin/policies", { service: svc, rules, note });
      setMsg({ tone: "ok", text: `Published version ${data.version}. It is live now.` });
      await load();
    } catch (e) { setMsg({ tone: "error", text: errMsg(e) }); }
  }
  async function activate(h) {
    try { await api.post(`/admin/policies/${h.id}/activate`); setMsg({ tone: "ok", text: `Version ${h.version} is active now.` }); await load(); }
    catch (e) { setMsg({ tone: "error", text: errMsg(e) }); }
  }

  return (
    <>
      <PageHeader title="Policy Manager" subtitle="Publish new rule versions. They apply to the very next request." />
      <select className="input mb-5 max-w-sm" value={svc} onChange={(e) => setSvc(e.target.value)} aria-label="Service">
        {services.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select>
      <Alert tone={msg.tone || "info"} className="mb-4">{msg.text}</Alert>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <Card className="space-y-3 p-4">
          <h2 className="text-lg font-bold">Edit rules</h2>
          <textarea className="input h-96 font-mono text-xs" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} aria-label="Rules (YAML)" />
          <input className="input" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} placeholder="What changed? (shown to students under What's new)" />
          <Button onClick={publish}>Validate and publish as a new version</Button>
          <Details summary="Rule types and allowed names">
            <ul className="list-disc space-y-1 pl-5 text-sm">
              <li><code>action_before</code>: needs <code>action</code> and <code>before</code></li>
              <li><code>required_approvals</code>: needs <code>approvers</code> (list of roles)</li>
              <li><code>approval_order</code>: needs <code>first</code> and <code>then</code></li>
              <li><code>required_inputs</code>: needs <code>action</code> and <code>inputs</code></li>
              <li><code>action_actor</code>: needs <code>action</code> and <code>actor</code></li>
            </ul>
            <p className="mt-2 text-xs text-slate-500">Every rule also needs a unique <code>id</code> and a plain-language <code>message</code>.</p>
            {cat && (<>
              <p className="mt-3 text-sm"><b>Actions:</b> {Object.keys(cat.actions).map((a) => <code key={a} className="mr-1">{a}</code>)}</p>
              <p className="mt-1 text-sm"><b>Roles:</b> {cat.actors.map((a) => <code key={a} className="mr-1">{a}</code>)}</p>
            </>)}
          </Details>
        </Card>
        <div className="space-y-3">
          <h2 className="text-lg font-bold">Versions</h2>
          {!hist ? <Spinner /> : hist.length === 0 ? <Empty>No rules yet for this service. Write the first set on the left.</Empty> : hist.map((h) => (
            <Card key={h.id} className="p-3 text-sm">
              <div className="flex items-center justify-between"><b>v{h.version}</b>{h.status === "active" && <Pill tone="ok">active</Pill>}</div>
              <div className="text-xs text-slate-500">{when(h.created_at)} · {h.created_by}</div>
              {h.note && <div className="mt-1">{h.note}</div>}
              {h.status !== "active" && <Button variant="secondary" className="mt-2 !px-3 !py-1 text-xs" onClick={() => activate(h)}>Make v{h.version} active</Button>}
            </Card>
          ))}
        </div>
      </div>
    </>
  );
}
