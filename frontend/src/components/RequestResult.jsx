import { useCallback, useEffect, useRef, useState } from "react";
import api, { errMsg } from "../api/client.js";
import { useAuth } from "../auth/AuthContext.jsx";
import { Alert, Button, Card, Details, Pill, Spinner, StatusPill } from "./ui.jsx";
import { REQUESTER_ROLES, STAGE_LABEL, TERMINAL, roleName, stepTitle, stepWho, when } from "../lib/labels.js";

const ICON = { done: "✅", ready: "⏳", waiting: "⏸️", rejected: "❌", cancelled: "⛔" };

function Stepper({ steps }) {
  return (
    <ol className="flex flex-wrap items-stretch gap-2">
      {steps.map((s, i) => (
        <li key={s.id} className="flex items-center gap-2">
          <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-center shadow-sm">
            <div className="text-xs font-semibold text-brand-700">{stepTitle(s)}</div>
            <div className="text-xs text-slate-500">{stepWho(s)}</div>
          </div>
          {i < steps.length - 1 && <span className="text-slate-400">→</span>}
        </li>
      ))}
    </ol>
  );
}

function Checklist({ checks }) {
  return (
    <ul className="space-y-1.5 text-sm">
      {checks.map((c) => (
        <li key={c.label} className="flex items-center gap-2">
          <span className={c.ok ? "text-emerald-600" : "text-red-600"} aria-hidden>{c.ok ? "✔" : "✘"}</span>
          <span className={c.label === "Policy compliance" ? "font-semibold" : ""}>{c.label}</span>
        </li>
      ))}
    </ul>
  );
}

export function Violations({ items }) {
  if (!items?.length) return null;
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
      <b>⚠ Policy violations found:</b>
      <ul className="mt-1 list-disc pl-5">
        {items.map((v, i) => <li key={i}><b>{v.rule}</b>{v.step ? ` (step ${v.step})` : ""}: {v.message}</li>)}
      </ul>
    </div>
  );
}

export function Rounds({ rounds }) {
  if (!rounds?.length) return <p className="text-sm text-slate-500">No rounds recorded.</p>;
  return (
    <ol className="space-y-3">
      {rounds.map((r) => (
        <li key={r.round} className="rounded-lg border border-slate-200 p-3">
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
            Round {r.round} {r.violations.length ? <Pill tone="bad">rejected</Pill> : <Pill tone="ok">passed all checks</Pill>}
          </div>
          <Violations items={r.violations} />
        </li>
      ))}
    </ol>
  );
}

function UploadPanel({ res, task, onChange }) {
  const { user } = useAuth();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const have = Object.fromEntries((res.documents || []).map((d) => [d.label, d]));
  const missing = task.inputs.filter((i) => !have[i]);

  async function upload(label, file) {
    if (!file) return;
    setBusy(label); setError("");
    const fd = new FormData();
    fd.append("label", label);
    fd.append("file", file);
    try { await api.post(`/requests/${res.request_id}/documents`, fd); await onChange(); }
    catch (e) { setError(errMsg(e)); }
    finally { setBusy(""); }
  }
  async function submit() {
    setBusy("submit"); setError("");
    try { await api.post(`/tasks/${task.id}/submit`); await onChange(); }
    catch (e) { setError(errMsg(e)); }
    finally { setBusy(""); }
  }
  if (!REQUESTER_ROLES.includes(user.role)) return null;

  return (
    <div className="mt-3 space-y-3 rounded-lg bg-brand-50/60 p-3">
      <p className="text-sm font-semibold text-slate-700">Upload what this step needs <span className="font-normal text-slate-500">(PDF, PNG, JPG or DOCX, up to 5 MB each)</span></p>
      {task.inputs.map((label) => (
        <div key={label} className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <span>{have[label] ? "✅" : "⬜"} <code className="rounded bg-white px-1.5 py-0.5">{label}</code> {have[label] ? `${have[label].filename} (${Math.ceil(have[label].size / 1024)} KB)` : "not uploaded yet"}</span>
          <label className="cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">
            {busy === label ? "Uploading…" : have[label] ? "Replace" : "Choose file"}
            <input type="file" className="hidden" accept=".pdf,.png,.jpg,.jpeg,.docx" disabled={!!busy}
              onChange={(e) => { upload(label, e.target.files[0]); e.target.value = ""; }} />
          </label>
        </div>
      ))}
      <Alert tone="error">{error}</Alert>
      <Button onClick={submit} disabled={!!missing.length || !!busy} title={missing.length ? "Upload every file first" : ""}>Submit to the office</Button>
    </div>
  );
}

