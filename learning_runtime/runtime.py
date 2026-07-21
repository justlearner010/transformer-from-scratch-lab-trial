from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from learning_runtime.coordinator import Coordinator
from learning_runtime.manifest import load_manifest
from learning_runtime.policies import PolicyEngine
from learning_runtime.schemas import (
    ActionContract,
    CourseManifest,
    GateStatus,
    LearnerState,
    TransitionDecision,
)
from learning_runtime.state_machine import LearningStateMachine
from learning_runtime.storage.event_ledger import EventLedger
from learning_runtime.storage.diagnostics import DiagnosticLog
from learning_runtime.storage.learner_state import replay_state
from learning_runtime.workspace.answer_workspace import AnswerWorkspace
from learning_runtime.workspace.git_guard import GitGuard
from learning_runtime.verification.models import (
    EvaluationRecord,
    VerificationAttachment,
    VerificationRequest,
)
from learning_runtime.verification.protocol import Verifier, VerificationProviderError
from learning_runtime.verification.registry import EvaluationConflictError, EvaluationRegistry
from learning_runtime.verification.rubric import RubricError, load_rubric
from learning_runtime.verification.service import StableVerificationService
from learning_runtime.verification.validator import VerificationOutputError


@dataclass(frozen=True)
class SubmissionReceipt:
    state: LearnerState
    evidence_id: str
    branch: str
    commit_sha: str


@dataclass(frozen=True)
class EvaluationReceipt:
    state: LearnerState
    record: EvaluationRecord
    decision: TransitionDecision


