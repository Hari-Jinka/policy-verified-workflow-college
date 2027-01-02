import { useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import api from "./api/client.js";
import { useAuth } from "./auth/AuthContext.jsx";
import ProtectedRoute, { homeFor } from "./auth/ProtectedRoute.jsx";
import Layout from "./components/Layout.jsx";
import Login from "./pages/Login.jsx";
import Overview from "./pages/student/Overview.jsx";
import NewRequest from "./pages/student/NewRequest.jsx";
import MyRequests from "./pages/student/MyRequests.jsx";
import RequestDetail from "./pages/student/RequestDetail.jsx";
import Help from "./pages/student/Help.jsx";
import Policies from "./pages/Policies.jsx";
import Inbox from "./pages/staff/Inbox.jsx";
import Console from "./pages/officer/Console.jsx";
import PolicyManager from "./pages/admin/PolicyManager.jsx";
import People from "./pages/admin/People.jsx";
import Labs from "./pages/labs/Labs.jsx";
import BookLab from "./pages/faculty/BookLab.jsx";
import Bookings from "./pages/faculty/Bookings.jsx";
import ManageLabs from "./pages/lab/ManageLabs.jsx";
import Notifications from "./pages/Notifications.jsx";
import AuditLog from "./pages/admin/AuditLog.jsx";
import PolicyDrafts from "./pages/admin/PolicyDrafts.jsx";
import { OFFICER_ROLES, APPROVER_ROLES, REQUESTER_ROLES, LAB_STAFF_ROLES } from "./lib/labels.js";

function NotFound() {
  const { user } = useAuth();
  return <Navigate to={user ? homeFor(user) : "/login"} replace />;
}

export default function App() {
  const [cfg, setCfg] = useState({ app_name: "Lab Booking", tagline: "Verified bookings, fewer clashes." });
  useEffect(() => {
    api.get("/config").then((r) => { setCfg(r.data); document.title = r.data.app_name; }).catch(() => {});
  }, []);
  const { user } = useAuth();

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to={homeFor(user)} replace /> : <Login appName={cfg.app_name} />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout appName={cfg.app_name} tagline={cfg.tagline} />}>
          <Route path="/policies" element={<Policies />} />
          <Route path="/labs" element={<Labs />} />
          <Route path="/notifications" element={<Notifications />} />
          <Route element={<ProtectedRoute roles={["faculty"]} />}>
            <Route path="/book" element={<BookLab />} />
            <Route path="/bookings" element={<Bookings />} />
          </Route>
          <Route element={<ProtectedRoute roles={LAB_STAFF_ROLES} />}>
            <Route path="/manage-labs" element={<ManageLabs />} />
          </Route>
          <Route element={<ProtectedRoute roles={["admin", "policy_reviewer"]} />}>
            <Route path="/admin/policy-drafts" element={<PolicyDrafts />} />
          </Route>
          <Route element={<ProtectedRoute roles={REQUESTER_ROLES} />}>
            <Route path="/" element={<Overview />} />
            <Route path="/new" element={<NewRequest />} />
            <Route path="/requests" element={<MyRequests />} />
            <Route path="/requests/:id" element={<RequestDetail />} />
            <Route path="/help" element={<Help />} />
          </Route>
          <Route element={<ProtectedRoute roles={[...APPROVER_ROLES, "lab_incharge"]} />}>
            <Route path="/tasks" element={<Inbox />} />
          </Route>
          <Route element={<ProtectedRoute roles={OFFICER_ROLES} />}>
            <Route path="/review" element={<Console />} />
          </Route>
          <Route element={<ProtectedRoute roles={["admin"]} />}>
            <Route path="/admin/policies" element={<PolicyManager />} />
            <Route path="/admin/people" element={<People />} />
            <Route path="/admin/audit" element={<AuditLog />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
