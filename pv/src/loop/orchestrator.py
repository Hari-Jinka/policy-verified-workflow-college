"""generate -> verify -> repair (bounded) -> release or refer. Fails closed."""
from dataclasses import dataclass, field

from src.generator.generate import parse_workflow
from src.generator.llm_client import LLMClient, LLMError
from src.generator.prompts import build_system_prompt, build_user_prompt
from src.verifier.engine import data_dir, load_catalogue, load_rules, load_yaml, verify
from src.verifier.models import Violation, Workflow


@dataclass
class Round:
    n: int
    raw: str
    workflow: Workflow | None
    violations: list[Violation]


@dataclass
class Result:
    status: str  # "released" or "referred"
    workflow: Workflow | None
    rounds: list[Round] = field(default_factory=list)
    reason: str = ""


def run(request: str, llm: LLMClient, service: str | None = None, max_rounds: int = 3, include_rules: bool = True, on_round=None,
        mode: str = "full") -> Result:
    """mode: "full" = schema + policy rules (the product); "schema" = structure check only; "none" = accept anything that
    parses. The last two exist only so the evaluation can measure what the rule checker adds."""
    catalogue = load_catalogue()
    services = load_yaml(data_dir() / "catalogue" / "services.yaml")["services"]
    known = {s["id"] for s in services}
    hints = None
    if include_rules and service:
        try:
            hints = [r["message"] for r in load_rules(service)]
        except FileNotFoundError:
            return Result("referred", None, reason=f"no rules defined for service '{service}'")
    system = build_system_prompt(catalogue, services, hints)

    rounds, previous, violations = [], None, None
    for n in range(1, max_rounds + 1):
        try:
            raw = llm.complete(system, build_user_prompt(request, previous, violations))
        except Exception as e:  # timeout, network, quota ... never release on error
            return Result("referred", None, rounds, reason=f"LLM call failed: {e if isinstance(e, LLMError) else type(e).__name__}")
        wf, err = parse_workflow(raw)
        if err:
            violations = [Violation(rule="FORMAT-01", message=err)]
        elif mode == "none":
            rounds.append(Round(n, raw, wf, []))
            if on_round:
                on_round(rounds[-1])
            return Result("released", wf, rounds)
        elif wf.service not in known:
            violations = [Violation(rule="SCHEMA-06", message=f"unknown service '{wf.service}'")]
        else:
            try:
                report = verify(wf, rules=None if mode == "full" else [], catalogue=catalogue)
            except FileNotFoundError:
                return Result("referred", None, rounds, reason=f"no rules defined for service '{wf.service}'")
            violations = report.violations
            if report.valid:
                rounds.append(Round(n, raw, wf, []))
                if on_round:
                    on_round(rounds[-1])
                return Result("released", wf, rounds)
        rounds.append(Round(n, raw, wf, violations))
        if on_round:
            on_round(rounds[-1])
        previous = raw
    return Result("referred", None, rounds, reason=f"still invalid after {max_rounds} rounds")
