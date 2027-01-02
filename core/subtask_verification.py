from __future__ import annotations

from dataclasses import dataclass
import json
import math

from .contracts import AgentResult, VerificationResult
from .subtask_uif import SubtaskRoute, SubtaskRouteSet
from .universal_intelligence import SpecialistRoute


_MAX_OUTPUT_NODES = 10_000
_MAX_OUTPUT_BYTES = 1_048_576


@dataclass(frozen=True)
class SubtaskEvidence:
    subtask_id: str
    agent_id: str
    output: str
    verified: bool


@dataclass(frozen=True)
class SubtaskVerificationGate:
    evidence: tuple[SubtaskEvidence, ...]
    verification: VerificationResult
    commit_eligible: bool


def _invalid(reason: str, evidence: tuple[SubtaskEvidence, ...] = ()) -> SubtaskVerificationGate:
    return SubtaskVerificationGate(
        evidence,
        VerificationResult(False, "subtask_verification", reason),
        False,
    )


def _safe_output_text(value: object) -> str | None:
    """Convert supported output values without invoking untrusted coercion hooks."""
    if type(value) is str:
        try:
            if not value.strip() or len(value.encode("utf-8")) > _MAX_OUTPUT_BYTES:
                return None
        except UnicodeEncodeError:
            return None
        return value

    budget = [0, 0]
    seen: set[int] = set()

    def account(byte_count: int) -> bool:
        budget[0] += 1
        budget[1] += byte_count
        return budget[0] <= _MAX_OUTPUT_NODES and budget[1] <= _MAX_OUTPUT_BYTES

    def normalize(item: object, depth: int = 0):
        if depth > 32:
            raise ValueError("output_depth_exceeded")
        if item is None or type(item) is bool:
            if not account(1):
                raise ValueError("output_budget_exceeded")
            return item
        if type(item) is str:
            if len(item) > _MAX_OUTPUT_BYTES - budget[1]:
                raise ValueError("output_budget_exceeded")
            try:
                encoded_length = len(item.encode("utf-8"))
            except UnicodeEncodeError:
                raise ValueError("output_invalid_unicode") from None
            if not account(encoded_length):
                raise ValueError("output_budget_exceeded")
            return item
        if type(item) is int:
            if not -(2 ** 63) <= item <= (2 ** 63) - 1 or not account(8):
                raise ValueError("output_integer_or_budget_invalid")
            return item
        if type(item) is float:
            if not math.isfinite(item) or not account(8):
                raise ValueError("output_float_or_budget_invalid")
            return item
        if type(item) not in (list, tuple, dict):
            raise ValueError("output_type_invalid")
        remaining = _MAX_OUTPUT_NODES - budget[0]
        if type(item) is dict:
            if len(item) > remaining // 2:
                raise ValueError("output_container_limit_exceeded")
        elif len(item) > remaining:
            raise ValueError("output_container_limit_exceeded")
        identity = id(item)
        if identity in seen:
            raise ValueError("output_cycle_detected")
        if not account(1):
            raise ValueError("output_budget_exceeded")
        seen.add(identity)
        try:
            if type(item) in (list, tuple):
                return [normalize(child, depth + 1) for child in item]
            result = {}
            for key, child in item.items():
                if type(key) is not str:
                    raise ValueError("output_mapping_key_invalid")
                normalized_key = normalize(key, depth + 1)
                result[normalized_key] = normalize(child, depth + 1)
            return result
        finally:
            seen.remove(identity)

    try:
        normalized = normalize(value)
        encoded = json.dumps(
            normalized, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )
        if len(encoded.encode("utf-8")) > _MAX_OUTPUT_BYTES:
            return None
        return encoded
    except (TypeError, ValueError, UnicodeEncodeError, OverflowError):
        return None


def verify_subtasks(route_set: SubtaskRouteSet, results: tuple[AgentResult, ...]) -> SubtaskVerificationGate:
    """Verify exact, canonical subtask coverage before any aggregate commit decision.

    These values cross a worker boundary. Exact contract types and bounded
    output normalization prevent hostile subclasses or arbitrary __str__ methods
    from being treated as verified evidence.
    """
    if type(route_set) is not SubtaskRouteSet:
        return _invalid("subtask_routes_invalid")
    if (
        type(route_set.task_id) is not str
        or not route_set.task_id.strip()
        or type(route_set.routes) is not tuple
        or not route_set.routes
        or type(route_set.verification) is not VerificationResult
        or not route_set.verification.is_well_formed()
        or not route_set.verification.valid
    ):
        return _invalid("subtask_routes_invalid")
    try:
        if len(route_set.task_id.encode("utf-8")) > 256:
            return _invalid("subtask_routes_invalid")
    except UnicodeEncodeError:
        return _invalid("subtask_routes_invalid")

    expected_list: list[str] = []
    for route in route_set.routes:
        if (
            type(route) is not SubtaskRoute
            or type(route.subtask_id) is not str
            or not route.subtask_id.strip()
            or type(route.route_authority) is not bool
            or route.route_authority is not False
            or type(route.route) is not SpecialistRoute
            or not route.route.is_well_formed()
        ):
            return _invalid("subtask_routes_invalid")
        try:
            if (
                len(route.subtask_id.encode("utf-8")) > 256
                or not route.subtask_id.startswith(route_set.task_id + ":")
            ):
                return _invalid("subtask_routes_invalid")
        except UnicodeEncodeError:
            return _invalid("subtask_routes_invalid")
        expected_list.append(route.subtask_id)

    expected = tuple(expected_list)
    if len(set(expected)) != len(expected):
        return _invalid("subtask_route_identity_invalid")
    if type(results) is not tuple or not results:
        return _invalid("subtask_results_missing")
    if len(results) != len(expected):
        return _invalid("subtask_result_coverage_mismatch")

    evidence: list[SubtaskEvidence] = []
    seen: set[str] = set()
    for result in results:
        if type(result) is not AgentResult or not result.is_well_formed():
            return _invalid("malformed_subtask_result", tuple(evidence))
        output_text = _safe_output_text(result.output)
        if (
            output_text is None
            or type(result.task_id) is not str
            or result.task_id not in expected
            or result.task_id in seen
        ):
            return _invalid("subtask_result_identity_invalid", tuple(evidence))
        if result.status != "completed":
            return _invalid("subtask_incomplete", tuple(evidence))
        verification = result.verification
        verified = (
            type(verification) is VerificationResult
            and verification.is_well_formed()
            and verification.valid
            and verification.stage == "agent_result"
        )
        evidence.append(SubtaskEvidence(result.task_id, result.agent_id, output_text, verified))
        seen.add(result.task_id)
        if not verified:
            return _invalid("subtask_unverified", tuple(evidence))

    if tuple(item.subtask_id for item in evidence) != expected:
        return _invalid("subtask_result_order_invalid", tuple(evidence))
    return SubtaskVerificationGate(
        tuple(evidence),
        VerificationResult(True, "subtask_verification", "subtask_commit_gate_ok"),
        True,
    )
