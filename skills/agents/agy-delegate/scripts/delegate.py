#!/usr/bin/env python3
"""Return a bounded result from one noninteractive agy turn."""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


RESPONSE_INSTRUCTIONS = """Return one JSON object with a short `summary` string and an `artifacts` array of paths.
Summarize the outcome and verification or the blocker. Keep detailed findings in the requested artifacts.
Report a blocker directly if you cannot proceed without asking the caller a question.

Task brief:
"""


def compact_text(value, limit):
    if not isinstance(value, str):
        return ""
    value = " ".join(value.split())
    if len(value) > limit:
        return value[: limit - 1] + "…"
    return value


def conversation_id(value):
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", value):
        return value
    return None


def read_response(value):
    if not isinstance(value, str):
        return {}
    value = value.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", value, re.DOTALL)
    if fenced:
        value = fenced.group(1)
    try:
        response = json.loads(value)
    except ValueError:
        return {}
    return response if isinstance(response, dict) else {}


def delegate(args, brief):
    command = [
        "agy", "--dangerously-skip-permissions",
        "--mode", "accept-edits" if args.edit else "plan",
        "--output-format", "json",
        "--print-timeout", f"{args.timeout}s",
    ]
    if args.conversation:
        command.extend(["--conversation", args.conversation])
    command.extend(["--print", RESPONSE_INSTRUCTIONS + brief])

    with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as output:
        try:
            process = subprocess.run(
                command, cwd=args.cwd, stdin=subprocess.DEVNULL, stdout=output,
                stderr=subprocess.DEVNULL, timeout=args.timeout + 5, check=False,
            )
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "error": "agy did not return a result before the deadline."}
        except FileNotFoundError:
            return {"status": "error", "error": "agy is unavailable on PATH."}
        except OSError as error:
            return {"status": "error", "error": compact_text(error.strerror, 300)}
        output.seek(0)
        try:
            result = json.load(output)
        except ValueError:
            result = None

    if not isinstance(result, dict):
        return {"status": "error", "error": f"agy exited with code {process.returncode} without a JSON result."}

    result_id = conversation_id(result.get("conversation_id"))
    compact = {"conversation_id": result_id} if result_id else {}
    if process.returncode != 0 or result.get("status") != "SUCCESS":
        error = compact_text(result.get("error"), 300)
        return {**compact, "status": "error", "error": error or "agy did not complete the turn."}

    response = read_response(result.get("response"))
    summary = compact_text(response.get("summary"), 480)
    if not summary:
        return {**compact, "status": "error", "error": "agy returned a result without a structured summary."}
    artifacts = response.get("artifacts")
    if not isinstance(artifacts, list):
        artifacts = []
    paths = [path for path in artifacts[:4] if isinstance(path, str) and 0 < len(path) <= 240]
    return {**compact, "status": "success", "summary": summary, "artifacts": paths}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cwd", required=True, type=Path, help="Workspace directory for agy")
    parser.add_argument("--edit", action="store_true", help="Run in accept-edits mode")
    parser.add_argument("--conversation", help="Resume this specific agy conversation")
    parser.add_argument("--timeout", type=int, default=600, help="Turn timeout in seconds")
    args = parser.parse_args()
    if not args.cwd.is_dir():
        parser.error("--cwd must be an existing directory")
    if args.timeout < 1:
        parser.error("--timeout must be positive")
    if args.conversation and not conversation_id(args.conversation):
        parser.error("--conversation must be a valid conversation ID")
    if sys.stdin.isatty():
        parser.error("provide the task brief on stdin")
    brief = sys.stdin.read().strip()
    if not brief:
        parser.error("the task brief is empty")

    result = delegate(args, brief)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
