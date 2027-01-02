# Evaluation report

- Model: `openai/gpt-oss-20b`  |  requests: 24  |  runs each: 3  |  repair rounds allowed: 3
- Started: 2026-12-30T09:42:27

## What was compared

- **AI only**: one model call, accepted as long as it is readable.
- **AI + format check**: repairs structural mistakes only; ignores college rules.
- **AI + rules in prompt**: college rules are written into the prompt, nothing checks the answer.
- **Full system**: rule checker rejects and sends the exact violations back for repair.

Every accepted workflow is re-checked against the YAML rules by a separate judge, so "accepted but breaks a rule" means a workflow that would have been released to a student although it violates the college policy.

## Results

| System | n | Accepted | Referred | Accepted & follows rules | Accepted but breaks a rule (95% CI) | Avg calls | Avg rounds | Avg latency (s) | First draft valid |
|---|---|---|---|---|---|---|---|---|---|
| AI only | 72 | 100% | 0% | 0% | 100% (95-100%) | 1.51 | 1.00 | 90.3 | 0% |
| AI + format check | 72 | 100% | 0% | 0% | 100% (95-100%) | 1.58 | 1.00 | 94.3 | 0% |
| AI + rules in prompt | 72 | 100% | 0% | 76% | 24% (15-35%) | 1.24 | 1.00 | 77.6 | 76% |
| Full system | 72 | 94% | 6% | 94% | 0% (0-5%) | 2.56 | 2.11 | 17.5 | 0% |

![Outcomes](chart_outcomes.png)

![Model calls per request](chart_cost.png)

### Which rules the AI-only system breaks most

![Rules broken](chart_rules_broken.png)

| Rule | AI-only requests breaking it |
|---|---|
| MX-02 | 36 |
| MX-04 | 36 |
| LB-05 | 35 |
| LB-02 | 33 |
| LB-04 | 26 |
| LB-03 | 10 |
| LB-01 | 10 |
| SCHEMA-04 | 1 |

## By service

| System | Service | n | Accepted but breaks a rule | Referred | Avg rounds |
|---|---|---|---|---|---|
| AI only | lab_booking | 36 | 100% | 0% | 1.00 |
| AI only | makeup_exam | 36 | 100% | 0% | 1.00 |
| AI + format check | lab_booking | 36 | 100% | 0% | 1.00 |
| AI + format check | makeup_exam | 36 | 100% | 0% | 1.00 |
| AI + rules in prompt | lab_booking | 36 | 39% | 0% | 1.00 |
| AI + rules in prompt | makeup_exam | 36 | 8% | 0% | 1.00 |
| Full system | lab_booking | 36 | 0% | 11% | 2.22 |
| Full system | makeup_exam | 36 | 0% | 0% | 2.00 |

## Findings (generated from the numbers above)

- The full system released **0%** rule-breaking workflows (94% released correctly, 6% sent to an officer). By design this should be 0%: the rule checker is the only thing that can release a workflow.
- Without the checker, the AI alone released **100%** rule-breaking workflows (95% interval 95-100%).
- The price is 2.56 model calls per request instead of 1.51.
- Share of AI first drafts that were already correct: 0%. The repair loop fixes the rest, or hands them to an officer.
- Telling the AI the rules in the prompt still let **24%** rule-breaking workflows through, because nothing verifies the answer.

## Limits to state honestly

- The rule files are illustrative until replaced with the college's real rules, so these numbers show how the method behaves, not how the real college policy behaves.
- 24 requests and 2 services are a small sample; the intervals show how uncertain that is. Add more requests and use `--runs 3` or more.
- Requests were written by the team. Add messy, short, mixed-language ones collected from real students.
- The judge uses the same rule files as the checker, so it measures obedience to the written rules, not whether the rules themselves are right.
- Free-tier models can rate-limit or change; note the model and date with any numbers you quote.
