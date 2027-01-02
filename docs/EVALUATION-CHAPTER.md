# Chapter: Evaluation

## 1. Aim

The question is whether a language model can be trusted to produce college administrative workflows on its own, and what changes when a deterministic policy checker decides which workflows are released. The system under test follows the principle "the LLM proposes, a deterministic component decides".

## 2. Experimental setup

**Model.** `openai/gpt-oss-20b`, accessed through the Groq API. The same model is used by every system, so only the surrounding pipeline differs.

**Requests.** 24 natural-language requests: 12 for a makeup exam and 12 for a faculty lab booking. Each request was run 3 times, giving 72 runs per system and 288 in total. Runs that failed because of provider rate limits were recorded as errors, excluded from the metrics and repeated, so all 288 reported runs are genuine model outputs.

**Systems compared.**

| System | Description |
|---|---|
| AI only | The model's workflow is accepted as it is. |
| AI + format check | The workflow must be well-formed, but its content is not checked. |
| AI + rules in prompt | The college rules are written in the prompt. Nothing checks the answer. |
| Full system | Schema check, then the policy engine. A rejected draft is sent back with the exact violations (at most a fixed number of repair rounds). If it is still invalid, the request is referred to an officer. |

**Rules.** The checker enforces rules of five types: an action must precede another action; required approvers; approval order; required inputs; and which actor may perform an action. The makeup-exam service has 4 rules (MX-01 to MX-04) and lab booking has 5 (LB-01 to LB-05).

**Judge.** Every accepted workflow is re-checked against the YAML rules by a separate judge routine. "Accepted but breaks a rule" means a workflow that would have been released to a student although it violates the policy.

**Metrics.** Accepted rate, referred rate, accepted and rule-following rate, accepted-but-breaks-a-rule rate with 95% Wilson confidence intervals, average model calls, average repair rounds, and the share of first drafts that were already valid.

## 3. Results

| System | n | Accepted | Referred | Accepted and follows rules | Accepted but breaks a rule (95% CI) | Avg calls | Avg rounds | First draft valid |
|---|---|---|---|---|---|---|---|---|
| AI only | 72 | 100% | 0% | 0% | 100% (95–100%) | 1.51 | 1.00 | 0% |
| AI + format check | 72 | 100% | 0% | 0% | 100% (95–100%) | 1.58 | 1.00 | 0% |
| AI + rules in prompt | 72 | 100% | 0% | 76% | 24% (15–35%) | 1.24 | 1.00 | 76% |
| Full system | 72 | 94% | 6% | 94% | **0% (0–5%)** | 2.56 | 2.11 | 0% |

**By service (accepted but breaks a rule):**

| System | lab_booking | makeup_exam |
|---|---|---|
| AI only | 100% | 100% |
| AI + format check | 100% | 100% |
| AI + rules in prompt | 39% | 8% |
| Full system | 0% (11% referred, 2.22 rounds) | 0% (0% referred, 2.00 rounds) |

**Which rules the AI-only system broke** (number of its 36 requests per service that broke each rule):

| Rule | Meaning | Requests breaking it |
|---|---|---|
| MX-02 | Approval from both class advisor and HOD is required | 36 of 36 |
| MX-04 | The form and a supporting document must be listed as inputs | 36 of 36 |
| LB-05 | The booking form and requested slot must be listed as inputs | 35 of 36 |
| LB-02 | Approval from the HOD is required | 33 of 36 |
| LB-04 | The booking form must be submitted by faculty | 26 of 36 |
| LB-03 | Availability must be confirmed by the lab in-charge | 10 of 36 |
| LB-01 | Availability must be confirmed before approval is requested | 10 of 36 |
| SCHEMA-04 | A structural error (not a college rule) | 1 |
| MX-01, MX-03 | Verify documents before approval; advisor before HOD | never broken |

## 4. Discussion

1. **The model alone is not safe to release.** All 72 AI-only workflows were well-formed and plausible, yet every one broke at least one college rule. A format check does not help (also 100%), because the failures are about content, not structure.
2. **The failures are systematic, not random.** The model broke the same institution-specific rules again and again: the required approvers, the required inputs and the correct actor. Rules that follow common sense (MX-01, MX-03) were never broken. This is expected, because a model cannot know a college's private procedures unless it is told.
3. **Telling the model the rules helps but gives no guarantee.** Putting the rules in the prompt raised first-draft validity to 76%, but 24% of released workflows still broke a rule (15–35% with 95% confidence), and lab booking, which has more rules, reached 39%.
4. **The full system released no rule-breaking workflow.** 0 of 72 (upper bound 5%). It needed about two repair rounds on average, and its first draft was valid in 0% of cases, so the repair loop does real work. The cost is about 2.6 model calls per request instead of about 1.
5. **It fails closed.** In 6% of runs (4 lab-booking requests) the model could not repair its draft within the allowed rounds. These were referred to an officer and nothing wrong was released. The price of safety is a small share of requests handled by a person.

## 5. Limitations

- **The rules are illustrative.** The rule files used in this run are drafts (`draft-0.1`) written for the project, not rules confirmed by a college. The result shows that the checker enforces whatever rules it is given, and not that those rules match a real institution's policy.
- **The judge and the checker use the same rule definitions.** A 0% rate for the full system is therefore guaranteed with respect to those rules. It says nothing about rules that nobody wrote down.
- **Small, single-model sample.** There are 24 requests, two services and one model. Repeats of one request are not independent, so the confidence intervals are somewhat optimistic.
- **Latency is not compared.** Provider rate limits inflated the waiting time of the baselines.
- **Scope of this run.** It used the frozen original rule set and request list. The later research-access service and the revised lab-booking rules were added after this run and are not part of these numbers.

## 6. Conclusion

On this evaluation, adding a deterministic policy checker with bounded repair turned an unreliable generator (100% of released workflows breaking a rule) into a system that released none, at the cost of roughly one extra model call and one extra repair round per request, and a small share of requests referred to an officer. Putting the rules in the prompt alone was not enough.
