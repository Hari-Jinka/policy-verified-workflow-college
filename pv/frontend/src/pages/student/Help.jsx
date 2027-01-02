import { Card, PageHeader } from "../../components/ui.jsx";

export default function Help() {
  return (
    <>
      <PageHeader title="Help" subtitle="How this assistant works" />
      <Card className="space-y-5 p-6 text-sm leading-relaxed">
        <section>
          <h2 className="mb-1 text-base font-bold">How it works</h2>
          <ol className="list-decimal space-y-1 pl-5">
            <li>You describe what you need in plain language.</li>
            <li>An AI drafts the steps. It is only a proposal.</li>
            <li>A fixed rule checker verifies the draft against the college's written rules. If a rule is broken, the AI must fix it.</li>
            <li>You see the steps only after they pass every check. If they cannot be verified, an officer reviews your request.</li>
          </ol>
        </section>
        <section>
          <h2 className="mb-1 text-base font-bold">What the labels mean</h2>
          <ul className="list-disc space-y-1 pl-5">
            <li><b>Verified</b>: the draft passed all rule checks.</li>
            <li><b>Referred</b>: the system could not verify it, so an officer will look at it.</li>
            <li><b>Approved by officer</b>: an officer released it manually. It did not pass the automatic checks.</li>
            <li><b>Resolved</b>: an officer handled it directly.</li>
          </ul>
        </section>
        <section>
          <h2 className="mb-1 text-base font-bold">After your workflow is verified</h2>
          <ul className="list-disc space-y-1 pl-5">
            <li>Open <b>My Requests</b> to see each step. When it is your turn, upload the files it asks for and press <b>Submit to the office</b>.</li>
            <li>The office and approvers then act on their steps in order. You see who did what, and the reason if anything is rejected.</li>
            <li><b>Policies &amp; Updates</b> shows the current rules for every service and what has changed recently.</li>
          </ul>
        </section>
      </Card>
    </>
  );
}
