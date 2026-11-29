# Repository Guidelines

## Language Policy for Skills

Write all skill assets in English, including `SKILL.md` files, `references/`, prompts, report templates, and default `assets/` copy.

- Keep scripts, docstrings, comments, and UI templates in English.
- Non-English string literals in `scripts/` are permitted only when functionally required by script logic or tests (such as multilingual transcript keyword matching or Unicode/CJK filename tests).

## Script Verification and Regression Tests

- Whenever modifying any script under `skills/**/scripts/`, run its co-located unit tests (e.g., `python3 -m unittest discover -s <skill-dir>/scripts -p "test_*.py"`) after the final edit.
- When fixing a bug triggered by a real CLI output format or parsing edge case, add a regression unit test reproducing that exact format before finishing.
