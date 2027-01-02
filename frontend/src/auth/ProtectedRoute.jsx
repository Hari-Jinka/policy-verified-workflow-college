import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "./AuthContext.jsx";
import { Spinner } from "../components/ui.jsx";

import { hasAny, rolesOf } from "../lib/labels.js";

/** Where a person lands after login. Accepts the user object (or a single role name). */
export const homeFor = (u) => {
  const roles = typeof u === "string" ? [u] : rolesOf(u);
  if (roles.includes("student") || roles.includes("faculty")) return "/";
  if (roles.includes("admin")) return "/review";
  if (roles.includes("lab_incharge") && !roles.some((r) => ["office", "class_advisor", "hod", "dean", "warden"].includes(r))) return "/manage-labs";
  if (roles.length === 1 && roles[0] === "policy_reviewer") return "/admin/policy-drafts";
  return "/tasks";
};

/** Wrap routes that need a login. Pass `roles` to also limit them to some roles. */
export default function ProtectedRoute({ roles }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="grid min-h-screen place-items-center"><Spinner /></div>;
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />;
  if (roles && !hasAny(user, roles)) return <Navigate to={homeFor(user)} replace />;
  return <Outlet />;
}
