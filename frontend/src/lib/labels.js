export const ROLE_LABEL = {
  student: "Student", faculty: "Faculty", office: "Office", class_advisor: "Class Advisor", hod: "HOD",
  dean: "Dean", warden: "Warden", lab_incharge: "Lab In-charge", admin: "Admin",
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
export const STAGE_LABEL = { in_progress: "In progress", completed: "Completed", rejected: "Rejected" };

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
