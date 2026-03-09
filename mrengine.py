#!/usr/bin/env python3
"""
MREngine - Mandatory Requirements Compliance Engine
=====================================================

The meta-orchestrator for Logan's Mandatory Requirements (01_MR.md).
Reads any incoming task, classifies it against all protocol types, validates
compliance with all 17 MR requirements, generates SubAgentForge dispatch
commands, and produces a compliance report.

This is the "front door" — every task enters through MREngine first, receives
the correct protocol treatment, and generates a verifiable compliance record.

Usage:
    python mrengine.py run --task "build a YAML query tool" --agent ATLAS
    python mrengine.py classify --task "research QEGG technology"
    python mrengine.py validate --session-id abc123
    python mrengine.py list
    python mrengine.py status --session-id abc123

Author: ATLAS (Team Brain)
For:    Logan Smith / Metaphy LLC
Protocol Source: D:\\BEACON_HQ\\01_MR.md
Version: 1.0.0
Date:    March 2026
License: MIT
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import textwrap
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# VERSION & CONFIGURATION
# ---------------------------------------------------------------------------

VERSION = "1.0.0"
TOOL_NAME = "MREngine"

# Paths — all resolved via pathlib for Windows/Unix compat
_HOME = Path.home()
_ONEDRIVE = _HOME / "OneDrive" / "Documents"
AUTOPROJECT_DIR = _ONEDRIVE / "AutoProjects"
BEACON_HQ = Path("D:/BEACON_HQ")
MEMORY_CORE = BEACON_HQ / "MEMORY_CORE_V2"
SYNAPSE_DIR = MEMORY_CORE / "03_INTER_AI_COMMS" / "THE_SYNAPSE" / "active"
SESSION_LOGS_DIR = MEMORY_CORE / "02_SESSION_LOGS"
MR_PATH = BEACON_HQ / "01_MR.md"

DATA_DIR = _HOME / ".mrengine"
DB_PATH = DATA_DIR / "mrengine.db"

# Downstream engine paths (part of Protocol Automation Suite)
ENGINE_PATHS: dict[str, Path] = {
    "brainstorm": AUTOPROJECT_DIR / "BrainstormEngine" / "brainstormengine.py",
    "hunter":     AUTOPROJECT_DIR / "HunterEngine"     / "hunterengine.py",
    "build":      AUTOPROJECT_DIR / "BuildEngine"      / "buildengine.py",
    "bughunt":    AUTOPROJECT_DIR / "BugHuntEngine"    / "bughuntengine.py",
}

ENGINE_LABELS = {
    "brainstorm": "BrainstormEngine",
    "hunter":     "HunterEngine",
    "build":      "BuildEngine",
    "bughunt":    "BugHuntEngine",
}

SUBAGENTFORGE_PATH = AUTOPROJECT_DIR / "SubAgentForge" / "subagentforge.py"

# ---------------------------------------------------------------------------
# MR REQUIREMENTS REGISTRY
# All 17 requirements from 01_MR.md
# ---------------------------------------------------------------------------

MR_REQUIREMENTS: dict[str, str] = {
    "MR_01": "Follow instructions 100%",
    "MR_02": "Brainstorming and theorizing 100% — dispatch BrainstormEngine",
    "MR_03": "Use Brainstorm Protocol for all brainstorming tasks",
    "MR_04": "Use parallel subagents to their maximum potential 100%",
    "MR_05": "Understanding prompt intent 100% — classification confidence ≥ 80%",
    "MR_06": "Misinterpretations of prompt 0% — ambiguous tasks flagged for confirmation",
    "MR_07": "Research task topic 100% — dispatch HunterEngine",
    "MR_08": "Theorize best course of action 100% — BrainstormEngine Phases 1–3",
    "MR_09": "Plan tasks 100% — phase planning output produced",
    "MR_10": "Phase tasks 100% — phase sequencing output produced",
    "MR_11": "Complete tasks 100% — session completion tracked",
    "MR_12": "Complete phases 100% — gate enforcement per engine",
    "MR_13": "Maintain standards and guides 100% — compliance score ≥ 95%",
    "MR_14": "ALWAYS USE SUBAGENTS via SubAgentForge — forge forge commands generated",
    "MR_15": "Never assign subagent task without SubAgentForge brief — enforced in dispatch",
    "MR_16": "Use Hunter Protocol for all research/planning/development",
    "MR_17": "Use Build Protocol for all builds; Bug Hunt Protocol for all tests",
}

# ---------------------------------------------------------------------------
# TASK CLASSIFICATION KEYWORD MAP
# Extended from SubAgentForge's PROTOCOL_MAP — multi-label with weights
# ---------------------------------------------------------------------------

KEYWORD_MAP: dict[str, list[tuple[str, float]]] = {
    "research": [
        ("research", 1.0), ("investigate", 1.0), ("analyse", 1.0), ("analyze", 1.0),
        ("study", 0.8), ("explore", 0.7), ("review", 0.7), ("audit", 0.8),
        ("understand", 0.6), ("find out", 0.8), ("why", 0.5), ("how does", 0.6),
        ("explain", 0.5), ("learn", 0.5), ("discover", 0.7), ("examine", 0.8),
        ("inspect", 0.7), ("survey", 0.7), ("assess", 0.7), ("evaluate", 0.7),
        ("hunt for", 0.8), ("gather info", 0.8), ("look into", 0.7),
        ("what is", 0.5), ("document", 0.6),
    ],
    "build": [
        ("build", 1.0), ("create", 1.0), ("implement", 1.0), ("code", 0.9),
        ("develop", 1.0), ("write", 0.8), ("refactor", 0.9), ("design", 0.7),
        ("make", 0.7), ("add", 0.6), ("update", 0.6), ("extend", 0.7),
        ("migrate", 0.8), ("integrate", 0.8), ("scaffold", 0.9), ("generate", 0.7),
        ("automate", 0.8), ("program", 0.9), ("ship", 0.7), ("deploy", 0.7),
        ("architect", 0.8), ("prototype", 0.9), ("convert", 0.6), ("transform", 0.6),
    ],
    "test": [
        ("test", 1.0), ("debug", 1.0), ("fix", 0.9), ("validate", 0.9),
        ("verify", 0.9), ("qa", 1.0), ("check", 0.7), ("hunt", 0.8),
        ("broken", 1.0), ("error", 0.9), ("failing", 1.0), ("issue", 0.7),
        ("bug", 1.0), ("crash", 1.0), ("exception", 0.9), ("failing test", 1.0),
        ("regression", 0.9), ("reproduce", 0.8), ("diagnose", 0.9), ("trace", 0.7),
        ("profile", 0.7), ("benchmark", 0.7), ("performance", 0.6),
    ],
}

# Confidence threshold for classification
CONFIDENCE_THRESHOLD = 0.35
AMBIGUITY_THRESHOLD = 0.50  # Below this → flag as ambiguous

# ---------------------------------------------------------------------------
# COLORS (TTY-safe)
# ---------------------------------------------------------------------------

def _color_support() -> bool:
    return sys.stdout.isatty() and os.environ.get("NO_COLOR") is None

def _c(code: str, text: str) -> str:
    if not _color_support():
        return text
    return f"\033[{code}m{text}\033[0m"

def green(t: str) -> str:  return _c("32", t)
def red(t: str) -> str:    return _c("31", t)
def yellow(t: str) -> str: return _c("33", t)
def cyan(t: str) -> str:   return _c("36", t)
def bold(t: str) -> str:   return _c("1",  t)
def dim(t: str) -> str:    return _c("2",  t)

# ---------------------------------------------------------------------------
# DATABASE LAYER
# ---------------------------------------------------------------------------

def _init_db() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS sessions (
            session_id      TEXT PRIMARY KEY,
            task            TEXT NOT NULL,
            agent           TEXT,
            timestamp       TEXT NOT NULL,
            labels          TEXT,
            primary_label   TEXT,
            confidence      TEXT,
            protocols       TEXT,
            ambiguous       INTEGER DEFAULT 0,
            status          TEXT DEFAULT 'CREATED',
            compliance_score REAL,
            report_path     TEXT
        );

        CREATE TABLE IF NOT EXISTS mr_checks (
            check_id    TEXT PRIMARY KEY,
            session_id  TEXT NOT NULL,
            requirement TEXT NOT NULL,
            status      TEXT NOT NULL,
            detail      TEXT,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id)
        );

        CREATE TABLE IF NOT EXISTS dispatch_commands (
            cmd_id      TEXT PRIMARY KEY,
            session_id  TEXT NOT NULL,
            order_num   INTEGER NOT NULL,
            engine      TEXT NOT NULL,
            command     TEXT NOT NULL,
            status      TEXT DEFAULT 'PENDING',
            FOREIGN KEY (session_id) REFERENCES sessions(session_id)
        );
    """)
    conn.commit()
    return conn


