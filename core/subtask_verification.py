from __future__ import annotations

from dataclasses import dataclass

from .contracts import AgentResult, VerificationResult
from .subtask_uif import SubtaskRoute, SubtaskRouteSet
from .universal_intelligence import SpecialistRoute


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


def verify_subtasks(route_set: SubtaskRouteSet, results: tuple[AgentResult, ...]) -> SubtaskVerificationGate:
    """Verify exact, canonical subtask coverage before any aggregate commit decision.

    These values cross a worker boundary. Exact contract types and bounded
    built-in strings prevent hostile subclasses or arbitrary __str__ methods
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
        if (
            type(result.output) is not str
            or not result.output.strip()
            or type(result.task_id) is not str
            or result.task_id not in expected
            or result.task_id in seen
        ):
            return _invalid("subtask_result_identity_invalid", tuple(evidence))
        try:
            if len(result.output.encode("utf-8")) > 1_048_576:
                return _invalid("malformed_subtask_result", tuple(evidence))
        except UnicodeEncodeError:
            return _invalid("malformed_subtask_result", tuple(evidence))
        if result.status != "completed":
            return _invalid("subtask_incomplete", tuple(evidence))
        verification = result.verification
        verified = (
            type(verification) is VerificationResult
            and verification.is_well_formed()
            and verification.valid
            and verification.stage == "agent_result"
        )
        evidence.append(SubtaskEvidence(result.task_id, result.agent_id, result.output, verified))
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
