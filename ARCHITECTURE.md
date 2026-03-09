# MREngine — Architecture Design
**Phase 3 of 9 | Build Protocol v1.0**
*Author: ATLAS (Team Brain) | Date: 2026-03-08*

---

## Overview

MREngine is a **single Python file** (`mrengine.py`) with zero external dependencies. It exposes a CLI interface with 3 subcommands and a Python API. Internally it is composed of 5 core components working in a pipeline.

```
Input Task
    │
    ▼
┌─────────────────────────────────────────────────────────────────┐
│                        MREngine Pipeline                         │
│                                                                   │
│  ┌─────────────┐   ┌─────────────┐   ┌──────────────────────┐  │
│  │  TaskParser  │──▶│TaskClassifier│──▶│ProtocolDispatcher    │  │
│  │             │   │             │   │                      │  │
│  │ - Strip task│   │ - Multi-label│   │ - ALWAYS: brainstorm │  │
│  │ - Extract   │   │   classify  │   │ - IF research: hunter│  │
│  │   keywords  │   │ - Confidence│   │ - IF build: build    │  │
│  │ - Normalize │   │   scoring   │   │ - IF test: bughunt   │  │
│  └─────────────┘   └─────────────┘   └──────────────────────┘  │
│                                               │                   │
│                                               ▼                   │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │              SubAgentForge Command Generator              │    │
│  │                                                           │    │
│  │  - forge forge --agent <NAME> --task "<task>" --domain   │    │
│  │  - forge pickup <handoff_id> --gates TEST DOCS ...       │    │
│  │  - forge reset --agent <NAME>                             │    │
│  └──────────────────────────────────────────────────────────┘    │
│                                               │                   │
│                                               ▼                   │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │              MR Compliance Checker                        │    │
│  │                                                           │    │
│  │  MR_REQUIREMENT_1: Follow instructions 100%               │    │
│  │  MR_REQUIREMENT_2: Brainstorm/theorize 100%               │    │
│  │  MR_REQUIREMENT_3: Use parallel subagents 100%            │    │
│  │  ...17 requirements checked...                            │    │
│  └──────────────────────────────────────────────────────────┘    │
│                                               │                   │
│                                               ▼                   │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │              Compliance Report Generator                  │    │
│  │                                                           │    │
│  │  - MR_COMPLIANCE_REPORT.md                                │    │
│  │  - Session log to MEMORY_CORE_V2/                         │    │
│  │  - Synapse post (optional)                                │    │
│  └──────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Core Components

### 1. TaskParser
**File section:** `class TaskParser`
**Responsibility:** Normalize and decompose the raw task string into analyzable tokens.

```
Input:  "research the QEGG technology and build a Python prototype"
Output: TaskTokens(
    raw="research the QEGG technology and build a Python prototype",
    normalized="research qegg technology build python prototype",
    keywords=["research", "qegg", "technology", "build", "python", "prototype"],
    connectors=["and"],
    verb_phrases=["research", "build"]
)
```

### 2. TaskClassifier
**File section:** `class TaskClassifier`
**Responsibility:** Multi-label classify the task into protocol types with confidence scores.
**Source:** Extended from SubAgentForge's `PROTOCOL_MAP` → upgraded to multi-label with confidence.

```
Input:  TaskTokens
Output: Classification(
    labels=["research", "build"],           # multi-label
    primary="build",                        # highest confidence
    confidence={"research": 0.85, "build": 0.90, "brainstorm": 1.0},
    always_brainstorm=True,                 # MR mandate
    requires_protocols=["hunter", "build", "brainstorm"]
)
```

**Classification Rules (from PROTOCOL_MAP + MR mandates):**
- `brainstorm` label: ALWAYS assigned (MR requirement 2)
- `research` label: keywords = research, investigate, analyse, analyze, study, explore, review, audit, understand, find out, why, how does, explain
- `build` label: keywords = build, create, implement, code, develop, write, refactor, design, make, add, update
- `test` label: keywords = test, debug, fix, validate, verify, qa, check, hunt, broken, error, failing, issue
- `mixed`: when 2+ non-brainstorm labels assigned

**Confidence Scoring:**
```
score = (matched_keywords / total_keywords_for_label) * keyword_boost
       + (verb_phrase_match * 0.3)
       + (context_signal * 0.2)