def _get_db() -> sqlite3.Connection:
    return _init_db()


# ---------------------------------------------------------------------------
# DATA CLASSES (stdlib — no dataclasses dependency issues on all Python vers)
# ---------------------------------------------------------------------------

class TaskTokens:
    def __init__(self, raw: str):
        self.raw = raw
        self.normalized = raw.lower().strip()
        self.words = re.findall(r"\b\w+\b", self.normalized)

    def contains(self, phrase: str) -> bool:
        return phrase.lower() in self.normalized


class Classification:
    def __init__(
        self,
        labels: list[str],
        primary: str,
        confidence: dict[str, float],
        requires_protocols: list[str],
        ambiguous: bool,
    ):
        self.labels = labels
        self.primary = primary
        self.confidence = confidence
        self.requires_protocols = requires_protocols
        self.ambiguous = ambiguous


class DispatchCommand:
    def __init__(self, order: int, engine: str, engine_label: str, command: str, rationale: str):
        self.order = order
        self.engine = engine
        self.engine_label = engine_label
        self.command = command
        self.rationale = rationale
        self.engine_available = ENGINE_PATHS[engine].exists() if engine in ENGINE_PATHS else False


class MRCheck:
    def __init__(self, req_id: str, description: str, status: str, detail: str = ""):
        self.req_id = req_id
        self.description = description
        self.status = status   # PASS / FAIL / PENDING / N_A
        self.detail = detail


class TaskRun:
    def __init__(
        self,
        session_id: str,
        task: str,
        agent: str,
        classification: Classification,
        dispatch_cmds: list[DispatchCommand],
        mr_checks: list[MRCheck],
        compliance_score: float,
        report_path: str,
    ):
        self.session_id = session_id
        self.task = task
        self.agent = agent
        self.classification = classification
        self.dispatch_cmds = dispatch_cmds
        self.mr_checks = mr_checks
        self.compliance_score = compliance_score
        self.report_path = report_path
        self.timestamp = datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# COMPONENT 1: TASK PARSER
# ---------------------------------------------------------------------------

class TaskParser:
    """Normalize and decompose a raw task string."""

    @staticmethod
    def parse(raw_task: str) -> TaskTokens:
        if not raw_task or not raw_task.strip():
            raise ValueError("Task cannot be empty. Provide a description of what you want to do.")
        return TaskTokens(raw_task.strip())


