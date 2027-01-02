import RequestForm from "../../components/RequestForm.jsx";
import { PageHeader } from "../../components/ui.jsx";

export default function NewRequest() {
  return (
    <>
      <PageHeader title="New Request" subtitle="Describe what you need in simple language. We'll handle the rest." />
      <RequestForm />
    </>
  );
}
