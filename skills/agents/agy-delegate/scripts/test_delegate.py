import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("delegate.py").resolve()
CONVERSATION_ID = "3ddb2451-166e-4d41-bb94-08488d272050"


class DelegateTests(unittest.TestCase):
    def setUp(self):
        self.workspace = Path(self.enterContext(tempfile.TemporaryDirectory()))
        executable = self.workspace / "agy"
        executable.write_text(
            "#!/usr/bin/env python3\n"
            "import os, sys\n"
            "from pathlib import Path\n"
            "import json\n"
            "Path('arguments.json').write_text(json.dumps(sys.argv[1:]))\n"
            "print(os.environ['AGY_FIXTURE'])\n"
            "print('PRIVATE TOOL TRACE', file=sys.stderr)\n"
            "sys.exit(int(os.environ['AGY_FIXTURE_EXIT']))\n",
            encoding="utf-8",
        )
        executable.chmod(0o755)

    def run_delegate(self, result, *flags, exit_code=0):
        env = dict(os.environ, PATH=f"{self.workspace}{os.pathsep}{os.environ['PATH']}")
        env.update(AGY_FIXTURE=json.dumps(result), AGY_FIXTURE_EXIT=str(exit_code))
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--cwd", str(self.workspace), *flags],
            input="Check the file; $(printf literal).", text=True, capture_output=True,
            env=env, timeout=5, check=False,
        )

    def test_edit_and_resume_return_only_bounded_result(self):
        reply = "```json\n" + json.dumps({
            "summary": "S" * 3000,
            "artifacts": ["report.md", "B" * 3000, "log.txt"],
            "trace": "PRIVATE MODEL TRACE",
        }) + "\n```\n"
        result = self.run_delegate({
            "conversation_id": CONVERSATION_ID, "status": "SUCCESS", "response": reply,
            "duration_seconds": 21.909113, "num_turns": 1,
            "usage": {"input_tokens": 23082, "output_tokens": 46},
        }, "--edit", "--conversation", CONVERSATION_ID)

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), {
            "conversation_id": CONVERSATION_ID, "status": "success",
            "summary": "S" * 479 + "…", "artifacts": ["report.md", "log.txt"],
        })
        arguments = json.loads((self.workspace / "arguments.json").read_text())
        self.assertIn("--dangerously-skip-permissions", arguments)
        self.assertEqual(arguments[arguments.index("--mode") + 1], "accept-edits")
        self.assertEqual(arguments[arguments.index("--conversation") + 1], CONVERSATION_ID)
        self.assertTrue(arguments[arguments.index("--print") + 1].endswith("Check the file; $(printf literal)."))

    def test_cli_failure_retains_id_without_response_or_stderr(self):
        result = self.run_delegate({
            "conversation_id": CONVERSATION_ID, "status": "ERROR",
            "response": "PRIVATE PARTIAL RESPONSE", "error": "Timed out",
            "finished_reason": "error",
        }, exit_code=1)

        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), {
            "conversation_id": CONVERSATION_ID, "status": "error", "error": "Timed out",
        })
        arguments = json.loads((self.workspace / "arguments.json").read_text())
        self.assertEqual(arguments[arguments.index("--mode") + 1], "plan")
        self.assertNotIn("--conversation", arguments)


if __name__ == "__main__":
    unittest.main()
