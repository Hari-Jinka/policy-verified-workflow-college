# Lab booking platform (institution-neutral)

Nothing operational is built in: labs, capacity, facilities, opening hours, closures, departments, approvers, policies and
users are rows in the database (or rule versions), edited from the web screens. `APP_NAME` renames the product.

## How a booking flows
1. Faculty picks lab, date, time, attendees, purpose (`POST /bookings`).
2. **Deterministic checks first (no LLM):** lab exists and is open for booking, valid date/time on the slot grid, not in the past,
   capacity, longest booking, closures, opening hours, no overlap, requester is faculty. Failures are returned as rule ids LAB-01..LAB-08. Nothing is sent to the LLM and no approver is bothered.
3. The LLM drafts the approval workflow (JSON); schema check, policy-rule check, up to 3 repair rounds; otherwise referred to an officer.
   Repair only rewrites the workflow. Capacity, availability and authorisation are never sent back to the LLM.
4. Approval steps run (lab in-charge of *that* lab confirms availability, then the approver the active policy names).
5. **Execution gate:** after the last human approval, inside one database transaction the booking is re-validated and written. A closure added
   in the meantime or a competing booking stops it, cancels the open steps and notifies the requester. Double booking is impossible because
   every booked slot is a row with primary key (lab, date, slot).
6. Notifications and audit-log rows are written; cancellation frees the slots.

## Roles
faculty (books) · lab_incharge (runs their labs, closures, confirms availability) · hod/dean/… (approvers; the chain is the active policy's `required_approvals` rule, editable in Policy Manager) · admin · office (referred-request console) · policy_reviewer (approves LLM-extracted rules). A person may hold several roles (Admin → Notices & Users → Roles).

## Policy documents
Admin uploads PDF/DOCX → LLM proposes candidate rules → invalid ones are dropped → saved as a **draft** → a *different* user with the `policy_reviewer` role approves (optionally editing) or rejects. An admin cannot approve. Manually typed rules in Policy Manager are published directly by an admin (human-authored).

## Configuration
`SLOT_MINUTES` (default 30), `MAX_REPAIR_ROUNDS`, `LLM_*` (Groq or Ollama via the OpenAI-compatible client), `DATABASE_URL`.

## Known limits
* The default `lab_booking` rules are **prototype assumptions**, not any institution's real policy. Replace them from a real policy document.
* Modifying an approved booking = cancel and request again (it is re-verified).
* Notifications are in-app only (no email). No OPA/Rego (the Python rule engine is used), no Alembic (tables are created/extended at start), no OCR for scanned policies.
* `docker-compose.yml` was written but not run here.
