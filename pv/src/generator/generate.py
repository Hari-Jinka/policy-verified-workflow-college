import json

from pydantic import ValidationError

from src.verifier.models import Workflow


def parse_workflow(text: str):
    """Turn the model's text into a Workflow. Returns (workflow, error_message)."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None, "no JSON object found in the model output"
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as e:
        return None, f"invalid JSON: {e.msg}"
    try:
        return Workflow(**data), None
    except ValidationError as e:
        first = e.errors()[0]
        return None, f"wrong structure at {'.'.join(str(p) for p in first['loc'])}: {first['msg']}"