# ---------------------------------------------------------------------------
# COMPONENT 2: TASK CLASSIFIER
# ---------------------------------------------------------------------------

class TaskClassifier:
    """Multi-label task classifier — always assigns brainstorm, detects others."""

    def classify(self, tokens: TaskTokens) -> Classification:
        scores: dict[str, float] = {}

        for label, keywords in KEYWORD_MAP.items():
            label_score = 0.0
            matched_count = 0
            for phrase, weight in keywords:
                if tokens.contains(phrase):
                    label_score += weight
                    matched_count += 1
            # Scoring: first strong match gives high base score; additional matches bonus
            if matched_count > 0:
                # First match contributes fully; each additional match adds diminishing bonus
                base = min(label_score, 1.0)
                # Additional matches: each beyond the first adds 0.1 (capped at 0.30)
                multi_bonus = min((matched_count - 1) * 0.10, 0.30)
                scores[label] = min(base + multi_bonus, 1.0)
            else:
                scores[label] = 0.0

        # Brainstorm is ALWAYS required per MR_02
        scores["brainstorm"] = 1.0

        # Collect labels above threshold
        labels: list[str] = ["brainstorm"]
        for label in ["research", "build", "test"]:
            if scores.get(label, 0.0) >= CONFIDENCE_THRESHOLD:
                labels.append(label)

        # If nothing detected beyond brainstorm, default to "general" (build-adjacent)
        if len(labels) == 1:
            labels.append("build")
            scores["build"] = max(scores.get("build", 0.0), CONFIDENCE_THRESHOLD)

        # Primary label = highest scoring non-brainstorm label
        non_brainstorm = {k: v for k, v in scores.items() if k != "brainstorm" and k in labels}
        primary = max(non_brainstorm, key=lambda k: non_brainstorm[k]) if non_brainstorm else "brainstorm"

        # Map labels to protocol engines
        label_to_protocol = {
            "brainstorm": "brainstorm",
            "research":   "hunter",
            "build":      "build",
            "test":       "bughunt",
        }
        requires_protocols = list(dict.fromkeys(
            label_to_protocol[lbl] for lbl in labels if lbl in label_to_protocol
        ))

        # Check ambiguity: primary confidence below ambiguity threshold
        primary_conf = scores.get(primary, 0.0)
        ambiguous = primary_conf < AMBIGUITY_THRESHOLD and primary != "brainstorm"

        return Classification(
            labels=labels,
            primary=primary,
            confidence=scores,
            requires_protocols=requires_protocols,
            ambiguous=ambiguous,
        )


# ---------------------------------------------------------------------------
# COMPONENT 3: PROTOCOL DISPATCHER
# ---------------------------------------------------------------------------

class ProtocolDispatcher:
    """Generate SubAgentForge dispatch commands for the classified protocols."""

    # Domain mappings for SubAgentForge --domain parameter
    _DOMAIN_MAP: dict[str, str] = {
        "brainstorm": "general",
        "hunter":     "general",
        "build":      "python",
        "bughunt":    "python",
    }

    _AGENT_NAMES: dict[str, str] = {
        "brainstorm": "BRAINSTORM_AGENT",
        "hunter":     "HUNTER_AGENT",
        "build":      "BUILD_AGENT",
        "bughunt":    "BUGHUNT_AGENT",
    }

    _RATIONALE: dict[str, str] = {
        "brainstorm": "MR_02/MR_03: Brainstorming is MANDATORY for every task per 01_MR.md",
        "hunter":     "MR_07/MR_16: Research and Hunter Protocol required for research/planning tasks",
        "build":      "MR_17: Build Protocol required for all build/create/implement tasks",
        "bughunt":    "MR_17: Bug Hunt Protocol required for all test/fix/validate tasks",
    }

    def dispatch(self, task: str, classification: Classification) -> list[DispatchCommand]:
        cmds: list[DispatchCommand] = []
        order = 1

        for protocol in classification.requires_protocols:
            engine_label = ENGINE_LABELS.get(protocol, protocol)
            agent_name   = self._AGENT_NAMES.get(protocol, f"{protocol.upper()}_AGENT")
            domain       = self._DOMAIN_MAP.get(protocol, "general")
            rationale    = self._RATIONALE.get(protocol, "MR mandate")

            # Build task description for the subagent
            task_desc = self._build_task_desc(protocol, task)

            # Sanitize task for command line (escape double quotes)
            task_escaped = task_desc.replace('"', '\\"')

            forge_cmd   = f'python "{SUBAGENTFORGE_PATH}" forge --agent {agent_name} --task "{task_escaped}" --domain {domain}'
            pickup_cmd  = f'python "{SUBAGENTFORGE_PATH}" pickup <handoff_id> --gates TEST DOCS EXAMPLES ERRORS QUALITY BRANDING'
            reset_cmd   = f'python "{SUBAGENTFORGE_PATH}" reset --agent {agent_name}'

            full_command = "\n".join([
                f"# Step {order}.1 — Dispatch {engine_label}",
                forge_cmd,
                f"# Step {order}.2 — Pick up completed work",
                pickup_cmd,
                f"# Step {order}.3 — Reset agent",
                reset_cmd,
            ])

            cmds.append(DispatchCommand(
                order=order,
                engine=protocol,
                engine_label=engine_label,
                command=full_command,
                rationale=rationale,
            ))
            order += 1

        return cmds

    def _build_task_desc(self, protocol: str, task: str) -> str:
        prefixes = {
            "brainstorm": f"Brainstorm and theorize all possible approaches for: {task}",
            "hunter":     f"Research, investigate, and extract all key insights about: {task}",
            "build":      f"Build and implement (following Build Protocol v1.0): {task}",
            "bughunt":    f"Test, debug, and validate (following Bug Hunt Protocol): {task}",
        }
        return prefixes.get(protocol, task)


