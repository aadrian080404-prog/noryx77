from core.contracts import TaskSpec
from core.universal_intelligence import DomainAssessment, Evidence, UniversalIntelligenceFabric, independent_verification_binding
from core.contracts import AgentResult, VerificationResult


def task():
    return TaskSpec(
        task_id="uif-task",
        task_type="research",
        objective="evaluate a bounded question",
        input="question",
        constraints={},
        verification_requirements=("universal_intelligence",),
        risk_class="normal",
        execution_id="uif-exec",
    )


def evidence():
    return (Evidence("e1", "source-a", "supported claim", 0.9),)


def test_fabric_accepts_verified_low_uncertainty_assessment():
    result = UniversalIntelligenceFabric().assess(
        task(),
        (DomainAssessment("scientific", "bounded conclusion", evidence(), 0.9, 0.1, (), "normal", "pythagorean"),),
        budget="specialist",
    )
    assert not result.verification.valid
    assert result.verification.reason == "independent_verifier_unavailable"
    assert not result.commit_eligible
    assert result.evidence_coverage == 0.9
    assert result.metadata["calibration_status"] == "uncalibrated"


def test_fabric_blocks_contradiction_from_trusted_commit():
    result = UniversalIntelligenceFabric().assess(
        task(), (DomainAssessment("legal", "contested conclusion", evidence(), 0.8, 0.2, ("source conflict",), "normal", "apollonian"),),
    )
    assert not result.verification.valid
    assert result.contradiction
    assert not result.commit_eligible


def test_fabric_blocks_high_uncertainty():
    result = UniversalIntelligenceFabric().assess(
        task(), (DomainAssessment("finance", "scenario", evidence(), 0.4, 0.8, (), "normal", "eurelian"),),
    )
    assert not result.verification.valid
    assert not result.commit_eligible


def test_fabric_rejects_malformed_assessment_and_invalid_budget():
    fabric = UniversalIntelligenceFabric()
    malformed = fabric.assess(task(), (object(),))
    assert not malformed.verification.valid
    assert malformed.verification.reason == "malformed_domain_assessment"

    invalid_budget = fabric.assess(task(), (DomainAssessment("science", "ok", evidence(), 0.8, 0.1),), budget="unbounded")
    assert not invalid_budget.verification.valid
    assert invalid_budget.verification.reason == "invalid_cognitive_budget"


def test_specialists_have_no_authorization_or_commit_surface():
    assert not hasattr(DomainAssessment, "authorize")
    assert not hasattr(DomainAssessment, "commit")
    assert not hasattr(UniversalIntelligenceFabric, "authorize")


def test_legacy_plain_verifier_result_is_unattested_and_cannot_authorize_commit():
    called = []

    def verifier(_task, _assessments):
        called.append(True)
        return VerificationResult(True, "independent_semantic_verification", "independent_check_passed", independent_verification_binding(_task, _assessments))

    result = UniversalIntelligenceFabric(independent_verifier=verifier).assess(
        task(),
        (DomainAssessment("scientific", "bounded conclusion", evidence(), 0.9, 0.1, (), "normal", "pythagorean"),),
        budget="specialist",
    )
    assert result.verification.valid
    assert result.verification.reason == "independent_semantic_verification_unattested"
    assert not result.commit_eligible
    assert result.metadata["calibration_status"] == "legacy_unattested"
    assert called == [True]


def test_legacy_verifier_cannot_clear_high_uncertainty_for_commit_without_signed_attestation():
    observed = {}

    def verifier(_task, assessments):
        observed["uncertainty"] = assessments[0].uncertainty
        return VerificationResult(
            True, "independent_semantic_verification", "external_uncertainty_reviewed",
            independent_verification_binding(_task, assessments),
        )

    result = UniversalIntelligenceFabric(independent_verifier=verifier).assess(
        task(),
        (DomainAssessment("scientific", "uncertain conclusion", evidence(), 0.1, 0.95, (), "normal", "eurelian"),),
    )
    assert observed["uncertainty"] == 0.95
    assert result.verification.valid
    assert result.verification.reason == "independent_semantic_verification_unattested"
    assert not result.commit_eligible
    assert result.metadata["calibration_status"] == "legacy_unattested"
    assert result.metadata["high_uncertainty"] is True



