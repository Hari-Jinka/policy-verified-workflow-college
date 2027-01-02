import { useCallback, useEffect, useRef, useState } from "react";
import api, { errMsg } from "../../api/client.js";
import { useAuth } from "../../auth/AuthContext.jsx";
import { Alert, Avatar, Button, Card, ConfirmDialog, DeleteButton, Field, PageHeader, Pill, Spinner, Tabs, roleTone } from "../../components/ui.jsx";
import { ROLE_LABEL } from "../../lib/labels.js";

const EXTRA_ROLES = Object.keys(ROLE_LABEL).filter((r) => r !== "student");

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
  const { user: me } = useAuth();
  const [rows, setRows] = useState(null);
  const [ask, setAsk] = useState(null);
  const [alsoRequests, setAlsoRequests] = useState(false);
  const [busy, setBusy] = useState(false);
  const [dlgError, setDlgError] = useState("");
  const [f, setF] = useState({ username: "", name: "", role: "faculty", password: "" });
  const [rolesFor, setRolesFor] = useState(null);
  const [picked, setPicked] = useState([]);
  async function saveRoles() {
    try { await api.patch(`/admin/users/${rolesFor.id}`, { roles: picked }); setRolesFor(null); setMsg({ tone: "ok", text: "Roles updated." }); load(); }
    catch (err) { setMsg({ tone: "error", text: errMsg(err) }); setRolesFor(null); }
  }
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
  const working = useRef(false);
  async function remove() {
    if (working.current || !ask) return;
    working.current = true; setBusy(true); setDlgError("");
    try {
      const { data } = await api.delete(`/admin/users/${ask.id}`, { params: { delete_requests: alsoRequests } });
      setMsg({ tone: "ok", text: `Deleted ${data.deleted}${data.requests_deleted ? ` and ${data.requests_deleted} request(s)` : ""}.` });
      setAsk(null); setAlsoRequests(false); load();
    } catch (err) {
      if (err.response?.status === 404) { setMsg({ tone: "ok", text: `${ask.username} was already deleted.` }); setAsk(null); load(); }
      else setDlgError(errMsg(err));
    } finally { working.current = false; setBusy(false); }
  }
  return (
    <div className="space-y-5">
      <Alert tone={msg.tone || "info"}>{msg.text}</Alert>
      <div className="grid gap-5 lg:grid-cols-[1fr_20rem]">
        <Card className="overflow-x-auto">
          {!rows ? <div className="p-4"><Spinner /></div> : (
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-gradient-to-r from-slate-50 to-brand-50/60 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Person</th><th className="px-4 py-3">Role</th><th className="px-4 py-3">Status</th><th /></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((u) => (
                  <tr key={u.id} className="transition hover:bg-brand-50/50">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-3">
                        <Avatar name={u.name} />
                        <div className="min-w-0"><div className="truncate font-semibold text-slate-900">{u.name}</div><div className="truncate text-xs text-slate-500">{u.username}</div></div>
                      </div>
                    </td>
                    <td className="px-4 py-2.5"><div className="flex flex-wrap gap-1">{(u.roles || [u.role]).map((r) => <Pill key={r} tone={roleTone(r)}>{ROLE_LABEL[r] || r}</Pill>)}</div></td>
                    <td className="px-4 py-2.5">{u.active ? <Pill dot tone="ok">Active</Pill> : <Pill>Off</Pill>}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-right">
                      <button onClick={() => { setPicked((u.roles || []).filter((r) => r !== u.role)); setRolesFor(u); }} className="mr-2 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-violet-700 transition hover:bg-violet-50">Roles</button>
                      <button onClick={() => toggle(u)} className="mr-2 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-brand-700 transition hover:bg-brand-50">{u.active ? "Deactivate" : "Activate"}</button>
                      <DeleteButton label="Delete" disabled={u.id === me.id} onClick={() => { setDlgError(""); setAlsoRequests(false); setAsk(u); }} />
                    </td>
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
      {rolesFor && (
        <div className="fixed inset-0 z-50 grid place-items-center p-4 animate-fade-in">
          <div className="absolute inset-0 bg-ink-950/50 backdrop-blur-sm" onClick={() => setRolesFor(null)} />
          <div role="dialog" aria-modal="true" className="relative w-full max-w-md animate-pop rounded-2xl bg-white p-6 shadow-2xl">
            <h2 className="mb-1 text-lg font-bold">Extra roles for {rolesFor.name}</h2>
            <p className="mb-3 text-sm text-slate-500">Main role: {ROLE_LABEL[rolesFor.role]}. A person can hold more than one role, for example faculty and lab in-charge.</p>
            <div className="grid grid-cols-2 gap-2">
              {EXTRA_ROLES.filter((r) => r !== rolesFor.role).map((r) => (
                <label key={r} className="flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-sm">
                  <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={picked.includes(r)} onChange={(e) => setPicked(e.target.checked ? [...picked, r] : picked.filter((x) => x !== r))} />{ROLE_LABEL[r]}</label>
              ))}
            </div>
            <div className="mt-5 flex justify-end gap-2"><Button variant="secondary" onClick={() => setRolesFor(null)}>Cancel</Button><Button onClick={saveRoles}>Save roles</Button></div>
          </div>
        </div>
      )}
      <ConfirmDialog open={!!ask} title={`Delete ${ask?.name || "this person"}?`} confirmLabel="Delete person" busy={busy} error={dlgError} onConfirm={remove} onCancel={() => setAsk(null)}>
        <p>The account <b>{ask?.username}</b> and its login sessions will be removed. They will no longer be able to log in.</p>
        <label className="flex cursor-pointer items-start gap-2 rounded-lg bg-slate-50 p-3">
          <input type="checkbox" className="mt-0.5 h-4 w-4 accent-red-600" checked={alsoRequests} onChange={(e) => setAlsoRequests(e.target.checked)} />
          <span>Also delete the requests this person made (with their uploaded files). If left unticked, the requests are kept for the record.</span>
        </label>
        <p className="text-xs text-slate-500">You cannot delete yourself or the last active admin. To only block someone from logging in, use Deactivate instead.</p>
      </ConfirmDialog>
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
