"""Local, secret-safe checks for an external learner's environment."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Mapping


class CheckStatus(str, Enum):
    READY = "ready"
    ACTION_REQUIRED = "action_required"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class ReadinessCheck:
    id: str
    label: str
    status: CheckStatus
    detail: str
    remedy: str | None = None


@dataclass(frozen=True)
class ReadinessReport:
    checks: tuple[ReadinessCheck, ...]

    @property
    def ready(self) -> bool:
        return all(check.status is CheckStatus.READY for check in self.checks)

    def render(self) -> str:
        icon = {
            CheckStatus.READY: "[OK]",
            CheckStatus.ACTION_REQUIRED: "[需操作]",
            CheckStatus.BLOCKED: "[阻塞]",
        }
        lines = ["学习环境检查："]
        for check in self.checks:
            lines.append(f"{icon[check.status]} {check.label}：{check.detail}")
            if check.remedy:
                lines.append(f"  下一步：{check.remedy}")
        if self.ready:
            lines.append("环境已就绪，可运行：uv run learning-os agent week-01")
        else:
            lines.append("修复上述项目后，重新运行：uv run learning-os doctor")
        return "\n".join(lines)


CommandRunner = Callable[[str, str], tuple[int, str]]


def inspect_readiness(
    repo_root: Path,
    *,
    environment: Mapping[str, str],
    command_runner: CommandRunner,
    python_version: tuple[int, int, int],
    uv_path: str | None,
) -> ReadinessReport:
    assets_ready = all(
        (
            (repo_root / "pyproject.toml").is_file(),
            (repo_root / "learning_runtime").is_dir(),
            (repo_root / "course-manifests" / "week-01.yaml").is_file(),
        )
    )
    checks = [
        ReadinessCheck(
            id="course-assets",
            label="课程文件",
            status=CheckStatus.READY if assets_ready else CheckStatus.BLOCKED,
            detail="课程文件完整" if assets_ready else "未找到 Week 1 课程文件",
            remedy=(
                None
                if assets_ready
                else "请在试用仓库根目录运行此命令，不要在 notebooks、labs 或其他目录启动。"
            ),
        ),
        ReadinessCheck(
            id="python",
            label="Python",
            status=(
                CheckStatus.READY
                if python_version >= (3, 12, 0)
                else CheckStatus.BLOCKED
            ),
            detail=f"Python {python_version[0]}.{python_version[1]}.{python_version[2]}",
            remedy=(
                None
                if python_version >= (3, 12, 0)
                else "请安装 Python 3.12 或更高版本，然后重新运行本检查。"
            ),
        ),
        ReadinessCheck(
            id="uv",
            label="uv",
            status=CheckStatus.READY if uv_path else CheckStatus.BLOCKED,
            detail="已找到 uv" if uv_path else "未找到 uv",
            remedy=(
                None
                if uv_path
                else "请先安装 uv：https://docs.astral.sh/uv/ ，然后重新运行本检查。"
            ),
        ),
    ]

    git_code, _ = command_runner("git", "--version")
    checks.append(
        ReadinessCheck(
            id="git",
            label="Git",
            status=CheckStatus.READY if git_code == 0 else CheckStatus.BLOCKED,
            detail="Git 可用" if git_code == 0 else "无法运行 Git",
            remedy=(
                None if git_code == 0 else "请安装 Git，然后重新运行本检查。"
            ),
        )
    )

    has_key = bool(environment.get("SILICONFLOW_API_KEY", "").strip())
    checks.append(
        ReadinessCheck(
            id="provider-key",
            label="AI 判定密钥",
            status=CheckStatus.READY if has_key else CheckStatus.ACTION_REQUIRED,
            detail="已配置" if has_key else "未配置",
            remedy=(
                None
                if has_key
                else "复制 .env.example 为 .env，在其中填写 SILICONFLOW_API_KEY；不要提交 .env。"
            ),
        )
    )
    return ReadinessReport(tuple(checks))
