from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from learning_runtime.manifest import ManifestError, load_manifest
from learning_runtime.verification.rubric import load_rubric


ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "course-manifests/week-01.yaml"


def load_raw_manifest() -> dict[str, object]:
    return yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))


def write_manifest(tmp_path: Path, raw: dict[str, object]) -> Path:
    path = tmp_path / "manifest.yaml"
    path.write_text(
        yaml.safe_dump(raw, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return path


def test_week_01_manifest_references_existing_course_contracts() -> None:
    manifest = load_manifest(MANIFEST_PATH, ROOT)

    assert manifest.course_id == "transformer-from-scratch"
    assert manifest.phase_id == "week-01"
    assert len(manifest.gates) == 7
    assert len({gate.gate_id for gate in manifest.gates}) == 7
    assert manifest.artifact_refs["task_chain"] == "tasks/week-01.md"
    assert manifest.failure_routes["week-00-review"] == (
        "weeks/week-00/README.md"
    )
    assert manifest.gates[0].rollback_target == "week-00-review"
    shape = manifest.knowledge_node("matrix-shape")
    assert shape.primary_type == "contract"
    assert shape.importance == "P0"
    assert shape.dependency_role == "hard"
    assert shape.target_depth == "D3"
    assert "attention" in shape.importance_reason


def test_week_01_manifest_defines_the_committed_answer_contract() -> None:
    manifest = load_manifest(MANIFEST_PATH, ROOT)

    assert manifest.learner_workspace.answer_root == "homework_answer"
    assert manifest.learner_workspace.template_ref == (
        "resources/week-01/answer-template.md"
    )
    gate = manifest.gate("week-01-gate-0")
    assert gate.submission.artifact_path == "homework_answer/week-01/gate-00.md"
    assert gate.submission.required_sections == (
        "闭卷答案",
        "推导或机制解释",
        "提交自检",
    )
    assert gate.submission.attachment_policy == "optional"
    diagnosis_gate = manifest.gate("week-01-gate-3")
    assert diagnosis_gate.submission.required_sections == (
        "预测", "实验结果", "差异与诊断", "提交自检"
    )


def test_duplicate_gate_id_is_rejected(tmp_path: Path) -> None:
    raw = load_raw_manifest()
    raw["gates"][1]["gate_id"] = raw["gates"][0]["gate_id"]

    with pytest.raises(ManifestError, match="week-01-gate-0"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_missing_artifact_path_is_rejected(tmp_path: Path) -> None:
    raw = load_raw_manifest()
    raw["artifact_refs"]["task_chain"] = "tasks/does-not-exist.md"

    with pytest.raises(ManifestError, match="tasks/does-not-exist.md"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_cyclic_gate_dependencies_are_rejected(tmp_path: Path) -> None:
    raw = load_raw_manifest()
    raw["dependencies"]["week-01-gate-0"] = ["week-01-gate-1"]

    with pytest.raises(ManifestError, match="cycle"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_unknown_rollback_target_is_rejected(tmp_path: Path) -> None:
    raw = deepcopy(load_raw_manifest())
    raw["gates"][0]["rollback_target"] = "unknown-week"

    with pytest.raises(ManifestError, match="unknown-week"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_missing_answer_template_is_rejected(tmp_path: Path) -> None:
    raw = load_raw_manifest()
    raw["learner_workspace"]["template_ref"] = "resources/missing-template.md"

    with pytest.raises(ManifestError, match="resources/missing-template.md"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_answer_artifact_cannot_escape_answer_root(tmp_path: Path) -> None:
    raw = load_raw_manifest()
    raw["gates"][0]["submission"]["artifact_path"] = "notes/gate-00.md"

    with pytest.raises(ManifestError, match="notes/gate-00.md"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_duplicate_answer_artifact_path_is_rejected(tmp_path: Path) -> None:
    raw = load_raw_manifest()
    raw["gates"][1]["submission"]["artifact_path"] = raw["gates"][0][
        "submission"
    ]["artifact_path"]

    with pytest.raises(ManifestError, match="gate-00.md"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_unknown_attachment_policy_is_rejected(tmp_path: Path) -> None:
    raw = load_raw_manifest()
    raw["gates"][0]["submission"]["attachment_policy"] = "always-grade"

    with pytest.raises(ManifestError, match="always-grade"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_knowledge_node_requires_a_published_learning_contract(tmp_path: Path) -> None:
    raw = load_raw_manifest()
    raw["knowledge_nodes"][0].pop("primary_type")

    with pytest.raises(ManifestError, match="primary_type"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_every_gate_requires_a_rubric_reference(tmp_path: Path) -> None:
    raw = load_raw_manifest()
    raw["gates"][1].pop("rubric_ref", None)
    raw["gates"][1].pop("rubric_version", None)

    with pytest.raises(ManifestError, match="week-01-gate-1.*rubric"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_all_week_one_gates_load_matching_versioned_rubrics() -> None:
    manifest = load_manifest(MANIFEST_PATH, ROOT)

    assert [load_rubric(ROOT, gate).gate_id for gate in manifest.gates] == [
        gate.gate_id for gate in manifest.gates
    ]
