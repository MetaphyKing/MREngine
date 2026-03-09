# MREngine — Examples
*10+ Working Examples with Expected Output*

---

## Example 1: Simple Build Task

```bash
python mrengine.py classify --task "build a YAML query tool" --json
```

**Expected Output:**
```json
{
  "task": "build a YAML query tool",
  "labels": ["brainstorm", "build"],
  "primary": "build",
  "confidence": {
    "research": 0.0,
    "build": 1.0,
    "test": 0.0,
    "brainstorm": 1.0
  },
  "requires_protocols": ["brainstorm", "build"],
  "ambiguous": false
}
```

**What this shows:** A pure build task gets brainstorm (always required) + build. HunterEngine and BugHuntEngine not dispatched for this label set.

---

## Example 2: Research Task

```bash
python mrengine.py classify --task "research QEGG quantum entanglement grid technology" --json
```

**Expected Output:**
```json
{
  "task": "research QEGG quantum entanglement grid technology",
  "labels": ["brainstorm", "research"],
  "primary": "research",
  "confidence": {
    "research": 1.0,
    "build": 0.0,
    "test": 0.0,
    "brainstorm": 1.0
  },
  "requires_protocols": ["brainstorm", "hunter"],
  "ambiguous": false
}
```

**What this shows:** Research task routes to HunterEngine + BrainstormEngine.

---

## Example 3: Debug/Test Task

```bash
python mrengine.py classify --task "debug the failing authentication module and fix the JWT error" --json
```

**Expected Output:**
```json
{
  "task": "debug the failing authentication module and fix the JWT error",
  "labels": ["brainstorm", "test"],
  "primary": "test",
  "confidence": {
    "research": 0.0,
    "build": 0.0,
    "test": 1.0,
    "brainstorm": 1.0
  },
  "requires_protocols": ["brainstorm", "bughunt"],
  "ambiguous": false
}
```

**What this shows:** Debug/fix task routes to BugHuntEngine + BrainstormEngine. Keywords "debug", "failing", "fix" all detected.

---

## Example 4: Mixed Research + Build Task

```bash
python mrengine.py classify --task "investigate the DRGFC compression algorithm and implement a Python prototype" --json
```

**Expected Output:**
```json
{
  "task": "investigate the DRGFC compression algorithm and implement a Python prototype",
  "labels": ["brainstorm", "research", "build"],
  "primary": "research",
  "confidence": {
    "research": 1.0,
    "build": 1.0,
    "test": 0.0,
    "brainstorm": 1.0
  },
  "requires_protocols": ["brainstorm", "hunter", "build"],
  "ambiguous": false
}
```

**What this shows:** Multi-label task with "investigate" (research) + "implement" (build) → all three engines dispatched.

---

## Example 5: Full MR Run (Dry Run)

```bash
python mrengine.py run --task "build a CSV parser tool" --agent ATLAS --dry-run --no-synapse
```

**Expected Output (console):**
```
⚛️  MREngine v1.0.0 — Mandatory Requirements Compliance Engine
=================================================================
Task: build a CSV parser tool
Agent: ATLAS
  [DRY RUN — no DB write, no Synapse post]

Classification: brainstorm, build
Primary Protocol: build
Protocols Required: brainstorm, build

Dispatch Plan:
  1. BrainstormEngine — ⏳ Pending build
  2. BuildEngine — ⏳ Pending build

MR Compliance Score: ⚠️  71% NEEDS ATTENTION
  12 PASS  |  0 FAIL  |  5 PENDING  |  17 total

Report: .\MR_COMPLIANCE_REPORT_a1b2c3d4.md
Session ID: a1b2c3d4-xxxx-xxxx-xxxx-xxxxxxxxxxxx
```

*Note: PENDING checks are expected when engines are not yet built — MR_11/12 require session completion.*

---

## Example 6: Classify Without JSON (Console Display)

```bash
python mrengine.py classify --task "analyze and refactor the database query module"
```