function Tracking({ res, onChange }) {
  const { user } = useAuth();
  const tasks = res.tasks;
  const done = tasks.filter((t) => t.status === "done").length;
  const bad = tasks.find((t) => t.status === "rejected");
  return (
    <section>
      <h3 className="mb-2 text-lg font-bold">Progress</h3>
      {res.stage === "completed" && <Alert tone="ok" className="mb-3">All steps are complete.</Alert>}
      {res.stage === "rejected" && <Alert tone="error" className="mb-3">Your request was rejected{bad ? ` at ${stepTitle(bad)}: ${bad.note}` : "."}</Alert>}
      <div className="mb-3">
        <div className="h-2 overflow-hidden rounded-full bg-slate-200"><div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${tasks.length ? (done / tasks.length) * 100 : 0}%` }} /></div>
        <div className="mt-1 text-xs text-slate-500">{done} of {tasks.length} steps done</div>
      </div>
      <div className="space-y-2">
        {tasks.map((t) => {
          const mine = REQUESTER_ROLES.includes(t.actor);
          const state = t.status === "ready" ? (mine ? "your turn" : `waiting for ${stepWho(t)}`) : { done: "done", waiting: "not started", rejected: "rejected", cancelled: "cancelled" }[t.status];
          return (
            <Card key={t.id} className="p-3">
              <div className="text-sm">{ICON[t.status]} <b>{t.seq}. {stepTitle(t)}</b> · {stepWho(t)} · <i className="text-slate-500">{state}</i></div>
              {t.status === "done" && t.done_by && t.actor !== "system" && <div className="mt-1 text-xs text-slate-500">Done by {t.done_by}{t.note ? `: ${t.note}` : ""}</div>}
              {t.status === "rejected" && <div className="mt-1 text-xs text-red-600">Rejected by {t.done_by}: {t.note}</div>}
              {t.status === "ready" && mine && REQUESTER_ROLES.includes(user.role) && <UploadPanel res={res} task={t} onChange={onChange} />}
            </Card>
          );
        })}
      </div>
    </section>
  );
}

/** Everything about one request. Polls while the checker is still working, so the page updates on its own. */
export default function RequestResult({ rid }) {
  const [res, setRes] = useState(null);
  const [trace, setTrace] = useState(null);
  const [error, setError] = useState("");
  const timer = useRef();

  const load = useCallback(async () => {
    try {
      const { data } = await api.get(`/requests/${rid}`);
      setRes(data);
      setError("");
      if (data.workflow || TERMINAL.includes(data.status)) {
        api.get(`/requests/${rid}/trace`).then((r) => setTrace(r.data)).catch(() => {});
      }
      return data;
    } catch (e) { setError(errMsg(e)); return null; }
  }, [rid]);

  useEffect(() => {
    setRes(null); setTrace(null);
    let stop = false;
    const tick = async () => {
      const d = await load();
      if (!stop && (!d || !TERMINAL.includes(d.status))) timer.current = setTimeout(tick, 1500);
    };
    tick();
    return () => { stop = true; clearTimeout(timer.current); };
  }, [rid, load]);

  if (error && !res) return <Alert tone="error">{error}</Alert>;
  if (!res) return <div className="py-10"><Spinner className="mx-auto" /></div>;

  const checking = res.status === "queued" || res.status === "running";
  const override = res.override;
  return (
    <div className="space-y-5">
      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm text-slate-500">Request <b className="text-slate-800">{res.request_id}</b> · {when(res.created_at)} UTC</div>
          <div className="flex gap-2">
            <StatusPill status={res.status} />
            {res.stage && <Pill tone={res.stage === "completed" ? "ok" : res.stage === "rejected" ? "bad" : "info"}>{STAGE_LABEL[res.stage]}</Pill>}
          </div>
        </div>
        <p className="mt-2 text-slate-800">{res.text}</p>
      </Card>

      {res.booking && (
        <Card className="border-sky-200 bg-sky-50/60 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="font-bold text-slate-900">🧪 {res.booking.lab_name} <span className="text-xs text-slate-400">{res.booking.lab_code}</span></div>
            {res.booking.booking_status === "confirmed" ? <Pill tone="ok" dot>Booking confirmed</Pill>
              : res.booking.booking_status === "cancelled" ? <Pill>Booking cancelled</Pill> : <Pill tone="warn" dot>Not booked yet</Pill>}
          </div>
          <div className="mt-1 text-sm text-slate-700">{res.booking.date} · {res.booking.start}–{res.booking.end} · {res.booking.attendees} attendees</div>
          <div className="text-xs text-slate-500">{res.booking.purpose}. The time is reserved only after every approval, and is checked again at that moment.</div>
        </Card>
      )}

      {checking && (
        <Alert tone="info">
          <div className="flex items-center gap-3"><Spinner className="h-5 w-5" /> Checking your request against the policy rules…</div>
          {res.events?.length > 0 && <ul className="mt-2 list-disc pl-8 text-xs">{res.events.map((e, i) => <li key={i}>{e.event}</li>)}</ul>}
        </Alert>
      )}

      {res.workflow && (
        <>
          <Card className={`overflow-hidden ${override ? "border-amber-300" : "border-emerald-300"}`}>
            <div className={`flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm font-bold ${override ? "bg-amber-100 text-amber-900" : "bg-emerald-600 text-white"}`}>
              <span>{override ? "⚠ Approved by an officer — not auto-verified" : "✔ Your workflow has been generated and verified!"}</span>
              <span className="flex gap-2">
                <span className="rounded-full bg-white/90 px-2.5 py-0.5 text-xs font-semibold text-slate-700">{override ? "Officer override" : "🛡 AI-drafted · Rule-verified"}</span>
                {res.policy_version && <span className="rounded-full bg-white/90 px-2.5 py-0.5 text-xs font-semibold text-slate-700">Policy {res.policy_version}</span>}
              </span>
            </div>
            <div className="grid gap-5 p-4 md:grid-cols-[1fr_16rem]">
              <div><div className="mb-2 text-sm font-bold">Generated Workflow</div><Stepper steps={res.workflow.steps} /></div>
              <div><div className="mb-2 text-sm font-bold">Verification</div><Checklist checks={res.checks} /></div>
            </div>
          </Card>
          {override && res.decision && <Alert tone="warn">Officer note: {res.decision.note}</Alert>}
          {res.tasks?.length > 0 && <Tracking res={res} onChange={load} />}
        </>
      )}

      {res.status === "resolved" && <Alert tone="ok">An officer handled this request directly. {res.decision?.note}</Alert>}
      {res.status === "referred" && <Alert tone="warn">This request could not be verified automatically, so an officer will review it. {res.reason}</Alert>}
      {res.status === "failed" && <Alert tone="error">Something went wrong. An officer will look at it.</Alert>}

      {trace?.rounds?.length > 0 && <Details summary="How the assistant got here (repair rounds)"><Rounds rounds={trace.rounds} /></Details>}
      {res.events?.length > 0 && !checking && (
        <Details summary="Timeline">
          <ul className="space-y-1 text-sm">
            {[...res.events].reverse().map((e, i) => <li key={i}><code className="text-xs text-slate-500">{when(e.time)}</code> <b>{e.actor}</b>: {e.event}</li>)}
          </ul>
        </Details>
      )}
    </div>
  );
}
