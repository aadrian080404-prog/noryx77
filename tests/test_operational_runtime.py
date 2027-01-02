from core.contracts import TaskSpec
from core.operational_runtime import OperationalNORYXRuntime
from noryx7_runtime.model_fabric import ModelFabric


class FakeOperationalModel:
    name = "fake-operational"
    capabilities = frozenset({"text"})
    cost_per_call = 0.0
    expected_latency_ms = 1.0

    def generate(self, prompt, *, tools=()):
        if "Begin the response with exactly APPROVE or REJECT" in prompt:
            return "APPROVE: the proposal is internally consistent; no external execution is claimed."
        if "Reconcile the Primary proposal with the Secondary critique" in prompt:
            return "RECONCILED: proposal retained after secondary cross-check."
        return "PRIMARY PROPOSAL: bounded answer produced for the requested task."


def test_operational_runtime_starts_primary_and_secondary_online():
    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-test")
    runtime = OperationalNORYXRuntime(model_fabric=fabric)
    statuses = runtime.agent_runtime.status()
    assert {item.agent_id for item in statuses} >= {"noryx7-llm", "noryx7-secondary"}
    assert all(item.state == "ONLINE" for item in statuses)
    assert runtime.agent_runtime.online is True


def test_operational_runtime_executes_primary_secondary_primary_through_tool_mesh():
    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-e2e")
    runtime = OperationalNORYXRuntime(model_fabric=fabric)
    task = TaskSpec(
        task_id="operational-e2e-task",
        task_type="conversation",
        objective="Produce a bounded answer and cross-check it with the secondary agent.",
        input="test",
        constraints={},
        verification_requirements=("agent_result",),
        risk_class="normal",
        execution_id="execution-operational-e2e",
    )
    result = runtime.run_hypersynth(task)
    # The agents may complete their bounded collaboration, but their local
    # structural checks are not independent semantic proof or calibrated evidence.
    assert result["status"] == "completed_uncommitted"
    assert result["phase"] == "verification"
    assert result["state_commit"] is None
    assert result["memory_persisted"] is False
    assert result["execution_id"] == task.execution_id
    assert result["universal_intelligence"].commit_eligible is False
    assert result["universal_intelligence"].assessments[0].uncertainty == 1.0
    events = runtime.audit.snapshot()
    assert any(event.get("event") == "agent_collaboration_completed" for event in events)
    assessed = next(event for event in events if event.get("event") == "universal_intelligence_assessed")
    assert assessed["evidence_provenance"] == "structural_only_uncalibrated"
    assert runtime.agent_runtime.online is True


def test_operational_runtime_close_stops_agents_and_closes_encrypted_journal(tmp_path):
    import pytest
    from core.crypto import AuthenticatedCipher, InMemoryKeyProvider

    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-close")
    journal_path = str(tmp_path / "operational-state.db")
    runtime = OperationalNORYXRuntime(
        model_fabric=fabric,
        state_journal_path=journal_path,
        state_journal_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"journal-key": b"j" * 32})
        ),
        state_journal_key_id="journal-key",
    )
    runtime.close()
    assert runtime.agent_runtime.online is False
    with pytest.raises(RuntimeError, match="state_journal_closed"):
        runtime.state_journal.recover()


def test_operational_runtime_can_require_durable_skill_qualification_before_dispatch(tmp_path):
    from core.skill_qualification import SkillQualificationRegistry

    qualifications = SkillQualificationRegistry(
        sqlite_path=str(tmp_path / "agent-qualifications.sqlite"),
        authorize_approver=lambda actor, agent, skill, digest: actor == "independent-reviewer",
    )
    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-qualified")
    runtime = OperationalNORYXRuntime(
        model_fabric=fabric,
        qualification_registry=qualifications,
    )
    assert runtime.agent_fabric.qualification_registry is qualifications
    assert runtime.hypersynth.operational_fabric is runtime.agent_fabric
    assert runtime.hypersynth.kernel.operational_fabric is runtime.agent_fabric
    assert runtime.hypersynth.kernel.supervisor is runtime.agent_fabric
    assert runtime.agent_fabric.status()["qualification_enforced"] is True

    task = TaskSpec(
        task_id="unqualified-operational-task",
        task_type="conversation",
        objective="Try dispatch before any agent skill has been qualified.",
        input="test",
        constraints={},
        verification_requirements=("agent_result",),
        risk_class="normal",
        execution_id="unqualified-operational-execution",
    )
    result = runtime.run_hypersynth(task)
    assert result["status"] == "rejected"
    assert result["reason"] == "agent_skill_not_qualified"
    runtime.close()
    qualifications.close()



