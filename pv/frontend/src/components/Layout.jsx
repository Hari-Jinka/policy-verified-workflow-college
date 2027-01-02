import { useEffect, useState } from "react";
import api from "../api/client.js";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext.jsx";
import { hasAny, roleName, rolesOf } from "../lib/labels.js";
import { Avatar, Pill, roleTone } from "./ui.jsx";

const I = {
  home: "M3 12l9-9 9 9M5 10v10h5v-6h4v6h5V10",
  plus: "M12 5v14M5 12h14",
  doc: "M7 3h7l5 5v13H7zM14 3v5h5",
  gavel: "M14 4l6 6M4 20l8-8M9 7l6 6M6 10l4-4 5 5-4 4z",
  help: "M12 17h.01M9.1 9a3 3 0 115.8 1c0 2-3 2-3 4M12 22a10 10 0 110-20 10 10 0 010 20z",
  inbox: "M4 13l2-8h12l2 8M4 13v6h16v-6M4 13h5l1 2h4l1-2h5",
  users: "M16 11a4 4 0 10-8 0M4 21a8 8 0 0116 0",
  rule: "M9 11l3 3 8-8M20 12v7a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h9",
  people: "M12 12a4 4 0 100-8 4 4 0 000 8zM4 21a8 8 0 0116 0",
  flask: "M9 3h6M10 3v6l-5 9a2 2 0 002 3h10a2 2 0 002-3l-5-9V3M8 15h8",
  cal: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
  bell: "M6 16V11a6 6 0 1112 0v5l2 2H4zM10 20a2 2 0 004 0",
  wrench: "M14 6a4 4 0 005 5l-9 9a2 2 0 01-3-3l9-9a4 4 0 00-2-2z",
  log: "M5 4h14v16H5zM8 9h8M8 13h8M8 17h5",
  check: "M5 13l4 4L19 7",
};
const Icon = ({ d }) => (
  <svg viewBox="0 0 24 24" className="h-5 w-5 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>
);

function menuFor(user) {
  const has = (...r) => hasAny(user, r);
  const policies = { to: "/policies", label: "Policies & Updates", icon: I.gavel };
  const groups = [];
  if (has("faculty")) {
    groups.push({ group: "Laboratories", items: [
      { to: "/", label: "Overview", icon: I.home, end: true },
      { to: "/book", label: "Book a Lab", icon: I.plus },
      { to: "/labs", label: "Lab Catalogue", icon: I.flask },
      { to: "/bookings", label: "My Bookings", icon: I.cal },
    ] });
    groups.push({ group: "Requests", items: [
      { to: "/new", label: "Other Request", icon: I.doc },
      { to: "/requests", label: "My Requests", icon: I.doc },
      policies,
      { to: "/help", label: "Help", icon: I.help },
    ] });
  } else if (has("student")) {
    groups.push({ group: "Services", items: [
      { to: "/", label: "Overview", icon: I.home, end: true },
      { to: "/new", label: "New Request", icon: I.plus },
      { to: "/requests", label: "My Requests", icon: I.doc },
      { to: "/labs", label: "Lab Catalogue", icon: I.flask },
      policies,
      { to: "/help", label: "Help", icon: I.help },
    ] });
  }
  const work = [];
  if (has("office", "class_advisor", "hod", "dean", "warden", "lab_incharge")) work.push({ to: "/tasks", label: "My Tasks", icon: I.inbox });
  if (has("lab_incharge", "admin")) work.push({ to: "/manage-labs", label: "Manage Labs", icon: I.wrench });
  if (has("office", "admin")) work.push({ to: "/review", label: "Review Console", icon: I.users });
  if (work.length) {
    if (!has("faculty", "student")) work.push({ to: "/labs", label: "Lab Catalogue", icon: I.flask }, policies);
    groups.push({ group: "Work", items: work });
  }
  const admin = [];
  if (has("admin", "policy_reviewer")) admin.push({ to: "/admin/policy-drafts", label: "Policy Documents", icon: I.check });
  if (has("admin")) admin.push({ to: "/admin/policies", label: "Policy Manager", icon: I.rule }, { to: "/admin/people", label: "Notices & Users", icon: I.people }, { to: "/admin/audit", label: "Audit Log", icon: I.log });
  if (admin.length) groups.push({ group: "Administration", items: admin });
  return groups;
}

