from collections.abc import Mapping

from learning_runtime.schemas import CriterionResult, CriterionStatus, Recommendation
from learning_runtime.verification.models import RawVerificationResponse, VerificationRequest


class VerificationOutputError(ValueError):
    """Raised when provider output exceeds or violates the criterion contract."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.raw_response: RawVerificationResponse | None = None


TOP_LEVEL_KEYS = {"criteria"}
CRITERION_KEYS = {
    "criterion_id",
    "status",
    "reason",
    "matched_reference_fact_ids",
    "missing_reference_fact_ids",
    "failure_mode",
}


def validate_response(
    raw: RawVerificationResponse, request: VerificationRequest
) -> tuple[CriterionResult, ...]:
    try:
        return _validate_response(raw, request)
    except VerificationOutputError as error:
        # Keep the provider result attached only while this local evaluation
        # unwinds. The runtime decides whether to write a local diagnostic.
        error.raw_response = raw
        raise


def _validate_response(
    raw: RawVerificationResponse, request: VerificationRequest
) -> tuple[CriterionResult, ...]:
    payload = raw.payload
    if set(payload) != TOP_LEVEL_KEYS:
        raise VerificationOutputError("invalid top-level verification fields")
    rows = payload.get("criteria")
    if not isinstance(rows, list):
        raise VerificationOutputError("criteria must be a list")
    expected = {item.criterion_id: item for item in request.rubric.criteria}
    results: list[CriterionResult] = []
    seen: set[str] = set()
    for value in rows:
        if not isinstance(value, Mapping) or set(value) != CRITERION_KEYS:
            raise VerificationOutputError("invalid criterion fields")
        criterion_id = str(value["criterion_id"])
        if criterion_id not in expected or criterion_id in seen:
            raise VerificationOutputError(f"unknown or duplicate criterion: {criterion_id}")
        seen.add(criterion_id)
        try:
            status = CriterionStatus(str(value["status"]))
        except ValueError as error:
            raise VerificationOutputError("invalid criterion status") from error
        matched = value["matched_reference_fact_ids"]
        missing = value["missing_reference_fact_ids"]
        if not all(
            isinstance(items, list) and all(isinstance(item, str) for item in items)
            for items in (matched, missing)
        ):
            raise VerificationOutputError("reference fact ids must be string lists")
        if len(matched) != len(set(matched)) or len(missing) != len(set(missing)):
            raise VerificationOutputError("reference fact ids must not repeat")
        fact_ids = {fact.fact_id for fact in expected[criterion_id].reference_facts}
        required_fact_ids = {
            fact.fact_id for fact in expected[criterion_id].reference_facts if fact.required
        }
        if not set(matched) <= fact_ids or not set(missing) <= fact_ids:
            raise VerificationOutputError("unknown reference fact id")
        if set(matched) & set(missing):
            raise VerificationOutputError("reference facts cannot be both matched and missing")
        if status is CriterionStatus.PASSED:
            if set(missing) or not required_fact_ids <= set(matched):
                raise VerificationOutputError("passed criterion must match every required reference fact")
        elif not missing:
            raise VerificationOutputError("non-passed criterion must identify missing reference facts")
        mode_raw = value["failure_mode"]
        failure_mode = None
        if mode_raw is not None:
            try:
                failure_mode = Recommendation(str(mode_raw))
            except ValueError as error:
                raise VerificationOutputError("invalid failure mode") from error
            if failure_mode.value not in expected[criterion_id].allowed_failure_modes:
                raise VerificationOutputError("failure mode is not allowed by rubric")
        if status is not CriterionStatus.FAILED and failure_mode is not None:
            raise VerificationOutputError("only failed criteria may have failure_mode")
        results.append(
            CriterionResult(
                criterion_id=criterion_id,
                status=status,
                evidence_refs=(request.evidence_id,),
                failed_node=(request.gate_id if status is CriterionStatus.FAILED else None),
                failure_mode=failure_mode,
                reason=str(value["reason"]),
                matched_reference_fact_ids=tuple(matched),
                missing_reference_fact_ids=tuple(missing),
            )
        )
    if seen != set(expected):
        raise VerificationOutputError("missing required criterion")
    return tuple(results)