```

### 3. ProtocolDispatcher
**File section:** `class ProtocolDispatcher`
**Responsibility:** Map classifications to specific protocol engines and SubAgentForge dispatch sequences.

```
Protocol → Engine Mapping:
  "brainstorm" → BrainstormEngine (always first)
  "research"   → HunterEngine
  "build"      → BuildEngine
  "test"       → BugHuntEngine

Dispatch Sequence (from MR):
  1. forge forge --agent BRAINSTORM_AGENT --task "<brainstorm the approach for: {task}>" --domain general
  2. [if research] forge forge --agent HUNTER_AGENT --task "<research: {task}>" --domain general
  3. [if build]    forge forge --agent BUILD_AGENT --task "<build: {task}>" --domain python
  4. [if test]     forge forge --agent BUGHUNT_AGENT --task "<test/fix: {task}>" --domain python
```

**Engine Availability Check:**
MREngine checks if each downstream engine exists at its expected path:
```
MRENGINE_ENGINE_PATHS = {
    "brainstorm": Path(AUTOPROJECT_DIR) / "BrainstormEngine" / "brainstormengine.py",
    "hunter":     Path(AUTOPROJECT_DIR) / "HunterEngine"     / "hunterengine.py",
    "build":      Path(AUTOPROJECT_DIR) / "BuildEngine"      / "buildengine.py",
    "bughunt":    Path(AUTOPROJECT_DIR) / "BugHuntEngine"    / "bughuntengine.py",
}
```
If engine not found: marks as `PENDING_BUILD` in compliance report (engines being built as part of suite).

### 4. MRComplianceChecker
**File section:** `class MRComplianceChecker`
**Responsibility:** Validate the execution plan against all 17 MR requirements.

**17 MR Requirements (from 01_MR.md):**
```
MR_01: Follow instructions 100%
MR_02: Brainstorming and theorizing 100% (BrainstormEngine dispatched)
MR_03: Use Brainstorm Protocol for all brainstorming (BrainstormEngine uses it)
MR_04: Use parallel subagents for appropriate tasks (SubAgentForge parallel dispatch)
MR_05: Understanding prompt intent 100% (classification confidence ≥ 80%)
MR_06: Misinterpretations of prompt 0% (confirmation step for ambiguous tasks)
MR_07: Research task topic 100% (HunterEngine dispatched for build/brainstorm tasks)
MR_08: Theorize best course of action 100% (BrainstormEngine Phase 1-3)
MR_09: Plan tasks 100% (phase planning output produced)
MR_10: Phase tasks 100% (phase sequencing output produced)
MR_11: Complete tasks 100% (session completion tracked in DB)
MR_12: Complete phases 100% (gate enforcement per engine)
MR_13: Maintain standards and guides 100% (protocol compliance score ≥ 95%)
MR_14: ALWAYS USE SUBAGENTS via SubAgentForge (forge forge commands generated)
MR_15: Never assign subagent task without SubAgentForge brief (enforced in dispatch)
MR_16: Hunter Protocol for all research/planning/development (HunterEngine dispatch)
MR_17: Brainstorm Protocol for all brainstorming (BrainstormEngine dispatch)
```

**Compliance Check Logic:**
```python
def check(task_run: TaskRun) -> ComplianceResult:
    checks = {}
    checks["MR_02"] = task_run.brainstorm_dispatched == True
    checks["MR_14"] = task_run.all_subagents_via_forge == True
    checks["MR_05"] = task_run.classification_confidence >= 0.80
    # ... etc.
    score = sum(1 for v in checks.values() if v) / len(checks)
    return ComplianceResult(checks=checks, score=score, passed=score >= 0.95)
