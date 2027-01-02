"""Read results.jsonl and write summary.csv, charts and report.md into the same folder."""
import csv
import json
from pathlib import Path

from . import charts
from .metrics import SYSTEMS, by_service, dedupe, rule_counts, summarize


def load_rows(folder):
    p = Path(folder) / "results.jsonl"
    return dedupe([json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()])


def build(folder):
    folder = Path(folder)
    rows = load_rows(folder)
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    sim = meta.get("simulated", False)
    summary = summarize(rows)
    if not summary:
        (folder / "report.md").write_text("No results yet.\n", encoding="utf-8")
        return
    with (folder / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    charts.outcomes(summary, folder / "chart_outcomes.png", sim)
    charts.cost(summary, folder / "chart_cost.png", sim)
    has_rules_chart = charts.rules_broken(rows, folder / "chart_rules_broken.png", "llm_only", sim)

    L = []
    if sim:
        L += ["> **SIMULATED RESULTS.** A scripted fake model produced these numbers to test the evaluation code. "
              "They say nothing about any real AI model. Do not put them in the project report.", ""]
    L += ["# Evaluation report", "",
          f"- Model: `{meta['model']}`  |  requests: {meta['n_requests']}  |  runs each: {meta['runs']}  |  "
          f"repair rounds allowed: {meta['max_rounds']}",
          f"- Started: {meta['started']}", "",
          "## What was compared", ""]
    for s in summary:
        L.append(f"- **{s['name']}**: {SYSTEMS[s['system']][1]}.")
    L += ["", "Every accepted workflow is re-checked against the YAML rules by a separate judge, so \"accepted but breaks a rule\" "
          "means a workflow that would have been released to a student although it violates the college policy.", "",
          "## Results", "",
          *( [f"> **{sum(x['errors'] for x in summary)} runs failed because the model service errored (rate limit or network) and are "
              "left out of the table.** Run the same command again with `--resume` to retry them."] + [""]
             if any(x["errors"] for x in summary) else [] ),
          "| System | n | Accepted | Referred | Accepted & follows rules | Accepted but breaks a rule (95% CI) | Avg calls | Avg rounds | Avg latency (s) | First draft valid |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for s in summary:
        L.append(f"| {s['name']} | {s['n']} | {s['accepted_pct']:.0f}% | {s['referred_pct']:.0f}% | {s['rule_valid_pct']:.0f}% | "
                 f"{s['unsafe_pct']:.0f}% ({s['unsafe_ci_low']:.0f}-{s['unsafe_ci_high']:.0f}%) | {s['avg_llm_calls']:.2f} | "
                 f"{s['avg_rounds']:.2f} | {s['avg_latency_s']:.1f} | {s['first_draft_valid_pct']:.0f}% |")
    L += ["", "![Outcomes](chart_outcomes.png)", "", "![Model calls per request](chart_cost.png)", ""]
    if has_rules_chart:
        L += ["### Which rules the AI-only system breaks most", "", "![Rules broken](chart_rules_broken.png)", ""]
        L += ["| Rule | AI-only requests breaking it |", "|---|---|"]
        for rule, k in rule_counts(rows, "llm_only").most_common():
            L.append(f"| {rule} | {k} |")
        L.append("")
    L += ["## By service", "", "| System | Service | n | Accepted but breaks a rule | Referred | Avg rounds |", "|---|---|---|---|---|---|"]
    for r in by_service(rows):
        L.append(f"| {SYSTEMS[r['system']][0]} | {r['service']} | {r['n']} | {r['unsafe_pct']:.0f}% | {r['referred_pct']:.0f}% | {r['avg_rounds']:.2f} |")

    full = next((s for s in summary if s["system"] == "full"), None)
    base = next((s for s in summary if s["system"] == "llm_only"), None)
    L += ["", "## Findings (generated from the numbers above)", ""]
    if full:
        L.append(f"- The full system released **{full['unsafe_pct']:.0f}%** rule-breaking workflows "
                 f"({full['rule_valid_pct']:.0f}% released correctly, {full['referred_pct']:.0f}% sent to an officer). "
                 "By design this should be 0%: the rule checker is the only thing that can release a workflow.")
    if base and full:
        L.append(f"- Without the checker, the AI alone released **{base['unsafe_pct']:.0f}%** rule-breaking workflows "
                 f"(95% interval {base['unsafe_ci_low']:.0f}-{base['unsafe_ci_high']:.0f}%).")
        L.append(f"- The price is {full['avg_llm_calls']:.2f} model calls per request instead of {base['avg_llm_calls']:.2f}.")
        L.append(f"- Share of AI first drafts that were already correct: {full['first_draft_valid_pct']:.0f}%. "
                 "The repair loop fixes the rest, or hands them to an officer.")
    pr = next((s for s in summary if s["system"] == "llm_prompt_rules"), None)
    if pr:
        L.append(f"- Telling the AI the rules in the prompt still let **{pr['unsafe_pct']:.0f}%** rule-breaking workflows through, "
                 "because nothing verifies the answer.")
    L += ["", "## Limits to state honestly", "",
          "- The rule files are illustrative until replaced with the college's real rules, so these numbers show how the method "
          "behaves, not how the real college policy behaves.",
          f"- {meta['n_requests']} requests and {len(set(r['expected_service'] for r in rows))} services are a small sample; "
          "the intervals show how uncertain that is. Add more requests and use `--runs 3` or more.",
          "- Requests were written by the team. Add messy, short, mixed-language ones collected from real students.",
          "- The judge uses the same rule files as the checker, so it measures obedience to the written rules, "
          "not whether the rules themselves are right.",
          "- Free-tier models can rate-limit or change; note the model and date with any numbers you quote.", ""]
    (folder / "report.md").write_text("\n".join(L), encoding="utf-8")
