# From written policy to checkable rules

Two proposed (draft) institutional policies were turned into rule files. Nothing here names a specific college;
each institution replaces the draft values with its own approved ones in the Policy Manager.

## What a rule can and cannot check
The rule checker looks at the **shape of a workflow**: which steps exist, who does them, in what order, and which
documents a step asks for. It cannot read a calendar or count seats. Things like "no overlapping booking",
"students must not exceed lab capacity" or "check equipment" are **done by a person in a step** (the lab in-charge's
availability step). The rules make sure that step exists, is done by the right role, and comes before any approval.

## Laboratory booking (`rules/lab_booking.yaml`, version 1.0-draft)
| Rule | Policy idea it enforces |
|---|---|
| LB-01 | Only an authenticated faculty member submits the request (eligibility) |
| LB-02 | Every request carries the booking form (lab, date, times, purpose, student count, facilities) and the requested slot |
| LB-03 | Availability, capacity and equipment are confirmed by the lab in-charge |
| LB-04 | That confirmation happens before any approval |
| LB-05 | Departmental (HOD) approval is required. The policy says the exact hierarchy is for the institution to finalize: edit this rule |
| LB-06 | The requester is told of a confirmation only after the approval step |
| LB-07 | The notice is sent by the system |

Not automated, by design: exceptional timing, special facilities or unusual resources are **not auto-approved**.
The system fails closed, the request goes to an officer, and an officer's release is labelled "not auto-verified".

## Research facility access (`rules/research_access.yaml`, new service, version 1.0-draft)
Routine path: application with endorsement letter, technical review, allocation, confirmation.
| Rule | Policy idea it enforces |
|---|---|
| RA-01 | The application form and the mentor / head-of-department recommendation letter are attached |
| RA-02, RA-03 | Technical review (suitability, availability, training, consumables, safety) by the facility in-charge, before any approval |
| RA-04 | Allocation approval by the facility in-charge |
| RA-05, RA-06 | The applicant is notified of the slot only after approval, by the system |
| RA-07, RA-08 | If an induction / safety briefing step is present: after approval, given by the facility in-charge |
| RA-09, RA-10 | If a close-out step is present: after approval, with a completion report attached |

Induction and the completion report apply to first-time users and substantial projects, so they are allowed but not
forced into every workflow. Extended access, competing demand, high risk, large consumables or external users need a
committee decision: those requests are meant for an officer, not for the automatic path.

New workflow steps: `complete_induction` and `submit_completion_report` (see `catalogue/actions.yaml`).

## How updates reach the database
When the API starts, a rules file replaces the active database version **only if** that version was itself imported from a
file and the file's `version` label changed. A version published by an administrator is never overwritten.
So after you pull these files and restart the API, `lab_booking` becomes version 2 and `research_access` is added.
The old version stays in the history and can be restored from the Policy Manager.

## Evaluation results stay comparable
Runs started earlier used the old lab booking rules. Resuming them automatically uses the frozen copy in
`eval/snapshots/v1/`. New runs use the live files and the extended dataset (32 requests, 3 services).
