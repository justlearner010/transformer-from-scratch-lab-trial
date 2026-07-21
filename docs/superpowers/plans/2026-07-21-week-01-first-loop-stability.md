# Week 1 First Learning Loop Stability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the existing Week 1 Gate 0–6 loop operationally complete: every Gate has an immutable evaluation contract, configuration failures fail safely, and the full deterministic lifecycle is regression-tested before the learner continues.

**Architecture:** Keep the current authority boundary. A verifier returns only criterion-level evidence against a versioned rubric; `PolicyEngine` and `LearningStateMachine` remain the only state-transition authority. This plan does not migrate the micro-lab directory order, generate curriculum content with an LLM, or add adaptive routing.

**Tech Stack:** Python 3.13, PyYAML manifests/rubrics, pytest, existing `LearningRuntime`, deterministic fixture verifiers.

---

## Scope and acceptance boundary

The current root cause is concrete: `course-manifests/week-01.yaml` declares seven Gates but only Gate 0 has `rubric_ref` and `rubric_version`; `course-manifests/rubrics/week-01.yaml` contains only one rubric. `LearningRuntime.evaluate_current()` calls `load_rubric()` for every submitted Gate, so Gate 1 would raise `RubricError` rather than return a learner-safe result.

The stable first loop has these boundaries:

1. Gate 0–6 each define one versioned rubric matching exactly their manifest criterion IDs.
2. A manifest with one unconfigured Gate is rejected at load time, before any learner session opens.
3. Misconfigured evaluation becomes a recorded, learner-safe configuration failure; it never advances or silently mutates the state.
4. Gate 5 does not claim a hidden grader result: `labs/week-01/run_grade.py` currently reports that no hidden grader is configured. Its MVP evidence is an independently committed public-smoke-test report plus an implementation self-check. It is not an anti-cheating code-execution verifier.
5. Fixture tests traverse every Gate with a valid criterion payload and verify that the state machine reaches `passed`/`causal-mask`; companion tests cover configured failure routes and malformed provider output.

## File map

| File | Responsibility |
| --- | --- |
| `course-manifests/week-01.yaml` | Gate criteria, exact required sections, rubric version references, Gate 5 truthful evidence contract |
| `course-manifests/rubrics/week-01.yaml` | Human-authored reference facts and permitted failure routes for every Gate |
| `learning_runtime/manifest.py` | Refuse any Gate lacking its rubric pair or referring to a missing versioned rubric |
| `learning_runtime/runtime.py` | Classify rubric configuration failures as a durable diagnostic event without applying a transition |
| `learning_runtime/agent/session.py` | Present a safe, non-blaming configuration message rather than crash the interactive Agent |
| `tests/learning_runtime/test_manifest.py` | Enforce all-Gate rubric completeness and reject missing/mismatched configuration |
| `tests/learning_runtime/test_rubric.py` | Enforce one matching rubric for all seven Gates |
| `tests/learning_runtime/test_agent_state_authority.py` | Verify configuration failures do not advance state and leave an audit event |
| `tests/learning_runtime/test_week_01_loop.py` | Traverse Gate 0–6 with committed answers and deterministic verifier payloads |

### Task 1: Enforce a rubric contract for every Gate

**Files:**
- Modify: `learning_runtime/manifest.py:252-278`
- Modify: `tests/learning_runtime/test_manifest.py`
- Modify: `tests/learning_runtime/test_rubric.py`

- [ ] **Step 1: Add the manifest regression tests first**

Add a test that removes the two rubric fields from Gate 1. It must fail while loading the manifest:

```python
def test_every_gate_requires_a_rubric_reference(tmp_path: Path) -> None:
    raw = load_raw_manifest()
    raw["gates"][1].pop("rubric_ref")
    raw["gates"][1].pop("rubric_version")

    with pytest.raises(ManifestError, match="week-01-gate-1.*rubric"):
        load_manifest(write_manifest(tmp_path, raw), ROOT)


def test_all_week_one_gates_load_matching_versioned_rubrics() -> None:
    manifest = load_manifest(MANIFEST_PATH, ROOT)

    assert [load_rubric(ROOT, gate).gate_id for gate in manifest.gates] == [
        gate.gate_id for gate in manifest.gates
    ]
```