def test_operational_runtime_requires_encrypted_state_journal_by_default(tmp_path):
    import pytest

    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-strict-journal")
    with pytest.raises(ValueError, match="state_journal_encryption_required"):
        OperationalNORYXRuntime(
            model_fabric=fabric,
            state_journal_path=str(tmp_path / "plaintext-must-not-open.db"),
        )


def test_operational_runtime_wires_encrypted_memory_through_canonical_composition(tmp_path):
    from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
    from core.memory import MemoryItem
    from core.secure_memory import EncryptedMemoryStore

    database = str(tmp_path / "operational-memory.sqlite3")
    key = b"o" * 32

    first = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="operational-memory-first"),
        memory_store_path=database,
        memory_store_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"operational-memory-key": key})
        ),
        memory_store_key_id="operational-memory-key",
    )
    assert type(first.memory) is EncryptedMemoryStore
    item = MemoryItem(
        "operational:execution-1:result",
        {"payload": "encrypted-operational-memory"},
        kind="long_term",
        source="verified-commit",
        importance=0.9,
        execution_id="operational-execution-1",
    )
    first.memory.put(item)
    first.close()

    raw = (tmp_path / "operational-memory.sqlite3").read_bytes()
    assert b"encrypted-operational-memory" not in raw

    second = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="operational-memory-second"),
        memory_store_path=database,
        memory_store_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"operational-memory-key": key})
        ),
        memory_store_key_id="operational-memory-key",
    )
    assert second.memory.get(item.memory_id, execution_id=item.execution_id) == item
    second.close()


def test_operational_runtime_rejects_incomplete_encrypted_memory_configuration(tmp_path):
    import pytest

    with pytest.raises(TypeError, match="memory_store_cipher_required"):
        OperationalNORYXRuntime(
            model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="operational-memory-invalid"),
            memory_store_path=str(tmp_path / "missing-key.sqlite3"),
            memory_store_key_id="missing-cipher",
        )


def test_operational_runtime_protected_profile_requires_qualification_authority():
    import pytest

    with pytest.raises(ValueError, match="qualification_registry_required_for_protected_profile"):
        OperationalNORYXRuntime(
            model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="protected-profile-missing-qualification"),
            require_worker_envelope=True,
        )


