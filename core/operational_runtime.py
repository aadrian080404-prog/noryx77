from __future__ import annotations

from .agent_runtime import AgentRuntime
from .operational_fabric import OperationalAgentFabric
from .planning import Planner
from .runtime import NORYXRuntime
from .skill_qualification import SkillQualificationRegistry
from .secure_memory import EncryptedMemoryStore
from .verifier_attestation import VerifierTrustStore
from .provider_operation_ledger import ProviderOperationLedger
from .worker_execution import CanonicalWorkerAdapter
from .user_approval import UserActionApprovalVerifier, UserApprovalGrantResolver


class OperationalNORYXRuntime(NORYXRuntime):
    """NORYX7 runtime with hosted agents and one canonical operational fabric."""

    REQUIRED_AGENT_IDS = frozenset({"noryx7-llm", "noryx7-secondary"})

    def __init__(
        self, limits=None, *,
        state_journal_path=None, state_journal_cipher=None,
        state_journal_key_id=None, state_journal_key_lifecycle=None,
        state_journal_require_encryption: bool = True,
        memory_store_path=None, memory_store_cipher=None, memory_store_key_id=None,
        memory_store_key_lifecycle=None, require_persistent_memory: bool = False,
        model_fabric=None, qualification_registry: SkillQualificationRegistry | None = None,
        provider_executor=None, independent_verifier=None,
        independent_attestation_provider=None, verifier_trust_store: VerifierTrustStore | None = None,
        require_worker_envelope: bool = False, recovery_controller=None,
        authorization_secret: bytes | None = None,
        user_approval_verifier: UserActionApprovalVerifier | None = None,
        user_approval_resolver=None,
        user_approval_policy_revision: str | None = None,
        require_user_action_approval: bool = False,
    ):
        if type(require_user_action_approval) is not bool:
            raise ValueError("invalid_user_action_approval_policy")
        approval_configured = any(value is not None for value in (
            user_approval_verifier, user_approval_resolver, user_approval_policy_revision,
        ))
        if require_user_action_approval and not approval_configured:
            raise ValueError("user_action_approval_configuration_required")
        if approval_configured and (
            type(user_approval_verifier) is not UserActionApprovalVerifier
            or not callable(user_approval_resolver)
            or type(user_approval_policy_revision) is not str
            or not user_approval_policy_revision.strip()
        ):
            raise ValueError("user_action_approval_configuration_invalid")
        if require_user_action_approval and not require_worker_envelope:
            raise ValueError("user_action_approval_requires_protected_worker_profile")
        if require_user_action_approval and authorization_secret is None:
            raise ValueError("user_action_approval_authority_required")
        if type(require_worker_envelope) is not bool:
            raise ValueError("invalid_worker_envelope_policy")
        if require_worker_envelope and qualification_registry is None:
            raise ValueError("qualification_registry_required_for_protected_profile")
        if require_worker_envelope and not require_persistent_memory:
            raise ValueError("persistent_encrypted_memory_required_for_protected_profile")
        if require_worker_envelope and (
            state_journal_path is None
            or state_journal_cipher is None
            or not isinstance(state_journal_key_id, str)
            or not state_journal_key_id.strip()
            or state_journal_require_encryption is not True
        ):
            raise ValueError("encrypted_durable_state_journal_required_for_protected_profile")
        if (independent_attestation_provider is None) != (verifier_trust_store is None):
            raise ValueError("verifier_attestation_provider_and_trust_store_required_together")
        if require_worker_envelope and not callable(independent_verifier):
            raise ValueError("independent_verifier_required_for_protected_profile")
        if model_fabric is None:
            raise ValueError("model_fabric_required_for_operational_agents")
        if qualification_registry is not None and not isinstance(qualification_registry, SkillQualificationRegistry):
            raise TypeError("invalid_skill_qualification_registry")
        super().__init__(
            limits,
            state_journal_path=state_journal_path,
            state_journal_cipher=state_journal_cipher,
            state_journal_key_id=state_journal_key_id,
            state_journal_key_lifecycle=state_journal_key_lifecycle,
            state_journal_require_encryption=state_journal_require_encryption,
            memory_store_path=memory_store_path,
            memory_store_cipher=memory_store_cipher,
            memory_store_key_id=memory_store_key_id,
            memory_store_key_lifecycle=memory_store_key_lifecycle,
            require_persistent_memory=require_persistent_memory,
            model_fabric=model_fabric,
            qualification_registry=qualification_registry,
            provider_executor=provider_executor,
            independent_verifier=independent_verifier,
            independent_attestation_provider=independent_attestation_provider,
            verifier_trust_store=verifier_trust_store,
            require_worker_envelope=require_worker_envelope,
            recovery_controller=recovery_controller,
            authorization_secret=authorization_secret,
        )
        self.require_user_action_approval = require_user_action_approval
        self.user_approval_grant_resolver = None
        if approval_configured:
            if self.authorization_authority is None:
                raise ValueError("user_action_approval_authority_required")
            self.user_approval_grant_resolver = UserApprovalGrantResolver(
                user_approval_verifier,
                self.authorization_authority,
                user_approval_resolver,
                policy_revision=user_approval_policy_revision,
                recovery_epoch_resolver=lambda: self.recovery.snapshot()[1],
            )
        self.hypersynth.authorization_grant_resolver = self.user_approval_grant_resolver
        self.hypersynth.require_authorization_grant_resolver = require_user_action_approval
        self.hypersynth.kernel.authorization_grant_resolver = self.user_approval_grant_resolver
        self.hypersynth.kernel.require_authorization_grant_resolver = require_user_action_approval
        self.agent_runtime = AgentRuntime(self.router, self.identity_registry)
        self.agent_fabric = OperationalAgentFabric(
            self.router, self.verifier, audit=self.audit,
            qualification_registry=qualification_registry,
            protected_dispatch=True,
        )
        self.hypersynth.kernel.planner = Planner(
            max_steps=self.limits.max_actions_per_task,
            collaboration_enabled=True,
        )
        # HYPERSYNTH allocation/execution now traverses the same operational fabric
        # (supervisor -> trusted router -> live agent) rather than a parallel selector.
        self.hypersynth.operational_fabric = self.agent_fabric
        self.hypersynth.kernel.operational_fabric = self.agent_fabric
        self.hypersynth.kernel.supervisor = self.agent_fabric
        statuses = self.agent_runtime.start()
        status_ids = {item.agent_id for item in statuses}
        if not self.REQUIRED_AGENT_IDS.issubset(status_ids):
            self.agent_runtime.stop()
            raise RuntimeError("primary_secondary_agents_missing")
        if not statuses or not all(item.state == "ONLINE" for item in statuses):
            self.agent_runtime.stop()
            raise RuntimeError("agent_runtime_not_online")
        fabric_ids = set(self.agent_fabric.available())
        if not self.REQUIRED_AGENT_IDS.issubset(fabric_ids):
            self.agent_runtime.stop()
            raise RuntimeError("operational_fabric_agents_missing")
        self.audit.record(
            "agent_runtime_online",
            agents=tuple(item.agent_id for item in statuses),
            states=tuple(item.state for item in statuses),
            required_agents=tuple(sorted(self.REQUIRED_AGENT_IDS)),
            operational_fabric=tuple(sorted(fabric_ids)),
            qualification_enforced=qualification_registry is not None,
        )


    def run_hypersynth(
        self, task, interaction_context=None, *, session_client_id=None,
        authenticated_user_principal=None, authorization_grant_resolver=None,
    ):
        configured = self.user_approval_grant_resolver
        if configured is not None:
            if authorization_grant_resolver is not None and authorization_grant_resolver is not configured:
                return self._rejection(
                    None, getattr(task, "task_id", None),
                    "external_authorization_resolver_override_denied", self.audit,
                    execution_id=getattr(task, "execution_id", None),
                )
            authorization_grant_resolver = configured
        elif self.require_user_action_approval:
            return self._rejection(
                None, getattr(task, "task_id", None),
                "user_action_approval_resolver_unavailable", self.audit,
                execution_id=getattr(task, "execution_id", None),
            )
        return super().run_hypersynth(
            task, interaction_context,
            session_client_id=session_client_id,
            authenticated_user_principal=authenticated_user_principal,
            authorization_grant_resolver=authorization_grant_resolver,
        )

    def security_posture(self) -> dict[str, object]:
        """Report configured controls without inferring protection from module presence."""
        journal = self.state_journal
        memory_encrypted = isinstance(self.memory, EncryptedMemoryStore)
        memory_persistent = memory_encrypted and self.memory.persistent
        provider_executor = self.hypersynth.tool_executor.provider_executor
        ledger = getattr(provider_executor, "operation_ledger", None)
        canonical_ledger = type(ledger) is ProviderOperationLedger
        provider_receipts_required = (
            canonical_ledger and ledger.requires_provider_receipts is True
        )
        independent_provider_verifier_required = (
            canonical_ledger
            and ledger.requires_independent_verifier_attestations is True
        )
        independent_verifier = self.hypersynth.kernel.universal_intelligence.independent_verifier
        worker_adapter = self.hypersynth.kernel.worker_adapter
        canonical_worker_dispatch = (
            type(worker_adapter) is CanonicalWorkerAdapter
            and worker_adapter.action_gate is self.hypersynth.action_gate
            and worker_adapter.tool_executor is self.hypersynth.tool_executor
            and worker_adapter.recovery is self.recovery
            and worker_adapter.identity_registry is self.identity_registry
        )
        canonical_fabric_dispatch = (
            self.hypersynth.operational_fabric is self.agent_fabric
            and self.hypersynth.kernel.operational_fabric is self.agent_fabric
            and self.hypersynth.kernel.supervisor is self.agent_fabric
        )
        return {
            "worker_envelope_required": self.hypersynth.require_worker_envelope is True,
            "authorization_authority_configured": self.authorization_authority is not None,
            "user_action_approval_required": self.require_user_action_approval is True,
            "user_action_approval_resolver_configured": self.user_approval_grant_resolver is not None,
            "authorization_authority_registry_bound": (
                self.authorization_authority is not None
                and self.authorization_authority.is_bound_to_identity_registry(
                    self.runtime_principal_registry
                    if self.require_worker_envelope else self.identity_registry
                ) is True
            ),
            "recovery_state_persistent": self.recovery.durable is True,
            "recovery_process_local_concurrent_admission_enabled": self.recovery.durable is not True,
            "agent_dispatch_protected": self.agent_fabric.protected_dispatch is True,
            "agent_canonical_worker_dispatch_configured": canonical_worker_dispatch,
            "agent_fabric_single_instance_bound": canonical_fabric_dispatch,
            # DefenseGate is available as a tested primitive but is not yet
            # composed with the canonical ActionGate/Recovery dispatch path.
            "defense_gate_configured": False,
            "defense_gate_enforced": False,
            "skill_qualification_configured": self.qualification_registry is not None,
            "state_journal_persistent": journal is not None,
            "state_journal_encrypted": journal is not None and journal.encrypted is True,
            "memory_persistent": memory_persistent,
            "memory_persistence_required": self.require_persistent_memory is True,
            "memory_encrypted": memory_encrypted,
            "provider_executor_configured": provider_executor is not None,
            "provider_operation_ledger_configured": ledger is not None,
            "provider_receipts_required": provider_receipts_required,
            "independent_provider_verifier_attestations_required": independent_provider_verifier_required,
            "strict_provider_evidence_configured": (
                provider_receipts_required and independent_provider_verifier_required
            ),
            "state_journal_key_lifecycle_configured": (
                journal is not None and journal.key_lifecycle_configured is True
            ),
            "memory_key_lifecycle_configured": (
                memory_encrypted and self.memory.key_lifecycle_configured is True
            ),
            "independent_verifier_configured": callable(independent_verifier),
            "signed_independent_verifier_configured": (
                callable(self.hypersynth.kernel.universal_intelligence.independent_attestation_provider)
                and self.hypersynth.kernel.universal_intelligence.verifier_trust_store is not None
            ),
            "protected_commit_verification_configured": (
                callable(self.hypersynth.kernel.universal_intelligence.independent_attestation_provider)
                and self.hypersynth.kernel.universal_intelligence.verifier_trust_store is not None
            ),
            # Explicitly disclose unresolved cross-boundary controls. These
            # flags are not inferred from the presence of adjacent primitives.
            "durable_execution_lease_dispatch_bound": False,
            "provider_fencing_enforced_at_effect_recipient": False,
            "state_memory_atomic_commit": False,
            "provider_recovery_atomic_commit": False,
            "egress_resolver_provenance_authenticated": False,
            "finch_dataset_provenance_attested": False,
            "financial_settlement_finality_attested": False,
            "federated_accreditation_authority_configured": False,
            "membership_reconfiguration_consensus_attested": False,
            "external_kms_attested": False,
            "os_egress_enforcement_attested": False,
            "network_evidence_authenticator_configured": False,
            "network_evidence_context_provider_configured": False,
            "network_evidence_replay_guard_configured": False,
            "network_evidence_clock_trusted": False,
            "network_continuity_admission_gate_attached": (
                self.offline is not None
                and self.offline.network_continuity_gate_attached is True
            ),
            # The offline runtime invokes NSCL admission before local compute
            # and again before local commit when the controller is attached.
            # This is local gate wiring only, not proof that evidence roots,
            # replay authority, clock, federation or external effects are trusted.
            "network_continuity_local_admission_checks_active": (
                self.offline is not None
                and self.offline.network_continuity_gate_attached is True
            ),
            "network_continuity_admission_enforced": False,
            "federated_consensus_attested": False,
        }

    def heartbeat_agents(self):
        statuses = self.agent_runtime.heartbeat()
        status_ids = {item.agent_id for item in statuses}
        if not self.REQUIRED_AGENT_IDS.issubset(status_ids) or not all(item.state == "ONLINE" for item in statuses):
            raise RuntimeError("agent_runtime_not_online")
        fabric_online = set(self.agent_fabric.online())
        if not self.REQUIRED_AGENT_IDS.issubset(fabric_online):
            raise RuntimeError("operational_fabric_not_online")
        return statuses

    def shutdown_agents(self):
        self.agent_runtime.stop()

    def close(self):
        """Stop hosted agents before closing the inherited durable runtime."""
        try:
            self.shutdown_agents()
        finally:
            super().close()