class LearningRuntime:
    """Structured application service shared by CLI and future Agents."""

    def __init__(self, repo_root: Path, runtime_dir: Path) -> None:
        self.repo_root = repo_root.resolve()
        self.runtime_dir = runtime_dir.resolve()
        self.ledger = EventLedger(runtime_dir / "events.jsonl")

    def start_session(self, phase: str) -> ActionContract:
        manifest = self._manifest(phase)
        if self.ledger.path.exists():
            raise ValueError(
                f"学习 session 已经存在：{self.ledger.path}；请使用 resume。"
            )
        branch = GitGuard(self.repo_root).assert_attached_branch()
        first_gate = manifest.gates[0]
        answer = AnswerWorkspace(self.repo_root, manifest).initialize_all()
        self.ledger.append(
            "session_started",
            {
                "course_id": manifest.course_id,
                "phase_id": manifest.phase_id,
                "current_gate": first_gate.gate_id,
                "unresolved_p0_nodes": list(first_gate.knowledge_node_ids),
                "manifest_path": "course-manifests/week-01.yaml",
                "student_branch": branch,
                "answer_path": answer.artifact_path.as_posix(),
            },
        )
        return Coordinator(manifest).next_action(self.get_state())

    def open_session(self, phase: str) -> ActionContract:
        manifest = self._manifest(phase)
        if not self.ledger.path.exists():
            return self.start_session(phase)
        state = self.get_state()
        if state.phase_id != phase:
            raise ValueError(
                f"existing session phase {state.phase_id} does not match {phase}"
            )
        AnswerWorkspace(self.repo_root, manifest).initialize_all()
        return Coordinator(manifest).next_action(state)

    def next_action(self) -> ActionContract:
        state = self.get_state()
        return Coordinator(self._manifest(state.phase_id)).next_action(state)

    def reopen_for_revision(self) -> ActionContract:
        """Reopen a diagnosed Gate without discarding its prior evidence."""
        state = self.get_state()
        if state.gate_status not in {
            GateStatus.DIAGNOSIS_REQUIRED,
            GateStatus.REINFORCEMENT_REQUIRED,
        }:
            raise ValueError(f"current state {state.gate_status.value} needs no revision")
        manifest = self._manifest(state.phase_id)
        transition = LearningStateMachine(manifest).transition(
            state, GateStatus.ACTIVE
        )
        self.ledger.append(
            transition.event_type,
            dict(transition.payload),
            transition.evidence_refs,
        )
        return self.next_action()

    def submit_answer(self, gate_id: str) -> SubmissionReceipt:
        state = self.get_state()
        manifest = self._manifest(state.phase_id)
        if gate_id != state.current_gate:
            raise ValueError(
                f"提交 Gate {gate_id} 与当前 Gate {state.current_gate} 不一致。"
            )
        if state.gate_status is not GateStatus.ACTIVE:
            raise ValueError(
                f"当前状态 {state.gate_status.value} 不允许再次提交。"
            )

        gate = manifest.gate(gate_id)
        guard = GitGuard(self.repo_root)
        guard.assert_attached_branch()
        inspection = AnswerWorkspace(self.repo_root, manifest).inspect(gate)
        snapshot = guard.snapshot_committed(
            [inspection.artifact_path, *inspection.attachment_paths]
        )
        observed_count = sum(
            event.event_type == "artifact_observed"
            for event in self.ledger.read()
        )
        evidence_id = f"evidence-{observed_count + 1:04d}"
        artifact_key = inspection.artifact_path.as_posix()
        evidence_refs = (evidence_id,)
        self.ledger.append(
            "artifact_observed",
            {
                "evidence_id": evidence_id,
                "type": "committed-answer",
                "source": artifact_key,
                "observation": {
                    "gate_id": gate_id,
                    "branch": snapshot.branch,
                    "commit_sha": snapshot.commit_sha,
                    "content_hash": snapshot.content_hashes[artifact_key],
                    "attachments": [
                        {
                            "path": path.as_posix(),
                            "content_hash": snapshot.content_hashes[path.as_posix()],
                        }
                        for path in inspection.attachment_paths
                    ],
                },
            },
            evidence_refs,
        )
        self.ledger.append(
            "attempt_submitted",
            {"gate_id": gate_id, "evidence_id": evidence_id},
            evidence_refs,
        )
        transition = LearningStateMachine(manifest).transition(
            self.get_state(),
            GateStatus.EVIDENCE_PENDING,
        )
        self.ledger.append(
            transition.event_type,
            dict(transition.payload),
            evidence_refs,
        )
        return SubmissionReceipt(
            state=self.get_state(),
            evidence_id=evidence_id,
            branch=snapshot.branch,
            commit_sha=snapshot.commit_sha,
        )

    def get_state(self) -> LearnerState:
        events = self.ledger.read()
        if not events:
            raise ValueError("没有可恢复的学习 session；请先运行 start week-01。")
        return replay_state(events)

    def evaluate_current(self, verifier: Verifier) -> EvaluationReceipt:
        state = self.get_state()
        if state.gate_status is not GateStatus.EVIDENCE_PENDING:
            raise ValueError(
                f"current state {state.gate_status.value} is not ready for evaluation"
            )
        manifest = self._manifest(state.phase_id)
        gate = manifest.gate(state.current_gate)
        artifact_event = next(
            (
                event
                for event in reversed(self.ledger.read())
                if event.event_type == "artifact_observed"
                and event.payload.get("observation", {}).get("gate_id")
                == state.current_gate
            ),
            None,
        )
        if artifact_event is None:
            raise ValueError(f"no observed artifact for {state.current_gate}")
        observation = artifact_event.payload["observation"]
        commit_sha = str(observation["commit_sha"])
        guard = GitGuard(self.repo_root)
        answer_path = Path(str(artifact_event.payload["source"]))
        answer_bytes = guard.read_committed(commit_sha, answer_path)
        self._assert_hash(answer_bytes, str(observation["content_hash"]))
        attachments: list[VerificationAttachment] = []
        for item in observation.get("attachments", []):
            path = Path(str(item["path"]))
            content = guard.read_committed(commit_sha, path)
            content_hash = str(item["content_hash"])
            self._assert_hash(content, content_hash)
            attachments.append(
                VerificationAttachment(path.as_posix(), content_hash, content)
            )
        try:
            rubric = load_rubric(self.repo_root, gate)
        except RubricError as error:
            self._record_configuration_failure(
                gate_id=gate.gate_id,
                evidence_id=str(artifact_event.payload["evidence_id"]),
                answer_hash=str(observation["content_hash"]),
                error=error,
            )
            raise
        request = VerificationRequest(
            course_id=manifest.course_id,
            gate_id=gate.gate_id,
            evidence_id=str(artifact_event.payload["evidence_id"]),
            answer_path=answer_path.as_posix(),
            answer_hash=str(observation["content_hash"]),
            answer_text=answer_bytes.decode("utf-8"),
            attachments=tuple(attachments),
            rubric=rubric,
            verifier_identity=verifier.identity,
        )
        try:
            record = StableVerificationService(
                EvaluationRegistry(self.ledger), verifier
            ).evaluate(request)
        except (
            VerificationOutputError,
            VerificationProviderError,
            EvaluationConflictError,
        ) as error:
            self._record_verification_failure(request, error)
            raise

        evaluating = LearningStateMachine(manifest).transition(
            self.get_state(), GateStatus.EVALUATING
        )
        self.ledger.append(
            evaluating.event_type,
            dict(evaluating.payload),
            (request.evidence_id,),
        )
        decision = PolicyEngine().decide(gate, record.results)
        self.ledger.append(
            "policy_decided",
            {
                "gate_id": gate.gate_id,
                "record_id": record.record_id,
                "evaluation_key": record.evaluation_key,
                "recommendation": decision.recommendation.value,
                "target_gate": decision.target_gate,
                "reason": decision.reason,
            },
            decision.evidence_refs,
        )
        transition = LearningStateMachine(manifest).apply_decision(
            self.get_state(), decision
        )
        self.ledger.append(
            transition.event_type,
            dict(transition.payload),
            transition.evidence_refs,
        )
        return EvaluationReceipt(self.get_state(), record, decision)

    def _record_configuration_failure(
        self,
        *,
        gate_id: str,
        evidence_id: str,
        answer_hash: str,
        error: RubricError,
    ) -> None:
        self.ledger.append(
            "verification_failed",
            {
                "gate_id": gate_id,
                "evidence_id": evidence_id,
                "error_code": "verification_configuration_invalid",
                "error_type": type(error).__name__,
                "error_message": str(error),
                "answer_hash": answer_hash,
            },
            (evidence_id,),
        )

    @staticmethod
    def _assert_hash(content: bytes, expected: str) -> None:
        actual = "sha256:" + sha256(content).hexdigest()
        if actual != expected:
            raise ValueError("committed evidence hash does not match Ledger")

    def _manifest(self, phase: str) -> CourseManifest:
        if phase != "week-01":
            raise ValueError(f"当前 MVP 只支持 week-01，收到：{phase}")
        return load_manifest(
            self.repo_root / "course-manifests/week-01.yaml",
            self.repo_root,
        )

    def _record_verification_failure(
        self, request: VerificationRequest, error: Exception
    ) -> None:
        if isinstance(error, VerificationOutputError):
            error_code = "verification_output_contract"
        elif isinstance(error, VerificationProviderError):
            error_code = "verification_provider_unavailable"
        elif isinstance(error, EvaluationConflictError):
            error_code = "verification_record_conflict"
        else:
            raise AssertionError(f"unexpected verification error: {type(error).__name__}")
        raw = (
            error.raw_response
            if isinstance(error, VerificationOutputError)
            else None
        )
        diagnostic = DiagnosticLog(self.runtime_dir).write_verification_failure(
            request=request,
            error_code=error_code,
            error=error,
            raw=raw,
        )
        try:
            diagnostic_path = diagnostic.relative_to(self.repo_root).as_posix()
        except ValueError:
            diagnostic_path = diagnostic.as_posix()
        self.ledger.append(
            "verification_failed",
            {
                "gate_id": request.gate_id,
                "evidence_id": request.evidence_id,
                "error_code": error_code,
                "error_type": type(error).__name__,
                "error_message": str(error),
                "diagnostic_path": diagnostic_path,
            },
            (request.evidence_id,),
        )
