import { useEffect, useRef } from "react";
import { STATUS_LABEL, STATUS_TONE } from "../lib/labels.js";

export const cx = (...a) => a.filter(Boolean).join(" ");

export function Spinner({ className = "" }) {
  return <div className={cx("h-6 w-6 animate-spin rounded-full border-2 border-brand-200 border-t-brand-600", className)} role="status" aria-label="Loading" />;
}

export function Card({ className = "", hover = false, children }) {
  return (
    <div className={cx("rounded-2xl border border-slate-200/80 bg-white shadow-card", hover && "transition duration-200 hover:-translate-y-0.5 hover:shadow-lift", className)}>
      {children}
    </div>
  );
}

const BTN = {
  primary: "bg-gradient-to-r from-brand-600 to-sky-600 text-white shadow-md shadow-brand-600/20 hover:from-brand-700 hover:to-sky-700 hover:shadow-lg hover:-translate-y-px focus-visible:ring-brand-300 disabled:from-slate-300 disabled:to-slate-300 disabled:shadow-none disabled:translate-y-0",
  secondary: "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 hover:border-slate-400 focus-visible:ring-slate-200 disabled:text-slate-400",
  danger: "border border-red-300 bg-white text-red-700 hover:bg-red-50 hover:border-red-400 focus-visible:ring-red-200 disabled:text-slate-400",
  "danger-solid": "bg-gradient-to-r from-red-600 to-rose-600 text-white shadow-md shadow-red-600/20 hover:from-red-700 hover:to-rose-700 focus-visible:ring-red-300 disabled:from-slate-300 disabled:to-slate-300",
};
export function Button({ variant = "primary", className = "", ...p }) {
  return (
    <button
      {...p}
      className={cx("inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition duration-150 focus:outline-none focus-visible:ring-4 active:scale-[.98] disabled:cursor-not-allowed", BTN[variant], className)}
    />
  );
}

export function TrashIcon({ className = "h-4 w-4" }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 002 2h6a2 2 0 002-2l1-12M9 7V4h6v3" />
    </svg>
  );
}

/** Small red trash button for table rows and cards. */
export function DeleteButton({ label = "Delete", onClick, className = "", disabled }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={label}
      aria-label={label}
      className={cx("inline-flex items-center gap-1.5 rounded-lg border border-transparent px-2.5 py-1.5 text-xs font-semibold text-red-600 transition hover:border-red-200 hover:bg-red-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-red-200 disabled:opacity-40", className)}
    >
      <TrashIcon /> {label}
    </button>
  );
}

/** A modal that asks before anything is deleted. Esc or clicking outside cancels. */
export function ConfirmDialog({ open, title, children, confirmLabel = "Delete", busy = false, error = "", onConfirm, onCancel }) {
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === "Escape" && !busy) onCancel(); };
    document.addEventListener("keydown", onKey);
    ref.current?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [open, busy, onCancel]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 grid place-items-center p-4 animate-fade-in" role="presentation">
      <div className="absolute inset-0 bg-ink-950/50 backdrop-blur-sm" onClick={() => !busy && onCancel()} />
      <div ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-label={title}
        className="relative w-full max-w-md animate-pop rounded-2xl bg-white p-6 shadow-2xl outline-none">
        <div className="mb-3 flex items-center gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-full bg-red-100 text-red-600"><TrashIcon className="h-5 w-5" /></span>
          <h2 className="text-lg font-bold text-slate-900">{title}</h2>
        </div>
        <div className="space-y-3 text-sm text-slate-600">{children}</div>
        {error && <div role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">{error}</div>}
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="secondary" onClick={onCancel} disabled={busy}>Cancel</Button>
          <Button variant="danger-solid" onClick={onConfirm} disabled={busy}>{busy ? "Deleting…" : confirmLabel}</Button>
        </div>
      </div>
    </div>
  );
}

const TONE = {
  ok: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  bad: "bg-red-50 text-red-700 ring-red-200",
  warn: "bg-amber-50 text-amber-800 ring-amber-200",
  info: "bg-sky-50 text-sky-700 ring-sky-200",
  violet: "bg-violet-50 text-violet-700 ring-violet-200",
  plain: "bg-slate-100 text-slate-600 ring-slate-200",
};
const DOT = { ok: "bg-emerald-500", bad: "bg-red-500", warn: "bg-amber-500", info: "bg-sky-500", violet: "bg-violet-500", plain: "bg-slate-400" };
export function Pill({ tone = "plain", dot = false, children }) {
  return (
    <span className={cx("inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset", TONE[tone])}>
      {dot && <span className={cx("h-1.5 w-1.5 rounded-full", DOT[tone], tone === "warn" && "animate-pulse")} />}
      {children}
    </span>
  );
}
export const StatusPill = ({ status, label }) => <Pill dot tone={STATUS_TONE[status] || "warn"}>{label || STATUS_LABEL[status] || status}</Pill>;

