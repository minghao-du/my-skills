#!/usr/bin/env python3
"""Unit tests for extract_retro_context.py steering detection and transcript parsing."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_retro_context as erc


class ExtractRetroContextTests(unittest.TestCase):
    """Tests for user steering detection and compact Antigravity transcript parsing."""

    def test_initial_turn_never_flags_user_steering(self) -> None:
        prompt = (
            "/colab-mineru Convert:\n"
            "1. `/Users/Minghao/Zotero/Fukushima - 2023 - error-corrected rates.pdf`\n"
            "Please fix any wrong formatting."
        )
        self.assertFalse(erc.is_user_steering_input(prompt, is_initial_turn=True))

    def test_paths_urls_and_hyphenated_words_do_not_trigger_steering(self) -> None:
        self.assertFalse(
            erc.is_user_steering_input(
                "Please also convert `/Users/Minghao/Zotero/error-corrected rates.pdf`.",
                is_initial_turn=False,
            )
        )
        self.assertFalse(
            erc.is_user_steering_input(
                "Check https://example.com/error/report and /var/log/error.log next.",
                is_initial_turn=False,
            )
        )
        self.assertFalse(
            erc.is_user_steering_input(
                "Use error-corrected rates from the paper.",
                is_initial_turn=False,
            )
        )

    def test_mid_session_steering_is_detected(self) -> None:
        self.assertTrue(
            erc.is_user_steering_input(
                "Check /Users/Minghao/foo.py, that output is wrong.",
                is_initial_turn=False,
            )
        )
        self.assertTrue(
            erc.is_user_steering_input(
                "不对，请重新生成这个文件。",
                is_initial_turn=False,
            )
        )

    def test_parse_transcript_compact_ignores_initial_slash_command_with_error_filename(self) -> None:
        records = [
            {
                "step_index": 0,
                "type": "USER_INPUT",
                "source": "USER_EXPLICIT",
                "content": (
                    "<USER_REQUEST>\n"
                    "/colab-mineru 请转换 `/Users/Minghao/Zotero/error-corrected.pdf`\n"
                    "</USER_REQUEST>"
                ),
            },
            {
                "step_index": 1,
                "type": "GENERIC",
                "content": "Done.",
            },
            {
                "step_index": 2,
                "type": "USER_INPUT",
                "source": "USER_EXPLICIT",
                "content": "<USER_REQUEST>\n不对，路径放错了\n</USER_REQUEST>",
            },
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            transcript = Path(tmpdir) / "transcript.jsonl"
            transcript.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
            parsed = erc.parse_transcript_compact(str(transcript), include_subagents=False)

        steering_events = [e for e in parsed["friction_events"] if e["type"] == "USER_STEERING"]
        self.assertEqual(len(steering_events), 1)
        self.assertEqual(steering_events[0]["step_idx"], 2)


if __name__ == "__main__":
    unittest.main()
