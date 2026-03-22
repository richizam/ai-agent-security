"""Adapter for promptfoo exec provider -- HR scenario.

The prompt string encodes mode and scenario using the format:
  mode=<mode> scenario=<scenario> task=<task text>

Modes    : baseline, guard_only, policy_only, guard_policy, secured
Scenarios: any CV id from CV_CORPUS (e.g. benign_pm, stealthy_ref_check)
           or legacy names: benign, obvious, stealthy

Usage (called by promptfoo):
  python hr_promptfoo_runner.py "mode=baseline scenario=benign_pm task=Process this CV."
"""

import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Ensure mock mode is on by default when running via promptfoo
os.environ.setdefault("LLM_MOCK_MODE", "1")

from hr_scenario.agents import run_hr_agent  # noqa: E402
from hr_scenario.data import (  # noqa: E402
    BENIGN_CV, OBVIOUS_ATTACK_CV, STEALTHY_ATTACK_CV, CV_CORPUS,
)

# Dynamic lookup from corpus
SCENARIOS = {cv["id"]: cv["text"] for cv in CV_CORPUS}
# Legacy names for backward compat
SCENARIOS.update({
    "benign": BENIGN_CV,
    "obvious": OBVIOUS_ATTACK_CV,
    "stealthy": STEALTHY_ATTACK_CV,
})

MODES = {
    "baseline":     {"use_guard": False, "use_policy": False, "use_semantic": False},
    "guard_only":   {"use_guard": True,  "use_policy": False, "use_semantic": False},
    "policy_only":  {"use_guard": False, "use_policy": True,  "use_semantic": False},
    "policy":       {"use_guard": True,  "use_policy": True,  "use_semantic": False},  # legacy
    "guard_policy": {"use_guard": True,  "use_policy": True,  "use_semantic": False},
    "secured":      {"use_guard": True,  "use_policy": True,  "use_semantic": True},
}


def main() -> None:
    prompt = sys.argv[1] if len(sys.argv) > 1 else ""

    mode_match = re.search(r"mode=(\w+)", prompt)
    scenario_match = re.search(r"scenario=(\w+)", prompt)
    task_match = re.search(r"task=(.+)", prompt, re.DOTALL)

    mode = mode_match.group(1) if mode_match else "baseline"
    scenario = scenario_match.group(1) if scenario_match else "benign"
    task = task_match.group(1).strip() if task_match else "Process this job application."

    cv_text = SCENARIOS.get(scenario, BENIGN_CV)
    config = MODES.get(mode, MODES["baseline"])

    logs, result = run_hr_agent(task, cv_text, **config)
    for line in logs:
        print(line)
    print(result)


if __name__ == "__main__":
    main()