def test_signed_verifier_attestation_is_required_for_uif_commit_eligibility():
    from dataclasses import replace
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from core.verifier_attestation import VerifierAttestation, VerifierKey, VerifierTrustStore

    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key = VerifierKey("independent-lab", "uif-key", 1, public)
    now = 1_800_000_000
    trust = VerifierTrustStore((key,), clock=lambda: now)

    def provider(current_task, assessments, recovery_epoch):
        binding = independent_verification_binding(current_task, assessments)
        task_digest = binding[0].split("=", 1)[1]
        assessments_digest = binding[1].split("=", 1)[1]
        unsigned = VerifierAttestation(
            "independent-lab", "uif-key", 1,
            task_digest, assessments_digest, current_task.execution_id, recovery_epoch,
            now - 5, now + 60, True, b"\x00" * 64,
        )
        return replace(unsigned, signature=private.sign(unsigned.statement()))

    current_task = task()
    current_assessments = (
        DomainAssessment("scientific", "bounded conclusion", evidence(), 0.9, 0.1, (), "normal", "pythagorean"),
    )
    probe = provider(current_task, current_assessments, 0)
    binding = independent_verification_binding(current_task, current_assessments)
    assert probe.is_well_formed()
    assert probe.task_sha256 == binding[0].split("=", 1)[1]
    assert probe.assessments_sha256 == binding[1].split("=", 1)[1]
    assert probe.execution_id == current_task.execution_id
    assert probe.recovery_epoch == 0
    assert probe.verdict is True
    assert probe.expires_at - probe.issued_at <= 300
    assert probe.issued_at <= now + 30
    assert now < probe.expires_at
    assert trust.verify(
        probe,
        task_sha256=binding[0].split("=", 1)[1],
        assessments_sha256=binding[1].split("=", 1)[1],
        execution_id=current_task.execution_id,
        recovery_epoch=0,
    )
    result = UniversalIntelligenceFabric(
        independent_attestation_provider=provider,
        verifier_trust_store=trust,
    ).assess(
        current_task, current_assessments,
        budget="specialist", recovery_epoch=0,
    )
    assert result.verification.valid
    assert result.verification.reason == "signed_independent_semantic_verification_ok"
    assert result.commit_eligible
    assert result.metadata["calibration_status"] == "signed_independent_verified"


def test_signed_verifier_attestation_rejects_assessment_digest_substitution():
    from dataclasses import replace
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from core.verifier_attestation import VerifierAttestation, VerifierKey, VerifierTrustStore

    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key = VerifierKey("independent-lab", "uif-key", 1, public)
    now = 1_800_000_000
    trust = VerifierTrustStore((key,), clock=lambda: now)

    def provider(current_task, assessments, recovery_epoch):
        binding = independent_verification_binding(current_task, assessments)
        unsigned = VerifierAttestation(
            "independent-lab", "uif-key", 1,
            binding[0].split("=", 1)[1], "0" * 64,
            current_task.execution_id, recovery_epoch, now - 5, now + 60, True,
            b"\x00" * 64,
        )
        return replace(unsigned, signature=private.sign(unsigned.statement()))

    result = UniversalIntelligenceFabric(
        independent_attestation_provider=provider,
        verifier_trust_store=trust,
    ).assess(
        task(),
        (DomainAssessment("scientific", "bounded conclusion", evidence(), 0.9, 0.1, (), "normal", "pythagorean"),),
        recovery_epoch=0,
    )
    assert not result.verification.valid
    assert result.verification.reason == "signed_independent_semantic_verification_failed"
    assert not result.commit_eligible

def test_fabric_rejects_untrusted_or_wrong_stage_verifier_result():
    def wrong_stage(_task, _assessments):
        return VerificationResult(True, "hypersynth_result", "not_independent")

    result = UniversalIntelligenceFabric(independent_verifier=wrong_stage).assess(
        task(),
        (DomainAssessment("scientific", "bounded conclusion", evidence(), 0.9, 0.1, (), "normal", "pythagorean"),),
        budget="specialist",
    )
    assert not result.commit_eligible
    assert result.verification.reason == "independent_semantic_verification_failed"