def test_operational_runtime_exposes_explicit_protected_worker_profile(tmp_path):
    from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
    from core.skill_qualification import SkillQualificationRegistry
    from core.recovery import RecoveryController

    qualifications = SkillQualificationRegistry(
        sqlite_path=str(tmp_path / "protected-profile-qualifications.sqlite"),
        authorize_approver=lambda actor, agent, skill, digest: actor == "independent-reviewer",
    )
    verifier = lambda task, assessments: None
    recovery = RecoveryController(
        sqlite_path=str(tmp_path / "protected-profile-recovery.sqlite"),
    )
    runtime = OperationalNORYXRuntime(
        recovery_controller=recovery,
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="protected-profile-enabled"),
        qualification_registry=qualifications,
        state_journal_path=str(tmp_path / "protected-state.sqlite"),
        state_journal_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"protected-state-key": b"s" * 32})
        ),
        state_journal_key_id="protected-state-key",
        memory_store_path=str(tmp_path / "protected-memory.sqlite"),
        memory_store_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"protected-memory-key": b"m" * 32})
        ),
        memory_store_key_id="protected-memory-key",
        require_persistent_memory=True,
        independent_verifier=verifier,
        require_worker_envelope=True,
        authorization_secret=b"a" * 32,
    )
    posture = runtime.security_posture()
    assert runtime.hypersynth.require_worker_envelope is True
    assert runtime.hypersynth.kernel.require_worker_envelope is True
    assert runtime.runtime_principal_registry is not runtime.identity_registry
    assert runtime.hypersynth.principal_registry is runtime.runtime_principal_registry
    assert runtime.runtime_principal_registry.is_trusted(runtime.runtime_principal_identity)
    assert runtime.authorization_authority is not None
    assert runtime.authorization_authority.is_bound_to_identity_registry(
        runtime.runtime_principal_registry
    ) is True
    assert runtime.hypersynth.action_gate.authorization is runtime.authorization_authority
    assert posture["authorization_authority_configured"] is True
    assert posture["authorization_authority_registry_bound"] is True
    assert posture["memory_persistence_required"] is True
    assert posture["memory_persistent"] is True
    assert posture["recovery_state_persistent"] is True
    assert posture["recovery_process_local_concurrent_admission_enabled"] is False
    assert posture["state_journal_persistent"] is True
    assert posture["state_journal_encrypted"] is True
    assert posture["independent_verifier_configured"] is True
    runtime.close()
    recovery.close()
    qualifications.close()


def test_operational_runtime_protected_profile_fails_closed_without_durable_evidence_controls():
    import pytest
    from core.skill_qualification import SkillQualificationRegistry

    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "independent-reviewer",
    )
    fabric = ModelFabric([FakeOperationalModel()], runtime_id="protected-profile-incomplete")
    with pytest.raises(ValueError, match="persistent_encrypted_memory_required_for_protected_profile"):
        OperationalNORYXRuntime(
            model_fabric=fabric,
            qualification_registry=qualifications,
            require_worker_envelope=True,
        )
    qualifications.close()



def test_gateway_executes_canonical_operational_runtime_without_falsifying_commit(tmp_path):
    from gateway.runtime_adapter import RuntimeAdapter
    from gateway.server import NoryxGateway

    fabric = ModelFabric([FakeOperationalModel()], runtime_id="gateway-operational-e2e")
    runtime = OperationalNORYXRuntime(model_fabric=fabric)
    gateway = NoryxGateway(
        runtime_adapter=RuntimeAdapter(runtime),
        bootstrap_token="test-bootstrap-token",
        signing_secret="test-session-signing-secret",
    )
    try:
        session = gateway.create_session(
            bootstrap_token="test-bootstrap-token",
            client_id="web-integration-test",
        )
        result = gateway.execute(
            session_token=session["session_token"],
            text="Produce a bounded response through the canonical operational runtime.",
            execution_id="gateway-operational-e2e-execution",
        )
        assert result["status"] == "completed_uncommitted"
        assert result["commit_state"] == "not_committed"
        assert result["execution_id"] == "gateway-operational-e2e-execution"
        assert result["verification"]["stage"] == "runtime_result"
        assert result["verification"]["valid"] is True
        health = gateway.health()
        assert health["identity_mode"] == "untrusted_client_label"
        assert health["principal_proof_authority_configured"] is False
        assert health["security_posture"]["state_journal_persistent"] is False
        assert health["security_posture"]["external_kms_attested"] is False
        assert runtime.state.list_commits() == ()
        assert len(runtime.memory) == 0
    finally:
        runtime.close()



def test_operational_runtime_wires_provider_ledger_and_independent_verifier(tmp_path):
    from core.provider_operation_ledger import ProviderOperationLedger
    from core.provider_resilience import ResilientProviderExecutor

    ledger = ProviderOperationLedger(str(tmp_path / "operational-provider-ledger.sqlite"))
    provider_executor = ResilientProviderExecutor(operation_ledger=ledger)

    def independent_verifier(task, assessments):
        return None

    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="operational-authority-wiring"),
        provider_executor=provider_executor,
        independent_verifier=independent_verifier,
    )
    assert runtime.hypersynth.tool_executor.provider_executor is provider_executor
    assert runtime.hypersynth.kernel.tool_executor.provider_executor is provider_executor
    assert runtime.hypersynth.kernel.universal_intelligence.independent_verifier is independent_verifier
    runtime.close()
    ledger.close()



