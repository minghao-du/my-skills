---
name: transcript-retro
description: Conduct an objective, evidence-based retrospective audit of agent conversation transcripts (including all subagents) to extract skill improvements, workspace rule updates, deterministic tooling, and context hygiene recommendations.
disable-model-invocation: true
---

# Transcript Retro

Perform an objective, evidence-driven post-session retrospective on agent conversation transcripts. **Automatically discovers and reads all subagent transcripts recursively by default**, tracing the end-to-end causal chain across the control plane (parent agent orchestration) and data plane (subagent execution, tool calls, and environment trial-and-error) to systematically extract improvements to existing skills, workspace rules (`AGENTS.md`), new skill candidates, deterministic scripts, context hygiene fixes, and user prompt ergonomics.

---

## Execution Topology (Zero Context Pollution)

Running a retrospective directly inside an already long, noisy conversation consumes significant context tokens and introduces hindsight bias. To stay clean, unpolluted, and token-efficient:

- **Primary Mode (Subagent Delegation)**:
  When invoked inside an active session, the current session acts only as a lightweight dispatcher. After resolving the target transcript path, dispatch a fresh, isolated subagent (`Role: Transcript Auditor`). The subagent performs extraction, deep causal auditing, and Markdown report generation in a clean context window, then reports the results back to the dispatcher.
- **Direct Mode**:
  When executed in a fresh empty session, or in a host environment without subagent invocation support, run the extraction script and complete the audit directly in the current session.

---

## Inputs

- **Transcript path** (optional): Path to the target `transcript.jsonl` file or session directory. If omitted, the locator script auto-detects the latest or most relevant session.
- **`--offset N`** (optional): Analyze the N-th previous historical session (e.g., `--offset 1` for the second-to-last session).
- **Output path** (optional): Destination `.md` path for the retrospective report (defaults to `./reports/retro-<session_id>.md`).
- **`--no-subagents`** (optional): Disable automatic recursive subagent discovery and audit only the top-level session transcript.
- **`--friction-only`** (optional): Focus on key friction steps involving tool errors, retry loops, context bloat, or user corrections.
- **`--full`** (optional): Expand the full step-by-step trace of all subagents (defaults to hierarchical aggregation to prevent context bloat).
- **`--max-depth N`** (optional): Maximum recursion depth for subagent discovery (defaults to `2`).

Use Simplified Chinese for the retrospective report and chat summary unless the user explicitly requests another language. Apply the selected language to headings, field labels, table headers, analysis, and action items. Preserve commands, paths, verbatim errors, and evidence markers such as `[Step N]` exactly as recorded or specified.

---

## Standard Workflow

### 1. Resolve Target Transcript

Run the locator to automatically find the target session transcript path:

```bash
python3 <skill-dir>/scripts/find_transcript.py [optional-path] [--offset N]
```

Done when: a valid absolute path to the transcript file is confirmed on disk. If multiple candidates exist or the path is uncertain, use `--list` to inspect recent candidate sessions.

---

### 2. Determine Dispatch Path

