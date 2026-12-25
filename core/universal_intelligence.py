"""Bounded Universal Intelligence Fabric contracts.

The fabric is domain-neutral: specialists produce evidence-bearing proposals;
verification decides whether a proposal is eligible for trusted commitment.
Specialists never receive authorization or state-commit authority here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping
from types import MappingProxyType


def _unit_interval(value: object) -> bool:
    # bool is an int subclass but is not a meaningful confidence/strength.
    if type(value) not in (int, float):
        return False
    try:
        return 0 <= value <= 1
    except (TypeError, ValueError, OverflowError):
        return False

from .contracts import TaskSpec, VerificationResult
from .canonical_digest import canonical_sha256
from .verifier_attestation import VerifierAttestation, VerifierTrustStore


def _canonical_task(task: object, *, text_input: bool = False) -> bool:
    """Reject derived contracts and hostile scalar fields before UIF access."""
    if type(task) is not TaskSpec:
        return False
    if any(
        type(getattr(task, field_name)) is not str
        for field_name in ("task_id", "task_type", "objective", "risk_class", "execution_id")
    ):
        return False
    if type(task.verification_requirements) is not tuple or any(
        type(item) is not str for item in task.verification_requirements
    ):
        return False
    if text_input and task.input is not None and type(task.input) is not str:
        return False
    return TaskSpec.is_well_formed(task)


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    source: str
    claim: str
    strength: float = 0.0

    def is_well_formed(self) -> bool:
        return (
            type(self.evidence_id) is str and bool(self.evidence_id.strip())
            and type(self.source) is str and bool(self.source.strip())
            and type(self.claim) is str and bool(self.claim.strip())
            and _unit_interval(self.strength)
        )


@dataclass(frozen=True)
class DomainAssessment:
    domain: str
    conclusion: str
    evidence: tuple[Evidence, ...] = ()
    confidence: float = 0.0
    uncertainty: float = 1.0
    contradictions: tuple[str, ...] = ()
    risk_level: str = "normal"
    strategy: str = "standard"

    def is_well_formed(self) -> bool:
        return (
            type(self.domain) is str and bool(self.domain.strip())
            and type(self.conclusion) is str and bool(self.conclusion.strip())
            and type(self.evidence) is tuple
            and all(type(item) is Evidence and item.is_well_formed() for item in self.evidence)
            and _unit_interval(self.confidence)
            and _unit_interval(self.uncertainty)
            and type(self.contradictions) is tuple
            and all(type(item) is str and bool(item.strip()) for item in self.contradictions)
            and type(self.risk_level) is str and bool(self.risk_level.strip())
            and type(self.strategy) is str and bool(self.strategy.strip())
        )

@dataclass(frozen=True)
class SpecialistRoute:
    domain: str
    strategy: str
    budget: str
    rationale: str

    def is_well_formed(self) -> bool:
        return (
            type(self.domain) is str and bool(self.domain.strip())
            and type(self.strategy) is str and bool(self.strategy.strip())
            and type(self.budget) is str and bool(self.budget.strip())
            and type(self.rationale) is str and bool(self.rationale.strip())
        )

    @property
    def route_id(self) -> str:
        """Stable digest of routing semantics, excluding explanatory rationale."""
        if not self.is_well_formed():
            raise ValueError("invalid_specialist_route")
        return canonical_sha256({
            "schema": "noryx7/specialist-route/v1",
            "domain": self.domain,
            "strategy": self.strategy,
            "budget": self.budget,
        })


@dataclass(frozen=True)
class FabricResult:
    task_id: str
    assessments: tuple[DomainAssessment, ...]
    evidence_coverage: float
    contradiction: bool
    commit_eligible: bool
    verification: VerificationResult
    metadata: Mapping[str, Any] = field(default_factory=dict)


def independent_verification_binding(task: TaskSpec, assessments: tuple[DomainAssessment, ...]) -> tuple[str, str]:
    """Return canonical task/assessment digests an independent verdict must echo.

    A verifier verdict is admissible only for the exact task and exact evidence
    batch supplied to that verifier invocation. The digest is a freshness and
    binding check, not a signature or proof of verifier independence.
    """
    if not _canonical_task(task) or type(assessments) is not tuple:
        raise ValueError("independent_verification_input_invalid")
    task_digest = canonical_sha256({
        "schema": "noryx7/uif-task/v1",
        "task_id": task.task_id,
        "task_type": task.task_type,
        "objective": task.objective,
        "input": task.input,
        "constraints": task.constraints,
        "verification_requirements": task.verification_requirements,
        "risk_class": task.risk_class,
        "execution_id": task.execution_id,
    })
    assessment_payload = []
    for item in assessments:
        if type(item) is not DomainAssessment or not item.is_well_formed():
            raise ValueError("independent_verification_input_invalid")
        assessment_payload.append({
            "domain": item.domain,
            "conclusion": item.conclusion,
            "evidence": tuple({
                "evidence_id": evidence.evidence_id,
                "source": evidence.source,
                "claim": evidence.claim,
                "strength": evidence.strength,
            } for evidence in item.evidence),
            "confidence": item.confidence,
            "uncertainty": item.uncertainty,
            "contradictions": item.contradictions,
            "risk_level": item.risk_level,
            "strategy": item.strategy,
        })
    assessment_digest = canonical_sha256({
        "schema": "noryx7/uif-assessments/v1",
        "assessments": tuple(assessment_payload),
    })
    return (f"task_sha256={task_digest}", f"assessments_sha256={assessment_digest}")


class UniversalIntelligenceFabric:
    """Coordinate bounded domain assessment and deterministic specialist routing."""

    RISK_RANK = MappingProxyType({"normal": 0, "sensitive": 1, "high": 2})

    STRATEGIES = ("pythagorean", "apollonian", "eurelian")
    BUDGETS = ("reflex", "standard", "deep", "specialist", "multi_agent", "simulation", "independent_verification")
    DOMAINS = (
        "software_engineering",
        "architecture_engineering",
        "legal_intelligence",
        "medical_evidence",
        "scientific_research",
        "finance_economics",
        "general_reasoning",
    )
    _DOMAIN_KEYWORDS = {
        "software_engineering": ("code", "coding", "program", "python", "javascript", "bug", "test", "api", "repository", "software"),
        "architecture_engineering": ("architecture", "system design", "distributed", "infrastructure", "hardware", "network", "scalability"),
        "legal_intelligence": ("law", "legal", "contract", "regulation", "compliance", "court", "statute"),
        "medical_evidence": ("medical", "medicine", "clinical", "diagnosis", "symptom", "treatment", "drug"),
        "scientific_research": ("science", "research", "experiment", "hypothesis", "paper", "physics", "chemistry", "biology"),
        "finance_economics": ("finance", "financial", "investment", "economy", "economics", "market", "stock", "budget", "revenue"),
    }

    def __init__(
        self, *, independent_verifier=None,
        independent_attestation_provider=None,
        verifier_trust_store: VerifierTrustStore | None = None,
    ) -> None:
        if independent_verifier is not None and not callable(independent_verifier):
            raise TypeError("independent_verifier_must_be_callable")
        if independent_attestation_provider is not None and not callable(independent_attestation_provider):
            raise TypeError("independent_attestation_provider_must_be_callable")
        if (independent_attestation_provider is None) != (verifier_trust_store is None):
            raise ValueError("verifier_attestation_provider_and_trust_store_required_together")
        if verifier_trust_store is not None and type(verifier_trust_store) is not VerifierTrustStore:
            raise TypeError("invalid_verifier_trust_store")
        self.independent_verifier = independent_verifier
        self.independent_attestation_provider = independent_attestation_provider
        self.verifier_trust_store = verifier_trust_store

    def route(self, task: TaskSpec) -> SpecialistRoute:
        """Select a bounded cognitive route; this changes cognition, never authority."""
        # A TaskSpec subclass can override validation or field access. Routing
        # consumes untrusted task data, so only the canonical contract is admitted.
        if not _canonical_task(task, text_input=True):
            raise ValueError("invalid_task")
        if task.risk_class not in self.RISK_RANK:
            raise ValueError("unsupported_task_risk_class")
        objective = task.objective.lower()
        task_input = (task.input or "").lower()
        text = f"{task.task_type} {task.objective} {task.input or ''}".lower()
        domain = "general_reasoning"
        best_score = 0
        for candidate, keywords in self._DOMAIN_KEYWORDS.items():
            # The objective is the primary semantic signal; input is supporting
            # context. This prevents generic context such as "analyze the code"
            # from overriding an explicit domain named in the user's objective.
            objective_score = sum(1 for keyword in keywords if keyword in objective)
            input_score = sum(1 for keyword in keywords if keyword in task_input)
            score = objective_score * 3 + input_score
            if score > best_score:
                best_score, domain = score, candidate
        if task.risk_class == "high":
            budget = "independent_verification"
            strategy = "eurelian"
        elif domain != "general_reasoning":
            budget = "specialist"
            strategy = ("pythagorean", "apollonian", "eurelian")[best_score % 3]
        elif len(text) > 600:
            budget = "deep"
            strategy = "apollonian"
        else:
            budget = "standard"
            strategy = "standard"
        return SpecialistRoute(domain, strategy, budget, f"deterministic objective/context/risk routing; domain_score={best_score}")

    def assess(self, task: TaskSpec, assessments: tuple[DomainAssessment, ...], *, budget: str = "standard", recovery_epoch: int | None = None) -> FabricResult:
        if not _canonical_task(task):
            return self._rejected("", "invalid_task")
        if task.risk_class not in self.RISK_RANK:
            return self._rejected(task.task_id, "unsupported_task_risk_class")
        if type(assessments) is not tuple or not assessments:
            return self._rejected(task.task_id, "no_domain_assessments")
        if type(budget) is not str or budget not in self.BUDGETS:
            return self._rejected(task.task_id, "invalid_cognitive_budget")
        if any(type(item) is not DomainAssessment or not item.is_well_formed() for item in assessments):
            return self._rejected(task.task_id, "malformed_domain_assessment")
        if any(item.risk_level not in self.RISK_RANK for item in assessments):
            return self._rejected(task.task_id, "unsupported_assessment_risk_class")
        task_risk_rank = self.RISK_RANK[task.risk_class]
        if any(self.RISK_RANK[item.risk_level] < task_risk_rank for item in assessments):
            return self._rejected(task.task_id, "assessment_risk_downgrade")
        effective_risk = max(
            (task.risk_class, *(item.risk_level for item in assessments)),
            key=self.RISK_RANK.__getitem__,
        )
        domains = [item.domain for item in assessments]
        if len(domains) != len(set(domains)):
            return self._rejected(task.task_id, "duplicate_domain_assessment")
        allowed_strategies = set(self.STRATEGIES) | {"standard"}
        strategies = {item.strategy for item in assessments}
        if not strategies.issubset(allowed_strategies):
            return self._rejected(task.task_id, "invalid_cognitive_strategy")
        evidence_items = [item for assessment in assessments for item in assessment.evidence]
        coverage = 0.0 if not evidence_items else sum(float(item.strength) for item in evidence_items) / len(evidence_items)
        contradiction = any(bool(item.contradictions) for item in assessments)
        high_risk = self.RISK_RANK[effective_risk] >= self.RISK_RANK["high"]
        high_uncertainty = any(float(item.uncertainty) > 0.5 for item in assessments)
        authenticated = False
        if contradiction:
            verification = VerificationResult(False, "universal_intelligence", "contradiction_or_uncertainty", (f"evidence_coverage={coverage:.3f}", f"budget={budget}", f"risk_high={high_risk}"))
        elif self.independent_attestation_provider is not None:
            try:
                expected_binding = independent_verification_binding(task, assessments)
                task_digest = expected_binding[0].split("=", 1)[1]
                assessments_digest = expected_binding[1].split("=", 1)[1]
                attestation = self.independent_attestation_provider(task, assessments, recovery_epoch)
                authenticated = (
                    type(recovery_epoch) is int and recovery_epoch >= 0
                    and type(attestation) is VerifierAttestation
                    and self.verifier_trust_store.verify(
                        attestation,
                        task_sha256=task_digest,
                        assessments_sha256=assessments_digest,
                        execution_id=task.execution_id,
                        recovery_epoch=recovery_epoch,
                    )
                )
            except Exception:
                authenticated = False
            if authenticated:
                verification = VerificationResult(
                    True, "universal_intelligence",
                    "signed_independent_semantic_verification_ok",
                    (f"evidence_coverage={coverage:.3f}", f"budget={budget}",
                     f"risk_high={high_risk}", f"high_uncertainty={high_uncertainty}",
                     f"verifier_id={attestation.verifier_id}",
                     f"verifier_key_id={attestation.key_id}",
                     f"verifier_key_version={attestation.key_version}"),
                )
            else:
                verification = VerificationResult(
                    False, "universal_intelligence",
                    "signed_independent_semantic_verification_failed",
                    (f"evidence_coverage={coverage:.3f}", f"budget={budget}",
                     f"risk_high={high_risk}", f"high_uncertainty={high_uncertainty}"),
                )
        elif self.independent_verifier is None:
            # Local confidence/evidence values are descriptive, never semantic
            # proof. Without an explicitly supplied verifier, remain fail-closed.
            verification = VerificationResult(
                False, "universal_intelligence", "independent_verifier_unavailable",
                (f"evidence_coverage={coverage:.3f}", f"budget={budget}",
                 f"high_uncertainty={high_uncertainty}", "calibration=unavailable"),
            )
        else:
            # Legacy callbacks may still produce a semantic assessment for
            # compatibility, but their unsigned result never grants commit authority.
            try:
                expected_binding = independent_verification_binding(task, assessments)
                independent_check = self.independent_verifier(task, assessments)
            except Exception:
                expected_binding = None
                independent_check = None
            if (
                expected_binding is not None
                and type(independent_check) is VerificationResult
                and VerificationResult.is_well_formed(independent_check)
                and independent_check.valid is True
                and independent_check.stage == "independent_semantic_verification"
                and type(independent_check.details) is tuple
                and all(type(item) is str for item in independent_check.details)
                and all(item in independent_check.details for item in expected_binding)
            ):
                verification = VerificationResult(
                    True, "universal_intelligence",
                    "independent_semantic_verification_unattested",
                    (f"evidence_coverage={coverage:.3f}", f"budget={budget}",
                     f"risk_high={high_risk}", f"high_uncertainty={high_uncertainty}"),
                )
            else:
                verification = VerificationResult(
                    False, "universal_intelligence",
                    "independent_semantic_verification_failed",
                    (f"evidence_coverage={coverage:.3f}", f"budget={budget}",
                     f"risk_high={high_risk}", f"high_uncertainty={high_uncertainty}"),
                )
        eligible = bool(verification.valid and not high_risk and authenticated)
        metadata = {
            "budget": budget,
            "domains": tuple(domains),
            "calibration_status": "signed_independent_verified" if authenticated else ("legacy_unattested" if verification.valid else "uncalibrated"),
            "high_uncertainty": high_uncertainty,
            "effective_risk": effective_risk,
        }
        return FabricResult(task.task_id, assessments, coverage, contradiction, eligible, verification, metadata)

    @staticmethod
    def _rejected(task_id: str, reason: str) -> FabricResult:
        verification = VerificationResult(False, "universal_intelligence", reason)
        return FabricResult(task_id, (), 0.0, False, False, verification, {})