const ALERT = {
  error: "border-red-200 bg-red-50 text-red-800",
  warn: "border-amber-200 bg-amber-50 text-amber-900",
  ok: "border-emerald-200 bg-emerald-50 text-emerald-800",
  info: "border-sky-200 bg-sky-50 text-sky-800",
};
export function Alert({ tone = "info", children, className = "" }) {
  if (!children) return null;
  return <div role={tone === "error" ? "alert" : undefined} className={cx("animate-fade-in rounded-xl border px-4 py-3 text-sm", ALERT[tone], className)}>{children}</div>;
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">{title}</h1>
        <div className="mt-1.5 h-1 w-12 rounded-full bg-gradient-to-r from-brand-500 to-violet-500" />
        {subtitle && <p className="mt-2 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {children}
    </div>
  );
}

const STAT = {
  "": { grad: "from-slate-700 to-slate-900", soft: "bg-slate-100 text-slate-700", icon: "∑" },
  ok: { grad: "from-emerald-500 to-teal-600", soft: "bg-emerald-100 text-emerald-700", icon: "✔" },
  warn: { grad: "from-amber-400 to-orange-500", soft: "bg-amber-100 text-amber-700", icon: "⏳" },
  bad: { grad: "from-rose-500 to-red-600", soft: "bg-red-100 text-red-700", icon: "⚑" },
  info: { grad: "from-sky-500 to-indigo-600", soft: "bg-sky-100 text-sky-700", icon: "★" },
};
export function Stat({ label, value, tone = "", icon }) {
  const t = STAT[tone] || STAT[""];
  return (
    <div className="group relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-4 shadow-card transition duration-200 hover:-translate-y-0.5 hover:shadow-lift">
      <div className={cx("absolute inset-x-0 top-0 h-1 bg-gradient-to-r", t.grad)} />
      <div className="flex items-center justify-between">
        <div className="text-sm font-medium text-slate-500">{label}</div>
        <span className={cx("grid h-8 w-8 place-items-center rounded-lg text-sm font-bold transition group-hover:scale-110", t.soft)} aria-hidden>{icon || t.icon}</span>
      </div>
      <div className={cx("mt-2 bg-gradient-to-r bg-clip-text text-4xl font-extrabold text-transparent", t.grad)}>{value ?? "-"}</div>
    </div>
  );
}

export function Tabs({ tabs, value, onChange, fill = false }) {
  return (
    <div className={cx("max-w-full gap-1 overflow-x-auto rounded-xl bg-slate-100 p-1", fill ? "flex w-full" : "inline-flex")} role="tablist">
      {tabs.map((t) => (
        <button
          key={t}
          role="tab"
          aria-selected={value === t}
          onClick={() => onChange(t)}
          className={cx("whitespace-nowrap rounded-lg py-1.5 font-semibold transition", fill ? "flex-1 px-1.5 text-[13px]" : "px-3 text-sm", value === t ? "bg-white text-brand-700 shadow-sm" : "text-slate-500 hover:text-slate-800")}
        >
          {t}
        </button>
      ))}
    </div>
  );
}

export const Empty = ({ children }) => (
  <div className="rounded-2xl border border-dashed border-slate-300 bg-white/60 p-8 text-center text-sm text-slate-500">
    <div className="mb-1 text-3xl" aria-hidden>🗂️</div>
    {children}
  </div>
);

export function Details({ summary, children }) {
  return (
    <details className="group rounded-xl border border-slate-200 bg-white transition open:shadow-card">
      <summary className="cursor-pointer select-none px-4 py-3 text-sm font-semibold text-slate-700 group-open:border-b group-open:border-slate-200">{summary}</summary>
      <div className="p-4">{children}</div>
    </details>
  );
}

export function Field({ label, children }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
    </label>
  );
}

const AVATAR = ["from-brand-500 to-sky-600", "from-violet-500 to-fuchsia-600", "from-amber-400 to-rose-500", "from-emerald-500 to-teal-600", "from-sky-500 to-indigo-600"];
export function Avatar({ name = "?", size = "h-9 w-9", className = "" }) {
  const n = (name || "?").trim();
  const grad = AVATAR[[...n].reduce((s, c) => s + c.charCodeAt(0), 0) % AVATAR.length];
  const initials = n.split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase()).join("") || "?";
  return <span className={cx("grid shrink-0 place-items-center rounded-full bg-gradient-to-br text-xs font-bold text-white shadow-sm", grad, size, className)} aria-hidden>{initials}</span>;
}

const ROLE_TONE = { student: "info", faculty: "violet", office: "warn", class_advisor: "ok", hod: "violet", dean: "bad", warden: "warn", lab_incharge: "info", admin: "bad", policy_reviewer: "ok" };
export const roleTone = (r) => ROLE_TONE[r] || "plain";