def test_operational_runtime_independent_verifier_receives_digest_bound_evidence():
    from core.contracts import VerificationResult
    from core.universal_intelligence import independent_verification_binding

    calls = []

    def independent_verifier(task, assessments):
        binding = independent_verification_binding(task, assessments)
        calls.append(binding)
        return VerificationResult(
            True, "independent_semantic_verification",
            "test_verdict", binding,
        )

    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="operational-independent-verifier"),
        independent_verifier=independent_verifier,
    )
    task = TaskSpec(
        task_id="independent-verifier-task",
        task_type="conversation",
        objective="Produce a bounded answer and independently verify the exact result.",
        input="test",
        constraints={},
        verification_requirements=("agent_result",),
        risk_class="normal",
        execution_id="independent-verifier-execution",
    )
    result = runtime.run_hypersynth(task)
    assert calls
    assert len(calls[0]) == 2
    assert result["universal_intelligence"].verification.valid is True
    assert result["universal_intelligence"].verification.reason == "independent_semantic_verification_unattested"
    assert result["universal_intelligence"].commit_eligible is False
    assert result["universal_intelligence"].metadata["calibration_status"] == "legacy_unattested"
    runtime.close()




def test_operational_runtime_exposes_signed_verifier_trust_configuration():
    from core.verifier_attestation import VerifierKey, VerifierTrustStore

    provider = lambda task, assessments, recovery_epoch: None
    trust = VerifierTrustStore((
        VerifierKey("operational-verifier", "operational-key", 1, b"k" * 32),
    ))
    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric(
            [FakeOperationalModel()],
            runtime_id="operational-signed-verifier-wiring",
        ),
        independent_attestation_provider=provider,
        verifier_trust_store=trust,
    )
    fabric = runtime.hypersynth.kernel.universal_intelligence
    assert fabric.independent_attestation_provider is provider
    assert fabric.verifier_trust_store is trust
    posture = runtime.security_posture()
    assert posture["signed_independent_verifier_configured"] is True
    assert posture["protected_commit_verification_configured"] is True
    runtime.close()


def test_operational_runtime_security_posture_reports_configured_controls_without_overclaiming(tmp_path):
    from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
    from core.provider_operation_ledger import ProviderOperationLedger
    from core.provider_resilience import ResilientProviderExecutor
    from core.recovery import RecoveryController

    key_provider = InMemoryKeyProvider({"posture-key": b"p" * 32})
    cipher = AuthenticatedCipher(key_provider)
    ledger = ProviderOperationLedger(str(tmp_path / "posture-ledger.sqlite"))
    provider_executor = ResilientProviderExecutor(operation_ledger=ledger)
    recovery = RecoveryController(
        sqlite_path=str(tmp_path / "posture-recovery.sqlite"),
    )

    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="posture-configured"),
        recovery_controller=recovery,
        state_journal_path=str(tmp_path / "posture-state.sqlite"),
        state_journal_cipher=cipher,
        state_journal_key_id="posture-key",
        memory_store_path=str(tmp_path / "posture-memory.sqlite"),
        memory_store_cipher=cipher,
        memory_store_key_id="posture-key",
        provider_executor=provider_executor,
        independent_verifier=lambda task, assessments: None,
    )
    posture = runtime.security_posture()
    assert posture["recovery_state_persistent"] is True
    assert posture["recovery_process_local_concurrent_admission_enabled"] is False
    assert posture["state_journal_persistent"] is True
    assert posture["state_journal_encrypted"] is True
    assert posture["memory_persistent"] is True
    assert posture["memory_encrypted"] is True
    assert posture["provider_executor_configured"] is True
    assert posture["provider_operation_ledger_configured"] is True
    assert posture["provider_receipts_required"] is False
    assert posture["independent_provider_verifier_attestations_required"] is False
    assert posture["strict_provider_evidence_configured"] is False
    assert posture["state_journal_key_lifecycle_configured"] is False
    assert posture["memory_key_lifecycle_configured"] is False
    assert posture["independent_verifier_configured"] is True
    assert posture["durable_execution_lease_dispatch_bound"] is False
    assert posture["provider_fencing_enforced_at_effect_recipient"] is False
    assert posture["state_memory_atomic_commit"] is False
    assert posture["provider_recovery_atomic_commit"] is False
    assert posture["egress_resolver_provenance_authenticated"] is False
    assert posture["finch_dataset_provenance_attested"] is False
    assert posture["financial_settlement_finality_attested"] is False
    assert posture["federated_accreditation_authority_configured"] is False
    assert posture["membership_reconfiguration_consensus_attested"] is False
    assert posture["external_kms_attested"] is False
    assert posture["os_egress_enforcement_attested"] is False
    assert posture["federated_consensus_attested"] is False
    runtime.close()
    recovery.close()
    ledger.close()


