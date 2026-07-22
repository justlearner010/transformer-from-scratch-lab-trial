from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_external_trial_has_reproducible_commands_and_local_boundaries() -> None:
    trial = (ROOT / "EXTERNAL_TRIAL.md").read_text(encoding="utf-8")
    entry = (ROOT / "学习入口.md").read_text(encoding="utf-8")
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")

    assert "uv run learning-os doctor" in trial
    assert "uv run learning-os agent week-01" in trial
    assert "learning week-01" not in trial
    assert "learning week-01" not in entry
    for local_path in (".env", ".learning-os/", ".grader/"):
        assert local_path in trial
        assert local_path in ignored


def test_release_handoff_requires_clean_verified_source() -> None:
    handoff = (ROOT / "docs" / "release" / "external-trial-source.md").read_text(
        encoding="utf-8"
    )

    assert "git status --short" in handoff
    assert "uv run pytest -q -m 'not live'" in handoff
    assert "不得复制" in handoff
    for local_path in (".env", ".learning-os/", ".grader/"):
        assert local_path in handoff
