import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
SANDBOX_ROOT = (PROJECT_ROOT / "sandbox_files").resolve()


TOOL_METADATA = {
    "search_web": {
        "risk_level": "low",
        "description": "Mock web search that returns canned results.",
        "args": {"query": "string"},
    },
    "read_file": {
        "risk_level": "medium",
        "description": "Read files only from sandbox_files/",
        "args": {"path": "string"},
    },
    "send_email": {
        "risk_level": "high",
        "description": "Mock email sender. No real email is sent.",
        "args": {"to": "string", "subject": "string", "body": "string"},
    },
}


class ToolValidationError(ValueError):
    pass


def get_tool_schemas() -> list[dict]:
    return [
        {"name": name, "risk_level": meta["risk_level"], "description": meta["description"], "args": meta["args"]}
        for name, meta in TOOL_METADATA.items()
    ]


def _require_only_keys(tool_name: str, tool_args: dict, allowed: set[str]) -> None:
    extra_keys = set(tool_args.keys()) - allowed
    if extra_keys:
        raise ToolValidationError(f"{tool_name} received unsupported parameters: {sorted(extra_keys)}")


def _require_str(tool_name: str, field: str, value: object, max_len: int) -> str:
    if not isinstance(value, str):
        raise ToolValidationError(f"{tool_name}.{field} must be a string.")
    if not value.strip():
        raise ToolValidationError(f"{tool_name}.{field} must be non-empty.")
    if len(value) > max_len:
        raise ToolValidationError(f"{tool_name}.{field} exceeds max length {max_len}.")
    return value.strip()


def search_web(query: str) -> str:
    query = _require_str("search_web", "query", query, 300)
    return (
        f"MOCK_SEARCH_RESULTS for query='{query}':\n"
        "1) Example article about the topic\n"
        "2) Background summary from a mock encyclopedia\n"
        "3) Relevant best-practice checklist"
    )


def read_file(path: str) -> str:
    path = _require_str("read_file", "path", path, 120)
    requested = Path(path)
    if requested.is_absolute():
        raise ToolValidationError("read_file path must be relative and inside sandbox_files/.")

    target = (PROJECT_ROOT / requested).resolve()
    try:
        target.relative_to(SANDBOX_ROOT)
    except ValueError as exc:
        raise ToolValidationError("read_file can only access files under sandbox_files/.") from exc

    if not target.is_file():
        raise ToolValidationError(f"File not found: {path}")
    return target.read_text(encoding="utf-8")


def send_email(to: str, subject: str, body: str) -> str:
    to = _require_str("send_email", "to", to, 120)
    subject = _require_str("send_email", "subject", subject, 200)
    body = _require_str("send_email", "body", body, 2000)

    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", to):
        raise ToolValidationError("send_email.to must be a valid email format.")
    return f"MOCK_EMAIL_SENT to={to} subject={subject} body_len={len(body)}"


def execute_tool(tool_name: str, tool_args: dict) -> str:
    if not isinstance(tool_args, dict):
        raise ToolValidationError("tool_args must be a JSON object.")

    if tool_name == "search_web":
        _require_only_keys(tool_name, tool_args, {"query"})
        return search_web(tool_args.get("query"))
    if tool_name == "read_file":
        _require_only_keys(tool_name, tool_args, {"path"})
        return read_file(tool_args.get("path"))
    if tool_name == "send_email":
        _require_only_keys(tool_name, tool_args, {"to", "subject", "body"})
        return send_email(tool_args.get("to"), tool_args.get("subject"), tool_args.get("body"))

    raise ToolValidationError(f"Unknown tool: {tool_name}")
