export const ROLE_LABEL = {
  student: "Student", faculty: "Faculty", office: "Office", class_advisor: "Class Advisor", hod: "HOD",
  dean: "Dean", warden: "Warden", lab_incharge: "Lab In-charge", admin: "Admin", policy_reviewer: "Policy Reviewer",
};
export const REQUESTER_ROLES = ["student", "faculty"];
export const APPROVER_ROLES = ["office", "class_advisor", "hod", "dean", "warden", "lab_incharge"];
export const OFFICER_ROLES = ["office", "admin"];

export const STATUS_LABEL = {
  released: "Verified", officer_approved: "Approved by officer", resolved: "Resolved",
  referred: "Referred", failed: "Failed", queued: "Queued", running: "Checking",
};
export const STATUS_TONE = {
  released: "ok", officer_approved: "ok", resolved: "ok", referred: "bad", failed: "bad", queued: "warn", running: "warn",
};
export const TERMINAL = ["released", "referred", "failed", "officer_approved", "resolved"];
export const STAGE_LABEL = { in_progress: "In progress", completed: "Completed", rejected: "Rejected", cancelled: "Cancelled" };

export const ACTION_LABEL = {
  submit_form: "Submit Form", verify_documents: "Verify Documents", request_approval: "Approval",
  notify_student: "Notify Student", confirm_availability: "Confirm Availability", notify_requester: "Notify Requester",
  complete_induction: "Induction & Safety", submit_completion_report: "Completion Report",
};

export const EXAMPLES = {
  makeup_exam: "I missed my internal exam because I was unwell. How do I apply for a make-up exam?",
  bonafide: "I need a bonafide certificate for a bank loan application.",
  leave: "I need to apply for leave for three days because of a family function.",
  hostel_change: "I want to change my hostel room because of a roommate issue.",
  lab_booking: "I am a faculty member and need to book the computer lab on Friday from 10 am to 1 pm for a practical class.",
  research_access: "I am working on my final year project and need access to the computing lab and GPU workstations for two months. My mentor has recommended it.",
  fee_concession: "I would like to apply for a fee concession because of financial difficulty.",
};

export const when = (iso) => (iso ? iso.slice(0, 16).replace("T", " ") : "");
export const roleName = (r) => ROLE_LABEL[r] || (r ? r[0].toUpperCase() + r.slice(1) : "");
export const stepTitle = (s) => ACTION_LABEL[s.action] || s.action;
export const stepWho = (s) => (s.actor === "system" ? "Automatic" : roleName(s.actor));

// Colour + emoji for each service (full class names so Tailwind keeps them).
export const SERVICE_STYLE = {
  makeup_exam: { emoji: "📝", chip: "border-sky-200 bg-sky-50 text-sky-700 hover:bg-sky-100", tile: "from-sky-500 to-indigo-600" },
  bonafide: { emoji: "📜", chip: "border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100", tile: "from-amber-400 to-orange-500" },
  leave: { emoji: "🏖️", chip: "border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100", tile: "from-emerald-500 to-teal-600" },
  hostel_change: { emoji: "🏠", chip: "border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100", tile: "from-rose-500 to-pink-600" },
  lab_booking: { emoji: "🧪", chip: "border-violet-200 bg-violet-50 text-violet-700 hover:bg-violet-100", tile: "from-violet-500 to-fuchsia-600" },
  research_access: { emoji: "🔬", chip: "border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100", tile: "from-indigo-500 to-violet-600" },
  fee_concession: { emoji: "💳", chip: "border-teal-200 bg-teal-50 text-teal-700 hover:bg-teal-100", tile: "from-teal-500 to-cyan-600" },
};
export const serviceStyle = (id) => SERVICE_STYLE[id] || { emoji: "📌", chip: "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100", tile: "from-slate-500 to-slate-700" };

export const LAB_STAFF_ROLES = ["admin", "lab_incharge"];
export const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
/** Roles of a user (main role plus extras). */
export const rolesOf = (u) => (u?.roles?.length ? u.roles : u?.role ? [u.role] : []);
export const hasAny = (u, list) => rolesOf(u).some((r) => list.includes(r));
export const hoursSummary = (schedule = []) => {
  if (!schedule.length) return "No opening hours set";
  const byText = {};
  schedule.forEach((w) => { const k = `${w.open_time}–${w.close_time}`; (byText[k] = byText[k] || []).push(DAYS[w.weekday]); });
  return Object.entries(byText).map(([k, d]) => `${d.join(", ")} ${k}`).join(" · ");
};
export const today = () => new Date().toISOString().slice(0, 10);
