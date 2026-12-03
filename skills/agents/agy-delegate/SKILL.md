---
name: agy-delegate
description: Delegate a bounded task to the agy CLI when the user names agy or a workflow selects agy as its subagent. Supports delegated edits, investigation, and follow-ups with a compact result.
---

# Delegate to agy

1. Write a brief with the task, acceptance criteria, relevant file paths, and edit scope. Use the repository or worktree assigned to this task. Send only context agy needs. For detailed findings, name an output file in the brief and ask agy to return its path.
2. Run the bundled script with Python 3 and an authenticated `agy` on `PATH`. Resolve the script path relative to this `SKILL.md`. The script skips agy's interactive permission prompts. Pass `--edit` for authorized edits. Omit it to use agy's plan mode for analysis. For follow-ups that benefit from prior context, pass `--conversation ID` using the result from that task and send only the new instructions.

   ```sh
   python3 /path/to/agy-delegate/scripts/delegate.py --cwd /path/to/worktree --edit <<'BRIEF'
   Fix the failing import in src/main.py. Limit edits to src/main.py.
   Run the focused test and report the outcome.
   BRIEF
   ```

3. Use the single JSON result to decide whether the task is done. Check the actual diff and relevant tests for edits. Read a returned artifact only when you need its details. Use the `conversation_id` for targeted follow-ups. If the call fails or times out, check the worktree for partial edits before deciding whether to resume.
