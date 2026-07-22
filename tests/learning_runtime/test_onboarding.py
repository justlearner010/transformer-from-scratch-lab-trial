from pathlib import Path

from learning_runtime.onboarding import CheckStatus, inspect_readiness


def runner(*arguments: str) -> tuple[int, str]:
    assert arguments == ("git", "--version")
    return 0, "git version 2.50.0"


def unavailable_git_runner(*arguments: str) -> tuple[int, str]:
    assert arguments == ("git", "--version")
    return 1, ""


def course_root(tmp_path: Path) -> Path:
    (tmp_path / "course-manifests").mkdir()
    (tmp_path / "course-manifests" / "week-01.yaml").write_text(
        "gates: []\n",
        encoding="utf-8",
    )
    (tmp_path / "learning_runtime").mkdir()
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'trial'\n",
        encoding="utf-8",
    )
    return tmp_path


def test_ready_report_never_renders_api_key(tmp_path: Path) -> None:
    report = inspect_readiness(
        course_root(tmp_path),
        environment={"SILICONFLOW_API_KEY": "secret-value"},
        command_runner=runner,
        python_version=(3, 13, 0),
        uv_path="/usr/local/bin/uv",
    )

    assert report.ready is True
    assert all(check.status is CheckStatus.READY for check in report.checks)
    assert "secret-value" not in report.render()


def test_missing_key_has_local_env_remedy(tmp_path: Path) -> None:
    report = inspect_readiness(
        course_root(tmp_path),
        environment={},
        command_runner=runner,
        python_version=(3, 13, 0),
        uv_path="/usr/local/bin/uv",
    )

    check = next(check for check in report.checks if check.id == "provider-key")

    assert check.status is CheckStatus.ACTION_REQUIRED
    assert check.remedy == (
        "复制 .env.example 为 .env，在其中填写 SILICONFLOW_API_KEY；不要提交 .env。"
    )
    assert "secret-value" not in report.render()


def test_missing_course_assets_block_start(tmp_path: Path) -> None:
    report = inspect_readiness(
        tmp_path,
        environment={"SILICONFLOW_API_KEY": "secret-value"},
        command_runner=runner,
        python_version=(3, 13, 0),
        uv_path="/usr/local/bin/uv",
    )

    check = next(check for check in report.checks if check.id == "course-assets")

    assert check.status is CheckStatus.BLOCKED
    assert check.remedy is not None
    assert "仓库根目录" in check.remedy
    assert "secret-value" not in report.render()


def test_old_python_version_is_blocked(tmp_path: Path) -> None:
    report = inspect_readiness(
        course_root(tmp_path),
        environment={"SILICONFLOW_API_KEY": "secret-value"},
        command_runner=runner,
        python_version=(3, 11, 9),
        uv_path="/usr/local/bin/uv",
    )

    check = next(check for check in report.checks if check.id == "python")

    assert check.status is CheckStatus.BLOCKED
    assert check.remedy == "请安装 Python 3.12 或更高版本，然后重新运行本检查。"
    assert "secret-value" not in report.render()


def test_unavailable_git_is_blocked(tmp_path: Path) -> None:
    report = inspect_readiness(
        course_root(tmp_path),
        environment={"SILICONFLOW_API_KEY": "secret-value"},
        command_runner=unavailable_git_runner,
        python_version=(3, 13, 0),
        uv_path="/usr/local/bin/uv",
    )

    check = next(check for check in report.checks if check.id == "git")

    assert check.status is CheckStatus.BLOCKED
    assert check.remedy == "请安装 Git，然后重新运行本检查。"
    assert "secret-value" not in report.render()