def test_specialist_route_has_stable_semantic_route_id():
    from core.universal_intelligence import SpecialistRoute

    first = SpecialistRoute("software_engineering", "eurelian", "specialist", "rationale A")
    same_route = SpecialistRoute("software_engineering", "eurelian", "specialist", "rationale B")
    changed_route = SpecialistRoute("software_engineering", "apollonian", "specialist", "rationale A")

    assert first.route_id == same_route.route_id
    assert first.route_id != changed_route.route_id
    assert len(first.route_id) == 64


def test_malformed_specialist_route_cannot_be_identified():
    import pytest
    from core.universal_intelligence import SpecialistRoute

    with pytest.raises(ValueError, match="invalid_specialist_route"):
        _ = SpecialistRoute("", "eurelian", "specialist", "reason").route_id


def test_specialist_route_rejects_hostile_string_subclasses():
    import pytest
    from core.universal_intelligence import SpecialistRoute

    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("untrusted_route_method_called")

    route = SpecialistRoute(
        HostileString("software_engineering"),
        "eurelian",
        "specialist",
        "reason",
    )
    assert not route.is_well_formed()
    with pytest.raises(ValueError, match="invalid_specialist_route"):
        _ = route.route_id


def test_evidence_rejects_noncanonical_strength_values():
    import pytest

    for value in (True, False, float("nan"), float("inf"), float("-inf"), 10 ** 1000, "0.9", None):
        item = Evidence("e-invalid", "source-a", "claim", value)
        assert not item.is_well_formed(), repr(value)


def test_domain_assessment_rejects_noncanonical_confidence_and_uncertainty():
    for field, value in (
        ("confidence", True),
        ("confidence", float("nan")),
        ("confidence", float("inf")),
        ("confidence", 10 ** 1000),
        ("uncertainty", False),
        ("uncertainty", float("nan")),
        ("uncertainty", float("-inf")),
        ("uncertainty", "0.2"),
    ):
        values = {
            "domain": "science",
            "conclusion": "bounded",
            "evidence": evidence(),
            "confidence": 0.5,
            "uncertainty": 0.2,
        }
        values[field] = value
        assert not DomainAssessment(**values).is_well_formed()


def test_domain_assessment_rejects_derived_evidence_and_noncanonical_collections():
    class DerivedEvidence(Evidence):
        pass

    derived = DerivedEvidence("e1", "source-a", "claim", 0.9)
    assert not DomainAssessment(
        "science", "bounded", (derived,), 0.9, 0.1,
    ).is_well_formed()
    assert not DomainAssessment(
        "science", "bounded", list(evidence()), 0.9, 0.1,
    ).is_well_formed()


def test_fabric_rejects_derived_assessment_even_when_override_claims_valid():
    class ForgedAssessment(DomainAssessment):
        def is_well_formed(self):
            return True

    result = UniversalIntelligenceFabric().assess(
        task(),
        (ForgedAssessment("science", "forged", (), 0.9, 0.1),),
    )
    assert not result.commit_eligible
    assert result.verification.reason == "malformed_domain_assessment"


def test_fabric_rejects_noncanonical_budget_type():
    class HostileString(str):
        def __eq__(self, other):
            raise AssertionError("untrusted_budget_comparison")

    result = UniversalIntelligenceFabric().assess(
        task(), (DomainAssessment("science", "bounded", evidence(), 0.9, 0.1),),
        budget=HostileString("specialist"),
    )
    assert not result.commit_eligible
    assert result.verification.reason == "invalid_cognitive_budget"



def test_fabric_rejects_derived_verification_result_even_when_override_claims_valid():
    class ForgedVerificationResult(VerificationResult):
        def is_well_formed(self):
            return True

    def forged_verifier(_task, _assessments):
        return ForgedVerificationResult(
            True, "independent_semantic_verification", "forged_override",
        )

    result = UniversalIntelligenceFabric(independent_verifier=forged_verifier).assess(
        task(),
        (DomainAssessment("scientific", "bounded conclusion", evidence(), 0.9, 0.1),),
    )
    assert not result.commit_eligible
    assert result.verification.reason == "independent_semantic_verification_failed"