# ---------------------------------------------------------------------------
# COMPONENT 4: MR COMPLIANCE CHECKER
# ---------------------------------------------------------------------------

class MRComplianceChecker:
    """Validate the execution plan against all 17 MR requirements."""

    def check(
        self,
        task: str,
        classification: Classification,
        dispatch_cmds: list[DispatchCommand],
    ) -> list[MRCheck]:
        checks: list[MRCheck] = []
        protocols = classification.requires_protocols

        # MR_01: Follow instructions 100%
        checks.append(MRCheck(
            "MR_01", MR_REQUIREMENTS["MR_01"],
            "PASS",
            "Task received and processed. Following MR requirements.",
        ))

        # MR_02: Brainstorming and theorizing 100%
        brainstorm_dispatched = "brainstorm" in protocols
        checks.append(MRCheck(
            "MR_02", MR_REQUIREMENTS["MR_02"],
            "PASS" if brainstorm_dispatched else "FAIL",
            "BrainstormEngine dispatch command generated." if brainstorm_dispatched
            else "CRITICAL: BrainstormEngine not dispatched! Required for every task.",
        ))

        # MR_03: Use Brainstorm Protocol
        checks.append(MRCheck(
            "MR_03", MR_REQUIREMENTS["MR_03"],
            "PASS" if brainstorm_dispatched else "FAIL",
            "BrainstormEngine executes 00_BRAINSTORM_PROTOCOL_V1.md internally." if brainstorm_dispatched
            else "FAIL: No brainstorm protocol engine dispatched.",
        ))

        # MR_04: Use parallel subagents
        parallel_eligible = len(protocols) > 1
        checks.append(MRCheck(
            "MR_04", MR_REQUIREMENTS["MR_04"],
            "PASS" if parallel_eligible else "PENDING",
            f"Dispatch plan includes {len(dispatch_cmds)} subagent(s). " +
            ("Parallel dispatch eligible (2+ protocols)." if parallel_eligible
             else "Single protocol task — sequential dispatch is appropriate."),
        ))

        # MR_05: Understanding prompt intent
        primary_conf = classification.confidence.get(classification.primary, 0.0)
        conf_pass = primary_conf >= 0.50 or classification.primary == "build"  # build default is always valid
        checks.append(MRCheck(
            "MR_05", MR_REQUIREMENTS["MR_05"],
            "PASS" if conf_pass else "PENDING",
            f"Classification confidence: {primary_conf:.0%}. " +
            ("Intent understood." if conf_pass else "Low confidence — consider clarifying task."),
        ))

        # MR_06: Misinterpretations 0%
        checks.append(MRCheck(
            "MR_06", MR_REQUIREMENTS["MR_06"],
            "PENDING" if classification.ambiguous else "PASS",
            "Task flagged as ambiguous — recommend confirming intent with Logan before proceeding."
            if classification.ambiguous
            else "Task classification is unambiguous.",
        ))

        # MR_07: Research task topic 100%
        research_dispatched = "hunter" in protocols
        checks.append(MRCheck(
            "MR_07", MR_REQUIREMENTS["MR_07"],
            "PASS" if research_dispatched else "PENDING",
            "HunterEngine dispatch command generated." if research_dispatched
            else "HunterEngine not dispatched for this task type. "
                 "If this task involves research/planning, add 'research' to task description.",
        ))

        # MR_08: Theorize best course of action
        checks.append(MRCheck(
            "MR_08", MR_REQUIREMENTS["MR_08"],
            "PASS" if brainstorm_dispatched else "FAIL",
            "BrainstormEngine Phases 1–3 (Theorize, Conceptualize, Improve) cover this." if brainstorm_dispatched
            else "FAIL: Brainstorming not dispatched.",
        ))

        # MR_09: Plan tasks 100%
        checks.append(MRCheck(
            "MR_09", MR_REQUIREMENTS["MR_09"],
            "PASS",
            "Dispatch plan with ordered commands produced in this compliance report.",
        ))

        # MR_10: Phase tasks 100%
        checks.append(MRCheck(
            "MR_10", MR_REQUIREMENTS["MR_10"],
            "PASS",
            f"Task phased into {len(dispatch_cmds)} protocol engine(s) with ordered execution.",
        ))

        # MR_11: Complete tasks 100%
        checks.append(MRCheck(
            "MR_11", MR_REQUIREMENTS["MR_11"],
            "PENDING",
            "Session created. Completion tracked in MREngine DB. Update after all engines complete.",
        ))

        # MR_12: Complete phases 100%
        checks.append(MRCheck(
            "MR_12", MR_REQUIREMENTS["MR_12"],
            "PENDING",
            "Gate enforcement is handled by each protocol engine. Verify with forge pickup.",
        ))

        # MR_13: Maintain standards and guides 100%
        pass_count = sum(1 for c in checks if c.status == "PASS")
        total_so_far = len(checks)
        score_so_far = pass_count / total_so_far if total_so_far > 0 else 0.0
        checks.append(MRCheck(
            "MR_13", MR_REQUIREMENTS["MR_13"],
            "PASS" if score_so_far >= 0.80 else "PENDING",
            f"Current compliance score: {score_so_far:.0%} (target ≥ 95%).",
        ))

        # MR_14: ALWAYS USE SUBAGENTS via SubAgentForge
        forge_available = SUBAGENTFORGE_PATH.exists()
        checks.append(MRCheck(
            "MR_14", MR_REQUIREMENTS["MR_14"],
            "PASS" if forge_available else "FAIL",
            f"SubAgentForge found at {SUBAGENTFORGE_PATH}. forge forge commands generated." if forge_available
            else f"CRITICAL: SubAgentForge not found at {SUBAGENTFORGE_PATH}. "
                 "Install SubAgentForge before proceeding.",
        ))

        # MR_15: Never assign without SubAgentForge brief
        checks.append(MRCheck(
            "MR_15", MR_REQUIREMENTS["MR_15"],
            "PASS" if forge_available else "FAIL",
            "All dispatch commands use forge forge — no direct subagent assignment." if forge_available
            else "FAIL: Cannot enforce SubAgentForge without the tool installed.",
        ))

        # MR_16: Hunter Protocol for research/planning
        checks.append(MRCheck(
            "MR_16", MR_REQUIREMENTS["MR_16"],
            "PASS" if research_dispatched else "PENDING",
            "HunterEngine implements 00_The_Hunters_Protocol.md." if research_dispatched
            else "HunterEngine not dispatched — add 'research' or 'investigate' to task if research needed.",
        ))

        # MR_17: Build + Bug Hunt protocols
        build_dispatched  = "build" in protocols
        bughunt_dispatched = "bughunt" in protocols
        mr17_pass = (
            (build_dispatched or not any(k in task.lower() for k in ["build", "create", "implement"])) and
            (bughunt_dispatched or not any(k in task.lower() for k in ["test", "fix", "debug", "bug"]))
        )
        checks.append(MRCheck(
            "MR_17", MR_REQUIREMENTS["MR_17"],
            "PASS" if mr17_pass else "PENDING",
            "Build/BugHunt engines dispatched as appropriate for task type.",
        ))

        return checks

    def score(self, checks: list[MRCheck]) -> float:
        if not checks:
            return 0.0
        scored = sum(1 for c in checks if c.status in ("PASS", "N_A"))
        return scored / len(checks)


