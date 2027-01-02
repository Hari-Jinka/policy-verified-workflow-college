import { useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api, { errMsg } from "../../api/client.js";
import RequestResult from "../../components/RequestResult.jsx";
import { ConfirmDialog, DeleteButton } from "../../components/ui.jsx";

export default function RequestDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [ask, setAsk] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const working = useRef(false);
  async function remove() {
    if (working.current) return;
    working.current = true; setBusy(true); setError("");
    try { await api.delete(`/requests/${id}`); navigate("/requests", { replace: true }); }
    catch (e) {
      if (e.response?.status === 404) navigate("/requests", { replace: true }); // already gone
      else { setError(errMsg(e)); working.current = false; setBusy(false); }
    }
  }
  return (
    <>
      <div className="mb-4 flex items-center justify-between gap-3">
        <Link to="/requests" className="text-sm font-semibold text-brand-700 hover:underline">← My Requests</Link>
        <DeleteButton label="Delete request" onClick={() => { setError(""); setAsk(true); }} />
      </div>
      <RequestResult rid={id} />
      <ConfirmDialog open={ask} title="Delete this request?" confirmLabel="Delete request" busy={busy} error={error} onConfirm={remove} onCancel={() => setAsk(false)}>
        <p>Request <b>{id}</b> will be removed with its steps, history and uploaded files. It cannot be undone.</p>
      </ConfirmDialog>
    </>
  );
}