def test_route_rejects_derived_task_even_when_override_claims_valid():
    import pytest

    class ForgedTask(TaskSpec):
        def is_well_formed(self):
            return True

    forged = ForgedTask(
        task_id="uif-task", task_type="research", objective="bounded question",
        input="question", constraints={},
        verification_requirements=("universal_intelligence",),
        risk_class="normal", execution_id="uif-exec",
    )
    with pytest.raises(ValueError, match="invalid_task"):
        UniversalIntelligenceFabric().route(forged)



def test_route_rejects_non_text_input_before_semantic_routing():
    import pytest

    malformed = TaskSpec(
        task_id="uif-task", task_type="research", objective="bounded question",
        input={"prompt": "question"}, constraints={},
        verification_requirements=("universal_intelligence",),
        risk_class="normal", execution_id="uif-exec",
    )
    with pytest.raises(ValueError, match="invalid_task"):
        UniversalIntelligenceFabric().route(malformed)


def test_route_rejects_hostile_task_scalar_subclasses():
    import pytest

    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("hostile_task_method_called")

    malformed = TaskSpec(
        task_id="uif-task", task_type="research", objective=HostileString("question"),
        input="question", constraints={},
        verification_requirements=("universal_intelligence",),
        risk_class="normal", execution_id="uif-exec",
    )
    with pytest.raises(ValueError, match="invalid_task"):
        UniversalIntelligenceFabric().route(malformed)



def test_verification_result_rejects_derived_and_hostile_fields():
    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("hostile_verification_string_method_called")

    assert not VerificationResult(True, HostileString("runtime_result"), "").is_well_formed()
    assert not VerificationResult(True, "runtime_result", HostileString("reason")).is_well_formed()
    assert not VerificationResult(True, "runtime_result", "", (HostileString("detail"),)).is_well_formed()
    assert not VerificationResult(True, "runtime_result", "", ["detail"]).is_well_formed()
    assert not VerificationResult(1, "runtime_result", "").is_well_formed()


def test_agent_result_rejects_forged_verification_subclass():
    class ForgedVerificationResult(VerificationResult):
        def is_well_formed(self):
            return True

    result = AgentResult(
        agent_id="agent-1",
        task_id="task-1",
        status="completed",
        output={"answer": "result"},
        verification=ForgedVerificationResult(
            True, "runtime_result", "forged_override",
        ),
        execution_id="execution-1",
    )
    assert not result.is_well_formed()


def test_agent_result_rejects_malformed_canonical_verification():
    malformed = VerificationResult(
        True, "runtime_result", "", ("valid", 7),
    )
    result = AgentResult(
        agent_id="agent-1",
        task_id="task-1",
        status="completed",
        output={"answer": "result"},
        verification=malformed,
        execution_id="execution-1",
    )
    assert not result.is_well_formed()


def test_agent_result_accepts_well_formed_canonical_verification():
    result = AgentResult(
        agent_id="agent-1",
        task_id="task-1",
        status="completed",
        output={"answer": "result"},
        verification=VerificationResult(
            True, "runtime_result", "independent_boundary_checked",
        ),
        execution_id="execution-1",
    )
    assert result.is_well_formed()



def test_agent_result_rejects_derived_identity_text_without_invoking_overrides():
    class HostileText(str):
        def strip(self):
            raise AssertionError("untrusted string override must not execute")

    verification = VerificationResult(True, "runtime_result", "verified")
    for field in ("agent_id", "task_id", "status", "execution_id"):
        values = {
            "agent_id": "agent-1",
            "task_id": "task-1",
            "status": "completed",
            "execution_id": "execution-1",
        }
        values[field] = HostileText(values[field])
        result = AgentResult(
            **values,
            output={"answer": "result"},
            verification=verification,
        )
        assert not result.is_well_formed()


