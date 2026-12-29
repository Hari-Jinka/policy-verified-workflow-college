import { Link, useParams } from "react-router-dom";
import RequestResult from "../../components/RequestResult.jsx";

export default function RequestDetail() {
  const { id } = useParams();
  return (
    <>
      <Link to="/requests" className="mb-4 inline-block text-sm font-semibold text-brand-700 hover:underline">← My Requests</Link>
      <RequestResult rid={id} />
    </>
  );
}
