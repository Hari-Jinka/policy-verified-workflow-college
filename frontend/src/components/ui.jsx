import { STATUS_LABEL, STATUS_TONE } from "../lib/labels.js";

const cx = (...a) => a.filter(Boolean).join(" ");

export function Spinner({ className = "" }) {
  return <div className={cx("h-6 w-6 animate-spin rounded-full border-2 border-brand-200 border-t-brand-600", className)} role="status" aria-label="Loading" />;
}

export function Card({ className = "", children }) {
  return <div className={cx("rounded-xl border border-slate-200 bg-white shadow-card", className)}>{children}</div>;
}

const BTN = {
  primary: "bg-brand-600 text-white hover:bg-brand-700 focus-visible:ring-brand-300 disabled:bg-slate-300",
  secondary: "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 focus-visible:ring-slate-200 disabled:text-slate-400",
  danger: "border border-red-300 bg-white text-red-700 hover:bg-red-50 focus-visible:ring-red-200 disabled:text-slate-400",
};
export function Button({ variant = "primary", className = "", ...p }) {
  return (
    <button
      {...p}
      className={cx("inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition focus:outline-none focus-visible:ring-2 disabled:cursor-not-allowed", BTN[variant], className)}
    />
  );
}

const TONE = {
  ok: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  bad: "bg-red-50 text-red-700 ring-red-200",
  warn: "bg-amber-50 text-amber-800 ring-amber-200",
  info: "bg-sky-50 text-sky-700 ring-sky-200",
  plain: "bg-slate-100 text-slate-600 ring-slate-200",
};
export function Pill({ tone = "plain", children }) {
  return <span className={cx("inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset", TONE[tone])}>{children}</span>;
}
export const StatusPill = ({ status, label }) => <Pill tone={STATUS_TONE[status] || "warn"}>{label || STATUS_LABEL[status] || status}</Pill>;

const ALERT = {
  error: "border-red-200 bg-red-50 text-red-800",
  warn: "border-amber-200 bg-amber-50 text-amber-900",
  ok: "border-emerald-200 bg-emerald-50 text-emerald-800",
  info: "border-sky-200 bg-sky-50 text-sky-800",
};
export function Alert({ tone = "info", children, className = "" }) {
  if (!children) return null;
  return <div role={tone === "error" ? "alert" : undefined} className={cx("rounded-lg border px-4 py-3 text-sm", ALERT[tone], className)}>{children}</div>;
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {children}
    </div>
  );
}

const STAT = { "": "text-slate-900", ok: "text-emerald-600", warn: "text-amber-600", bad: "text-red-600" };
export function Stat({ label, value, tone = "" }) {
  return (
    <Card className="p-4">
      <div className="text-sm text-slate-500">{label}</div>
      <div className={cx("mt-1 text-3xl font-bold", STAT[tone])}>{value ?? "-"}</div>
    </Card>
  );
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="flex gap-1 overflow-x-auto border-b border-slate-200" role="tablist">
      {tabs.map((t) => (
        <button
          key={t}
          role="tab"
          aria-selected={value === t}
          onClick={() => onChange(t)}
          className={cx("whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium transition", value === t ? "border-brand-600 text-brand-700" : "border-transparent text-slate-500 hover:text-slate-800")}
        >
          {t}
        </button>
      ))}
    </div>
  );
}

export const Empty = ({ children }) => (
  <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">{children}</div>
);

export function Details({ summary, children }) {
  return (
    <details className="group rounded-lg border border-slate-200 bg-white">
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