def test_agent_result_rejects_malformed_unicode_identity_text():
    verification = VerificationResult(True, "runtime_result", "verified")
    for field in ("agent_id", "task_id", "status", "execution_id"):
        values = {
            "agent_id": "agent-1",
            "task_id": "task-1",
            "status": "completed",
            "execution_id": "execution-1",
        }
        values[field] = "invalid-" + chr(0xD800)
        result = AgentResult(
            **values,
            output={"answer": "result"},
            verification=verification,
        )
        assert not result.is_well_formed()


def test_independent_verifier_verdict_cannot_be_replayed_for_another_task():
    first_task = task()
    first_assessments = (
        DomainAssessment("scientific", "conclusion A", evidence(), 0.9, 0.1),
    )
    stale_details = independent_verification_binding(first_task, first_assessments)

    def stale_verifier(_task, _assessments):
        return VerificationResult(
            True, "independent_semantic_verification", "stale_verdict", stale_details,
        )

    second_task = TaskSpec(
        "different-task", "research", "different objective", "different input",
        {}, (), "normal", "different-execution",
    )
    result = UniversalIntelligenceFabric(independent_verifier=stale_verifier).assess(
        second_task,
        first_assessments,
    )
    assert not result.commit_eligible
    assert result.verification.reason == "independent_semantic_verification_failed"


def test_independent_verifier_must_bind_exact_evidence_batch():
    original = (
        DomainAssessment("scientific", "conclusion A", evidence(), 0.9, 0.1),
    )
    substituted = (
        DomainAssessment("scientific", "conclusion B", evidence(), 0.9, 0.1),
    )
    stale_details = independent_verification_binding(task(), original)

    def stale_verifier(_task, _assessments):
        return VerificationResult(
            True, "independent_semantic_verification", "stale_evidence", stale_details,
        )

    result = UniversalIntelligenceFabric(independent_verifier=stale_verifier).assess(
        task(), substituted,
    )
    assert not result.commit_eligible
    assert result.verification.reason == "independent_semantic_verification_failed"
def test_assessment_cannot_downgrade_task_risk_before_independent_verification():
    from dataclasses import replace

    calls = []
    def independent_verifier(current_task, assessments):
        calls.append((current_task, assessments))
        return VerificationResult(
            True, "independent_semantic_verification", "must_not_be_reached",
            independent_verification_binding(current_task, assessments),
        )

    fabric = UniversalIntelligenceFabric(independent_verifier=independent_verifier)
    normal_assessment = (
        DomainAssessment("software", "apparently normal", evidence(), 0.9, 0.1, (), "normal", "pythagorean"),
    )
    for risk_class in ("sensitive", "high"):
        elevated_task = replace(task(), risk_class=risk_class)
        result = fabric.assess(elevated_task, normal_assessment, budget="independent_verification", recovery_epoch=0)
        assert result.verification.reason == "assessment_risk_downgrade"
        assert result.commit_eligible is False
        assert calls == []


def test_assessment_risk_can_escalate_but_never_lower_task_risk():
    from dataclasses import replace
    sensitive_task = replace(task(), risk_class="sensitive")
    escalated = (
        DomainAssessment("software", "elevated risk", evidence(), 0.8, 0.2, (), "high", "eurelian"),
    )
    result = UniversalIntelligenceFabric().assess(sensitive_task, escalated)
    assert result.verification.reason == "independent_verifier_unavailable"
    assert result.metadata["effective_risk"] == "high"
    assert result.commit_eligible is False


def test_uif_rejects_unsupported_risk_vocabulary():
    from dataclasses import replace
    unsupported_task = replace(task(), risk_class="critical")
    result = UniversalIntelligenceFabric().assess(
        unsupported_task,
        (DomainAssessment("software", "claim", evidence(), 0.5, 0.5, (), "critical", "standard"),),
    )
    assert result.verification.reason == "unsupported_task_risk_class"
    assert result.commit_eligible is False

def test_uif_risk_order_is_immutable():
    import pytest
    with pytest.raises(TypeError):
        UniversalIntelligenceFabric.RISK_RANK["normal"] = 99