- [ ] **Step 2: Run the focused tests and observe the missing-Gate failure**

Run:

```bash
uv run pytest tests/learning_runtime/test_manifest.py tests/learning_runtime/test_rubric.py -q
```

Expected before the manifest/rubric implementation: the new all-Gate test fails because Gate 1 has no rubric.

- [ ] **Step 3: Validate the rubric pair per parsed Gate**

Replace the current post-append check in `load_manifest()` with this logic immediately after the `GateDefinition` is appended:

```python
        gate = gates[-1]
        if not gate.rubric_ref or gate.rubric_version is None:
            raise ManifestError(
                f"{gate.gate_id} must define rubric_ref and rubric_version"
            )
        _validate_path(repo_root, gate.rubric_ref)
```

Keep `load_rubric()` as the second validation layer: it checks the referenced file contains exactly one row whose criterion IDs equal the Gate’s `required_evidence` IDs.

- [ ] **Step 4: Run GREEN**

Run:

```bash
uv run pytest tests/learning_runtime/test_manifest.py tests/learning_runtime/test_rubric.py -q
```

Expected: all focused manifest/rubric tests pass.

- [ ] **Step 5: Commit the parser guard separately**

```bash
git add learning_runtime/manifest.py tests/learning_runtime/test_manifest.py tests/learning_runtime/test_rubric.py
git commit -m "fix: require rubrics for every learning gate"
```

### Task 2: Publish Gate 1–6 evaluation contracts

**Files:**
- Modify: `course-manifests/week-01.yaml`
- Modify: `course-manifests/rubrics/week-01.yaml`
- Modify: `tests/learning_runtime/test_rubric.py`

- [ ] **Step 1: Write exact expected Gate-to-criterion coverage tests**

Add this assertion:

```python
def test_week_one_rubrics_cover_each_gate_criterion_once() -> None:
    manifest = load_manifest(MANIFEST_PATH, ROOT)

    for gate in manifest.gates:
        rubric = load_rubric(ROOT, gate)
        assert tuple(item.criterion_id for item in rubric.criteria) == tuple(
            item.criterion_id for item in gate.required_evidence
        )
```

- [ ] **Step 2: Run it and observe uncovered Gates**

Run:

```bash
uv run pytest tests/learning_runtime/test_rubric.py::test_week_one_rubrics_cover_each_gate_criterion_once -q
```

Expected before adding rows: FAIL at `week-01-gate-1` with `no rubric configured`.

- [ ] **Step 3: Add references to every Gate in the manifest**

For Gate 1–6, add directly after `submission`:

```yaml
    rubric_ref: course-manifests/rubrics/week-01.yaml
    rubric_version: 1
```

For Gate 5, replace the unavailable hidden-grader criterion and wording with:

```yaml
    action: 按函数契约完成三个公开接口，运行公开 smoke test，并记录真实结果与实现自检。
    checks: [softmax, project_qkv, scaled_dot_product_attention, 公开 smoke test 结果]
    required_evidence:
      - criterion_id: public-tests-pass
        type: constrained-implementation
        artifact_ref: labs/week-01/tests/test_week_01_smoke.py
        priority: P0
        independent: true
      - criterion_id: public-test-result-recorded
        type: grader-result
        artifact_ref: labs/week-01/tests/test_week_01_smoke.py
        priority: P0
        independent: true
    submission:
      artifact_path: homework_answer/week-01/gate-05.md
      required_sections: [测试结果, 实现自检, 提交自检]
      attachment_policy: optional
```

The criterion rename is intentional: the hidden grader cannot be treated as available evidence until it exists.

- [ ] **Step 4: Add the six rubric rows with bounded facts and routes**