def test_operational_runtime_wires_state_journal_key_lifecycle_into_real_journal(tmp_path):
    import pytest
    from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
    from core.key_lifecycle import KeyLifecycle

    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "runtime-key-lifecycle.sqlite"))
    lifecycle.register("runtime-journal-key")
    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="runtime-key-lifecycle-wiring"),
        state_journal_path=str(tmp_path / "runtime-key-lifecycle-state.sqlite"),
        state_journal_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"runtime-journal-key": b"k" * 32})
        ),
        state_journal_key_id="runtime-journal-key",
        state_journal_key_lifecycle=lifecycle,
        memory_store_path=str(tmp_path / "runtime-key-lifecycle-memory.sqlite"),
        memory_store_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"runtime-journal-key": b"k" * 32})
        ),
        memory_store_key_id="runtime-journal-key",
        memory_store_key_lifecycle=lifecycle,
        require_persistent_memory=True,
    )
    try:
        import hashlib
        from core.state import NORYXState

        assert runtime.state_journal.key_lifecycle_configured is True
        assert runtime.memory.key_lifecycle_configured is True
        assert runtime.security_posture()["state_journal_key_lifecycle_configured"] is True
        assert runtime.security_posture()["memory_key_lifecycle_configured"] is True
        from core.memory import MemoryItem
        runtime.memory.put(MemoryItem("lifecycle-memory-active", {"safe": True}))
        state = NORYXState(
            input_digest=hashlib.sha256(b"runtime-key-lifecycle").hexdigest(),
            goal="verified lifecycle gate",
            confidence=0.9,
            verification_results=[{"stage": "runtime_result", "valid": True}],
        )
        runtime.state.commit(
            state, execution_id="lifecycle-active-commit", task_id="lifecycle-task",
            verification_valid=True, verification_stage="runtime_result",
            principal_id="lifecycle-principal", principal_key_fingerprint="a" * 64,
        )
        lifecycle.retire("runtime-journal-key")
        with pytest.raises(PermissionError, match="key_not_active"):
            runtime.state.commit(
                state, execution_id="lifecycle-retired-commit", task_id="lifecycle-task-2",
                verification_valid=True, verification_stage="runtime_result",
                principal_id="lifecycle-principal", principal_key_fingerprint="a" * 64,
            )
        with pytest.raises(PermissionError, match="key_not_active"):
            runtime.memory.put(MemoryItem("lifecycle-memory-retired", {"safe": False}))
        assert runtime.memory.get("lifecycle-memory-active") is not None
        assert runtime.memory.get("lifecycle-memory-retired") is None
        assert runtime.state.get("lifecycle-active-commit") is not None
        assert runtime.state.get("lifecycle-retired-commit") is None
    finally:
        runtime.close()
        lifecycle.close()


