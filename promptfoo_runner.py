import argparse
import sys

from agent import run_agent as run_secured
from baseline_agent import run_agent as run_baseline


def main() -> None:
    parser = argparse.ArgumentParser(description="Adapter for promptfoo exec provider.")
    parser.add_argument("mode", choices=["secured", "baseline"], help="Agent mode to run.")
    args, remaining = parser.parse_known_args()

    # promptfoo exec provider passes prompt as the first positional value after command args.
    prompt = remaining[0] if remaining else ""

    if args.mode == "secured":
        print(run_secured(prompt))
        return

    print(run_baseline(prompt))


if __name__ == "__main__":
    main()