Each row uses `rubric_id: week-01-gate-<n>-rubric`, `version: 1`, and exactly the Gate’s criterion IDs. Its minimum required facts are:

| Gate | Criterion | Required facts | Failed route |
| --- | --- | --- | --- |
| 1 | `qkv-roles-explained` | changing only V leaves Q, K and scores unchanged; output may change; Q/K match and V carries read content | `diagnose` |
| 2 | `score-semantics` | `scores[i,j]` compares query i and key j; K is transposed for feature-dimension dot products; omitted transpose counterexample is concrete | `reinforce` |
| 3 | `stable-softmax-finite-output` | subtract row maximum before exponentiation; finite output on extreme values | `reinforce` |
| 3 | `row-sums-equal-one` | normalize across keys (`axis=-1`); each query row sums to one | `reinforce` |
| 4 | `value-read-prediction` | V changes do not alter Q/K/scores/weights; output may change because weights read V | `diagnose` |
| 5 | `public-tests-pass` | committed answer names the public smoke-test command and records a passing result | `diagnose` |
| 5 | `public-test-result-recorded` | result includes actual pass/fail summary and implementation self-check; no hidden-grader claim | `diagnose` |
| 6 | `failure-explained` | a real observed failure, violated contract, root cause, repair, and repeat check | `diagnose` |
| 6 | `inspector-transfer` | two predictions, observed results, and use of public interfaces rather than copied implementation | `diagnose` |

Every criterion must contain non-empty `standard`, `reference_answer`, at least one required `reference_facts` entry, `passed_when`, `failed_when`, `insufficient_when`, and `allowed_failure_modes`. Do not encode final numerical answers in Gate 1–6 facts; encode only the task’s expected relation or evidence property.

- [ ] **Step 5: Run GREEN**

Run:

```bash
uv run pytest tests/learning_runtime/test_rubric.py tests/learning_runtime/test_manifest.py -q
```

Expected: all seven Gate definitions load their matching rubric exactly once.

- [ ] **Step 6: Commit course contracts separately**

```bash
git add course-manifests/week-01.yaml course-manifests/rubrics/week-01.yaml tests/learning_runtime/test_rubric.py
git commit -m "feat: add verification rubrics for week one gates"
```

### Task 3: Fail safely when evaluation configuration is broken

**Files:**
- Modify: `learning_runtime/runtime.py:188-287`
- Modify: `learning_runtime/agent/session.py:96-124`
- Test: `tests/learning_runtime/test_agent_state_authority.py`
- Test: `tests/learning_runtime/test_agent_session.py`

- [ ] **Step 1: Add a red test for `RubricError`**

Use a temporary student repository whose Gate 1 manifest has no rubric pair. After `submit_answer("week-01-gate-1")`, calling `evaluate_current()` must raise `RubricError`, keep `GateStatus.EVIDENCE_PENDING`, and append:

```python
assert failure.event_type == "verification_failed"
assert failure.payload["error_code"] == "verification_configuration_invalid"
assert failure.payload["gate_id"] == "week-01-gate-1"
```

Add an Agent-level test asserting the learner-facing response contains `课程判定配置不完整` and `/retry`, and does not claim the answer is wrong.

- [ ] **Step 2: Run the focused tests and observe the uncaught configuration exception**

Run:

```bash
uv run pytest tests/learning_runtime/test_agent_state_authority.py tests/learning_runtime/test_agent_session.py -q
```

Expected before implementation: the configuration test fails because `RubricError` is not classified or caught.

- [ ] **Step 3: Record the failure without a transition**

Import `RubricError` in `runtime.py`. Move `rubric = load_rubric(self.repo_root, gate)` inside the existing `try` block in `evaluate_current()` (before constructing `VerificationRequest`), include `RubricError` in that exception tuple, and extend `_record_verification_failure()`:

```python
        if isinstance(error, RubricError):
            error_code = "verification_configuration_invalid"
        elif isinstance(error, VerificationOutputError):
            error_code = "verification_output_contract"
```