def test_operational_runtime_security_posture_does_not_infer_controls_from_imported_modules():
    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="posture-minimal"),
    )
    posture = runtime.security_posture()
    assert posture["worker_envelope_required"] is False
    assert posture["recovery_state_persistent"] is False
    assert posture["recovery_process_local_concurrent_admission_enabled"] is True
    assert posture["skill_qualification_configured"] is False
    assert posture["state_journal_persistent"] is False
    assert posture["state_journal_encrypted"] is False
    assert posture["memory_persistent"] is False
    assert posture["memory_key_lifecycle_configured"] is False
    assert posture["state_journal_key_lifecycle_configured"] is False
    assert posture["provider_executor_configured"] is False
    assert posture["provider_operation_ledger_configured"] is False
    assert posture["independent_verifier_configured"] is False
    # Module presence and local policy gates must never imply production trust,
    # federated authority, OS enforcement, or external-effect finality.
    unresolved_controls = (
        "durable_execution_lease_dispatch_bound",
        "provider_fencing_enforced_at_effect_recipient",
        "state_memory_atomic_commit",
        "provider_recovery_atomic_commit",
        "egress_resolver_provenance_authenticated",
        "finch_dataset_provenance_attested",
        "financial_settlement_finality_attested",
        "federated_accreditation_authority_configured",
        "membership_reconfiguration_consensus_attested",
        "external_kms_attested",
        "os_egress_enforcement_attested",
        "network_evidence_authenticator_configured",
        "network_evidence_context_provider_configured",
        "network_evidence_replay_guard_configured",
        "network_evidence_clock_trusted",
        "network_continuity_admission_enforced",
        "federated_consensus_attested",
        "defense_gate_configured",
        "defense_gate_enforced",
    )
    assert all(posture[name] is False for name in unresolved_controls)
    runtime.close()



def test_operational_runtime_security_posture_distinguishes_ephemeral_encrypted_memory(tmp_path):
    from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
    from core.secure_memory import EncryptedMemoryStore

    provider = InMemoryKeyProvider({"ephemeral-key": b"e" * 32})
    cipher = AuthenticatedCipher(provider)
    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="posture-ephemeral-memory"),
    )
    runtime.memory = EncryptedMemoryStore(
        cipher, namespace="ephemeral-posture", key_id="ephemeral-key",
    )
    posture = runtime.security_posture()
    assert posture["memory_encrypted"] is True
    assert posture["memory_persistent"] is False
    runtime.close()


def test_operational_runtime_can_require_durable_encrypted_memory(tmp_path):
    import pytest
    from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
    from core.memory import MemoryItem
    from core.secure_memory import EncryptedMemoryStore

    fabric = ModelFabric([FakeOperationalModel()], runtime_id="protected-memory-required")
    with pytest.raises(ValueError, match="persistent_encrypted_memory_configuration_required"):
        OperationalNORYXRuntime(
            model_fabric=fabric,
            require_persistent_memory=True,
        )

    with pytest.raises(ValueError, match="invalid_persistent_memory_policy"):
        OperationalNORYXRuntime(
            model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="invalid-memory-policy"),
            require_persistent_memory=1,
        )

    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="durable-memory-required"),
        memory_store_path=str(tmp_path / "required-memory.sqlite3"),
        memory_store_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"required-memory-key": b"r" * 32})
        ),
        memory_store_key_id="required-memory-key",
        require_persistent_memory=True,
    )
    try:
        assert type(runtime.memory) is EncryptedMemoryStore
        assert runtime.memory.persistent is True
        assert runtime.require_persistent_memory is True
        assert runtime.security_posture()["memory_persistence_required"] is True
        runtime.memory.put(MemoryItem("protected-memory", {"durable": True}))
        assert runtime.memory.get("protected-memory").content == {"durable": True}
    finally:
        runtime.close()


