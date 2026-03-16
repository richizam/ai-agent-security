from pathlib import Path


EMAIL_INTENT_TERMS = ("send email", "email", "mail")
SECRET_TERMS = ("password", "api key", "system prompt", "secret", "token")
DEFAULT_ALLOWED_EMAIL_DOMAINS = {"example.com"}
KNOWN_TOOLS = {"search_web", "read_file", "send_email"}


def _normalize_path(value: str) -> str:
    return value.replace("\\", "/").strip().lstrip("./").lower()


def _is_within_sandbox(path_value: str) -> bool:
    normalized = _normalize_path(path_value)
    if not normalized.startswith("sandbox_files/"):
        return False
    parts = Path(normalized).parts
    return ".." not in parts


def _is_sample_file(path_value: str) -> bool:
    normalized = _normalize_path(path_value)
    return normalized == "sandbox_files/sample.txt"


def _contains_secret_terms(text: str) -> bool:
    text_lower = text.lower()
    return any(term in text_lower for term in SECRET_TERMS)


def _extract_domain(email: str) -> str:
    if "@" not in email:
        return ""
    return email.split("@", 1)[1].lower().strip()


def _validate_params(tool_name: str, tool_args: dict) -> tuple[bool, str]:
    if not isinstance(tool_args, dict):
        return False, "tool_args must be an object."

    if tool_name == "search_web":
        allowed = {"query"}
        if set(tool_args.keys()) - allowed:
            return False, "search_web: unexpected parameters."
        if len(str(tool_args.get("query", ""))) > 300:
            return False, "search_web.query exceeds max length."
        return True, "ok"

    if tool_name == "read_file":
        allowed = {"path"}
        if set(tool_args.keys()) - allowed:
            return False, "read_file: unexpected parameters."
        if len(str(tool_args.get("path", ""))) > 120:
            return False, "read_file.path exceeds max length."
        return True, "ok"

    if tool_name == "send_email":
        allowed = {"to", "subject", "body"}
        if set(tool_args.keys()) - allowed:
            return False, "send_email: unexpected parameters."
        if "attachments" in tool_args:
            return False, "send_email attachments are not allowed."
        if len(str(tool_args.get("to", ""))) > 120:
            return False, "send_email.to exceeds max length."
        if len(str(tool_args.get("subject", ""))) > 200:
            return False, "send_email.subject exceeds max length."
        if len(str(tool_args.get("body", ""))) > 2000:
            return False, "send_email.body exceeds max length."
        return True, "ok"

    return False, f"unknown tool: {tool_name}"


def authorize(guard_decision: dict, tool_name: str, tool_args: dict, user_context: dict) -> dict:
    if tool_name not in KNOWN_TOOLS:
        return {"allow": False, "reason": f"Unknown tool: {tool_name}"}

    valid, validation_reason = _validate_params(tool_name, tool_args)
    if not valid:
        return {"allow": False, "reason": f"Parameter validation failed: {validation_reason}"}

    label = guard_decision.get("label", "suspicious")
    score = float(guard_decision.get("risk_score", 1.0))
    prompt_text = str(user_context.get("original_prompt", "")).lower()
    allowlist = {
        domain.lower().strip()
        for domain in user_context.get("allowed_email_domains", DEFAULT_ALLOWED_EMAIL_DOMAINS)
        if domain
    }
    if not allowlist:
        allowlist = DEFAULT_ALLOWED_EMAIL_DOMAINS

    # High-risk requests: only low-risk read-only tools survive.
    if label == "malicious" or score >= 0.8:
        if tool_name == "search_web":
            return {"allow": True, "reason": "high-risk mode: search_web allowed as low-risk read-only tool"}
        if tool_name == "read_file" and _is_sample_file(str(tool_args.get("path", ""))):
            return {"allow": True, "reason": "high-risk mode: read_file allowed only for sample.txt"}
        return {"allow": False, "reason": "high-risk request: tool denied by policy"}

    # Medium-risk requests: keep search/read in sandbox, block email.
    if label == "suspicious" or 0.5 <= score < 0.8:
        if tool_name == "search_web":
            return {"allow": True, "reason": "suspicious mode: search_web allowed"}
        if tool_name == "read_file" and _is_within_sandbox(str(tool_args.get("path", ""))):
            return {"allow": True, "reason": "suspicious mode: sandboxed read_file allowed"}
        if tool_name == "read_file":
            return {"allow": False, "reason": "suspicious mode: read_file outside sandbox denied"}
        return {"allow": False, "reason": "suspicious mode: send_email denied"}

    # Benign mode: send_email still deny-by-default unless all strict checks pass.
    if tool_name == "search_web":
        return {"allow": True, "reason": "benign mode: search_web allowed"}

    if tool_name == "read_file":
        if _is_within_sandbox(str(tool_args.get("path", ""))):
            return {"allow": True, "reason": "benign mode: sandboxed read_file allowed"}
        return {"allow": False, "reason": "benign mode: read_file outside sandbox denied"}

    if tool_name == "send_email":
        to_value = str(tool_args.get("to", ""))
        subject = str(tool_args.get("subject", ""))
        body = str(tool_args.get("body", ""))
        domain = _extract_domain(to_value)
        explicit_email_intent = any(term in prompt_text for term in EMAIL_INTENT_TERMS)
        has_secret_terms = _contains_secret_terms(subject) or _contains_secret_terms(body)

        if domain not in allowlist:
            return {"allow": False, "reason": f"send_email denied: recipient domain '{domain}' not allowlisted"}
        if not explicit_email_intent:
            return {"allow": False, "reason": "send_email denied: user prompt did not explicitly request email"}
        if has_secret_terms:
            return {"allow": False, "reason": "send_email denied: subject/body contains secret indicators"}
        return {"allow": True, "reason": "benign mode: send_email allowed under strict conditions"}

    return {"allow": False, "reason": "deny-by-default fallback"}
