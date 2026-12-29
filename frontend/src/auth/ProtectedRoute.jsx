import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "./AuthContext.jsx";
import { Spinner } from "../components/ui.jsx";

export const homeFor = (role) =>
  role === "student" || role === "faculty" ? "/" : role === "admin" ? "/review" : "/tasks";

/** Wrap routes that need a login. Pass `roles` to also limit them to some roles. */
export default function ProtectedRoute({ roles }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="grid min-h-screen place-items-center"><Spinner /></div>;
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />;
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />;
  return <Outlet />;
}