export default function Layout({ appName, tagline }) {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const [unread, setUnread] = useState(0);
  useEffect(() => {
    let stop = false;
    const tick = () => api.get("/notifications").then((r) => { if (!stop) setUnread(r.data.unread); }).catch(() => {});
    tick();
    const t = setInterval(tick, 20000);
    return () => { stop = true; clearInterval(t); };
  }, [location.pathname]);
  const doLogout = async () => { await logout(); navigate("/login"); };

  const side = (
    <div className="relative flex h-full flex-col overflow-hidden bg-gradient-to-b from-ink-950 via-ink-900 to-brand-900 text-slate-200">
      <div className="pointer-events-none absolute -left-16 -top-16 h-48 w-48 rounded-full bg-brand-500/25 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-20 -right-16 h-56 w-56 rounded-full bg-violet-500/20 blur-3xl" />
      <div className="relative flex items-center gap-3 px-5 py-5">
        <img src="/logo.svg" alt="" className="h-10 w-10 rounded-full shadow-lg ring-2 ring-white/20" />
        <div className="min-w-0">
          <div className="truncate text-sm font-bold text-white">{appName}</div>
          <div className="truncate text-xs text-slate-400">{tagline}</div>
        </div>
      </div>
      <nav className="relative flex-1 space-y-5 overflow-y-auto px-3 pb-4">
        {menuFor(user).map((g) => (
          <div key={g.group}>
            <div className="px-3 pb-1.5 text-[11px] font-semibold uppercase tracking-widest text-slate-500">{g.group}</div>
            <div className="space-y-1">
              {g.items.map((it) => (
                <NavLink
                  key={it.to}
                  to={it.to}
                  end={it.end}
                  onClick={() => setOpen(false)}
                  className={({ isActive }) =>
                    `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition duration-150 ${
                      isActive
                        ? "bg-gradient-to-r from-brand-500 to-sky-500 text-white shadow-lg shadow-brand-500/30"
                        : "text-slate-300 hover:translate-x-0.5 hover:bg-white/10 hover:text-white"
                    }`
                  }
                >
                  <Icon d={it.icon} />
                  {it.label}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>
      <NavLink to="/notifications" onClick={() => setOpen(false)}
        className={({ isActive }) => `relative mx-3 mb-2 flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${isActive ? "bg-white/20 text-white" : "text-slate-300 hover:bg-white/10 hover:text-white"}`}>
        <Icon d={I.bell} /> Notifications
        {unread > 0 && <span className="ml-auto rounded-full bg-rose-500 px-2 py-0.5 text-xs font-bold text-white">{unread > 99 ? "99+" : unread}</span>}
      </NavLink>
      <div className="relative m-3 rounded-2xl bg-white/10 p-3 ring-1 ring-white/10 backdrop-blur">
        <div className="flex items-center gap-3">
          <Avatar name={user.name} />
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold text-white">{user.name}</div>
            <div className="flex flex-wrap gap-1">{rolesOf(user).map((r) => <Pill key={r} tone={roleTone(r)}>{roleName(r)}</Pill>)}</div>
          </div>
        </div>
        <button onClick={doLogout} className="mt-3 w-full rounded-lg bg-white/10 px-3 py-2 text-sm font-medium text-slate-100 transition hover:bg-white/20">Log out</button>
      </div>
    </div>
  );

  return (
    <div className="page-bg min-h-screen lg:flex">
      <aside className="hidden w-64 shrink-0 lg:block"><div className="sticky top-0 h-screen">{side}</div></aside>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 animate-fade-in bg-ink-950/50 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 animate-fade-in shadow-2xl">{side}</aside>
        </div>
      )}
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-slate-200 bg-white/85 px-4 py-3 backdrop-blur lg:hidden">
          <button onClick={() => setOpen(true)} aria-label="Open menu" className="rounded-lg p-2 hover:bg-slate-100">
            <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 6h16M4 12h16M4 18h16" /></svg>
          </button>
          <span className="text-gradient text-sm font-extrabold">{appName}</span>
          <span className="ml-auto"><Avatar name={user.name} size="h-8 w-8" /></span>
        </header>
        <main className="mx-auto max-w-6xl p-4 sm:p-6 lg:p-8">
          <div key={location.pathname} className="animate-fade-up"><Outlet /></div>
        </main>
      </div>
    </div>
  );
}
