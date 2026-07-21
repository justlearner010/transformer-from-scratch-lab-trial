from pathlib import Path
import re
import subprocess

from learning_runtime.runtime import LearningRuntime
from learning_runtime.schemas import GateStatus
from learning_runtime.verification.models import RawVerificationResponse, VerifierIdentity


def git(repo: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()


class PassingVerifier:
    identity = VerifierIdentity(
        "fixture", "fixture", "gate-rubric-v2", "criterion-json-v2",
        {"temperature": 0},
    )

    def verify(self, request):
        return RawVerificationResponse(
            {
                "criteria": [
                    {
                        "criterion_id": criterion.criterion_id,
                        "status": "passed",
                        "reason": "fixture evidence matches each required fact",
                        "matched_reference_fact_ids": [
                            fact.fact_id for fact in criterion.reference_facts
                            if fact.required
                        ],
                        "missing_reference_fact_ids": [],
                        "failure_mode": None,
                    }
                    for criterion in request.rubric.criteria
                ]
            },
            f"fixture-{request.gate_id}",
            "fixture",
            {},
        )


class GateThreeFailureVerifier(PassingVerifier):
    def verify(self, request):
        criteria = []
        for position, criterion in enumerate(request.rubric.criteria):
            if position == 0:
                criteria.append({
                    "criterion_id": criterion.criterion_id,
                    "status": "failed",
                    "reason": "fixture reproduces the known prerequisite gap",
                    "matched_reference_fact_ids": [],
                    "missing_reference_fact_ids": [
                        fact.fact_id for fact in criterion.reference_facts
                        if fact.required
                    ],
                    "failure_mode": "reinforce",
                })
            else:
                criteria.append({
                    "criterion_id": criterion.criterion_id,
                    "status": "passed",
                    "reason": "fixture evidence matches each required fact",
                    "matched_reference_fact_ids": [
                        fact.fact_id for fact in criterion.reference_facts
                        if fact.required
                    ],
                    "missing_reference_fact_ids": [],
                    "failure_mode": None,
                })
        return RawVerificationResponse(
            {"criteria": criteria}, "fixture-gate-three-failure", "fixture", {}
        )


def complete_current_answer(repo: Path, gate_id: str) -> None:
    gate_number = int(gate_id.rsplit("-", 1)[-1])
    answer = repo / f"homework_answer/week-01/gate-{gate_number:02d}.md"
    text = re.sub(
        r"<!--.*?-->",
        f"本次为 {gate_id} 留下独立的测试证据。",
        answer.read_text(encoding="utf-8"),
        flags=re.DOTALL,
    )
    answer.write_text(text, encoding="utf-8")
    git(repo, "add", answer.relative_to(repo).as_posix())
    git(repo, "commit", "-m", f"answer {gate_id}")


def advance_to_gate(runtime: LearningRuntime, repo: Path, target_gate: str) -> None:
    verifier = PassingVerifier()
    while runtime.get_state().current_gate != target_gate:
        gate_id = runtime.get_state().current_gate
        complete_current_answer(repo, gate_id)
        runtime.submit_answer(gate_id)
        runtime.evaluate_current(verifier)


def test_all_week_one_gates_can_reach_the_next_capability(student_repo: Path) -> None:
    git(student_repo, "switch", "-c", "learner/test/week-01")
    runtime = LearningRuntime(student_repo, student_repo / ".learning-os")
    runtime.start_session("week-01")
    verifier = PassingVerifier()

    while runtime.get_state().gate_status is not GateStatus.PASSED:
        gate_id = runtime.get_state().current_gate
        complete_current_answer(student_repo, gate_id)
        runtime.submit_answer(gate_id)
        runtime.evaluate_current(verifier)

    state = runtime.get_state()
    assert state.gate_status is GateStatus.PASSED
    assert state.unlocked_capability == "causal-mask"
    assert [event.payload["recommendation"] for event in runtime.ledger.read()
            if event.event_type == "policy_decided"] == ["pass"] * 7


def test_gate_three_reinforcement_returns_to_its_manifest_prerequisite(
    student_repo: Path,
) -> None:
    git(student_repo, "switch", "-c", "learner/test/week-01")
    runtime = LearningRuntime(student_repo, student_repo / ".learning-os")
    runtime.start_session("week-01")
    advance_to_gate(runtime, student_repo, "week-01-gate-3")

    complete_current_answer(student_repo, "week-01-gate-3")
    runtime.submit_answer("week-01-gate-3")
    receipt = runtime.evaluate_current(GateThreeFailureVerifier())

    assert receipt.state.current_gate == "week-01-gate-2"
    assert receipt.state.gate_status is GateStatus.REINFORCEMENT_REQUIRED
    assert receipt.decision.recommendation.value == "reinforce"