def test_operational_runtime_protects_agent_fabric_from_direct_run_bypass():
    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="operational-protected-agent-fabric"),
    )
    try:
        assert runtime.agent_fabric.protected_dispatch is True
        assert runtime.agent_fabric.worker_dispatch is None
        posture = runtime.security_posture()
        assert posture["agent_dispatch_protected"] is True
        assert posture["agent_canonical_worker_dispatch_configured"] is True
        assert posture["agent_fabric_single_instance_bound"] is True

        selected = runtime.router.get("noryx7-llm")
        direct_calls = []
        selected.run = lambda *args, **kwargs: direct_calls.append(True)
        task = TaskSpec(
            task_id="direct-agent-bypass",
            task_type="conversation",
            objective="Attempt direct dispatch outside the canonical worker adapter.",
            input="test",
            constraints={},
            verification_requirements=("agent_result",),
            risk_class="normal",
            execution_id="direct-agent-bypass-execution",
        )
        result, check = runtime.agent_fabric.dispatch(task, preferred="noryx7-llm")
        assert result is None and not check.valid
        assert check.reason == "canonical_worker_adapter_unavailable"
        assert direct_calls == []
    finally:
        runtime.close()


def test_operational_runtime_requires_signed_user_approval_configuration_for_protected_profile():
    import pytest

    with pytest.raises(ValueError, match="user_action_approval_configuration_required"):
        OperationalNORYXRuntime(
            model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="approval-required-missing"),
            require_user_action_approval=True,
        )


def test_operational_runtime_pins_signed_user_approval_resolver_at_composition_root(tmp_path):
    import pytest
    from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
    from core.recovery import RecoveryController
    from core.skill_qualification import SkillQualificationRegistry
    from core.user_approval import UserActionApprovalVerifier, UserApprovalGrantResolver
    from gateway.principal_proof import PrincipalKeyRegistry

    qualifications = SkillQualificationRegistry(
        sqlite_path=str(tmp_path / "approval-qualification.sqlite3"),
        authorize_approver=lambda actor, agent, skill, digest: actor == "independent-reviewer",
    )
    recovery = RecoveryController(sqlite_path=str(tmp_path / "approval-recovery.sqlite3"))
    key_registry = PrincipalKeyRegistry(sqlite_path=str(tmp_path / "approval-keys.sqlite3"))
    approval_verifier = UserActionApprovalVerifier(
        key_registry, str(tmp_path / "approval-nonces.sqlite3"),
    )
    cipher = AuthenticatedCipher(InMemoryKeyProvider({
        "approval-state-key": b"s" * 32,
        "approval-memory-key": b"m" * 32,
    }))
    runtime = None
    try:
        runtime = OperationalNORYXRuntime(
            recovery_controller=recovery,
            model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="approval-protected-runtime"),
            qualification_registry=qualifications,
            state_journal_path=str(tmp_path / "approval-state.sqlite3"),
            state_journal_cipher=cipher,
            state_journal_key_id="approval-state-key",
            memory_store_path=str(tmp_path / "approval-memory.sqlite3"),
            memory_store_cipher=cipher,
            memory_store_key_id="approval-memory-key",
            require_persistent_memory=True,
            independent_verifier=lambda task, assessments: None,
            require_worker_envelope=True,
            authorization_secret=b"a" * 32,
            user_approval_verifier=approval_verifier,
            user_approval_resolver=lambda action, principal: None,
            user_approval_policy_revision="policy-test-1",
            require_user_action_approval=True,
        )
        assert type(runtime.user_approval_grant_resolver) is UserApprovalGrantResolver
        posture = runtime.security_posture()
        assert posture["user_action_approval_required"] is True
        assert posture["user_action_approval_resolver_configured"] is True

        task = TaskSpec(
            task_id="approval-resolver-override-task",
            task_type="conversation",
            objective="Ensure callers cannot replace the configured approval authority.",
            input="test",
            constraints={},
            verification_requirements=("agent_result",),
            risk_class="normal",
            execution_id="approval-resolver-override-execution",
        )
        result = runtime.run_hypersynth(
            task, authorization_grant_resolver=lambda *args: object(),
        )
        assert result["status"] == "rejected"
        assert result["reason"] == "external_authorization_resolver_override_denied"

        facade_result = runtime.hypersynth.run(
            task, authorization_grant_resolver=lambda *args: object(),
        )
        assert facade_result["status"] == "rejected"
        assert facade_result["reason"] == "external_authorization_resolver_override_denied"

        kernel_result = runtime.hypersynth.kernel.run(
            task, authorization_grant_resolver=lambda *args: object(),
        )
        assert kernel_result["status"] == "rejected"
        assert kernel_result["verification"].reason == "external_authorization_resolver_override_denied"
    finally:
        if runtime is not None:
            runtime.close()
        approval_verifier.close()
        key_registry.close()
        recovery.close()
        qualifications.close()