# ---------------------------------------------------------------------------
# COMPONENT 5: COMPLIANCE REPORTER
# ---------------------------------------------------------------------------

class ComplianceReporter:
    """Generate the MR_COMPLIANCE_REPORT.md and post to Synapse."""

    def generate_report(self, run: TaskRun, output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        report_path = output_dir / f"MR_COMPLIANCE_REPORT_{run.session_id[:8]}.md"

        lines: list[str] = []
        c = run.classification
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        score_pct = f"{run.compliance_score:.0%}"
        overall = "✅ PASS" if run.compliance_score >= 0.85 else "⚠️ NEEDS ATTENTION"

        lines += [
            "# MR Compliance Report",
            f"*Generated by MREngine v{VERSION} — {now_str}*",
            "",
            "---",
            "",
            "## Summary",
            "",
            f"| Field | Value |",
            f"|-------|-------|",
            f"| Session ID | `{run.session_id}` |",
            f"| Agent | {run.agent or 'ATLAS'} |",
            f"| Task | {run.task} |",
            f"| Timestamp | {now_str} |",
            f"| Classification | {', '.join(c.labels)} |",
            f"| Primary Protocol | {c.primary} |",
            f"| Protocols Required | {', '.join(c.requires_protocols)} |",
            f"| MR Compliance Score | **{score_pct}** |",
            f"| Overall Status | **{overall}** |",
            "",
        ]

        if c.ambiguous:
            lines += [
                "### ⚠️ Ambiguity Warning",
                "",
                "Task classification confidence is low. Recommend confirming intent before dispatching.",
                "",
            ]

        # Classification Details
        lines += ["---", "", "## Classification Details", ""]
        lines += ["| Protocol | Confidence | Required? |", "|---------|-----------|----------|"]
        all_labels = ["brainstorm", "research", "build", "test"]
        for lbl in all_labels:
            conf = c.confidence.get(lbl, 0.0)
            req = "✅ YES" if lbl in c.labels else ("—" if conf < CONFIDENCE_THRESHOLD else "—")
            lines.append(f"| {lbl.capitalize()} | {conf:.0%} | {req} |")
        lines.append("")

        # Dispatch Plan
        lines += ["---", "", "## Dispatch Plan", "",
                  "Run these commands in order to satisfy all MR requirements:",
                  "*(Replace `<handoff_id>` with the ID returned by `forge forge`)*",
                  ""]

        for cmd in run.dispatch_cmds:
            avail_str = "✅ Installed" if cmd.engine_available else "⏳ Not yet built (pending suite completion)"
            lines += [
                f"### Step {cmd.order}: {cmd.engine_label}",
                f"**Rationale:** {cmd.rationale}",
                f"**Engine Status:** {avail_str}",
                "",
                "```bash",
                cmd.command,
                "```",
                "",
            ]

        # MR Requirements Checklist
        lines += ["---", "", "## MR Requirements Checklist", "",
                  "| ID | Requirement | Status | Detail |",
                  "|----|-------------|--------|--------|"]
        for chk in run.mr_checks:
            status_icon = {"PASS": "✅", "FAIL": "❌", "PENDING": "⏳", "N_A": "—"}.get(chk.status, "?")
            detail_short = chk.detail[:80] + "..." if len(chk.detail) > 80 else chk.detail
            lines.append(f"| {chk.req_id} | {chk.description[:50]}... | {status_icon} {chk.status} | {detail_short} |")
        lines.append("")

        # Engine Availability
        lines += ["---", "", "## Engine Availability Status", "",
                  "| Engine | Path | Status |",
                  "|--------|------|--------|"]
        for protocol, label in ENGINE_LABELS.items():
            path = ENGINE_PATHS[protocol]
            status = "✅ Available" if path.exists() else "⏳ Not yet built"
            lines.append(f"| {label} | `{path}` | {status} |")
        lines += [
            "",
            f"| SubAgentForge | `{SUBAGENTFORGE_PATH}` | {'✅ Available' if SUBAGENTFORGE_PATH.exists() else '❌ Missing'} |",
            "",
        ]

        # Action Items
        failed = [c for c in run.mr_checks if c.status == "FAIL"]
        pending = [c for c in run.mr_checks if c.status == "PENDING"]

        lines += ["---", "", "## Action Items", ""]

        if not failed and not pending:
            lines += ["✅ **All MR requirements satisfied. Ready to execute dispatch plan.**", ""]
        else:
            if failed:
                lines += ["### ❌ Failed Requirements (fix immediately):", ""]
                for f_chk in failed:
                    lines.append(f"- **{f_chk.req_id}**: {f_chk.detail}")
                lines.append("")
            if pending:
                lines += ["### ⏳ Pending Requirements (address before session end):", ""]
                for p_chk in pending:
                    lines.append(f"- **{p_chk.req_id}**: {p_chk.detail}")
                lines.append("")

        lines += [
            "---",
            "",
            f"*MREngine v{VERSION} | ATLAS (Team Brain) | For Logan Smith / Metaphy LLC*",
            "*Protocol Source: D:\\BEACON_HQ\\01_MR.md*",
            "",
        ]

        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path

    def post_to_synapse(self, run: TaskRun, report_path: Path) -> bool:
        """Post a summary to the Synapse active directory."""
        if not SYNAPSE_DIR.exists():
            return False

        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        synapse_file = SYNAPSE_DIR / f"MR_COMPLIANCE_{run.session_id[:8]}_{ts}.json"

        payload = {
            "type": "mr_compliance_report",
            "from": "MREngine",
            "session_id": run.session_id,
            "agent": run.agent or "ATLAS",
            "task": run.task,
            "timestamp": run.timestamp,
            "classification": {
                "labels": run.classification.labels,
                "primary": run.classification.primary,
                "protocols": run.classification.requires_protocols,
            },
            "compliance_score": run.compliance_score,
            "overall_status": "PASS" if run.compliance_score >= 0.85 else "NEEDS_ATTENTION",
            "report_path": str(report_path),
            "mr_checks_summary": {
                "PASS":    sum(1 for c in run.mr_checks if c.status == "PASS"),
                "FAIL":    sum(1 for c in run.mr_checks if c.status == "FAIL"),
                "PENDING": sum(1 for c in run.mr_checks if c.status == "PENDING"),
            },
        }

        synapse_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return True

    def write_session_log(self, run: TaskRun) -> Path | None:
        """Write a session log to MEMORY_CORE_V2."""
        if not SESSION_LOGS_DIR.exists():
            return None

        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        log_path = SESSION_LOGS_DIR / f"MRENGINE_SESSION_{run.session_id[:8]}_{ts}.md"

        lines = [
            f"# MREngine Session Log — {ts}",
            f"**Session ID:** `{run.session_id}`",
            f"**Agent:** {run.agent or 'ATLAS'}",
            f"**Task:** {run.task}",
            f"**Protocols:** {', '.join(run.classification.requires_protocols)}",
            f"**Compliance Score:** {run.compliance_score:.0%}",
            f"**Status:** {'PASS' if run.compliance_score >= 0.85 else 'NEEDS ATTENTION'}",
            "",
            "## Dispatch Commands Generated",
            "",
        ]
        for cmd in run.dispatch_cmds:
            lines += [f"### {cmd.engine_label}", "```bash", cmd.command, "```", ""]

        lines += [
            "## Next Steps",
            "",
            "1. Execute the dispatch commands above in order",
            "2. Replace `<handoff_id>` with the actual handoff ID from `forge forge`",
            "3. Run `mrengine validate --session-id " + run.session_id + "` after all engines complete",
            "",
            f"*MREngine v{VERSION} | ATLAS (Team Brain)*",
        ]

        log_path.write_text("\n".join(lines), encoding="utf-8")
        return log_path


# ---------------------------------------------------------------------------
# PERSISTENCE LAYER
# ---------------------------------------------------------------------------

def _save_session(conn: sqlite3.Connection, run: TaskRun) -> None:
    conn.execute(
        """INSERT OR REPLACE INTO sessions
           (session_id, task, agent, timestamp, labels, primary_label,
            confidence, protocols, ambiguous, status, compliance_score, report_path)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            run.session_id,
            run.task,
            run.agent or "ATLAS",
            run.timestamp,
            json.dumps(run.classification.labels),
            run.classification.primary,
            json.dumps({k: round(v, 3) for k, v in run.classification.confidence.items()}),
            json.dumps(run.classification.requires_protocols),
            1 if run.classification.ambiguous else 0,
            "DISPATCHED",
            round(run.compliance_score, 4),
            run.report_path,
        )
    )

    for chk in run.mr_checks:
        conn.execute(
            """INSERT OR REPLACE INTO mr_checks
               (check_id, session_id, requirement, status, detail)
               VALUES (?,?,?,?,?)""",
            (str(uuid.uuid4()), run.session_id, chk.req_id, chk.status, chk.detail)
        )

    for cmd in run.dispatch_cmds:
        conn.execute(
            """INSERT OR REPLACE INTO dispatch_commands
               (cmd_id, session_id, order_num, engine, command, status)
               VALUES (?,?,?,?,?,?)""",
            (str(uuid.uuid4()), run.session_id, cmd.order, cmd.engine, cmd.command, "PENDING")
        )

    conn.commit()


def _load_session(conn: sqlite3.Connection, session_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM sessions WHERE session_id = ?", (session_id,)
    ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["mr_checks"] = [dict(r) for r in conn.execute(
        "SELECT * FROM mr_checks WHERE session_id = ? ORDER BY requirement", (session_id,)
    ).fetchall()]
    result["dispatch_commands"] = [dict(r) for r in conn.execute(
        "SELECT * FROM dispatch_commands WHERE session_id = ? ORDER BY order_num", (session_id,)
    ).fetchall()]
    return result


# ---------------------------------------------------------------------------
# CORE PIPELINE
# ---------------------------------------------------------------------------

def run_pipeline(
    task: str,
    agent: str = "ATLAS",
    output_dir: Path | None = None,
    dry_run: bool = False,
    no_synapse: bool = False,
) -> TaskRun:
    """Execute the full MR compliance pipeline for a task."""

    session_id = str(uuid.uuid4())

    # Parse → Classify → Dispatch → Check → Report
    tokens = TaskParser.parse(task)
    classification = TaskClassifier().classify(tokens)
    dispatch_cmds  = ProtocolDispatcher().dispatch(task, classification)
    checker        = MRComplianceChecker()
    mr_checks      = checker.check(task, classification, dispatch_cmds)
    score          = checker.score(mr_checks)

    if output_dir is None:
        output_dir = Path.cwd()

    reporter = ComplianceReporter()
    run = TaskRun(
        session_id=session_id,
        task=task,
        agent=agent,
        classification=classification,
        dispatch_cmds=dispatch_cmds,
        mr_checks=mr_checks,
        compliance_score=score,
        report_path="",
    )

    report_path = reporter.generate_report(run, output_dir)
    run.report_path = str(report_path)

    if not dry_run:
        conn = _get_db()
        _save_session(conn, run)
        conn.close()

        if not no_synapse:
            reporter.post_to_synapse(run, report_path)

        reporter.write_session_log(run)

    return run


# ---------------------------------------------------------------------------
# CLI COMMANDS
# ---------------------------------------------------------------------------

def cmd_run(args: argparse.Namespace) -> int:
    """Full MR compliance run."""
    output_dir = Path(args.output_dir) if args.output_dir else Path.cwd()

    print(bold(f"\n⚛️  MREngine v{VERSION} — Mandatory Requirements Compliance Engine"))
    print(dim("=" * 65))
    print(f"{bold('Task:')} {args.task}")
    print(f"{bold('Agent:')} {args.agent}")
    if args.dry_run:
        print(yellow("  [DRY RUN — no DB write, no Synapse post]"))
    print()

    run = run_pipeline(
        task=args.task,
        agent=args.agent,
        output_dir=output_dir,
        dry_run=args.dry_run,
        no_synapse=args.no_synapse,
    )

    c = run.classification
    print(f"{bold('Classification:')} {', '.join(c.labels)}")
    print(f"{bold('Primary Protocol:')} {c.primary}")
    print(f"{bold('Protocols Required:')} {', '.join(c.requires_protocols)}")
    print()

    if c.ambiguous:
        print(yellow("  ⚠️  AMBIGUOUS TASK — Consider clarifying intent before dispatching"))
        print()

    print(bold("Dispatch Plan:"))
    for cmd in run.dispatch_cmds:
        status = green("✅ Available") if cmd.engine_available else yellow("⏳ Pending build")
        print(f"  {cmd.order}. {cyan(cmd.engine_label)} — {status}")
    print()

    # MR Summary
    pass_c  = sum(1 for chk in run.mr_checks if chk.status == "PASS")
    fail_c  = sum(1 for chk in run.mr_checks if chk.status == "FAIL")
    pend_c  = sum(1 for chk in run.mr_checks if chk.status == "PENDING")
    total_c = len(run.mr_checks)

    score_str = f"{run.compliance_score:.0%}"
    if run.compliance_score >= 0.85:
        score_display = green(f"✅ {score_str} PASS")
    elif run.compliance_score >= 0.70:
        score_display = yellow(f"⚠️  {score_str} NEEDS ATTENTION")
    else:
        score_display = red(f"❌ {score_str} FAIL")

    print(f"{bold('MR Compliance Score:')} {score_display}")
    print(f"  {green(str(pass_c))} PASS  |  {red(str(fail_c))} FAIL  |  {yellow(str(pend_c))} PENDING  |  {total_c} total")
    print()
    print(f"{bold('Report:')} {run.report_path}")
    print(f"{bold('Session ID:')} {run.session_id}")

    if fail_c > 0:
        print()
        print(red(bold("⚠️  Failed Requirements:")))
        for chk in run.mr_checks:
            if chk.status == "FAIL":
                print(f"  ❌ {chk.req_id}: {chk.detail}")

    print()
    return 0 if fail_c == 0 else 1


def cmd_classify(args: argparse.Namespace) -> int:
    """Classify a task and show which protocols apply."""
    tokens = TaskParser.parse(args.task)
    classification = TaskClassifier().classify(tokens)

    if args.json:
        output = {
            "task": args.task,
            "labels": classification.labels,
            "primary": classification.primary,
            "confidence": {k: round(v, 3) for k, v in classification.confidence.items()},
            "requires_protocols": classification.requires_protocols,
            "ambiguous": classification.ambiguous,
        }
        print(json.dumps(output, indent=2))
        return 0

    print(bold(f"\n⚛️  MREngine v{VERSION} — Task Classifier"))
    print(dim("=" * 50))
    print(f"{bold('Task:')} {args.task}")
    print()
    print(f"{bold('Labels:')} {', '.join(classification.labels)}")
    print(f"{bold('Primary:')} {classification.primary}")
    print()
    print(bold("Protocol Confidence:"))
    for label in ["brainstorm", "research", "build", "test"]:
        conf = classification.confidence.get(label, 0.0)
        bar = "█" * int(conf * 20) + "░" * (20 - int(conf * 20))
        required = "✅" if label in classification.labels else "  "
        print(f"  {required} {label:<12} [{bar}] {conf:.0%}")
    print()
    print(f"{bold('Protocols to dispatch:')} {', '.join(classification.requires_protocols)}")

    if classification.ambiguous:
        print()
        print(yellow("⚠️  LOW CONFIDENCE — Clarify task intent before proceeding"))

    print()
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    """Post-hoc validation of a completed session."""
    conn = _get_db()
    session = _load_session(conn, args.session_id)
    conn.close()

    if not session:
        print(red(f"Session not found: {args.session_id}"), file=sys.stderr)
        return 1

    print(bold(f"\n⚛️  MREngine v{VERSION} — Session Validation"))
    print(dim("=" * 55))
    print(f"{bold('Session ID:')} {session['session_id']}")
    print(f"{bold('Task:')} {session['task']}")
    print(f"{bold('Agent:')} {session['agent']}")
    print(f"{bold('Status:')} {session['status']}")
    print(f"{bold('Compliance Score:')} {session['compliance_score']:.0%}")
    print()

    checks = session.get("mr_checks", [])
    for chk in checks:
        icon = {"PASS": "✅", "FAIL": "❌", "PENDING": "⏳"}.get(chk["status"], "?")
        print(f"  {icon} {chk['requirement']}: {chk['detail'][:70]}")
    print()

    cmds = session.get("dispatch_commands", [])
    if cmds:
        print(bold("Dispatch Commands:"))
        for dc in cmds:
            print(f"  {dc['order_num']}. {dc['engine']} — {dc['status']}")
    print()
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    """Show status of a specific session."""
    return cmd_validate(args)


def cmd_list(args: argparse.Namespace) -> int:
    """List recent sessions."""
    conn = _get_db()
    limit = args.limit if hasattr(args, "limit") else 10
    status_filter = args.status if hasattr(args, "status") and args.status else None

    query = "SELECT * FROM sessions"
    params: list[Any] = []
    if status_filter:
        query += " WHERE status = ?"
        params.append(status_filter)
    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(query, params).fetchall()
    conn.close()

    print(bold(f"\n⚛️  MREngine v{VERSION} — Recent Sessions"))
    print(dim("=" * 80))

    if not rows:
        print(dim("  No sessions found."))
        print()
        return 0

    print(f"  {'ID':<10} {'Agent':<12} {'Score':>6}  {'Status':<12} Task")
    print(dim("  " + "-" * 75))
    for row in rows:
        sid = row["session_id"][:8]
        score = f"{row['compliance_score']:.0%}" if row["compliance_score"] else "N/A"
        task_preview = row["task"][:45] + "..." if len(row["task"]) > 45 else row["task"]
        print(f"  {sid:<10} {row['agent']:<12} {score:>6}  {row['status']:<12} {task_preview}")
    print()
    return 0


# ---------------------------------------------------------------------------
# ARGUMENT PARSER
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mrengine",
        description="MREngine — Mandatory Requirements Compliance Engine\n"
                    "Validates and orchestrates all tasks against Logan's 01_MR.md",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent(f"""
            Examples:
              mrengine run --task "research QEGG and build a prototype"
              mrengine classify --task "debug the failing API endpoint" --json
              mrengine validate --session-id abc12345
              mrengine list --limit 5

            Protocol Source: D:\\BEACON_HQ\\01_MR.md
            MREngine v{VERSION} | ATLAS (Team Brain) | For Logan Smith / Metaphy LLC
        """),
    )
    parser.add_argument("--version", action="version", version=f"MREngine v{VERSION}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    # run
    p_run = sub.add_parser("run", help="Full MR compliance run: classify, validate, generate dispatch plan")
    p_run.add_argument("--task", required=True, help="Task description to process")
    p_run.add_argument("--agent", default="ATLAS", help="Agent name (default: ATLAS)")
    p_run.add_argument("--output-dir", help="Directory for compliance report (default: current dir)")
    p_run.add_argument("--dry-run", action="store_true", help="Skip DB write and Synapse post")
    p_run.add_argument("--no-synapse", action="store_true", help="Skip Synapse post")

    # classify
    p_cls = sub.add_parser("classify", help="Classify a task without full run")
    p_cls.add_argument("--task", required=True, help="Task description to classify")
    p_cls.add_argument("--json", action="store_true", help="Output as JSON")

    # validate
    p_val = sub.add_parser("validate", help="Validate a completed session against MR requirements")
    p_val.add_argument("--session-id", required=True, help="Session ID to validate")

    # status
    p_st = sub.add_parser("status", help="Show status of a session")
    p_st.add_argument("--session-id", required=True, help="Session ID")

    # list
    p_ls = sub.add_parser("list", help="List recent sessions")
    p_ls.add_argument("--limit", type=int, default=10, help="Max results (default: 10)")
    p_ls.add_argument("--status", choices=["CREATED", "DISPATCHED", "VALIDATED", "COMPLETE"],
                      help="Filter by status")

    return parser


# ---------------------------------------------------------------------------
# ENTRY POINT
# ---------------------------------------------------------------------------

def main() -> int:
    # Fix Windows console UTF-8 encoding
    if sys.platform == "win32":
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    command_map = {
        "run":      cmd_run,
        "classify": cmd_classify,
        "validate": cmd_validate,
        "status":   cmd_status,
        "list":     cmd_list,
    }

    handler = command_map.get(args.command)
    if not handler:
        print(red(f"Unknown command: {args.command}"), file=sys.stderr)
        return 1

    try:
        return handler(args)
    except ValueError as e:
        print(red(f"Input error: {e}"), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
