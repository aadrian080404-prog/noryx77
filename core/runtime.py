import hashlib
import json
from dataclasses import replace
import time
from uuid import uuid4
from math import isfinite

from .actions import ActionGate, AuthorizationAuthority
from .agents import DeterministicAgent
from .llm.agent import LLMBackedAgent
from .llm.self_knowledge import SelfKnowledgeProvider
from .audit import AuditLog
from .contracts import ActionSpec, AgentResult, TaskSpec, VerificationResult
from .crypto import AuthenticatedCipher
from .decomposition import TaskDecomposer
from .hypersynth_runtime import HypersynthRuntime
from .identity import AgentIdentityAuthority, IdentityRegistry
from .interaction_context import InteractionContext, build_interaction_context
from .user_understanding import UnderstandingConsent, UserContent, UserUnderstandingEngine
from .limits import RuntimeLimits
from .memory import MemoryItem, MemoryStore
from .secure_memory import EncryptedMemoryStore
from .offline import OfflineExecution, OfflineRuntime, OfflineSnapshot
from .offline_adapters import BoundAuthenticatedCipher, PolicyOfflineAdapter, VerificationOfflineAdapter
from .orchestration import OrchestrationCoordinator, OrchestrationEnvelope, OrchestrationStage
from .policy import PolicyEngine
from .recovery import RecoveryController
from .router import ResourceRouter
from .security import SecurityBoundary
from .state import NORYXState, StateCommit, StateStore
from .state_journal import StateJournal
from .key_lifecycle import KeyLifecycle
from .verification import VerificationEngine
from .skill_qualification import SkillQualificationRegistry
from .verifier_attestation import VerifierTrustStore


