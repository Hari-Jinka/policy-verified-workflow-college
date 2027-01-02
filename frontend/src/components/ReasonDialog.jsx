import { useEffect, useState } from "react";
import { Button } from "./ui.jsx";

/** A small modal that asks for a short reason (or note) before an action such as cancelling a booking. */
export default function ReasonDialog({ open, title, children, confirmLabel = "Confirm", label = "Reason", busy = false, error = "", onConfirm, onCancel, tone = "danger-solid" }) {
  const [text, setText] = useState("");
  useEffect(() => { if (open) setText(""); }, [open]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 grid place-items-center p-4 animate-fade-in" role="presentation">
      <div className="absolute inset-0 bg-ink-950/50 backdrop-blur-sm" onClick={() => !busy && onCancel()} />
      <div role="dialog" aria-modal="true" aria-label={title} className="relative w-full max-w-md animate-pop rounded-2xl bg-white p-6 shadow-2xl">
        <h2 className="mb-3 text-lg font-bold text-slate-900">{title}</h2>
        <div className="space-y-3 text-sm text-slate-600">{children}</div>
        <label className="mt-3 block"><span className="label">{label}</span>
          <textarea className="input h-20" maxLength={300} value={text} onChange={(e) => setText(e.target.value)} autoFocus /></label>
        {error && <div role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">{error}</div>}
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="secondary" onClick={onCancel} disabled={busy}>Back</Button>
          <Button variant={tone} onClick={() => onConfirm(text.trim())} disabled={busy || text.trim().length < 3}>{busy ? "Please wait…" : confirmLabel}</Button>
        </div>
      </div>
    </div>
  );
}