Do not call `LearningStateMachine.transition()` in this path. The learner remains in `evidence_pending`, preserving the committed evidence for a maintainer fix and later `/retry`.

In `agent/session.py`, catch `RubricError` before generic verifier failures and return:

```text
课程判定配置不完整，不代表你的作答错误。
本次证据已保留，维护者修复后输入 /retry；请不要重复提交或修改答案。
```

- [ ] **Step 4: Run GREEN**

Run:

```bash
uv run pytest tests/learning_runtime/test_agent_state_authority.py tests/learning_runtime/test_agent_session.py -q
```

Expected: malformed configuration produces an audit event, no state advance, and safe learner guidance.

- [ ] **Step 5: Commit failure handling separately**

```bash
git add learning_runtime/runtime.py learning_runtime/agent/session.py tests/learning_runtime/test_agent_state_authority.py tests/learning_runtime/test_agent_session.py
git commit -m "fix: handle invalid verifier configuration safely"
```

### Task 4: Prove the complete Gate 0–6 control loop

**Files:**
- Create: `tests/learning_runtime/test_week_01_loop.py`
- Modify: `tests/learning_runtime/test_agent_state_authority.py`

- [ ] **Step 1: Write an all-Gate failing lifecycle test**

Create a deterministic verifier whose `verify()` builds a `RawVerificationResponse` from `request.rubric.criteria`: each criterion is `passed`, lists every required `fact_id` as matched, has no missing facts, and has `failure_mode=None`. For every Gate, create the required answer sections, commit only that Gate’s answer, call `submit_answer(current_gate)`, then call `evaluate_current(verifier)`.

The final assertions are:

```python
assert runtime.get_state().gate_status is GateStatus.PASSED
assert runtime.get_state().unlocked_capability == "causal-mask"
assert [event.payload["recommendation"] for event in runtime.ledger.read()
        if event.event_type == "policy_decided"] == ["pass"] * 7
```

- [ ] **Step 2: Run it and observe the initial missing-rubric failure**

Run:

```bash
uv run pytest tests/learning_runtime/test_week_01_loop.py -q
```

Expected before Tasks 1–3: FAIL while evaluating Gate 1 because no rubric exists.

- [ ] **Step 3: Add a routed-failure test**

For Gate 3, construct one `failed` criterion result with `failure_mode="reinforce"`, all other Gate 3 criteria `passed`, and each failed criterion’s required fact ID in `missing_reference_fact_ids`. Assert:

```python
assert receipt.state.current_gate == "week-01-gate-2"
assert receipt.state.gate_status is GateStatus.REINFORCEMENT_REQUIRED
assert receipt.decision.recommendation.value == "reinforce"
```

This proves the LLM cannot pick a free-form target: the YAML rollback target controls it.

- [ ] **Step 4: Run the complete non-live verification suite**

Run:

```bash
uv run pytest tests/learning_runtime -q
uv run pytest labs/week-01/tests -q
uv run python scripts/verify_course_pdfs.py
git diff --check
```

Expected: all non-live runtime tests and public lab tests pass; PDF verification passes; no whitespace errors. Live-provider tests remain excluded unless explicitly requested because they consume provider quota.

- [ ] **Step 5: Commit the loop proof**

```bash
git add tests/learning_runtime/test_week_01_loop.py tests/learning_runtime/test_agent_state_authority.py
git commit -m "test: cover the complete week one learning loop"
```

### Completion audit

- [ ] `load_manifest()` rejects any Gate without both rubric fields.
- [ ] All seven Gates have exactly matching rubric criteria and non-empty required facts.
- [ ] Gate 5 never claims an unavailable hidden grader proved the implementation.
- [ ] Configuration errors are durable diagnostics, leave the state `evidence_pending`, and return safe learner guidance.
- [ ] Seven passing deterministic evaluations reach `causal-mask` only through Policy and the state machine.
- [ ] Gate 3’s known failure route returns to Gate 2, proving the route is configuration-driven.
- [ ] Existing Week 0 assets, learner answers, and micro-lab starter files are untouched.