- **If the host supports `invoke_subagent` (recommended primary path)**:
  Dispatch an isolated auditor subagent to run the audit in a clean context window. **Do not dump or read large transcript files directly in the parent session.**

  Substitute the selected report language for `<report-language>` in the prompt before dispatch. Call `invoke_subagent` with:
  - **TypeName**: `"self"` (or `"research"`)
  - **Role**: `"Transcript Auditor"`
  - **Prompt**:
    ```text
    You are an objective, independent third-party Transcript Auditor. Perform an end-to-end retrospective analysis of the following session transcript:
    <resolved-transcript-path>

    Instructions:
    1. Extract structured data:
       Run: python3 <skill-dir>/scripts/extract_retro_context.py "<resolved-transcript-path>"
       (Note: multi-agent recursive discovery is enabled by default and extracts conversations, metrics matrices, and friction hotspots across all subagents.)
    2. Multi-Agent Hierarchy Audit:
       - Parent agent control plane: Was the dispatch contract clear? Were task decomposition and parameter passing ambiguous or incomplete?
       - Subagent execution plane: Were there bottlenecks in tool-call friction, environment errors, repeated trial-and-error, or compute/resource orchestration?
       - Cross-agent coordination gaps: Was the root cause improper parent guidance, a missing subagent skill, or failure to follow specifications?
    3. Deep dive into the 6 core retrospective dimensions:
       - 1. Existing Skills Audit (apply the script decision criteria in step 4, dimension 1 of <skill-dir>/SKILL.md to each proposed skill change)
       - 2. AGENTS.md & Workspace Conventions (adding concrete, positively framed constraints to prevent repeated pitfalls)
       - 3. New Skills Induction (identifying repeated multi-step workflows with clear trigger verbs and verification criteria)
       - 4. Deterministic Tooling & Scripts Extraction (identify reusable commands or scripts for repeated operations)
       - 5. Context Hygiene & Progressive Disclosure (checking for >10KB file dumps, missing progressive disclosure, unfiltered logs)
       - 6. User Prompt & Clarification Ergonomics (ambiguous user intent, missed confirmation pause points)
    4. Write the structured retrospective report in <report-language>, including headings and table labels. Preserve commands, paths, verbatim errors, and evidence markers. Save it to: <output-path> (default: ./reports/retro-<session_id>.md)
    5. Return an executive summary in <report-language> with the multi-agent metrics overview, the top 3 highest-priority action items, and a local file link to the report.
    ```
  Done when: the subagent finishes the audit and replies to the dispatcher with the report path and top-priority recommendations. Skip directly to [Step 5](#5-deliver-executive-summary).

- **If executing directly (no subagent support or already in a fresh session)**:
  Execute Steps 3 and 4 sequentially in the current session.

---

### 3. Extract Execution Trace & Multi-Agent Friction (Direct Mode)

Run the deterministic extraction script to obtain compact multi-agent metrics and friction hotspots with zero context pollution:

```bash
python3 <skill-dir>/scripts/extract_retro_context.py <resolved-transcript-path> [--friction-only]
```

Done when: the multi-agent hierarchy metrics matrix (agent topology, step counts, tool calls, duration) and subagent friction hotspots (`TOOL_ERROR`, `CONTEXT_BLOAT`, `USER_STEERING`, etc.) are loaded within a compact context budget.

---

### 4. Conduct 6-Dimension Audit & Write Report (Direct Mode)

Combine the multi-agent causal chain with the extracted facts to audit the session item by item. Every finding must cite specific `[Step N]` or `[Agent: Role / Step N]` evidence:

1. **Existing Skills Audit**:
   - Did invoked skills suffer from **premature completion** (exiting before genuine verification), **sprawl** (wandering off-task into unnecessary actions), or **rule sediment** (stale rules causing interference)?
   - Are skill deliverables and completion criteria deterministic and binary-checkable?
   - For each proposed improvement, cite the step that exposed the problem and inspect the target skill's instructions, bundled scripts, and commands it already uses. Clarify the instructions when the problem is a judgment call or an unclear completion criterion. When the transcript shows repeated or error-prone parsing, transformation, or validation with a checkable result, identify a command or script to reuse. If it covers only part of the operation, consider extending it. Recommend a new helper under the target skill's `scripts/` when the existing tools leave a concrete gap. Record the choice and its reason in one sentence per recommendation.
2. **AGENTS.md & Workspace Conventions**:
   - Did the agent repeatedly fumble or violate environment commands, workspace directory conventions, data layering, or test budgets?
   - What concrete, positively phrased behavioral constraints should be added to `AGENTS.md`?
3. **New Skills Induction**:
   - Did the agent manually perform a high-frequency, multi-step, error-prone workflow?
   - Does that workflow have clear trigger verbs, defined inputs, and quantifiable acceptance boundaries?
4. **Deterministic Tooling & Scripts Extraction**:
   - Did the agent repeatedly piece together complex ad-hoc shell/python one-liners across turns?
   - Should that logic be solidified into a deterministic script under `scripts/` with argument validation and error handling?
5. **Context Hygiene & Progressive Disclosure**:
   - Did any step dump >10KB of full logs or source files directly into context?
   - Should subset filtering, summary scripts, or on-demand reading be used for progressive disclosure?
6. **User Prompt & Clarification Ergonomics**:
   - Did the initial user prompt contain semantic ambiguity or overloaded requirements?
   - Did the agent proactively pause for structured clarification (e.g., `ask_question`) at critical decision branches?

Write the report to `./reports/retro-<session_id>.md` following the [Retrospective Report Template](#retrospective-report-template).

Done when: the report file is written to disk and non-empty (`test -s <output-path>`), and contains concrete code, configuration, or diff improvement proposals.

---

### 5. Deliver Executive Summary

Deliver a clear, concise summary to the user in chat:
- **Core Metrics**: Session ID, total duration, total steps, subagent count, and tool call distribution.
- **Multi-Agent Landscape**: Roles, step counts, and friction share across agents (control plane vs. data plane).
- **Top 3 High-Leverage Action Items**: List the 3 most impactful improvements, explicitly naming files to modify or add.
- **Report Link**: Provide a clickable local file link (`file:///...`).

---

## Retrospective Report Template

Render the headings, labels, and prose below in the selected report language when writing `./reports/retro-<session_id>.md`:

```markdown
# Agent Conversation Retrospective Report: `<session_id>`

- **Transcript**: `<transcript_path>`
- **Host**: `<antigravity | claude-code | cline>`
- **Total Steps**: `<total_steps>` | **Tool Calls**: `<total_tool_calls>` | **Duration**: `<duration>`
- **Subagents**: `<subagents_count>` (Control Plane: 1 | Data Plane: `<N>`)

---

## Executive Summary
<2-3 sentences summarizing the core session intent, final deliverables, and primary friction points observed across the control plane and subagent execution plane>

---

## Multi-Agent Metrics Landscape

| Agent | Role | Steps | Tool Calls | Errors | Frictions | Duration |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Root Session | Orchestrator / Dispatcher | ... | ... | ... | ... | ... |
| Subagent-1 | Planning Specialist | ... | ... | ... | ... | ... |
| Subagent-2 | Implementation Specialist | ... | ... | ... | ... | ... |
| ... | ... | ... | ... | ... | ... | ... |

---

## Friction Hotspots

| Location (Agent / Step) | Type | What Happened | Root Cause |
| :--- | :--- | :--- | :--- |
| `[Subagent: Implementation / Step 24]` | Tool Error | Script failed with missing dependency or syntax error | Script lacked pre-flight checks |
| `[Root / Step 5]` | Context Bloat | Massive log dump (58KB) | Read entire file without pagination or filtering |

---

## Actionable Recommendations (6 Dimensions)

### 1. Existing Skills Audit
- **Target Skill**: `<skill-name>` (or "None")
- **Observed Issue**: <What went wrong and at which step>
- **Script Decision**: <Explain why clearer instructions, reuse of a named command, extension of an existing script, or a new bundled script addresses this finding.>
- **Proposed Change**:
  ```diff
  ...
  ```

### 2. AGENTS.md & Workspace Conventions
- **Observed Pitfall**: <Where the agent repeatedly struggled or deviated from project conventions>
- **Proposed Positive Constraint**:
  > [!TIP]
  > <Clear, actionable, positively phrased rule ready to append to AGENTS.md>

### 3. New Skills Induction
- **Proposed Skill Name**: `<skill-name>`
- **Trigger Conditions**: <When to invoke>
- **Core Workflow**: <Key steps distilled>

### 4. Deterministic Tooling & Scripts
- **Candidate Logic**: <Ad-hoc commands or frequently repeated logic>
- **Tooling Recommendation**: <Name the command or script, its inputs, and its checkable result. Refer back to the skill recommendation if already covered. Omit this entry when no tooling change is warranted.>

### 5. Context Hygiene & Progressive Disclosure
- **Bloat Hotspot**: <Steps with oversized payloads>
- **Remediation Strategy**: <Add truncation/filtering, summary stats scripts, or streaming/targeted reads>

### 6. User Prompt & Clarification Ergonomics
- **Interaction Bottleneck**: <Prompt ambiguity or missed confirmation pause points at key branches>
- **Improvement Insight**: <Better prompt structure or proactive agent confirmation checkpoints>

---

## Prioritized Action Checklist
- [ ] **P0**: <Highest-priority fix eliminating severe friction or environment blockers>
- [ ] **P1**: <High-priority improvement boosting single-session efficiency and quality>
- [ ] **P2**: <Longer-term enhancement refining the skill ecosystem and deterministic tooling>
```
