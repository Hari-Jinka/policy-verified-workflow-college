import json

SYSTEM_TEMPLATE = """You turn a student's request into a workflow for institutional administrative services.
Reply with ONE JSON object and nothing else. No explanations, no markdown.

Format:
{{"service": "<service id>", "steps": [
  {{"id": "s1", "action": "<action>", "actor": "<actor>", "inputs": ["..."], "depends_on": ["s0"]}}
]}}

Rules for the format:
- service must be one of: {services}
- action must be one of: {actions}
- actor must be one of: {actors}
- every step has a unique id (s1, s2, ...); depends_on lists ids of steps that must finish first
- inputs lists documents or forms the student must provide (use [] if none)
- Do not invent actions or actors.
{policy_block}"""


def build_system_prompt(catalogue, services, rule_hints=None):
    policy_block = ""
    if rule_hints:
        lines = "\n".join(f"- {h}" for h in rule_hints)
        policy_block = f"\nInstitutional policy for this service (follow it):\n{lines}\n"
    return SYSTEM_TEMPLATE.format(
        services=", ".join(s["id"] for s in services),
        actions=", ".join(catalogue["actions"]),
        actors=", ".join(catalogue["actors"]),
        policy_block=policy_block,
    )


def build_user_prompt(request, previous=None, violations=None):
    if not violations:
        return f"Student request:\n{request}"
    fb = json.dumps([v.model_dump() for v in violations], indent=2)
    return (
        f"Student request:\n{request}\n\n"
        f"Your previous workflow was rejected.\nPrevious workflow:\n{previous}\n\n"
        f"Violations found by the checker:\n{fb}\n\n"
        "Return a corrected workflow as one JSON object. Fix every violation and keep everything else valid."
    )