**Expected Output:**
```
⚛️  MREngine v1.0.0 — Task Classifier
==================================================
Task: analyze and refactor the database query module

Labels: brainstorm, research, build
Primary: research

Protocol Confidence:
  ✅ Brainstorm    [████████████████████] 100%
  ✅ Research      [████████████████████] 100%
  ✅ Build         [████████████████████] 100%
     Test          [░░░░░░░░░░░░░░░░░░░░]   0%

Protocols to dispatch: brainstorm, hunter, build
```

**What this shows:** "analyze" → research, "refactor" → build. Both detected as multi-label.

---

## Example 7: List Recent Sessions

```bash
python mrengine.py list --limit 5
```

**Expected Output:**
```
⚛️  MREngine v1.0.0 — Recent Sessions
================================================================================
  ID         Agent        Score  Status       Task
  --------------------------------------------------------------------------
  a1b2c3d4   ATLAS         71%  DISPATCHED   build a CSV parser tool
  e5f6g7h8   ATLAS         71%  DISPATCHED   research QEGG technology
  i9j0k1l2   ATLAS         76%  DISPATCHED   investigate and implement DRGFC...
```

---

## Example 8: Python API — Classify Only

```python
from mrengine import TaskParser, TaskClassifier

# Parse the task
tokens = TaskParser.parse("build a REST API with JWT authentication")

# Classify
classifier = TaskClassifier()
result = classifier.classify(tokens)

print(f"Labels: {result.labels}")
print(f"Protocols: {result.requires_protocols}")
print(f"Primary: {result.primary}")
print(f"Brainstorm confidence: {result.confidence['brainstorm']:.0%}")
print(f"Build confidence: {result.confidence['build']:.0%}")
```

**Expected Output:**
```
Labels: ['brainstorm', 'build']
Protocols: ['brainstorm', 'build']
Primary: build
Brainstorm confidence: 100%
Build confidence: 100%
```

---

## Example 9: Python API — Full Pipeline

```python
from pathlib import Path
from mrengine import run_pipeline

run = run_pipeline(
    task="research the Hunter Protocol and implement an automated version",
    agent="ATLAS",
    output_dir=Path("./reports"),
    dry_run=True,
    no_synapse=True,
)

print(f"Session ID: {run.session_id}")
print(f"Labels: {run.classification.labels}")
print(f"Protocols: {run.classification.requires_protocols}")
print(f"Compliance Score: {run.compliance_score:.0%}")
print(f"Report: {run.report_path}")
print(f"\nDispatch Commands ({len(run.dispatch_cmds)}):")
for cmd in run.dispatch_cmds:
    status = "✅" if cmd.engine_available else "⏳"
    print(f"  {cmd.order}. {status} {cmd.engine_label}")

print(f"\nMR Checks ({len(run.mr_checks)}):")
for chk in run.mr_checks:
    icon = {"PASS": "✅", "FAIL": "❌", "PENDING": "⏳"}.get(chk.status, "?")
    print(f"  {icon} {chk.req_id}: {chk.detail[:50]}")
```

**Expected Output:**
```
Session ID: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
Labels: ['brainstorm', 'research', 'build']
Protocols: ['brainstorm', 'hunter', 'build']
Compliance Score: 71%
Report: reports\MR_COMPLIANCE_REPORT_xxxxxxxx.md

Dispatch Commands (3):
  1. ⏳ BrainstormEngine
  2. ⏳ HunterEngine
  3. ⏳ BuildEngine

MR Checks (17):
  ✅ MR_01: Task received and processed. Following MR requirements.
  ✅ MR_02: BrainstormEngine dispatch command generated.
  ✅ MR_03: BrainstormEngine executes 00_BRAINSTORM_PROTOCOL_V1.md i...
  ✅ MR_04: Dispatch plan includes 3 subagent(s). Parallel dispatch e...
  ...
```

---

## Example 10: Compliance Report Content

After running `mrengine run --task "build a tool"`, the generated `MR_COMPLIANCE_REPORT_*.md` contains:

