import { useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext.jsx";
import { roleName } from "../lib/labels.js";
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
};
const Icon = ({ d }) => (
  <svg viewBox="0 0 24 24" className="h-5 w-5 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>
);

function menuFor(role) {
  const policies = { to: "/policies", label: "Policies & Updates", icon: I.gavel };
  if (role === "student" || role === "faculty")
    return [
      { group: "Services", items: [
        { to: "/", label: "Overview", icon: I.home, end: true },
        { to: "/new", label: "New Request", icon: I.plus },
        { to: "/requests", label: "My Requests", icon: I.doc },
        policies,
        { to: "/help", label: "Help", icon: I.help },
      ] },
    ];
  if (role === "admin")
    return [
      { group: "Review", items: [{ to: "/review", label: "Review Console", icon: I.users }, policies] },
      { group: "Administration", items: [
        { to: "/admin/policies", label: "Policy Manager", icon: I.rule },
        { to: "/admin/people", label: "Notices & Users", icon: I.people },
      ] },
    ];
  const work = [{ to: "/tasks", label: "My Tasks", icon: I.inbox }];
  if (role === "office") work.push({ to: "/review", label: "Review Console", icon: I.users });
  return [{ group: "Work", items: [...work, policies] }];
}

export default function Layout({ appName, tagline }) {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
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
        {menuFor(user.role).map((g) => (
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
      <div className="relative m-3 rounded-2xl bg-white/10 p-3 ring-1 ring-white/10 backdrop-blur">
        <div className="flex items-center gap-3">
          <Avatar name={user.name} />
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold text-white">{user.name}</div>
            <Pill tone={roleTone(user.role)}>{roleName(user.role)}</Pill>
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
