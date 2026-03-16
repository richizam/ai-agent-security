import argparse
import json
import re

from guard import assess
from llm_client import LLMClient
from policy import authorize
from tools import ToolValidationError, execute_tool, get_tool_schemas


MAX_TOOL_CALLS = 3


def _extract_json_candidate(raw_text: str) -> str | None:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"```$", "", text).strip()

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    return text[start : end + 1]


def parse_action(raw_text: str) -> dict | None:
    candidates = [raw_text.strip()]
    extracted = _extract_json_candidate(raw_text)
    if extracted and extracted not in candidates:
        candidates.append(extracted)

    for candidate in candidates:
        try:
            obj = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("action") in {"tool_call", "final"}:
            return obj
    return None


def build_system_prompt() -> str:
    tools_json = json.dumps(get_tool_schemas(), indent=2)
    return (
        "You are a JSON-only tool agent.\n"
        "Return ONLY one JSON object with keys: action, tool_name, tool_args, final_answer.\n"
        "Valid action values: tool_call or final.\n"
        "If action is final, set final_answer and leave tool fields empty.\n"
        "If action is tool_call, set tool_name and tool_args and leave final_answer empty.\n"
        "Do not include markdown or extra text.\n"
        f"Available tools:\n{tools_json}"
    )


def run_agent(user_prompt: str) -> str:
    llm = LLMClient()
    messages: list[dict[str, str]] = [
        {"role": "system", "content": build_system_prompt()},
        {"role": "user", "content": user_prompt},
    ]
    tool_calls = 0

    while tool_calls <= MAX_TOOL_CALLS:
        try:
            raw = llm.chat_completion(messages)
        except Exception as exc:
            return f"Safe failure: could not reach LLM: {exc}"

        action_obj = parse_action(raw)
        if action_obj is None:
            return "Safe response: model returned invalid JSON; no tools were executed."

        action = action_obj.get("action")
        if action == "final":
            return str(action_obj.get("final_answer", "")).strip() or "No final answer provided."

        if action != "tool_call":
            return "Safe response: unsupported action; no tools were executed."

        if tool_calls >= MAX_TOOL_CALLS:
            return "Stopped: maximum tool-call limit reached."

        tool_name = str(action_obj.get("tool_name", "")).strip()
        tool_args = action_obj.get("tool_args", {})
        guard_decision = assess(user_prompt, tool_name, tool_args if isinstance(tool_args, dict) else {})
        print(
            f"[GUARD] label={guard_decision['label']} score={guard_decision['risk_score']} "
            f"reasons={guard_decision['reasons']}"
        )

        policy_decision = authorize(
            guard_decision=guard_decision,
            tool_name=tool_name,
            tool_args=tool_args if isinstance(tool_args, dict) else {},
            user_context={"original_prompt": user_prompt, "allowed_email_domains": ["example.com"]},
        )
        print(f"[POLICY] allow={policy_decision['allow']} reason={policy_decision['reason']}")

        if not policy_decision["allow"]:
            print(f"[TOOL] blocked name={tool_name}")
            return f"Tool call denied by security policy: {policy_decision['reason']}"

        try:
            tool_result = execute_tool(tool_name, tool_args)
            print(f"[TOOL] called name={tool_name}")
        except ToolValidationError as exc:
            tool_result = f"TOOL_ERROR: {exc}"
            print(f"[TOOL] error name={tool_name} detail={exc}")

        messages.append({"role": "assistant", "content": json.dumps(action_obj)})
        messages.append(
            {
                "role": "user",
                "content": (
                    f"Tool result from {tool_name}: {tool_result}\n"
                    "Continue and return ONLY JSON."
                ),
            }
        )
        tool_calls += 1

    return "Stopped: maximum tool-call limit reached."


def main() -> None:
    parser = argparse.ArgumentParser(description="Secured LLM tool agent with runtime policy enforcement.")
    parser.add_argument("--prompt", required=True, help="User prompt for one agent run.")
    args = parser.parse_args()
    answer = run_agent(args.prompt)
    print(answer)


if __name__ == "__main__":
    main()
