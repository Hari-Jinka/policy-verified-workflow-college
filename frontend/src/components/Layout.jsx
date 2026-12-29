import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext.jsx";
import { roleName } from "../lib/labels.js";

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
  const doLogout = async () => { await logout(); navigate("/login"); };

  const side = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 px-5 py-5">
        <img src="/logo.svg" alt="" className="h-9 w-9" />
        <div className="min-w-0">
          <div className="truncate text-sm font-bold text-slate-900">{appName}</div>
          <div className="truncate text-xs text-slate-500">{tagline}</div>
        </div>
      </div>
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 pb-4">
        {menuFor(user.role).map((g) => (
          <div key={g.group}>
            <div className="px-3 pb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">{g.group}</div>
            {g.items.map((it) => (
              <NavLink
                key={it.to}
                to={it.to}
                end={it.end}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100"}`
                }
              >
                <Icon d={it.icon} />
                {it.label}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="border-t border-slate-200 p-4">
        <div className="truncate text-sm font-semibold text-slate-900">{user.name}</div>
        <div className="mb-3 text-xs text-slate-500">{roleName(user.role)}</div>
        <button onClick={doLogout} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">Log out</button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen lg:flex">
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:block"><div className="sticky top-0 h-screen">{side}</div></aside>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 bg-white shadow-xl">{side}</aside>
        </div>
      )}
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-slate-200 bg-white/90 px-4 py-3 backdrop-blur lg:hidden">
          <button onClick={() => setOpen(true)} aria-label="Open menu" className="rounded-lg p-2 hover:bg-slate-100">
            <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 6h16M4 12h16M4 18h16" /></svg>
          </button>
          <span className="text-sm font-bold">{appName}</span>
        </header>
        <main className="mx-auto max-w-6xl p-4 sm:p-6 lg:p-8"><Outlet /></main>
      </div>
    </div>
  );
}