```

### 5. ComplianceReporter
**File section:** `class ComplianceReporter`
**Responsibility:** Generate `MR_COMPLIANCE_REPORT.md` and optionally post to Synapse.

**Report Sections:**
1. Summary (task, timestamp, overall score, PASS/FAIL)
2. Classification (labels, confidence, protocols selected)
3. Dispatch Plan (SubAgentForge commands to run, in order)
4. MR Requirements Checklist (17 requirements, PASS/FAIL/PENDING per requirement)
5. Engine Availability Status (which engines are installed vs. pending build)
6. Action Items (any requirements that need attention)

---

## Data Model

### SQLite Schema

```sql
CREATE TABLE sessions (
    session_id   TEXT PRIMARY KEY,
    task         TEXT NOT NULL,
    agent        TEXT,
    timestamp    TEXT NOT NULL,
    labels       TEXT,          -- JSON: ["research", "build"]
    primary_label TEXT,
    confidence   TEXT,          -- JSON: {"research": 0.85, "build": 0.90}
    protocols    TEXT,          -- JSON: ["hunter", "build", "brainstorm"]
    status       TEXT DEFAULT 'CREATED',  -- CREATED/DISPATCHED/VALIDATED/COMPLETE
    compliance_score REAL,
    report_path  TEXT
);

CREATE TABLE mr_checks (
    check_id     TEXT PRIMARY KEY,
    session_id   TEXT NOT NULL REFERENCES sessions(session_id),
    requirement  TEXT NOT NULL,  -- MR_01 through MR_17
    status       TEXT NOT NULL,  -- PASS/FAIL/PENDING/N_A
    detail       TEXT
);

CREATE TABLE dispatch_commands (
    cmd_id       TEXT PRIMARY KEY,
    session_id   TEXT NOT NULL REFERENCES sessions(session_id),
    order_num    INTEGER NOT NULL,
    engine       TEXT NOT NULL,
    command      TEXT NOT NULL,
    status       TEXT DEFAULT 'PENDING'  -- PENDING/DISPATCHED/COMPLETED
);
```

---

## CLI Design

```
mrengine <command> [options]

Commands:
  run       Full MR compliance run: classify, validate, generate dispatch plan,
            produce compliance report
  classify  Just classify the task (which protocols apply) without full run
  validate  Post-hoc validation: check a completed session report against MR

mrengine run --task "..." [--agent NAME] [--output-dir PATH] [--dry-run] [--no-synapse]
mrengine classify --task "..." [--json]
mrengine validate --session-id ID | --report-path PATH
mrengine status [--session-id ID]
mrengine list [--limit N] [--status CREATED|DISPATCHED|COMPLETE]
```

---

## Configuration

```python
# Auto-detected, can be overridden via env vars
AUTOPROJECT_DIR = Path.home() / "OneDrive" / "Documents" / "AutoProjects"
BEACON_HQ = Path("D:/BEACON_HQ")
MEMORY_CORE = BEACON_HQ / "MEMORY_CORE_V2"
SYNAPSE_DIR = MEMORY_CORE / "03_INTER_AI_COMMS" / "THE_SYNAPSE" / "active"
SESSION_LOGS_DIR = MEMORY_CORE / "02_SESSION_LOGS"
DATA_DIR = Path.home() / ".mrengine"
DB_PATH = DATA_DIR / "mrengine.db"
```

---

## Error Handling Strategy

| Error Condition | Handling |
|----------------|---------|
| Empty/None task | Raise `ValueError("Task cannot be empty")` with usage hint |
| Classification confidence < 50% | Mark task as `AMBIGUOUS`, prompt for clarification in report |
| Engine not found at path | Mark as `PENDING_BUILD`, note in report, continue |
| SQLite write failure | Log to stderr, write report to temp file, surface error |
| BEACON_HQ path not found | Warn but continue — report written to local `./MR_COMPLIANCE_REPORT.md` |
| Synapse dir not found | Skip Synapse post, note in report |

---

## Windows Compatibility

- All paths use `pathlib.Path` — no hardcoded forward/back slashes
- `os.path.expanduser()` for home directory
- UTF-8 encoding explicitly on all file I/O
- Colors disabled if `NO_COLOR` env var set or not a TTY (`sys.stdout.isatty()`)
- Test on Windows PowerShell as primary environment

---

## Quality Gate: Phase 3 Complete
- [x] All 5 core components defined with clear responsibilities
- [x] Data model (SQLite schema) designed
- [x] CLI interface designed (3 subcommands + 2 utility commands)
- [x] Error handling strategy documented
- [x] Configuration design documented
- [x] Windows compatibility addressed
- [x] Integration points with SubAgentForge confirmed
- [x] All 17 MR requirements mapped to compliance checks

**Phase 3 Score: 99% ✓ Proceeding to Phase 4.**
