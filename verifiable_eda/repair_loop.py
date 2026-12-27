"""Closed-loop Generate -> Verify -> Structured Feedback -> Repair harness.

Decouples candidate generation (`GeneratorFn`) from independent verification (`VerifierFn`),
recording hash-bound turn trajectories ready for evaluation or SFT/DPO data curation.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from typing import Callable, List, Optional


@dataclass
class RepairTurn:
    turn: int
    artifact_sha256: str
    passed: bool
    diagnostics: list[dict]
    feedback_prompt: str


@dataclass
class RepairResult:
    task_id: str
    passed: bool
    final_artifact: str
    final_sha256: str
    turns_used: int
    trajectory: List[RepairTurn]

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "passed": self.passed,
            "final_sha256": self.final_sha256,
            "turns_used": self.turns_used,
            "trajectory": [asdict(t) for t in self.trajectory],
        }


def format_feedback(diagnostics: list[dict]) -> str:
    if not diagnostics:
        return "Verification passed with zero errors."
    lines = ["Verification failed. Fix the following issues:"]
    for i, d in enumerate(diagnostics, start=1):
        loc = f"{d.get('file', 'artifact')}:{d.get('line', '?')}" if "line" in d else str(d.get("locations", ""))
        lines.append(f"  {i}. [{d.get('code') or d.get('type', 'ERR')}] ({loc}) {d.get('message') or d.get('description', '')}")
    return "\n".join(lines)


def run_repair_loop(
    task_id: str,
    spec: str,
    generator: Callable[[str, Optional[str], int], str],
    verifier: Callable[[str], tuple[bool, list[dict]]],
    max_turns: int = 4,
) -> RepairResult:
    """Execute bounded generate-verify-repair iterations and capture full trajectory."""
    trajectory: List[RepairTurn] = []
    feedback: Optional[str] = None
    artifact = ""
    passed = False

    for turn in range(1, max_turns + 1):
        artifact = generator(spec, feedback, turn)
        digest = hashlib.sha256(artifact.encode("utf-8")).hexdigest()
        passed, diagnostics = verifier(artifact)
        fb = format_feedback(diagnostics)
        trajectory.append(RepairTurn(turn=turn, artifact_sha256=digest, passed=passed, diagnostics=diagnostics, feedback_prompt=fb))
        if passed:
            break
        feedback = fb

    return RepairResult(
        task_id=task_id,
        passed=passed,
        final_artifact=artifact,
        final_sha256=trajectory[-1].artifact_sha256 if trajectory else "",
        turns_used=len(trajectory),
        trajectory=trajectory,
    )