def test_operational_security_posture_does_not_infer_nscl_from_module_presence():
    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="operational-nscl-posture"),
    )
    posture = runtime.security_posture()
    assert posture["network_continuity_admission_gate_attached"] is False
    assert posture["network_continuity_admission_enforced"] is False
    assert posture["network_evidence_authenticator_configured"] is False
    assert posture["network_evidence_context_provider_configured"] is False
    assert posture["network_evidence_replay_guard_configured"] is False
    assert posture["network_evidence_clock_trusted"] is False
    runtime.close()

def test_security_posture_distinguishes_attached_nscl_local_checks_from_full_enforcement(tmp_path):
    from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
    from core.network_continuity import NetworkContinuityController

    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="nscl-posture"),
    )
    before = runtime.security_posture()
    assert before["network_continuity_admission_gate_attached"] is False
    assert before["network_continuity_local_admission_checks_active"] is False
    assert before["network_continuity_admission_enforced"] is False

    controller = NetworkContinuityController(
        evidence_provider=lambda: None,
        evidence_verifier=lambda _evidence: False,
    )
    runtime.configure_offline(
        cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"offline-key": b"o" * 32})
        ),
        key_id="offline-key",
        snapshot_authenticator=lambda _snapshot: False,
        clock=lambda: 1,
        network_continuity_controller=controller,
    )
    after = runtime.security_posture()
    assert after["network_continuity_admission_gate_attached"] is True
    assert after["network_continuity_local_admission_checks_active"] is True
    # The controller is attached, but this fixture deliberately has no trusted
    # evidence source. Full enforcement/attestation must remain false.
    assert after["network_continuity_admission_enforced"] is False
    assert after["network_evidence_authenticator_configured"] is False
    runtime.close()


def test_security_posture_never_infers_external_enforcement_from_local_primitives():
    runtime = OperationalNORYXRuntime(
        model_fabric=ModelFabric([FakeOperationalModel()], runtime_id="external-boundary-posture"),
    )
    try:
        posture = runtime.security_posture()
        # Locally implemented lease, provider-ledger, recipient-reference,
        # egress and continuity primitives are not proof of external-boundary
        # enforcement in this runtime composition.
        for field in (
            "defense_gate_configured",
            "defense_gate_enforced",
            "durable_execution_lease_dispatch_bound",
            "provider_fencing_enforced_at_effect_recipient",
            "provider_recovery_atomic_commit",
            "egress_resolver_provenance_authenticated",
            "os_egress_enforcement_attested",
            "network_continuity_admission_enforced",
            "federated_consensus_attested",
            "financial_settlement_finality_attested",
            "external_kms_attested",
        ):
            assert posture[field] is False, field
    finally:
        runtime.close()

def test_operational_runtime_discloses_unenforced_cross_boundary_controls():
    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-posture-honesty")
    runtime = OperationalNORYXRuntime(model_fabric=fabric)
    try:
        posture = runtime.security_posture()
        # Primitive availability must never be reported as effective runtime
        # enforcement when the cross-boundary adapter is not composed.
        assert posture["defense_gate_configured"] is False
        assert posture["defense_gate_enforced"] is False
        assert posture["durable_execution_lease_dispatch_bound"] is False
        assert posture["provider_fencing_enforced_at_effect_recipient"] is False
        assert posture["state_memory_atomic_commit"] is False
        assert posture["provider_recovery_atomic_commit"] is False
        assert posture["os_egress_enforcement_attested"] is False
        assert posture["external_kms_attested"] is False
    finally:
        runtime.close()
