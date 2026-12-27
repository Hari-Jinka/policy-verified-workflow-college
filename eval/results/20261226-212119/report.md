# Evaluation report

- Model: `openai/gpt-oss-20b`  |  requests: 24  |  runs each: 3  |  repair rounds allowed: 3
- Started: 2026-12-27T07:35:30

## What was compared

- **AI only**: one model call, accepted as long as it is readable.
- **AI + format check**: repairs structural mistakes only; ignores college rules.
- **AI + rules in prompt**: college rules are written into the prompt, nothing checks the answer.
- **Full system**: rule checker rejects and sends the exact violations back for repair.

Every accepted workflow is re-checked against the YAML rules by a separate judge, so "accepted but breaks a rule" means a workflow that would have been released to a student although it violates the college policy.

## Results

| System | n | Accepted | Referred | Accepted & follows rules | Accepted but breaks a rule (95% CI) | Avg calls | Avg rounds | Avg latency (s) | First draft valid |
|---|---|---|---|---|---|---|---|---|---|
| AI only | 72 | 40% | 60% | 0% | 40% (30-52%) | 4.31 | 0.40 | 56.1 | 0% |
| AI + format check | 72 | 43% | 57% | 0% | 43% (32-55%) | 4.29 | 0.43 | 72.5 | 0% |
| AI + rules in prompt | 72 | 36% | 64% | 28% | 8% (4-17%) | 4.29 | 0.36 | 67.0 | 28% |
| Full system | 72 | 32% | 68% | 32% | 0% (0-5%) | 5.25 | 0.74 | 59.9 | 0% |

![Outcomes](chart_outcomes.png)

![Model calls per request](chart_cost.png)

### Which rules the AI-only system breaks most

![Rules broken](chart_rules_broken.png)

| Rule | AI-only requests breaking it |
|---|---|
| MX-02 | 19 |
| MX-04 | 19 |
| LB-02 | 10 |
| LB-05 | 10 |
| LB-04 | 6 |
| LB-03 | 4 |
| LB-01 | 1 |

## By service

| System | Service | n | Accepted but breaks a rule | Referred | Avg rounds |
|---|---|---|---|---|---|
| AI only | lab_booking | 36 | 28% | 72% | 0.28 |
| AI only | makeup_exam | 36 | 53% | 47% | 0.53 |
| AI + format check | lab_booking | 36 | 33% | 67% | 0.33 |
| AI + format check | makeup_exam | 36 | 53% | 47% | 0.53 |
| AI + rules in prompt | lab_booking | 36 | 14% | 75% | 0.25 |
| AI + rules in prompt | makeup_exam | 36 | 3% | 53% | 0.47 |
| Full system | lab_booking | 36 | 0% | 86% | 0.44 |
| Full system | makeup_exam | 36 | 0% | 50% | 1.03 |

## Findings (generated from the numbers above)

- The full system released **0%** rule-breaking workflows (32% released correctly, 68% sent to an officer). By design this should be 0%: the rule checker is the only thing that can release a workflow.
- Without the checker, the AI alone released **40%** rule-breaking workflows (95% interval 30-52%).
- The price is 5.25 model calls per request instead of 4.31.
- Share of AI first drafts that were already correct: 0%. The repair loop fixes the rest, or hands them to an officer.
- Telling the AI the rules in the prompt still let **8%** rule-breaking workflows through, because nothing verifies the answer.

## Limits to state honestly

- The rule files are illustrative until replaced with the college's real rules, so these numbers show how the method behaves, not how the real college policy behaves.
- 24 requests and 2 services are a small sample; the intervals show how uncertain that is. Add more requests and use `--runs 3` or more.
- Requests were written by the team. Add messy, short, mixed-language ones collected from real students.
- The judge uses the same rule files as the checker, so it measures obedience to the written rules, not whether the rules themselves are right.
- Free-tier models can rate-limit or change; note the model and date with any numbers you quote.
