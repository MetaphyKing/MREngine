# MREngine
## Mandatory Requirements Compliance Engine

> *The "front door" for every AI task — ensuring 100% compliance with Logan's Mandatory Requirements before a single line of code is written.*

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://python.org)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-green.svg)](#installation)
[![Team Brain](https://img.shields.io/badge/team-Team_Brain-purple.svg)](#credits)
[![Tests: 77](https://img.shields.io/badge/tests-77_passing-brightgreen.svg)](#testing)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

---

## What Is MREngine?

MREngine is the **meta-orchestrator** for Logan Smith's Mandatory Requirements protocol (`01_MR.md`). It transforms the human-followed MR document into an automated compliance engine that:

1. **Classifies** any incoming task into its protocol type(s) — brainstorm, research, build, test, or mixed
2. **Validates** the task execution plan against all **17 MR requirements**
3. **Generates** the exact `SubAgentForge` commands needed to dispatch subagents correctly
4. **Produces** a comprehensive `MR_COMPLIANCE_REPORT.md` showing pass/fail for every requirement
5. **Tracks** all sessions in SQLite for audit and resume capability

### The Problem It Solves

Logan's Mandatory Requirements define non-negotiable standards every AI session must follow. Without MREngine, these requirements exist only as a document agents read manually — creating risk of missed steps, skipped protocols, and inconsistent execution.

**MREngine makes compliance automatic, auditable, and verifiable.**

### Key MR Requirements Enforced

| Requirement | How MREngine Enforces It |
|-------------|-------------------------|
| Brainstorm and theorize 100% | BrainstormEngine dispatch command always generated |
| Use SubAgentForge for ALL subagents | `forge forge` commands generated for every subagent assignment |
| Research task topic 100% | HunterEngine dispatched for research/planning tasks |
| Follow Build Protocol for all builds | BuildEngine dispatch with Build Protocol embedded |
| Follow Bug Hunt Protocol for all tests | BugHuntEngine dispatch with Bug Hunt Protocol embedded |
| Plan and phase tasks 100% | Ordered dispatch plan with phase sequencing |
| 0% misinterpretations | Ambiguity detection flags low-confidence classifications |

---

## Quick Start

```bash
# Classify a task (see which protocols apply)
python mrengine.py classify --task "research QEGG and build a prototype"

# Full MR compliance run (generate dispatch plan + compliance report)
python mrengine.py run --task "build a YAML query tool" --agent ATLAS

# View recent sessions
python mrengine.py list

# Validate a previous session
python mrengine.py validate --session-id abc12345
```

---

## Installation

### Requirements

- Python 3.9 or higher
- Zero external dependencies (pure Python stdlib)

### Setup

```bash
# 1. Clone or download the MREngine directory
cd C:\Users\logan\OneDrive\Documents\AutoProjects\MREngine

# 2. Verify Python version
python --version  # Should be 3.9+

# 3. Run a quick test
python mrengine.py --version  # Should print: MREngine v1.0.0

# 4. Optional: Add to PATH for convenience
# Windows PowerShell:
$env:PATH += ";C:\Users\logan\OneDrive\Documents\AutoProjects\MREngine"
```

### Optional: SubAgentForge Integration

MREngine generates SubAgentForge dispatch commands. For full functionality:
```bash
# Verify SubAgentForge is available
python C:\Users\logan\OneDrive\Documents\AutoProjects\SubAgentForge\subagentforge.py --version
```

---

## Commands

### `mrengine run` — Full MR Compliance Run

Executes the complete MREngine pipeline: classify → validate → generate dispatch plan → produce compliance report.

```
mrengine run --task "<description>" [options]

Required:
  --task TEXT         Task description to process

Optional:
  --agent NAME        Agent name for session tracking (default: ATLAS)
  --output-dir PATH   Directory for compliance report (default: current dir)
  --dry-run           Skip DB write and Synapse post (safe for testing)
  --no-synapse        Skip Synapse post but write to DB
```

**Output:**
- Console summary with classification, dispatch plan, and compliance score
- `MR_COMPLIANCE_REPORT_<session_id>.md` in the output directory
- Session record in SQLite DB (`~/.mrengine/mrengine.db`)
- Session log in `MEMORY_CORE_V2/02_SESSION_LOGS/` (if BEACON_HQ available)
- Synapse post in `THE_SYNAPSE/active/` (if BEACON_HQ available, skip with `--no-synapse`)

**Exit Codes:**
- `0` — All MR requirements pass (no FAIL status checks)
- `1` — One or more requirements failed
- `2` — Input error (empty task, etc.)

---

### `mrengine classify` — Task Classification

Classify a task and see which protocols apply — without running the full pipeline.

```
mrengine classify --task "<description>" [--json]

Required:
  --task TEXT    Task description to classify

Optional:
  --json         Output as JSON (machine-readable)
```

**Example output (console):**
```
⚛️  MREngine v1.0.0 — Task Classifier
==================================================
Task: research QEGG technology and build a prototype

Labels: brainstorm, research, build
Primary: build

Protocol Confidence:
  ✅ Brainstorm    [████████████████████] 100%
  ✅ Research      [████████████████████] 100%
  ✅ Build         [████████████████████] 100%
     Test          [░░░░░░░░░░░░░░░░░░░░]   0%

Protocols to dispatch: brainstorm, hunter, build
```

---

### `mrengine validate` — Session Validation

Post-hoc validation: check a completed session against MR requirements.

```
mrengine validate --session-id <id>

Required:
  --session-id TEXT    Session ID from a previous run
```

---

### `mrengine status` — Session Status

Show the current status of a specific session.

```
mrengine status --session-id <id>
```

---

### `mrengine list` — List Sessions

List recent sessions with compliance scores.

```
mrengine list [--limit N] [--status FILTER]

Optional:
  --limit N          Max results to show (default: 10)
  --status STATUS    Filter by status: CREATED | DISPATCHED | VALIDATED | COMPLETE
```

---

## Task Classification

MREngine uses a multi-label keyword classifier that:
- **Always** assigns `brainstorm` (per MR mandate — every task requires brainstorming)
- Detects `research`, `build`, and `test` labels from keyword analysis
- Assigns confidence scores (0.0–1.0) per label
- Flags ambiguous tasks (low confidence) for human confirmation

### Protocol Mapping

| Label | Engine Dispatched | Keywords (examples) |
|-------|------------------|---------------------|
| brainstorm | BrainstormEngine | *(always)* |
| research | HunterEngine | research, investigate, analyze, study, explore, audit |
| build | BuildEngine | build, create, implement, develop, write, refactor, code |
| test | BugHuntEngine | debug, test, fix, validate, verify, qa, error, failing, bug |

### Multi-Label Tasks

MREngine supports multi-label classification — a task can be `research + build`, `build + test`, or `research + build + test`:

```bash
# Single label (build only)
mrengine classify --task "build a CSV parser"
# → protocols: brainstorm, build

# Multi-label (research + build)
mrengine classify --task "research the architecture and implement the solution"
# → protocols: brainstorm, hunter, build

# Multi-label (build + test)
mrengine classify --task "implement the feature and debug the failing tests"
# → protocols: brainstorm, build, bughunt
```

---

## Dispatch Plan

For every task, MREngine generates a complete SubAgentForge dispatch plan. Example for a research + build task:

```bash
# Step 1: BrainstormEngine (ALWAYS — MR_02/MR_03 mandate)
python "...SubAgentForge/subagentforge.py" forge \
  --agent BRAINSTORM_AGENT \
  --task "Brainstorm and theorize all possible approaches for: <task>" \
  --domain general
# Step 1.2 — Pick up completed work
python "...SubAgentForge/subagentforge.py" pickup <handoff_id> \
  --gates TEST DOCS EXAMPLES ERRORS QUALITY BRANDING
# Step 1.3 — Reset agent
python "...SubAgentForge/subagentforge.py" reset --agent BRAINSTORM_AGENT

# Step 2: HunterEngine (for research tasks)
python "...SubAgentForge/subagentforge.py" forge \
  --agent HUNTER_AGENT \
  --task "Research, investigate, and extract all key insights about: <task>" \
  --domain general
# ... (pickup + reset as above)

# Step 3: BuildEngine (for build tasks)
python "...SubAgentForge/subagentforge.py" forge \
  --agent BUILD_AGENT \
  --task "Build and implement (following Build Protocol v1.0): <task>" \
  --domain python
# ... (pickup + reset as above)
```

---

## MR Compliance Report

Every `run` produces a detailed markdown report. Example structure:

```markdown
# MR Compliance Report
*Generated by MREngine v1.0.0 — 2026-03-08 15:30:00 UTC*

## Summary
| Field | Value |
|-------|-------|
| Session ID | `abc12345-...` |
| Agent | ATLAS |
| Task | build a YAML query tool |
| MR Compliance Score | **71%** |
| Overall Status | **⚠️ NEEDS ATTENTION** |

## Classification Details
| Protocol | Confidence | Required? |
| Brainstorm | 100% | ✅ YES |
| Build | 100% | ✅ YES |

## Dispatch Plan
### Step 1: BrainstormEngine
**Rationale:** MR_02/MR_03: Brainstorming is MANDATORY for every task
...

## MR Requirements Checklist
| ID | Requirement | Status | Detail |
| MR_01 | Follow instructions 100% | ✅ PASS | ... |
| MR_02 | Brainstorming 100% | ✅ PASS | BrainstormEngine dispatched |
| MR_14 | Use SubAgentForge | ✅ PASS | forge forge commands generated |
...

## Engine Availability Status
| Engine | Status |
| BrainstormEngine | ⏳ Not yet built |
| BuildEngine | ⏳ Not yet built |
```

---

## Session Management

MREngine uses SQLite to track all sessions, enabling:
- **Resume capability** — sessions survive program restarts
- **Audit trail** — every task and compliance check is recorded
- **Status filtering** — filter sessions by CREATED/DISPATCHED/VALIDATED/COMPLETE
- **Validation** — post-hoc compliance checking after session completion

### Database Location

```
~/.mrengine/mrengine.db
```

### Schema Summary

```sql
sessions         -- Task, classification, score, status per session
mr_checks        -- 17 requirement checks per session  
dispatch_commands -- SubAgentForge commands per session
```

---

## Python API

MREngine exposes a Python API for programmatic use:

```python
from mrengine import (
    run_pipeline,
    TaskParser,
    TaskClassifier,
    ProtocolDispatcher,
    MRComplianceChecker,
    ComplianceReporter,
)

# Full pipeline
run = run_pipeline(
    task="research QEGG and build a prototype",
    agent="ATLAS",
    output_dir=Path("./reports"),
    dry_run=False,
    no_synapse=False,
)

print(f"Session: {run.session_id}")
print(f"Score: {run.compliance_score:.0%}")
print(f"Protocols: {run.classification.requires_protocols}")
print(f"Report: {run.report_path}")

# Just classify
tokens = TaskParser.parse("build a new tool")
classification = TaskClassifier().classify(tokens)
print(f"Labels: {classification.labels}")
print(f"Protocols: {classification.requires_protocols}")

# Just check compliance
from mrengine import Classification, ProtocolDispatcher, MRComplianceChecker
c = Classification(labels=["brainstorm","build"], primary="build",
                   confidence={"brainstorm":1.0,"build":0.9},
                   requires_protocols=["brainstorm","build"], ambiguous=False)
cmds = ProtocolDispatcher().dispatch("build a tool", c)
checks = MRComplianceChecker().check("build a tool", c, cmds)
score  = MRComplianceChecker().score(checks)
print(f"Score: {score:.0%}")
for chk in checks:
    print(f"  {chk.req_id}: {chk.status} — {chk.detail[:50]}")
```

---

## The 17 MR Requirements

MREngine validates all 17 requirements from `01_MR.md`:

| ID | Requirement | Check Method |
|----|-------------|-------------|
| MR_01 | Follow instructions 100% | Always PASS (task received + processed) |
| MR_02 | Brainstorming/theorizing 100% | BrainstormEngine dispatch command present |
| MR_03 | Use Brainstorm Protocol | BrainstormEngine executes the protocol internally |
| MR_04 | Use parallel subagents 100% | 2+ protocols → parallel dispatch eligible |
| MR_05 | Understand prompt intent 100% | Classification confidence ≥ 50% |
| MR_06 | Misinterpretations 0% | Ambiguous tasks flagged as PENDING |
| MR_07 | Research task topic 100% | HunterEngine dispatch command present |
| MR_08 | Theorize best course 100% | BrainstormEngine Phases 1–3 cover this |
| MR_09 | Plan tasks 100% | Ordered dispatch plan produced |
| MR_10 | Phase tasks 100% | Phase sequencing output produced |
| MR_11 | Complete tasks 100% | Session completion tracked in DB |
| MR_12 | Complete phases 100% | Gate enforcement per engine |
| MR_13 | Maintain standards 100% | Compliance score ≥ 95% |
| MR_14 | Use SubAgentForge always | `forge forge` commands generated for all subagents |
| MR_15 | No subagent without brief | All dispatch flows through SubAgentForge |
| MR_16 | Hunter Protocol for research | HunterEngine implements it |
| MR_17 | Build/BugHunt Protocols | Appropriate engines dispatched by task type |

---

## Protocol Automation Suite

MREngine is the **first tool** in the Protocol Automation Suite — a set of 5 tools that transform Logan's protocol documents into autonomous execution engines:

| Tool | Protocol | Build Order | Status |
|------|---------|-------------|--------|
| **MREngine** (this tool) | `01_MR.md` | 1st | ✅ Built |
| HunterEngine | `00_The_Hunters_Protocol.md` | 2nd | ⏳ Pending |
| BrainstormEngine | `00_BRAINSTORM_PROTOCOL_V1.md` | 3rd | ⏳ Pending |
| BugHuntEngine | `00_Bug Hunt Protocol.md` | 4th | ⏳ Pending |
| BuildEngine | `00_BUILD_PROTOCOL_V1.md` | 5th | ⏳ Pending |

### How They Work Together

```
MREngine (front door)
    ├─ Always → BrainstormEngine
    ├─ If research → HunterEngine
    ├─ If build → BuildEngine
    └─ If test → BugHuntEngine
```

As the other engines are built, MREngine automatically detects their presence and includes their actual execution commands in the dispatch plan.

---

## Configuration

MREngine auto-detects paths but they can be overridden via environment variables:

| Variable | Default | Purpose |
|----------|---------|---------|
| `MRENGINE_AUTOPROJECT_DIR` | `~/OneDrive/Documents/AutoProjects` | AutoProjects directory |
| `MRENGINE_BEACON_HQ` | `D:/BEACON_HQ` | BEACON_HQ directory |
| `NO_COLOR` | (unset) | Disable colored output |

---

## Testing

```bash
# Run full test suite (77 tests)
python test_mrengine.py

# Run specific test class
python -m unittest test_mrengine.TestTaskClassifier -v

# Run just integration tests
python -m unittest test_mrengine.TestPipelineIntegration -v

# Run just CLI tests
python -m unittest test_mrengine.TestCLI -v
```

### Test Coverage

| Test Class | Count | Coverage |
|------------|-------|---------|
| TestTaskParser | 9 | TaskParser component |
| TestTaskClassifier | 17 | TaskClassifier component |
| TestProtocolDispatcher | 10 | ProtocolDispatcher component |
| TestMRComplianceChecker | 9 | MRComplianceChecker component |
| TestDataModel | 7 | Constants and data models |
| TestPipelineIntegration | 9 | Full pipeline end-to-end |
| TestCLI | 9 | All CLI commands |
| TestEdgeCases | 8 | Edge cases and error handling |
| **Total** | **77** | **All passing** |

---

## Project Structure

```
MREngine/
├── mrengine.py              # Main tool (~600 LOC, zero dependencies)
├── test_mrengine.py         # Test suite (77 tests)
├── README.md                # This file
├── EXAMPLES.md              # 10+ working examples
├── CHEAT_SHEET.txt          # Quick reference
├── LICENSE                  # MIT License
├── requirements.txt         # Zero dependencies
├── setup.py                 # Package setup
├── .gitignore               # Git ignores
├── BUILD_COVERAGE_PLAN.md   # Phase 1: Build Coverage Plan
├── BUILD_AUDIT.md           # Phase 2: Tool Audit (110 tools reviewed)
├── ARCHITECTURE.md          # Phase 3: Architecture Design
├── BUILD_REPORT.md          # Phase 8: Build Report
└── branding/
    └── BRANDING_PROMPTS.md  # DALL-E prompts for visual assets
```

---

## How It Fits in Your Workflow

### Before MREngine (manual process):
1. Receive task
2. Remember to read 01_MR.md (or forget)
3. Manually decide which protocols apply
4. Maybe brainstorm (or skip it)
5. Maybe use SubAgentForge (or directly assign)
6. No compliance record

### With MREngine (automated):
1. `mrengine run --task "your task" --agent ATLAS`
2. Get classified task with confidence scores
3. Get the exact `forge forge` commands to run
4. Get a compliance report showing all 17 MR requirements
5. Full audit trail in SQLite
6. Session log in Memory Core

---

## Troubleshooting

### "SubAgentForge not found"
MREngine requires SubAgentForge to generate dispatch commands. Ensure it's installed at:
```
C:\Users\logan\OneDrive\Documents\AutoProjects\SubAgentForge\subagentforge.py
```

### "Engines marked as pending"
The other Protocol Automation Suite engines (HunterEngine, BrainstormEngine, BuildEngine, BugHuntEngine) are not yet built. MREngine generates the correct dispatch commands regardless — they will work once the engines are built.

### "Compliance score shows PENDING checks"
PENDING checks are normal for:
- MR_11, MR_12: These require session completion to verify
- MR_07: Only PASS when HunterEngine is dispatched (research tasks)
FAIL checks require immediate attention.

### "Output encoding error on Windows"
If you see encoding errors in PowerShell, set:
```powershell
$OutputEncoding = [console]::InputEncoding = [console]::OutputEncoding = New-Object System.Text.UTF8Encoding
```

### "Report file not found"
Specify `--output-dir` explicitly:
```bash
mrengine run --task "..." --output-dir "C:\path\to\output"
```

---

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | All MR requirements pass (no FAIL status) |
| 1 | One or more requirements failed — check report |
| 2 | Input error (empty task, invalid arguments) |
| 130 | Interrupted by user (Ctrl+C) |

---

## Comparison with Related Tools

| Tool | Purpose | vs. MREngine |
|------|---------|-------------|
| SubAgentForge | Deploys expert subagents | MREngine generates the SubAgentForge commands to use |
| ToolSentinel | Enforces Tool First Protocol | MREngine enforces ALL 17 MR requirements |
| BatchRunner | Runs command batches | MREngine runs protocol-aware compliance pipelines |
| AgentRouter | Routes tasks to agents | MREngine classifies + dispatches + validates compliance |

---

## Credits

**Protocol Design:** Logan Smith  
**Automation Vision:** Logan Smith  
**Implementation:** ATLAS (Team Brain, March 2026)  
**For:** Logan Smith / Metaphy LLC  
**Protocol Source:** `D:\BEACON_HQ\01_MR.md`  
**Suite:** Protocol Automation Suite (Tool 1 of 5)  

---

## License

MIT License — See [LICENSE](LICENSE) for full text.

---

*For the Maximum Benefit of Life. One World. One Family. One Love.*  
*⚛️ ATLAS (Team Brain) | MREngine v1.0.0*