class NORYXRuntime:
    """Controlled runtime: validate -> understand -> represent -> route -> plan -> execute -> verify -> commit."""

    def __init__(
        self,
        limits: RuntimeLimits | None = None,
        *,
        state_journal_path: str | None = None,
        state_journal_cipher: AuthenticatedCipher | None = None,
        state_journal_key_id: str | None = None,
        state_journal_key_lifecycle: KeyLifecycle | None = None,
        state_journal_require_encryption: bool = False,
        memory_store_path: str | None = None,
        memory_store_cipher: AuthenticatedCipher | None = None,
        memory_store_key_id: str | None = None,
        memory_store_key_lifecycle: KeyLifecycle | None = None,
        require_persistent_memory: bool = False,
        model_fabric=None,
        user_understanding: UserUnderstandingEngine | None = None,
        qualification_registry: SkillQualificationRegistry | None = None,
        provider_executor=None,
        authorization_secret: bytes | None = None,
        independent_verifier=None,
        independent_attestation_provider=None,
        verifier_trust_store: VerifierTrustStore | None = None,
        require_worker_envelope: bool = False,
        recovery_controller: RecoveryController | None = None,
    ):
        self.limits = limits if limits is not None else RuntimeLimits()
        if type(require_worker_envelope) is not bool:
            raise ValueError("invalid_worker_envelope_policy")
        if authorization_secret is not None:
            if type(authorization_secret) is not bytes or len(authorization_secret) < 32:
                raise ValueError("authorization_secret_must_be_at_least_32_bytes")
            if require_worker_envelope is not True:
                raise ValueError("authorization_authority_requires_protected_worker_profile")
        self.require_worker_envelope = require_worker_envelope
        if type(require_persistent_memory) is not bool:
            raise ValueError("invalid_persistent_memory_policy")
        if require_persistent_memory and (
            memory_store_path is None
            or not isinstance(memory_store_cipher, AuthenticatedCipher)
            or not isinstance(memory_store_key_id, str)
            or not memory_store_key_id.strip()
        ):
            raise ValueError("persistent_encrypted_memory_configuration_required")
        self.require_persistent_memory = require_persistent_memory
        if state_journal_key_lifecycle is not None and type(state_journal_key_lifecycle) is not KeyLifecycle:
            raise TypeError("invalid_state_journal_key_lifecycle")
        if memory_store_key_lifecycle is not None and type(memory_store_key_lifecycle) is not KeyLifecycle:
            raise TypeError("invalid_memory_key_lifecycle")
        if type(state_journal_require_encryption) is not bool:
            raise ValueError("invalid_state_journal_encryption_policy")
        if qualification_registry is not None and not isinstance(qualification_registry, SkillQualificationRegistry):
            raise TypeError("invalid_skill_qualification_registry")
        if (independent_attestation_provider is None) != (verifier_trust_store is None):
            raise ValueError("verifier_attestation_provider_and_trust_store_required_together")
        if independent_attestation_provider is not None and not callable(independent_attestation_provider):
            raise ValueError("independent_attestation_provider_must_be_callable")
        if verifier_trust_store is not None and type(verifier_trust_store) is not VerifierTrustStore:
            raise TypeError("invalid_verifier_trust_store")
        if require_worker_envelope:
            if qualification_registry is None:
                raise ValueError("qualification_registry_required_for_protected_profile")
            if not require_persistent_memory:
                raise ValueError("persistent_encrypted_memory_required_for_protected_profile")
            if (
                state_journal_path is None
                or not isinstance(state_journal_cipher, AuthenticatedCipher)
                or not isinstance(state_journal_key_id, str)
                or not state_journal_key_id.strip()
                or state_journal_require_encryption is not True
            ):
                raise ValueError("encrypted_durable_state_journal_required_for_protected_profile")
            if not callable(independent_verifier):
                raise ValueError("independent_verifier_required_for_protected_profile")
            if (
                type(recovery_controller) is not RecoveryController
                or recovery_controller.durable is not True
            ):
                raise ValueError("durable_recovery_controller_required_for_protected_profile")
        self.qualification_registry = qualification_registry
        self._model_fabric = model_fabric
        if user_understanding is not None and not isinstance(user_understanding, UserUnderstandingEngine):
            raise TypeError("invalid_user_understanding_engine")
        self.user_understanding = user_understanding
        if recovery_controller is not None and type(recovery_controller) is not RecoveryController:
            raise TypeError("invalid_shared_recovery_controller")
        self.verifier = VerificationEngine()
        self.policy = PolicyEngine()
        self.recovery = recovery_controller if recovery_controller is not None else RecoveryController()
        self.security = SecurityBoundary(self.policy, self.verifier, recovery=self.recovery)
        self.action_gate = ActionGate(self.policy, self.security, self.limits)
        if memory_store_path is None and memory_store_key_lifecycle is not None:
            raise ValueError("memory_store_path_required_for_key_lifecycle")
        if memory_store_path is None and (memory_store_cipher is not None or memory_store_key_id is not None):
            raise ValueError("memory_store_path_required_for_encryption")
        if memory_store_path is not None:
            if not isinstance(memory_store_cipher, AuthenticatedCipher):
                raise TypeError("memory_store_cipher_required")
            if not isinstance(memory_store_key_id, str) or not memory_store_key_id.strip():
                raise ValueError("memory_store_key_id_required")
            self.memory = EncryptedMemoryStore(
                memory_store_cipher,
                namespace="runtime-memory",
                max_items=self.limits.max_memory_items,
                sqlite_path=memory_store_path,
                key_id=memory_store_key_id,
                require_persistent=require_persistent_memory,
                key_lifecycle=memory_store_key_lifecycle,
            )
        else:
            self.memory = MemoryStore(max_items=self.limits.max_memory_items)
        if state_journal_path is None and (state_journal_cipher is not None or state_journal_key_id is not None):
            raise ValueError("state_journal_path_required_for_encryption")
        self.state_journal = (
            StateJournal(
                state_journal_path,
                max_commits=self.limits.max_memory_items,
                cipher=state_journal_cipher,
                key_id=state_journal_key_id,
                require_encryption=state_journal_require_encryption,
                key_lifecycle=state_journal_key_lifecycle,
            )
            if state_journal_path else None
        )
        self.state = StateStore(max_commits=self.limits.max_memory_items, journal=self.state_journal)
        self.audit = AuditLog()
        self.identity_registry = IdentityRegistry()
        deterministic_identity, _ = AgentIdentityAuthority.generate("deterministic")
        self.identity_registry.register(deterministic_identity)
        self.router = ResourceRouter(identity_registry=self.identity_registry)
        self.router.register(DeterministicAgent(self.verifier, identity=deterministic_identity))

        if model_fabric is not None:
            llm_identity, _ = AgentIdentityAuthority.generate("noryx7-llm")
            self.identity_registry.register(llm_identity)
            self.router.register(
                LLMBackedAgent(
                    model_fabric,
                    verifier=self.verifier,
                    self_knowledge=SelfKnowledgeProvider(runtime=self),
                    identity=llm_identity,
                )
            )

        self.decomposer = TaskDecomposer()
        # In the protected profile, the service/runtime principal is a distinct
        # authority from both the user principal and worker AgentIdentity.
        self.runtime_principal_registry = None
        self.runtime_principal_identity = None
        if require_worker_envelope:
            self.runtime_principal_registry = IdentityRegistry()
            self.runtime_principal_identity, _ = AgentIdentityAuthority.generate(
                "noryx7-runtime-principal",
            )
            self.runtime_principal_registry.register(self.runtime_principal_identity)
        authorization_registry = (
            self.runtime_principal_registry
            if require_worker_envelope else self.identity_registry
        )
        self.authorization_authority = (
            AuthorizationAuthority(
                authorization_secret,
                identity_registry=authorization_registry,
            )
            if authorization_secret is not None else None
        )
        self.hypersynth = HypersynthRuntime(
            verifier=self.verifier,
            router=self.router,
            audit=self.audit,
            limits=self.limits,
            memory=self.memory,
            recovery=self.recovery,
            qualification_registry=self.qualification_registry,
            provider_executor=provider_executor,
            independent_verifier=independent_verifier,
            independent_attestation_provider=independent_attestation_provider,
            verifier_trust_store=verifier_trust_store,
            require_worker_envelope=require_worker_envelope,
            principal_registry=authorization_registry,
            authorization_authority=self.authorization_authority,
        )
        self.capability_registry = self.hypersynth.tool_executor.capabilities
        self.tool_executor = self.hypersynth.tool_executor
        self.frontier_capabilities = self.hypersynth.frontier_capabilities
        self._offline: OfflineRuntime | None = None
        # Rebuild any memory publication lost after a durable state commit.
        # The journal is authoritative; conflicting memory records fail startup.
        if self.state_journal is not None:
            self.reconcile_committed_memory()

    def configure_offline(
        self,
        *,
        cipher: AuthenticatedCipher,
        key_id: str,
        snapshot_authenticator,
        clock,
        queue_path: str | None = None,
        reconnect_evidence_verifier=None,
        sync_acknowledgement_trust_store=None,
        network_continuity_controller=None,
    ) -> None:
        """Configure the canonical fail-closed offline runtime.

        Reconnect remains denied unless a trusted transport composition root
        supplies a verifier for evidence derived from the live authenticated
        channel. A caller-provided boolean or test stub is not transport proof.
        """
        if queue_path is not None:
            if self.state_journal is None:
                raise ValueError("durable_offline_queue_requires_state_journal")
            if self.state_journal.encrypted is not True:
                raise ValueError("durable_offline_queue_requires_encrypted_state_journal")
        self._offline = OfflineRuntime(
            recovery=self.recovery,
            policy=PolicyOfflineAdapter(self.policy),
            verifier=VerificationOfflineAdapter(self.verifier),
            cipher=BoundAuthenticatedCipher(cipher, key_id=key_id),
            clock=clock,
            snapshot_authenticator=snapshot_authenticator,
            queue_path=queue_path,
            state_store=self.state,
            reconnect_evidence_verifier=reconnect_evidence_verifier,
            sync_acknowledgement_trust_store=sync_acknowledgement_trust_store,
            network_continuity_controller=network_continuity_controller,
        )
        self.audit.record(
            "offline_runtime_configured",
            key_id=key_id,
        )

    @property
    def offline(self) -> OfflineRuntime | None:
        return self._offline

    def close(self) -> None:
        """Close durable runtime resources; safe to call more than once."""
        if self._offline is not None:
            close_offline = getattr(self._offline, "close", None)
            if callable(close_offline):
                close_offline()
        if self.state_journal is not None:
            self.state_journal.close()
        if isinstance(self.memory, EncryptedMemoryStore):
            self.memory.close()

    def reconcile_offline_queue(self) -> dict[str, int]:
        """Resolve crash-window outbox records against authoritative state commits."""
        if self._offline is None:
            raise RuntimeError("offline_runtime_not_configured")
        return self._offline.reconcile_with_state()

    def reconcile_committed_memory(self) -> dict[str, int]:
        """Repair post-commit memory gaps from the durable state journal.

        State commitment remains authoritative. Each execution's deterministic
        memory records are reconstructed from its committed final_answer and
        published as one atomic batch. Existing conflicting records are never
        silently overwritten.
        """
        list_commits = getattr(self.state, "list_commits", None)
        put_many_if_absent = getattr(self.memory, "put_many_if_absent", None)
        if not callable(list_commits) or not callable(put_many_if_absent):
            raise RuntimeError("memory_reconciliation_atomic_insert_contract_required")

        commits = list_commits()
        checked = 0
        complete = 0
        repaired = 0
        for commit in commits:
            if type(commit) is not StateCommit:
                raise RuntimeError("persisted_state_commit_malformed")
            if commit.verification_stage != "runtime_result":
                raise RuntimeError("persisted_state_commit_unverified")
            if type(commit.state.final_answer) is not str or not commit.state.final_answer:
                raise RuntimeError("committed_final_answer_unavailable")

            expected = (
                MemoryItem(
                    "task:" + commit.execution_id + ":" + commit.task_id,
                    commit.state.final_answer,
                    kind="working",
                    source=commit.task_id,
                    importance=0.5,
                    execution_id=commit.execution_id,
                ),
                MemoryItem(
                    "execution:" + commit.execution_id + ":final",
                    commit.state.final_answer,
                    kind="working",
                    source=commit.task_id,
                    importance=0.7,
                    execution_id=commit.execution_id,
                ),
            )
            checked += 1
            inserted = put_many_if_absent(expected)
            if type(inserted) is not int or not 0 <= inserted <= len(expected):
                raise RuntimeError("memory_reconciliation_insert_result_invalid")
            if inserted == 0:
                complete += 1
            repaired += inserted

        result = {
            "commits_checked": checked,
            "commits_complete": complete,
            "records_repaired": repaired,
        }
        self.audit.record("committed_memory_reconciliation_completed", **result)
        return result

    def install_offline_snapshot(self, snapshot: OfflineSnapshot) -> None:
        if self._offline is None:
            raise RuntimeError("offline_not_configured")
        self._offline.install_snapshot(snapshot)
        self.audit.record(
            "offline_snapshot_installed",
            snapshot_id=snapshot.snapshot_id,
            principal_id=snapshot.principal_id,
        )

    def run_offline(
        self,
        task: TaskSpec,
        *,
        capability: str,
        local_executor,
    ) -> dict:
        """Execute one fail-closed offline task through the canonical runtime."""
        task_id = getattr(task, "task_id", None)
        execution_id = getattr(task, "execution_id", None) or str(uuid4())
        principal_id = execution_id

        # The protected worker profile requires task-bound independent semantic
        # evidence from the UIF. The offline adapter currently supplies only a
        # local output-presence check, so it must not create a protected commit.
        if self.require_worker_envelope:
            reason = "protected_profile_offline_execution_requires_independent_semantic_evidence"
            self.audit.record(
                "offline_execution_denied",
                task_id=task_id,
                execution_id=execution_id,
                reason=reason,
            )
            return {
                "status": "rejected",
                "reason": reason,
                "task_id": task_id,
                "execution_id": execution_id,
            }

        if self._offline is None:
            return {
                "status": "rejected",
                "reason": "offline_not_configured",
                "task_id": task_id,
                "execution_id": execution_id,
            }

        try:
            snapshot = self._offline._snapshot
            if snapshot is None:
                raise RuntimeError("offline_snapshot_required")

            # Bind authorization-relevant execution metadata into the digest
            # that the StateCommit later carries as input_digest.
            payload = json.dumps(
                {
                    "task_id": task_id,
                    "task_type": getattr(task, "task_type", ""),
                    "objective": getattr(task, "objective", ""),
                    "input": getattr(task, "input", None),
                    "constraints": getattr(task, "constraints", {}),
                    "capability": capability,
                    "base_state_version": snapshot.state_version,
                },
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                default=str,
            ).encode("utf-8")

            payload_digest = hashlib.sha256(payload).hexdigest()

            execution = OfflineExecution(
                execution_id=execution_id,
                principal_id=principal_id,
                operation=getattr(task, "task_type", "local-analysis"),
                capability=capability,
                payload_digest=payload_digest,
                base_state_version=snapshot.state_version,
            )

            committed = {}

            def commit(execution_spec, produced) -> None:
                # Reconstruct the concrete verifier result at the commit boundary.
                # The offline admission adapter's boolean is not itself commit evidence.
                verification = self.verifier.verify_output(
                    produced,
                    stage="runtime_result",
                )
                if (
                    not verification.is_well_formed()
                    or verification.valid is not True
                    or verification.stage != "runtime_result"
                ):
                    raise PermissionError("offline_runtime_result_verification_failed")

                state = NORYXState(
                    input_digest=payload_digest,
                    goal=getattr(task, "objective", ""),
                    subtasks=[],
                    selected_models=[],
                    hypotheses=[],
                    verification_results=[
                        {
                            "stage": verification.stage,
                            "valid": verification.valid,
                            "reason": verification.reason,
                        }
                    ],
                    # No calibrated confidence estimate exists for this check.
                    confidence=0.0,
                    final_answer=produced.decode("utf-8", errors="replace")
                    if isinstance(produced, bytes)
                    else str(produced),
                    status="completed",
                )

                principal_key_fingerprint = hashlib.sha256(
                    f"offline-principal:{execution_spec.principal_id}".encode("utf-8")
                ).hexdigest()

                state_commit = self.state.commit(
                    state,
                    execution_id=execution_spec.execution_id,
                    task_id=task_id,
                    verification_valid=verification.valid,
                    verification_stage=verification.stage,
                    principal_id=execution_spec.principal_id,
                    principal_key_fingerprint=principal_key_fingerprint,
                )
                committed["state_commit"] = state_commit
                # Offline memory follows the same invariant: commit first, persist second.
                committed["memory_persisted"] = True
                try:
                    final_text = (
                        produced.decode("utf-8", errors="replace")
                        if isinstance(produced, bytes)
                        else str(produced)
                    )
                    memory_items = (
                        MemoryItem(
                            "task:" + execution_spec.execution_id + ":" + task_id,
                            final_text,
                            kind="working",
                            source=task_id,
                            importance=0.5,
                            execution_id=execution_spec.execution_id,
                        ),
                        MemoryItem(
                            "execution:" + execution_spec.execution_id + ":final",
                            final_text,
                            kind="working",
                            source=task_id,
                            importance=0.7,
                            execution_id=execution_spec.execution_id,
                        ),
                    )
                    put_many = getattr(self.memory, "put_many", None)
                    if not callable(put_many):
                        raise RuntimeError("atomic_memory_batch_required")
                    put_many(memory_items)
                except Exception as memory_error:
                    committed["memory_persisted"] = False
                    self.audit.record(
                        "memory_post_commit_persistence_failure",
                        task_id=task_id,
                        execution_id=execution_spec.execution_id,
                        error=type(memory_error).__name__,
                    )

            sync_envelope = self._offline.execute(
                execution=execution,
                payload=payload,
                execute=lambda: local_executor(task),
                commit=commit,
            )

            return {
                "status": "completed",
                "task_id": task_id,
                "execution_id": execution_id,
                "state_commit": committed["state_commit"],
                "memory_persisted": committed.get("memory_persisted", False),
                "sync_envelope": sync_envelope,
            }

        except Exception as exc:
            reason = str(exc) or "offline_execution_failed"
            self.audit.record(
                "offline_execution_rejected",
                task_id=task_id,
                execution_id=execution_id,
                reason=reason,
            )
            return {
                "status": "rejected",
                "reason": reason,
                "task_id": task_id,
                "execution_id": execution_id,
            }

    def run_hypersynth(
        self,
        task: TaskSpec,
        interaction_context: InteractionContext | None = None,
        *,
        session_client_id: str | None = None,
        authenticated_user_principal=None,
        authorization_grant_resolver=None,
    ):
        if session_client_id is not None and (
            type(session_client_id) is not str
            or not session_client_id.strip()
        ):
            return self._rejection(
                None, getattr(task, "task_id", None),
                "session_client_id_invalid", self.audit,
            )
        constraints = getattr(task, "constraints", {})
        browser_origin = (
            isinstance(constraints, dict)
            and constraints.get("_noryx7_origin") == "noryx-browser"
        )
        if browser_origin and (
            session_client_id is None
            or session_client_id != constraints.get("_noryx7_client_id")
        ):
            return self._rejection(
                None, getattr(task, "task_id", None),
                "session_client_binding_mismatch", self.audit,
            )
        execution_id = getattr(task, "execution_id", None) or uuid4().hex
        if getattr(task, "execution_id", None) != execution_id:
            task = replace(task, execution_id=execution_id)

        recovery_state, recovery_epoch = self.recovery.snapshot()
        if recovery_state.value != "normal":
            self.audit.record(
                "recovery_execution_denied",
                task_id=getattr(task, "task_id", None),
                execution_id=execution_id,
                reason="recovery_state_denies_execution",
            )
            return {
                "status": "rejected",
                "reason": "recovery_state_denies_execution",
                "task_id": getattr(task, "task_id", None),
                "execution_id": execution_id,
            }

        task_id = getattr(task, "task_id", None)
        envelope = None

        try:
            if interaction_context is None and self.user_understanding is not None:
                content = UserContent(
                    content_id=task_id or execution_id,
                    text=str(getattr(task, "input", "")),
                    source="runtime_task_input",
                )
                profile = self.user_understanding.build_profile((content,))
                interaction_context = build_interaction_context(profile)
                self.audit.record(
                    "user_understanding_derived",
                    task_id=task_id,
                    execution_id=execution_id,
                    profile_id=profile.profile_id,
                    context_id=interaction_context.context_id,
                    consent=self.user_understanding.consent.value,
                )
            envelope = self._context_envelope(
                task,
                interaction_context,
                execution_id,
            )

            envelope = OrchestrationCoordinator.with_intent_digest(
                envelope,
                f"{task.task_type}|{task.objective}",
            )

            envelope, transition = OrchestrationCoordinator.transition(
                envelope,
                OrchestrationStage.ROUTED,
            )

            self.audit.record(
                "orchestration_transition",
                task_id=task_id,
                execution_id=execution_id,
                stage=envelope.stage.value,
                envelope_digest=transition.envelope_digest,
            )

            result = self.hypersynth.run(
                task,
                interaction_context=interaction_context,
                preferred_agent=(
                    "noryx7-llm"
                    if self._model_fabric is not None
                    else None
                ),
                session_client_id=session_client_id,
                authenticated_principal=self.runtime_principal_identity,
                authenticated_user_principal=authenticated_user_principal,
                authorization_grant_resolver=authorization_grant_resolver,
            )

            if not isinstance(result, dict):
                return self._rejection(
                    envelope,
                    task_id,
                    "malformed_hypersynth_result",
                    self.audit, execution_id=execution_id,
                )

            if result.get("execution_id") != execution_id:
                return self._rejection(
                    envelope,
                    task_id,
                    "task_identity_mismatch",
                    self.audit, execution_id=execution_id,
                )

            if result.get("status") == "completed_uncommitted":
                verification = result.get("verification")
                fabric_result = result.get("universal_intelligence")
                results = result.get("results")
                if not (
                    type(verification) is VerificationResult
                    and verification.is_well_formed()
                    and verification.valid
                    and verification.stage == "hypersynth_result"
                    and getattr(fabric_result, "commit_eligible", None) is False
                    and result.get("commit_eligible") is False
                    and isinstance(results, tuple)
                    and results
                ):
                    return self._rejection(envelope, task_id, "invalid_uncommitted_execution_contract", self.audit, verification=verification, execution_id=execution_id)
                final_result = results[-1]
                final_answer = getattr(final_result, "output", None)
                agent_id = getattr(final_result, "agent_id", None)
                if not isinstance(final_answer, str) or not isinstance(agent_id, str) or not agent_id.strip():
                    return self._rejection(envelope, task_id, "invalid_uncommitted_execution_result", self.audit, execution_id=execution_id)
                runtime_verification = self.verifier.verify_output(final_answer, stage="runtime_result")
                if not (runtime_verification.is_well_formed() and runtime_verification.valid and runtime_verification.stage == "runtime_result"):
                    return self._rejection(envelope, task_id, runtime_verification.reason or "runtime_verification_failed", self.audit, verification=runtime_verification, execution_id=execution_id)
                try:
                    self._principal_binding(agent_id)
                    self.recovery.require_normal(expected_epoch=recovery_epoch)
                except (PermissionError, LookupError) as exc:
                    return self._rejection(envelope, task_id, "uncommitted_result_authority_or_recovery_denied", self.audit, error=type(exc).__name__, execution_id=execution_id)
                self.audit.record("execution_completed_without_state_commit", task_id=task_id, execution_id=execution_id, commit_reason=result.get("commit_block_reason"))
                return {**result, "status": "completed_uncommitted", "task_id": task_id, "execution_id": execution_id, "result": final_answer, "verification": runtime_verification, "hypersynth_verification": verification, "orchestration_stage": "verification_uncommitted", "state_commit": None, "memory_persisted": False, "audit": self.audit.snapshot()}

            if result.get("status") != "completed":
                verification = result.get("verification")
                reason = "hypersynth_rejected"
                if type(verification) is VerificationResult:
                    reason = verification.reason or reason
                return self._rejection(
                    envelope,
                    task_id,
                    reason,
                    self.audit,
                    verification=verification, execution_id=execution_id,
                )

            verification = result.get("verification")

            if not (
                type(verification) is VerificationResult
                and verification.is_well_formed()
                and verification.valid
                and verification.stage == "hypersynth_result"
            ):
                return self._rejection(
                    envelope,
                    task_id,
                    "invalid_hypersynth_verification",
                    self.audit,
                    verification=verification, execution_id=execution_id,
                )

            results = result.get("results")

            if not isinstance(results, tuple) or not results:
                return self._rejection(
                    envelope,
                    task_id,
                    "invalid_hypersynth_results",
                    self.audit, execution_id=execution_id,
                )

            final_result = results[-1]
            final_answer = getattr(final_result, "output", None)
            agent_id = getattr(final_result, "agent_id", None)

            if not isinstance(final_answer, str):
                return self._rejection(
                    envelope,
                    task_id,
                    "invalid_hypersynth_output",
                    self.audit, execution_id=execution_id,
                )

            runtime_verification = self.verifier.verify_output(
                final_answer,
                stage="runtime_result",
            )

            if not (
                type(runtime_verification) is VerificationResult
                and runtime_verification.is_well_formed()
                and runtime_verification.valid is True
                and runtime_verification.stage == "runtime_result"
            ):
                reason = (
                    runtime_verification.reason
                    if type(runtime_verification) is VerificationResult
                    and runtime_verification.is_well_formed()
                    else "runtime_verification_malformed"
                )
                return self._rejection(
                    envelope, task_id, reason or "runtime_verification_failed",
                    self.audit,
                    verification=runtime_verification if type(runtime_verification) is VerificationResult else None,
                    execution_id=execution_id,
                )

            plan_material = repr(result.get("plan", ""))

            if not plan_material.strip():
                plan_material = task.objective

            if len(plan_material.encode("utf-8")) > 2048:
                plan_material = plan_material.encode("utf-8")[:2048].decode(
                    "utf-8",
                    "ignore",
                )

            envelope = OrchestrationCoordinator.with_plan_digest(
                envelope,
                plan_material,
            )

            envelope, transition = OrchestrationCoordinator.transition(
                envelope,
                OrchestrationStage.PLANNED,
            )

            self.audit.record(
                "orchestration_transition",
                task_id=task_id,
                execution_id=execution_id,
                stage=envelope.stage.value,
                envelope_digest=transition.envelope_digest,
            )

            envelope, transition = OrchestrationCoordinator.transition(
                envelope,
                OrchestrationStage.EXECUTING,
            )

            self.audit.record(
                "orchestration_transition",
                task_id=task_id,
                execution_id=execution_id,
                stage=envelope.stage.value,
                envelope_digest=transition.envelope_digest,
            )

            envelope, transition = OrchestrationCoordinator.transition(
                envelope,
                OrchestrationStage.VERIFYING,
            )

            self.audit.record(
                "orchestration_transition",
                task_id=task_id,
                execution_id=execution_id,
                stage=envelope.stage.value,
                envelope_digest=transition.envelope_digest,
            )

            if not isinstance(agent_id, str) or not agent_id.strip():
                return self._rejection(
                    envelope,
                    task_id,
                    "agent_identity_missing",
                    self.audit,
                    verification=runtime_verification, execution_id=execution_id,
                )

            verification_results = [
                {
                    "stage": verification.stage,
                    "valid": verification.valid,
                    "reason": verification.reason,
                },
                {
                    "stage": runtime_verification.stage,
                    "valid": runtime_verification.valid,
                    "reason": runtime_verification.reason,
                },
            ]

            reflection = result.get("reflection")
            try:
                confidence = getattr(reflection, "confidence", None)
            except Exception:
                confidence = None

            # Missing or malformed self-assessment is absence of evidence,
            # never a reason to persist maximum confidence.
            if type(confidence) not in (int, float):
                confidence = 0.0
            else:
                try:
                    numeric_confidence = float(confidence)
                except (OverflowError, TypeError, ValueError):
                    numeric_confidence = 0.0
                if not isfinite(numeric_confidence):
                    numeric_confidence = 0.0
                confidence = max(0.0, min(1.0, numeric_confidence))

            state = NORYXState(
                input_digest=hashlib.sha256(
                    str(task.input).encode("utf-8")
                ).hexdigest(),
                goal=task.objective,
                subtasks=[
                    getattr(item, "task_id", task_id)
                    for item in results
                ],
                selected_models=sorted(
                    {
                        getattr(item, "agent_id", agent_id)
                        for item in results
                        if isinstance(
                            getattr(item, "agent_id", agent_id),
                            str,
                        )
                    }
                ),
                hypotheses=[],
                verification_results=verification_results,
                confidence=confidence,
                final_answer=final_answer,
                status="verified",
            )

            try:
                registry = getattr(self.router, "identity_registry", None)
                if registry is not self.identity_registry:
                    raise PermissionError("runtime_identity_registry_mismatch")

                def commit_under_trusted_identity(identity):
                    agent = self.router.route(agent_id)
                    if getattr(agent, "identity", None) != identity:
                        raise PermissionError("agent_identity_binding_changed")
                    principal_key_fingerprint = hashlib.sha256(
                        identity.public_key
                    ).hexdigest()
                    return self.state.commit(
                        state,
                        execution_id=execution_id,
                        task_id=task_id,
                        principal_id=identity.agent_id,
                        principal_key_fingerprint=principal_key_fingerprint,
                        verification_valid=True,
                        verification_stage="runtime_result",
                    )

                def commit_with_trusted_identity():
                    return registry.with_trusted_identity(
                        agent_id, commit_under_trusted_identity,
                    )

                def commit_with_qualification():
                    qualification_registry = self.qualification_registry
                    if qualification_registry is None:
                        return commit_with_trusted_identity()
                    snapshots = result.get("qualification_snapshots")
                    required_version = (
                        task.constraints.get("_noryx7_skill_version", "1")
                        if isinstance(task.constraints, dict) else "1"
                    )
                    expected_bindings = {
                        (getattr(item, "agent_id", None), task.task_type, required_version)
                        for item in results
                    }
                    actual_bindings = {
                        (getattr(snapshot, "agent_id", None),
                         getattr(snapshot, "skill_name", None),
                         getattr(snapshot, "version", None))
                        for snapshot in snapshots
                    } if type(snapshots) is tuple else set()
                    if (
                        type(snapshots) is not tuple
                        or not snapshots
                        or actual_bindings != expected_bindings
                    ):
                        raise PermissionError("qualification_commit_evidence_missing")
                    return qualification_registry.run_if_unchanged(
                        snapshots, commit_with_trusted_identity,
                    )

                # Recovery epoch, qualification revisions and identity are
                # fenced across the bounded durable commit. No authority
                # transition may interleave with state commitment.
                commit = self.recovery.run_if_normal(
                    commit_with_qualification,
                    expected_epoch=recovery_epoch,
                )
            except Exception as exc:
                return self._rejection(
                    envelope,
                    task_id,
                    "state_commit_failed",
                    self.audit,
                    error=type(exc).__name__, execution_id=execution_id,
                )

            envelope, transition = OrchestrationCoordinator.transition(
                envelope,
                OrchestrationStage.COMMITTED,
            )

            # Memory is updated only after the durable state commit has succeeded.
            memory_persisted = True
            try:
                memory_items = (
                    MemoryItem(
                        "task:" + execution_id + ":" + task_id,
                        final_answer,
                        kind="working",
                        source=task_id,
                        importance=0.5,
                        execution_id=execution_id,
                    ),
                    MemoryItem(
                        "execution:" + execution_id + ":final",
                        final_answer,
                        kind="working",
                        source=task_id,
                        importance=0.7,
                        execution_id=execution_id,
                    ),
                )
                put_many = getattr(self.memory, "put_many", None)
                if not callable(put_many):
                    raise RuntimeError("atomic_memory_batch_required")
                put_many(memory_items)
            except Exception as memory_error:
                memory_persisted = False
                self.audit.record(
                    "memory_post_commit_persistence_failure",
                    task_id=task_id,
                    execution_id=execution_id,
                    error=type(memory_error).__name__,
                )

            self.audit.record(
                "state_commit",
                task_id=task_id,
                execution_id=execution_id,
                sequence=commit.sequence,
            )

            self.audit.record(
                "orchestration_committed",
                task_id=task_id,
                execution_id=execution_id,
                envelope_digest=transition.envelope_digest,
            )

            return {
                **result,
                "status": "completed",
                "task_id": task_id,
                "execution_id": execution_id,
                "result": final_answer,
                "verification": runtime_verification,
                "hypersynth_verification": verification,
                "orchestration_stage": envelope.stage.value,
                "state_commit": commit,
                "memory_persisted": memory_persisted,
                "audit": self.audit.snapshot(),
            }

        except (PermissionError, LookupError) as exc:
            return self._rejection(
                envelope,
                task_id,
                "agent_identity_untrusted",
                self.audit,
                error=type(exc).__name__, execution_id=execution_id,
            )

        except Exception as exc:
            return self._rejection(
                envelope,
                task_id,
                "hypersynth_runtime_integration_failed",
                self.audit,
                error=type(exc).__name__, execution_id=execution_id,
            )

    @staticmethod
    def _default_interaction_context(task: TaskSpec) -> InteractionContext:
        context_id = hashlib.sha256(
            f"runtime:{getattr(task, "task_id", "")}".encode("utf-8")
        ).hexdigest()
        return InteractionContext(
            profile_id="runtime",
            signals=(),
            context_id=context_id,
        )

    def _context_envelope(
        self,
        task: TaskSpec,
        interaction_context: InteractionContext | None,
        execution_id: str,
        principal_id: str | None = None,
    ) -> OrchestrationEnvelope:
        if interaction_context is None:
            interaction_context = self._default_interaction_context(task)

        if not isinstance(interaction_context, InteractionContext):
            raise TypeError("interaction_context_required")

        interaction_context.as_prompt_context()

        principal = (
            principal_id
            or getattr(task, "principal_id", None)
            or "deterministic"
        )

        envelope = OrchestrationEnvelope(
            request_id=task.task_id,
            principal_id=principal,
            operation=task.task_type,
            interaction_context=interaction_context,
        )

        envelope, _ = OrchestrationCoordinator.transition(
            envelope,
            OrchestrationStage.UNDERSTOOD,
        )
        envelope, _ = OrchestrationCoordinator.transition(
            envelope,
            OrchestrationStage.REPRESENTED,
        )

        return envelope

    def _principal_binding(
        self,
        agent_id: str,
    ) -> tuple[str, str | None]:
        registry = getattr(self.router, "identity_registry", None)
        try:
            agent = self.router.route(agent_id)
        except LookupError:
            if registry is not None:
                raise PermissionError("agent_identity_untrusted") from None
            raise

        if registry is None:
            return agent_id, None

        identity = getattr(agent, "identity", None)

        if registry.is_trusted(identity) is not True:
            raise PermissionError("agent_identity_untrusted")

        fingerprint = hashlib.sha256(
            identity.public_key
        ).hexdigest()

        return identity.agent_id, fingerprint

    def _rejection(
        self,
        envelope: OrchestrationEnvelope | None,
        task_id: str | None,
        reason: str,
        audit: AuditLog,
        verification: VerificationResult | None = None,
        execution_id: str | None = None,
        error: str | None = None,
    ) -> dict:
        if not isinstance(reason, str) or not reason.strip():
            reason = "controlled_runtime_failure"

        orchestration_stage = OrchestrationStage.REJECTED.value

        if envelope is not None:
            try:
                if envelope.stage not in (
                    OrchestrationStage.COMMITTED,
                    OrchestrationStage.REJECTED,
                ):
                    envelope, _ = OrchestrationCoordinator.reject(envelope)
                orchestration_stage = envelope.stage.value
            except Exception:
                orchestration_stage = OrchestrationStage.REJECTED.value

        audit.record(
            "orchestration_rejection",
            task_id=task_id,
            reason=reason,
            orchestration_stage=orchestration_stage,
        )

        result = {
            "status": "rejected",
            "reason": reason,
            "task_id": task_id,
            "execution_id": execution_id,
            "orchestration_stage": orchestration_stage,
        }
        if error is not None:
            result["error"] = error
        if verification is not None:
            result["verification"] = verification
        return result

    @staticmethod
    def _plan_material(subtasks) -> str:
        if subtasks is None:
            raise ValueError("subtasks_required")

        try:
            material = json.dumps(
                [
                    {
                        "task_id": getattr(item, "task_id", ""),
                        "task_type": getattr(item, "task_type", ""),
                        "objective": getattr(item, "objective", ""),
                        "input": getattr(item, "input", ""),
                        "constraints": getattr(item, "constraints", {}),
                        "risk_class": getattr(item, "risk_class", ""),
                    }
                    for item in subtasks
                ],
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                default=str,
            )
        except Exception as exc:
            raise ValueError("plan_material_invalid") from exc

        if not material.strip():
            raise ValueError("plan_material_empty")

        return material

    def run(self, task: TaskSpec, agent_id: str = "deterministic", interaction_context: InteractionContext | None = None):
        started = time.monotonic()
        deadline = started + self.limits.max_task_seconds
        task_id = getattr(task, "task_id", None)
        execution_id = getattr(task, "execution_id", "") or uuid4().hex
        envelope = None
        recovery_state, recovery_epoch = self.recovery.snapshot()
        if recovery_state.value != "normal":
            self.audit.record("recovery_execution_denied", task_id=task_id, reason="recovery_state_denies_execution")
            return {"status": "rejected", "reason": "recovery_state_denies_execution", "task_id": task_id}
        def deadline_exceeded() -> bool:
            return time.monotonic() > deadline
        try:
            task_check = self.verifier.verify_task(task)
        except Exception:
            self.audit.record("task_verification_failure", task_id=task_id, reason="controlled_runtime_failure")
            return {"status": "rejected", "reason": "controlled_runtime_failure", "task_id": task_id}
        self.audit.record("task_verification", task_id=task_id, valid=task_check.valid, reason=task_check.reason)
        if not task_check.valid:
            return {"status": "rejected", "reason": task_check.reason, "verification": task_check}
        if not self.limits.validate_input(task.input):
            verification = VerificationResult(
                False,
                "runtime_result",
                "input_limit_exceeded",
            )
            result = {
                "status": "rejected",
                "reason": "input_limit_exceeded",
                "task_id": task_id,
                "verification": verification,
            }
            self.audit.record("task_rejected", task_id=task_id, reason=result["reason"])
            return result
        if deadline_exceeded():
            self.audit.record("task_timeout", task_id=task_id, reason="max_task_seconds_exceeded")
            return {"status": "rejected", "reason": "max_task_seconds_exceeded", "task_id": task_id}
        try:
            operational_fabric = self.hypersynth.operational_fabric
            if operational_fabric is not None:
                agent, qualification_decision = operational_fabric.select(task, preferred=agent_id)
                if not qualification_decision.accepted or agent is None:
                    return {"status": "rejected", "reason": qualification_decision.reason, "task_id": task_id}
                if agent.agent_id != agent_id:
                    return {"status": "rejected", "reason": "requested_agent_not_qualified", "task_id": task_id}
            else:
                agent = self.router.route(agent_id)
            principal_id, principal_key_fingerprint = self._principal_binding(agent.agent_id)
        except LookupError:
            return {"status": "rejected", "reason": "agent_unavailable", "task_id": task_id}
        except PermissionError:
            return {"status": "rejected", "reason": "agent_identity_untrusted", "task_id": task_id}
        if agent is None:
            return {"status": "rejected", "reason": "agent_unavailable", "task_id": task_id}
        try:
            envelope = self._context_envelope(task, interaction_context, execution_id, principal_id)
            envelope = OrchestrationCoordinator.with_intent_digest(envelope, task.objective)
            self.audit.record("orchestration_context", task_id=task_id, context_id=envelope.interaction_context.context_id,
                              envelope_digest=OrchestrationCoordinator.digest(envelope))
        except (TypeError, ValueError):
            self.audit.record("orchestration_rejection", task_id=task_id, reason="invalid_interaction_context")
            return {"status": "rejected", "reason": "invalid_interaction_context", "task_id": task_id}
        try:
            subtasks = self.decomposer.decompose(task)
            envelope, _ = OrchestrationCoordinator.transition(envelope, OrchestrationStage.ROUTED)
            envelope = OrchestrationCoordinator.with_plan_digest(envelope, self._plan_material(subtasks))
            envelope, _ = OrchestrationCoordinator.transition(envelope, OrchestrationStage.PLANNED)
        except LookupError:
            return self._rejection(envelope, task_id, "agent_unavailable", self.audit)
        except Exception:
            return self._rejection(envelope, task_id, "routing_failure", self.audit)
        if len(subtasks) > self.limits.max_actions_per_task:
            return self._rejection(envelope, task_id, "max_actions_per_task_exceeded", self.audit)
        envelope, _ = OrchestrationCoordinator.transition(envelope, OrchestrationStage.EXECUTING)
        results = []
        for subtask in subtasks:
            if deadline_exceeded():
                return self._rejection(envelope, task_id, "max_task_seconds_exceeded", self.audit)
            child = TaskSpec(subtask.subtask_id, subtask.task_type, subtask.objective, task.input,
                             task.constraints, task.verification_requirements, task.risk_class, execution_id)
            action = ActionSpec("act:" + child.task_id, "compute", execution_id=child.execution_id, risk_class=child.risk_class)
            qualification_snapshot = None
            if operational_fabric is not None:
                qualified_agent, qualification_decision = operational_fabric.select(child, preferred=agent.agent_id)
                if (
                    not qualification_decision.accepted
                    or qualified_agent is None
                    or qualified_agent.agent_id != agent.agent_id
                ):
                    return self._rejection(envelope, child.task_id, "agent_skill_qualification_changed", self.audit)
                try:
                    qualification_snapshot = operational_fabric.qualification_snapshot(
                        child, qualified_agent.agent_id,
                    )
                except Exception:
                    return self._rejection(envelope, child.task_id, "qualification_snapshot_unavailable", self.audit)
            try:
                decision, result = self.recovery.run_if_normal(
                    lambda: self.action_gate.authorize_and_execute(
                        action, lambda: agent.run(child), calls_used=len(results), execution_id=child.execution_id),
                    expected_epoch=recovery_epoch,
                )
            except PermissionError as exc:
                return self._rejection(envelope, child.task_id, str(exc), self.audit)
            except Exception:
                return self._rejection(envelope, child.task_id, "action_execution_failure", self.audit)
            self.audit.record("action_gate", task_id=child.task_id, allowed=decision.allowed, reason=decision.reason)
            if not decision.allowed:
                return self._rejection(envelope, child.task_id, decision.reason, self.audit, verification=decision.verification)
            if not isinstance(result, AgentResult) or not result.is_well_formed():
                return self._rejection(envelope, child.task_id, "malformed_agent_result", self.audit)
            if result.agent_id != agent.agent_id:
                verification = VerificationResult(
                    False,
                    "agent_result",
                    "agent_identity_mismatch",
                )
                return self._rejection(
                    envelope,
                    child.task_id,
                    "agent_identity_mismatch",
                    self.audit,
                    verification=verification,
                )
            if result.task_id != child.task_id:
                verification = VerificationResult(
                    False,
                    "agent_result",
                    "task_identity_mismatch",
                )
                return self._rejection(
                    envelope,
                    child.task_id,
                    "task_identity_mismatch",
                    self.audit,
                    verification=verification,
                )
            if result.execution_id != execution_id:
                return self._rejection(envelope, child.task_id, "execution_identity_mismatch", self.audit)
            if result.status != "completed":
                return self._rejection(envelope, child.task_id, "invalid_result_status", self.audit)
            if result.verification is None or not result.verification.is_well_formed() or not result.verification.valid:
                return self._rejection(envelope, child.task_id, "unverified_agent_result", self.audit)
            if result.verification.stage != "agent_result":
                return self._rejection(envelope, child.task_id, "verification_stage_mismatch", self.audit)
            if operational_fabric is not None:
                admission = operational_fabric.admit(
                    child, result, selected_agent_id=agent.agent_id,
                    qualification_snapshot=qualification_snapshot,
                )
                if not (
                    type(admission) is VerificationResult
                    and admission.is_well_formed()
                    and admission.valid is True
                    and admission.stage == "agent_result"
                ):
                    return self._rejection(
                        envelope, child.task_id,
                        admission.reason if type(admission) is VerificationResult and admission.is_well_formed() else "agent_admission_verification_invalid",
                        self.audit,
                        verification=admission if type(admission) is VerificationResult else None,
                    )
            if deadline_exceeded():
                return self._rejection(envelope, child.task_id, "max_task_seconds_exceeded", self.audit)
            output = result.output
            if not self.limits.validate_output(output) or not self.limits.validate_output_items(output):
                return self._rejection(envelope, child.task_id, "output_limit_exceeded", self.audit)
            runtime_verification = self.verifier.verify_output(output, stage="runtime_result")
            if not (
                type(runtime_verification) is VerificationResult
                and runtime_verification.is_well_formed()
                and runtime_verification.valid is True
                and runtime_verification.stage == "runtime_result"
            ):
                return self._rejection(
                    envelope, child.task_id, "runtime_output_verification_failed",
                    self.audit,
                    verification=runtime_verification if type(runtime_verification) is VerificationResult else None,
                )
            results.append(result)
        if deadline_exceeded():
            return self._rejection(envelope, task_id, "max_task_seconds_exceeded", self.audit)
        envelope, _ = OrchestrationCoordinator.transition(envelope, OrchestrationStage.VERIFYING)
        expected_task_ids = tuple(x.subtask_id for x in subtasks)
        aggregate_verification = self.verifier.verify_agent_results(
            results, expected_agent_id=agent.agent_id, expected_execution_id=execution_id,
            expected_task_ids=expected_task_ids)
        if (
            type(aggregate_verification) not in (tuple, list)
            or not aggregate_verification
            or any(
                type(check) is not VerificationResult
                or not check.is_well_formed()
                or check.valid is not True
                or check.stage != "runtime_results"
                for check in aggregate_verification
            )
        ):
            aggregate_checks = (
                aggregate_verification
                if type(aggregate_verification) in (tuple, list)
                else ()
            )
            failed = next(
                (
                    check for check in aggregate_checks
                    if type(check) is not VerificationResult
                    or not check.is_well_formed()
                    or check.valid is not True
                    or check.stage != "runtime_results"
                ),
                VerificationResult(False, "runtime_results", "aggregate_verification_malformed"),
            )
            return self._rejection(
                envelope, task_id,
                failed.reason if type(failed) is VerificationResult and failed.is_well_formed() else "aggregate_verification_failed",
                self.audit,
                verification=failed if type(failed) is VerificationResult else None,
            )
        final_answer = results[-1].output if results else ""
        state = NORYXState(
            input_digest=hashlib.sha256(str(task.input).encode("utf-8")).hexdigest(),
            goal=task.objective,
            subtasks=[x.subtask_id for x in subtasks],
            selected_models=[agent_id],
            verification_results=[{"stage": check.stage, "valid": check.valid, "reason": check.reason} for check in aggregate_verification],
            # This legacy path has no calibrated confidence source.
            confidence=0.0,
            final_answer=str(final_answer),
            status="verified",
        )
        try:
            # Fence the final state commit with the same recovery epoch that
            # admitted execution. A recovery transition after verification
            # must prevent a success-shaped durable commit.
            def commit_verified_state():
                current_principal_id, current_key_fingerprint = self._principal_binding(
                    agent.agent_id
                )
                if (
                    current_principal_id != principal_id
                    or current_key_fingerprint != principal_key_fingerprint
                ):
                    raise PermissionError("principal_binding_changed")
                return self.state.commit(
                    state, execution_id=execution_id, task_id=task_id,
                    principal_id=principal_id, principal_key_fingerprint=principal_key_fingerprint,
                    verification_valid=True, verification_stage="runtime_result",
                )

            commit = self.recovery.run_if_normal(
                commit_verified_state,
                expected_epoch=recovery_epoch,
            )
            envelope, _ = OrchestrationCoordinator.transition(envelope, OrchestrationStage.COMMITTED)
        except Exception as exc:
            return self._rejection(envelope, task_id, "state_commit_failed", self.audit, error=type(exc).__name__)
        self.audit.record("state_commit", task_id=task_id, execution_id=execution_id, sequence=commit.sequence)
        return {"status": "completed", "task_id": task_id, "execution_id": execution_id,
                "result": final_answer, "results": tuple(results),
                "verification": aggregate_verification,
                "orchestration_stage": envelope.stage.value, "state_commit": commit,
                "audit": self.audit.snapshot()}
