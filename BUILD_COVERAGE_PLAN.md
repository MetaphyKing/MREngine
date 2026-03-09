# MREngine — Build Coverage Plan
**Phase 1 of 9 | Build Protocol v1.0**
*Author: ATLAS (Team Brain) | Date: 2026-03-08*

---

## Project Definition

**Tool Name:** MREngine (Mandatory Requirements Engine)
**Version:** 1.0.0
**Classification:** Tier 2 — Complex (meta-orchestrator, multi-protocol integration)
**Protocol Source:** `D:\BEACON_HQ\01_MR.md`
**Requested By:** Logan Smith
**Part of Suite:** Protocol Automation Suite (5 tools)

---

## Problem Statement

Logan's Mandatory Requirements (`01_MR.md`) define a critical set of non-negotiable standards that every AI agent session MUST follow. These include: mandatory brainstorming and theorizing for every task, mandatory SubAgentForge usage for ALL subagent assignments, mandatory Hunter Protocol for research/planning, mandatory Build Protocol for builds, mandatory Bug Hunt Protocol for testing, and 100% completion of all phases and tasks.

Currently, these requirements are **documents that agents read and self-enforce** — there is no automated system to:
- Validate that the correct protocols are being invoked
- Ensure brainstorming occurs for every task
- Verify SubAgentForge is used for all subagent dispatch
- Track compliance against each MR requirement
- Generate a compliance report mapping requirements to satisfaction status
- Dispatch the correct downstream engine(s) based on task type

**MREngine is the "front door" — every task enters through it, gets classified, validated for MR compliance, and dispatched to the correct protocol engine(s).**

---

## Scope Definition

### In Scope (v1.0)
- **Task Classification:** Analyze incoming task descriptions, classify type (brainstorm/build/test/research/mixed)
- **MR Compliance Validation:** Check all 17 MR requirements against the task execution plan
- **SubAgentForge Enforcement:** Generate correct `forge forge` commands and validate they are used
- **Protocol Dispatch Guidance:** Output the exact protocol engines to invoke and in what order
- **Compliance Report Generation:** Produce `MR_COMPLIANCE_REPORT.md` with pass/fail per requirement
- **Session State Tracking:** SQLite DB tracking task ID, classification, engines dispatched, phase completion
- **Three CLI commands:** `run`, `classify`, `validate`
- **Zero external dependencies:** Pure Python stdlib only

### Out of Scope (v1.0 — deferred to v2.0)
- Actually executing other engines (MREngine orchestrates guidance; actual execution is the agent's job)
- Real-time monitoring of running sessions
- Integration with BCH (BEACON Command Hub)
- Web-based dashboard for compliance metrics

---

## Integration Points

| System | Integration Type | Purpose |
|--------|-----------------|---------|
| `SubAgentForge` | Command generation | Generate `forge forge` commands for subagent dispatch |
| `AgentHandoff` | Reference | Track handoff IDs in compliance report |
| `ToolRegistry` | Read | Identify available tools for protocol execution |
| `BrainstormEngine` | Dispatch guidance | Always dispatched per MR mandate |
| `HunterEngine` | Dispatch guidance | Dispatched for research/planning tasks |
| `BuildEngine` | Dispatch guidance | Dispatched for build/create tasks |
| `BugHuntEngine` | Dispatch guidance | Dispatched for test/fix tasks |
| `THE_SYNAPSE/active/` | Write | Post compliance reports if team-relevant |
| `MEMORY_CORE_V2/02_SESSION_LOGS/` | Write | Session logs and bookmarks |

---

## Success Criteria

| Criterion | Measurement | Target |
|-----------|------------|--------|
| Task classification accuracy | Test suite with labeled tasks | ≥95% correct |
| MR requirement coverage | Requirements tracked / total requirements | 17/17 (100%) |
| Compliance report completeness | Fields present in report / required fields | 100% |
| CLI commands operational | All 3 commands execute without error | 3/3 (100%) |
| Session state persistence | Resume after session end | SQLite round-trip test |
| Zero dependencies | `pip show` on clean env | 0 external packages |
| Test suite | Unit + integration tests passing | ≥10 unit, ≥5 integration |
| SubAgentForge commands valid | Generated commands parse correctly | 100% |

---

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Other engines not yet built (HunterEngine, BrainstormEngine, BuildEngine, BugHuntEngine) | HIGH | MEDIUM | MREngine v1.0 generates dispatch GUIDANCE (shell commands) — does not require other engines to be built yet. Gracefully notes if engine not found at path. |
| Task classification false positives/negatives | MEDIUM | MEDIUM | Use multi-keyword analysis with confidence scoring. Flag ambiguous tasks for human review. |
| SQLite concurrency (multiple sessions) | LOW | LOW | Single-writer pattern; append-only session log. |
| MR document changes invalidating requirements list | LOW | HIGH | MR requirements are compiled into MREngine constants + documented. Any MR change requires MREngine update (tracked in CHANGELOG). |
| Windows path handling | MEDIUM | MEDIUM | Use `pathlib.Path` throughout; test on Windows explicitly. |

---

## Delta Change Detection Analysis

Per Logan's philosophy: **Start simple, add complexity only when proven necessary.**

MREngine v1.0 design decisions:
1. **Classification:** Simple keyword matching + weighting (not ML/NLP) — delta from SubAgentForge's `PROTOCOL_MAP` is adding multi-label classification and confidence scoring
2. **Compliance tracking:** SQLite (not full DB system) — adequate for session-level tracking
3. **Dispatch:** Print `forge forge` commands with explanations (not auto-execute) — agent executes them, MREngine tracks results
4. **Report:** Markdown output (not web dashboard) — readable by humans and AI agents alike

---

## Files to Create

```
MREngine/
├── mrengine.py              # Main tool — TaskClassifier, ComplianceChecker, Dispatcher, Reporter
├── test_mrengine.py         # Test suite (15+ unit, 8+ integration)
├── README.md                # 400+ lines, professional documentation
├── EXAMPLES.md              # 10+ working examples with expected output
├── CHEAT_SHEET.txt          # Quick reference
├── LICENSE                  # MIT License
├── requirements.txt         # Zero dependencies
├── setup.py                 # Package setup
├── .gitignore               # Git ignores
├── BUILD_COVERAGE_PLAN.md   # This file (Phase 1)
├── BUILD_AUDIT.md           # Phase 2 output
├── ARCHITECTURE.md          # Phase 3 output
├── BUILD_REPORT.md          # Phase 8 output
└── branding/
    └── BRANDING_PROMPTS.md  # DALL-E prompts
```

---

## Timeline Estimate

| Phase | Estimated Time |
|-------|---------------|
| Phase 1: Coverage Plan | 15 min |
| Phase 2: Tool Audit | 20 min |
| Phase 3: Architecture | 20 min |
| Phase 4: Implementation | 60 min |
| Phase 5: Testing | 45 min |
| Phase 6: Documentation | 40 min |
| Phase 7: Quality Gates | 15 min |
| Phase 8: Build Report | 15 min |
| Phase 9: Deployment | 15 min |
| **Total** | **~4 hours** |

---

## Quality Gate: Phase 1 Complete
- [x] Project scope clearly defined
- [x] Integration points documented
- [x] Success criteria measurable and specific
- [x] Risks identified with mitigations
- [x] Delta Change Detection applied
- [x] File structure defined
- [x] Timeline estimated

**Phase 1 Score: 99% ✓ Proceeding to Phase 2.**