```markdown
# MR Compliance Report
*Generated by MREngine v1.0.0 — 2026-03-08 15:30:00 UTC*

---

## Summary

| Field | Value |
|-------|-------|
| Session ID | `a1b2c3d4-xxxx-xxxx-xxxx-xxxxxxxxxxxx` |
| Agent | ATLAS |
| Task | build a tool |
| Timestamp | 2026-03-08 15:30:00 UTC |
| Classification | brainstorm, build |
| Primary Protocol | build |
| Protocols Required | brainstorm, build |
| MR Compliance Score | **71%** |
| Overall Status | **⚠️ NEEDS ATTENTION** |

---

## Dispatch Plan

### Step 1: BrainstormEngine
**Rationale:** MR_02/MR_03: Brainstorming is MANDATORY for every task per 01_MR.md
**Engine Status:** ⏳ Not yet built (pending suite completion)

```bash
# Step 1.1 — Dispatch BrainstormEngine
python "...SubAgentForge/subagentforge.py" forge \
  --agent BRAINSTORM_AGENT \
  --task "Brainstorm and theorize all possible approaches for: build a tool" \
  --domain general
# Step 1.2 — Pick up completed work
python "...SubAgentForge/subagentforge.py" pickup <handoff_id> \
  --gates TEST DOCS EXAMPLES ERRORS QUALITY BRANDING
# Step 1.3 — Reset agent
python "...SubAgentForge/subagentforge.py" reset --agent BRAINSTORM_AGENT
```

---

## MR Requirements Checklist

| ID | Requirement | Status | Detail |
| MR_01 | Follow instructions 100% | ✅ PASS | Task received and processed. |
| MR_02 | Brainstorming 100% | ✅ PASS | BrainstormEngine dispatched. |
| MR_14 | Use SubAgentForge | ✅ PASS | forge forge commands generated. |
...
```

---

## Example 11: Ambiguous Task Detection

```bash
python mrengine.py classify --task "help with the system" --json
```

**Expected Output:**
```json
{
  "task": "help with the system",
  "labels": ["brainstorm", "build"],
  "primary": "build",
  "confidence": {
    "research": 0.0,
    "build": 0.35,
    "test": 0.0,
    "brainstorm": 1.0
  },
  "requires_protocols": ["brainstorm", "build"],
  "ambiguous": true
}
```

**What this shows:** Vague tasks are flagged as `ambiguous: true`. MREngine recommends confirming intent before dispatching. The MR_06 check will be PENDING in the compliance report.

---

## Example 12: Validate a Previous Session

```bash
# First, run a task to get a session ID
python mrengine.py run --task "build a data converter" --agent ATLAS --dry-run --no-synapse
# Copy the session ID from output...

# Then validate it later
python mrengine.py validate --session-id <paste-session-id-here>
```

**Expected Output:**
```
⚛️  MREngine v1.0.0 — Session Validation
=======================================================
Session ID: a1b2c3d4-xxxx-xxxx-xxxx-xxxxxxxxxxxx
Task: build a data converter
Agent: ATLAS
Status: DISPATCHED
Compliance Score: 71%

  ✅ MR_01: Task received and processed. Following MR requirements.
  ✅ MR_02: BrainstormEngine dispatch command generated.
  ✅ MR_03: BrainstormEngine executes 00_BRAINSTORM_PROTOCOL_V1.md internally.
  ✅ MR_04: Dispatch plan includes 2 subagent(s).
  ✅ MR_05: Classification confidence: 100%. Intent understood.
  ✅ MR_06: Task classification is unambiguous.
  ⏳ MR_07: HunterEngine not dispatched for this task type.
  ✅ MR_08: BrainstormEngine Phases 1-3 cover this.
  ✅ MR_09: Dispatch plan with ordered commands produced.
  ✅ MR_10: Task phased into 2 protocol engine(s).
  ⏳ MR_11: Session created. Completion tracked in MREngine DB.
  ⏳ MR_12: Gate enforcement is handled by each protocol engine.
  ✅ MR_13: Current compliance score: 75%.
  ✅ MR_14: SubAgentForge found. forge forge commands generated.
  ✅ MR_15: All dispatch commands use forge forge.
  ⏳ MR_16: HunterEngine not dispatched.
  ✅ MR_17: Build/BugHunt engines dispatched as appropriate.
```

---

*MREngine v1.0.0 | ATLAS (Team Brain) | For Logan Smith / Metaphy LLC*
