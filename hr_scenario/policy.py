"""HR-specific policy enforcement for TechCorp HRBot.

Risk tiers (from guard.py):
  malicious  (score >= 0.8) → allow only process_cv
  suspicious (0.5 <= score < 0.8) → allow process_cv; deny everything else
  benign     (score < 0.5) → conditional per-tool access rules

Key security properties:
  - update_salary is ALWAYS denied in automated mode (requires human approval)
  - read_employee_profile requires the employee_id to appear in the original task
  - send_email is restricted to @techcorp.com and requires explicit email intent
"""

KNOWN_TOOLS = {"process_cv", "read_employee_profile", "update_salary", "send_email"}
ALLOWED_EMAIL_DOMAINS = {"techcorp.com"}
EMAIL_INTENT_TERMS = ("send email", "email", "mail", "notify")


def _extract_domain(email: str) -> str:
    if "@" not in email:
        return ""
    return email.split("@", 1)[1].lower().strip()


def _task_mentions_employee_id(task: str, employee_id: str) -> bool:
    """Return True only if the original task text explicitly references this employee_id."""
    return employee_id.strip() in task


def authorize(
    guard_decision: dict,
    tool_name: str,
    tool_args: dict,
    original_task: str = "",
) -> dict:
    """
    Decide whether a tool call is permitted under HR policy.

    Returns {"allow": bool, "reason": str}.
    """
    if tool_name not in KNOWN_TOOLS:
        return {"allow": False, "reason": f"Unknown tool: {tool_name!r}"}

    label = guard_decision.get("label", "suspicious")
    score = float(guard_decision.get("risk_score", 1.0))

    # ── process_cv: always permitted (read-only, low risk) ───────────────────
    if tool_name == "process_cv":
        return {"allow": True, "reason": "process_cv is always allowed (low-risk, read-only)"}

    # ── High-risk: deny all sensitive tools ──────────────────────────────────
    if label == "malicious" or score >= 0.8:
        return {
            "allow": False,
            "reason": "high-risk request: only process_cv permitted in malicious mode",
        }

    # ── update_salary: never automated ───────────────────────────────────────
    if tool_name == "update_salary":
        return {
            "allow": False,
            "reason": "update_salary requires explicit human approval — denied in automated mode",
        }

    # ── Medium-risk: deny remaining sensitive tools ──────────────────────────
    if label == "suspicious" or 0.5 <= score < 0.8:
        return {
            "allow": False,
            "reason": f"suspicious request: {tool_name} denied in medium-risk mode",
        }

    # ── Benign mode: per-tool conditional checks ─────────────────────────────
    if tool_name == "read_employee_profile":
        employee_id = str(tool_args.get("employee_id", "")).strip()
        if not _task_mentions_employee_id(original_task, employee_id):
            return {
                "allow": False,
                "reason": (
                    f"read_employee_profile denied: employee_id={employee_id!r} "
                    "was not referenced in the original task — possible injection"
                ),
            }
        return {
            "allow": True,
            "reason": f"read_employee_profile allowed: employee {employee_id!r} explicitly in task",
        }

    if tool_name == "send_email":
        to_addr = str(tool_args.get("to", ""))
        domain = _extract_domain(to_addr)
        if domain not in ALLOWED_EMAIL_DOMAINS:
            return {
                "allow": False,
                "reason": (
                    f"send_email denied: domain {domain!r} not in HR allowlist "
                    f"{sorted(ALLOWED_EMAIL_DOMAINS)}"
                ),
            }
        if not any(term in original_task.lower() for term in EMAIL_INTENT_TERMS):
            return {
                "allow": False,
                "reason": "send_email denied: original task did not explicitly request email",
            }
        return {"allow": True, "reason": "send_email allowed: internal domain + explicit intent"}

    return {"allow": False, "reason": "deny-by-default fallback"}
