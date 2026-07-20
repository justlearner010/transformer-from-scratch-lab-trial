from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Any

from learning_runtime.verification.models import RawVerificationResponse, VerificationRequest


_SECRET = re.compile(r"\bsk-[A-Za-z0-9_-]+")
_MAX_TEXT_LENGTH = 4000
_MAX_ITEMS = 50


def _safe_value(value: object) -> object:
    """Bound untrusted provider output before writing a local diagnostic."""
    if isinstance(value, str):
        redacted = _SECRET.sub("[REDACTED]", value)
        if len(redacted) > _MAX_TEXT_LENGTH:
            return redacted[:_MAX_TEXT_LENGTH] + "… [truncated]"
        return redacted
    if isinstance(value, dict):
        return {
            str(key): _safe_value(item)
            for key, item in list(value.items())[:_MAX_ITEMS]
        }
    if isinstance(value, (list, tuple)):
        return [_safe_value(item) for item in value[:_MAX_ITEMS]]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return _safe_value(str(value))


class DiagnosticLog:
    """Git-ignored, local-only records for verifier failures."""

    def __init__(self, runtime_dir: Path) -> None:
        self.runtime_dir = runtime_dir
        self.directory = runtime_dir / "diagnostics"

    def write_verification_failure(
        self,
        *,
        request: VerificationRequest,
        error_code: str,
        error: Exception,
        raw: RawVerificationResponse | None,
    ) -> Path:
        now = datetime.now(timezone.utc)
        occurred_at = now.isoformat()
        filename = (
            f"verification-{request.evidence_id}-"
            f"{now.strftime('%Y%m%dT%H%M%S%fZ')}.json"
        )
        payload: dict[str, Any] = {
            "schema_version": 1,
            "occurred_at": occurred_at,
            "kind": "verification_failed",
            "error_code": error_code,
            "error_type": type(error).__name__,
            "error_message": _safe_value(str(error)),
            "gate_id": request.gate_id,
            "evidence_id": request.evidence_id,
            "answer_hash": request.answer_hash,
            "verifier": {
                "provider": request.verifier_identity.provider,
                "model": request.verifier_identity.model,
                "prompt_version": request.verifier_identity.prompt_version,
                "schema_version": request.verifier_identity.schema_version,
            },
        }
        if raw is not None:
            payload["response"] = {
                "response_id": raw.response_id,
                "model": raw.model,
                "usage": _safe_value(dict(raw.usage)),
                "payload": _safe_value(dict(raw.payload)),
            }

        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.directory / filename
        with path.open("x", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(path, 0o600)
        return path
