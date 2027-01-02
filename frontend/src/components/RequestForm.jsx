import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { errMsg } from "../api/client.js";
import { Alert, Button, Card } from "./ui.jsx";
import { EXAMPLES, serviceStyle } from "../lib/labels.js";

export default function RequestForm() {
  const [text, setText] = useState("");
  const [services, setServices] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  useEffect(() => { api.get("/services").then((r) => setServices(r.data)).catch(() => {}); }, []);

  async function submit(e) {
    e.preventDefault();
    if (text.trim().length < 10) return setError("Please write at least 10 characters.");
    setBusy(true); setError("");
    try {
      const { data } = await api.post("/requests", { text: text.trim() });
      navigate(`/requests/${data.request_id}`);
    } catch (err) { setError(errMsg(err)); setBusy(false); }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_18rem]">
      <Card className="p-5">
        <form onSubmit={submit} className="space-y-3">
          <h2 className="flex items-center gap-2 text-lg font-bold"><span aria-hidden>✍️</span> New Request</h2>
          <textarea className="input min-h-[7rem]" maxLength={1000} value={text} onChange={(e) => setText(e.target.value)}
            placeholder="Describe what you need, in your own words…" aria-label="Your request" />
          <div className="flex items-center justify-between text-xs text-slate-500"><span>We check the plan against the college rules before you see it.</span><span>{text.length}/1000</span></div>
          <Alert tone="error">{error}</Alert>
          <Button type="submit" disabled={busy}>{busy ? "Submitting…" : "Submit Request →"}</Button>
        </form>
      </Card>
      <Card className="p-5">
        <div className="mb-2 text-sm font-bold">Popular services</div>
        <div className="flex flex-wrap gap-2">
          {services.map((s) => {
            const st = serviceStyle(s.id);
            return (
              <button key={s.id} type="button" onClick={() => setText(EXAMPLES[s.id] || s.description)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold transition hover:-translate-y-0.5 hover:shadow ${st.chip}`}>
                <span aria-hidden>{st.emoji}</span>{s.name}
              </button>
            );
          })}
        </div>
        <p className="mt-3 text-xs text-slate-500">Click one to fill in an example, then edit it.</p>
      </Card>
    </div>
  );
}
