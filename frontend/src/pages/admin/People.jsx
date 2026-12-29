import { useCallback, useEffect, useState } from "react";
import api, { errMsg } from "../../api/client.js";
import { Alert, Button, Card, Field, PageHeader, Pill, Spinner, Tabs } from "../../components/ui.jsx";
import { ROLE_LABEL } from "../../lib/labels.js";

function Notice() {
  const [f, setF] = useState({ title: "", body: "" });
  const [msg, setMsg] = useState({ tone: "", text: "" });
  async function submit(e) {
    e.preventDefault();
    try { await api.post("/admin/announcements", f); setF({ title: "", body: "" }); setMsg({ tone: "ok", text: "Published under Policies & Updates → What's new." }); }
    catch (err) { setMsg({ tone: "error", text: errMsg(err) }); }
  }
  return (
    <Card className="max-w-2xl p-5">
      <form onSubmit={submit} className="space-y-3">
        <Field label="Title"><input className="input" maxLength={200} minLength={3} required value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
        <Field label="Details"><textarea className="input h-28" maxLength={2000} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} /></Field>
        <Alert tone={msg.tone || "info"}>{msg.text}</Alert>
        <Button type="submit">Publish notice</Button>
      </form>
    </Card>
  );
}

function Accounts() {
  const [rows, setRows] = useState(null);
  const [f, setF] = useState({ username: "", name: "", role: "faculty", password: "" });
  const [msg, setMsg] = useState({ tone: "", text: "" });
  const load = useCallback(() => api.get("/admin/users").then((r) => setRows(r.data)).catch((e) => setMsg({ tone: "error", text: errMsg(e) })), []);
  useEffect(() => { load(); }, [load]);

  async function create(e) {
    e.preventDefault();
    try { const { data } = await api.post("/admin/users", f); setMsg({ tone: "ok", text: `Created ${data.username}.` }); setF({ ...f, username: "", name: "", password: "" }); load(); }
    catch (err) { setMsg({ tone: "error", text: errMsg(err) }); }
  }
  async function toggle(u) {
    try { await api.post(`/admin/users/${u.id}/active`, { active: !u.active }); load(); }
    catch (err) { setMsg({ tone: "error", text: errMsg(err) }); }
  }
  return (
    <div className="space-y-5">
      <Alert tone={msg.tone || "info"}>{msg.text}</Alert>
      <div className="grid gap-5 lg:grid-cols-[1fr_20rem]">
        <Card className="overflow-x-auto">
          {!rows ? <div className="p-4"><Spinner /></div> : (
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-4 py-2">Username</th><th className="px-4 py-2">Name</th><th className="px-4 py-2">Role</th><th className="px-4 py-2">Status</th><th /></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-2 font-medium">{u.username}</td><td className="px-4 py-2">{u.name}</td><td className="px-4 py-2">{ROLE_LABEL[u.role] || u.role}</td>
                    <td className="px-4 py-2">{u.active ? <Pill tone="ok">Active</Pill> : <Pill>Off</Pill>}</td>
                    <td className="px-4 py-2 text-right"><button onClick={() => toggle(u)} className="text-xs font-semibold text-brand-700 hover:underline">{u.active ? "Deactivate" : "Activate"}</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
        <Card className="p-4">
          <h2 className="mb-3 text-base font-bold">Add a staff or faculty account</h2>
          <form onSubmit={create} className="space-y-3">
            <Field label="Username"><input className="input" required minLength={3} value={f.username} onChange={(e) => setF({ ...f, username: e.target.value })} /></Field>
            <Field label="Full name"><input className="input" required minLength={2} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
            <Field label="Role">
              <select className="input" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>
                {Object.entries(ROLE_LABEL).filter(([r]) => r !== "student").map(([r, l]) => <option key={r} value={r}>{l}</option>)}
              </select>
            </Field>
            <Field label="Temporary password (at least 8 characters)"><input className="input" type="password" required minLength={8} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} autoComplete="new-password" /></Field>
            <Button type="submit" className="w-full">Create account</Button>
          </form>
        </Card>
      </div>
    </div>
  );
}

export default function People() {
  const [tab, setTab] = useState("Accounts");
  return (
    <>
      <PageHeader title="Notices & Users" subtitle="Announce things to students and manage accounts" />
      <Tabs tabs={["Accounts", "Post a notice"]} value={tab} onChange={setTab} />
      <div className="mt-5">{tab === "Accounts" ? <Accounts /> : <Notice />}</div>
    </>
  );
}
