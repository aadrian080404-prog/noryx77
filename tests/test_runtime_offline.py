import hashlib
import json

from core.contracts import TaskSpec
from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
from core.offline import OfflineSnapshot
from core.runtime import NORYXRuntime


def _snapshot(principal: str, issued_at: int = 100) -> OfflineSnapshot:
    body = {
        "snapshot_id": "snap-1",
        "principal_id": principal,
        "issued_at": issued_at,
        "policy_version": "policy-1",
        "artifact_version": "artifact-1",
        "capabilities": ("compute_local",),
        "state_version": "0",
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    return OfflineSnapshot(**body, integrity_digest=hashlib.sha256(canonical).hexdigest())


def _runtime(queue_path: str | None = None, *, reconnect_evidence_verifier=None,
             network_continuity_controller=None) -> NORYXRuntime:
    provider = InMemoryKeyProvider({"offline-1": b"K" * 32})
    cipher = AuthenticatedCipher(provider)
    runtime = NORYXRuntime(
        state_journal_path=(queue_path + ".state.sqlite3") if queue_path else None,
        state_journal_cipher=cipher if queue_path else None,
        state_journal_key_id="offline-1" if queue_path else None,
        state_journal_require_encryption=bool(queue_path),
        memory_store_path=(queue_path + ".memory.sqlite3") if queue_path else None,
        memory_store_cipher=cipher if queue_path else None,
        memory_store_key_id="offline-1" if queue_path else None,
    )
    runtime.configure_offline(
        cipher=cipher,
        key_id="offline-1",
        snapshot_authenticator=lambda snapshot: snapshot.snapshot_id == "snap-1",
        clock=lambda: 100,
        queue_path=queue_path,
        reconnect_evidence_verifier=reconnect_evidence_verifier,
        network_continuity_controller=network_continuity_controller,
    )
    return runtime


def test_runtime_offline_uses_shared_policy_verification_recovery_and_state():
    runtime = _runtime()
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")

    result = runtime.run_offline(task, capability="compute_local", local_executor=lambda task: "local-result")

    assert result["status"] == "completed"
    assert result["state_commit"].verification_stage == "runtime_result"
    assert result["state_commit"].state.status == "committed"
    assert result["state_commit"].state.confidence == 0.0
    assert result["state_commit"].state.verification_results == [
        {"stage": "runtime_result", "valid": True, "reason": "output_present"}
    ]
    assert result["sync_envelope"].ciphertext != b""
    assert runtime.offline is not None
    assert runtime.offline.network_continuity_gate_attached is False
    assert runtime.offline.state.value == "sync_pending"


def test_runtime_offline_rejects_unconfigured_execution():
    runtime = NORYXRuntime()
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")

    result = runtime.run_offline(task, capability="compute_local", local_executor=lambda task: "ok")

    assert result["status"] == "rejected"
    assert result["reason"] == "offline_not_configured"


def test_runtime_offline_does_not_commit_unverified_result():
    runtime = _runtime()
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")

    result = runtime.run_offline(task, capability="compute_local", local_executor=lambda task: object())

    assert result["status"] == "rejected"
    assert len(runtime.state) == 0
    assert len(runtime.offline.queue) == 0



def test_runtime_offline_durable_queue_survives_runtime_restart(tmp_path):
    queue_path = str(tmp_path / "offline-outbox.sqlite3")
    runtime = _runtime(queue_path)
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")

    result = runtime.run_offline(task, capability="compute_local", local_executor=lambda task: "local-result")
    assert result["status"] == "completed"
    assert len(runtime.offline.queue.snapshot()) == 1
    runtime.close()

    reopened = _runtime(queue_path)
    pending = reopened.offline.queue.snapshot()
    assert len(pending) == 1
    assert pending[0].execution.execution_id == "exec-1"
    assert reopened.offline.queue.decrypt("exec-1") != b""
    reopened.close()



def test_runtime_reconciles_prepared_queue_records_against_state_store(tmp_path):
    queue_path = str(tmp_path / "offline-reconcile.sqlite3")
    runtime = _runtime(queue_path)
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    from core.offline import OfflineExecution

    payload = b"prepared"
    execution = OfflineExecution(
        "exec-1", "exec-1", "local-analysis", "compute_local",
        hashlib.sha256(payload).hexdigest(), "0",
    )
    runtime.offline.queue.enqueue(execution, payload)

    result = runtime.reconcile_offline_queue()
    assert result == {"promoted": 0, "discarded": 1}
    assert len(runtime.offline.queue) == 0
    runtime.close()



def test_runtime_offline_durable_queue_requires_encrypted_state_journal(tmp_path):
    import pytest

    provider = InMemoryKeyProvider({"offline-1": b"K" * 32})
    cipher = AuthenticatedCipher(provider)
    runtime = NORYXRuntime()
    with pytest.raises(ValueError, match="requires_state_journal"):
        runtime.configure_offline(
            cipher=cipher, key_id="offline-1",
            snapshot_authenticator=lambda snapshot: True,
            clock=lambda: 100,
            queue_path=str(tmp_path / "outbox.sqlite3"),
        )

    plaintext_runtime = NORYXRuntime(state_journal_path=str(tmp_path / "plain-state.sqlite3"))
    with pytest.raises(ValueError, match="requires_encrypted_state_journal"):
        plaintext_runtime.configure_offline(
            cipher=cipher, key_id="offline-1",
            snapshot_authenticator=lambda snapshot: True,
            clock=lambda: 100,
            queue_path=str(tmp_path / "outbox-plain.sqlite3"),
        )
    plaintext_runtime.close()


def test_runtime_offline_reconciliation_rejects_active_execution(tmp_path):
    import pytest
    from core.offline import OfflineState

    runtime = _runtime(str(tmp_path / "active-outbox.sqlite3"))
    runtime.offline._state = OfflineState.EXECUTING
    with pytest.raises(RuntimeError, match="during_execution"):
        runtime.reconcile_offline_queue()
    # The test forced EXECUTING without starting an operation; restore the
    # lifecycle state before exercising normal resource shutdown.
    runtime.offline._state = OfflineState.READY
    runtime.close()


def test_runtime_recovers_commit_between_state_journal_and_outbox_marker(tmp_path):
    queue_path = str(tmp_path / "commit-gap-outbox.sqlite3")
    runtime = _runtime(queue_path)
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")

    def fail_marker(_execution_id):
        raise RuntimeError("outbox_marker_unavailable")

    runtime.offline.queue.mark_committed = fail_marker
    result = runtime.run_offline(
        task, capability="compute_local",
        local_executor=lambda task: "committed-before-marker",
    )
    assert result["status"] == "rejected"
    assert runtime.state.get("exec-1") is not None
    assert runtime.offline.queue.prepared_execution_ids() == ("exec-1",)
    runtime.close()

    reopened = _runtime(queue_path)
    assert reopened.state.get("exec-1") is not None
    recovered = reopened.reconcile_offline_queue()
    assert recovered == {"promoted": 1, "discarded": 0}
    assert [item.execution.execution_id for item in reopened.offline.queue.snapshot()] == ["exec-1"]
    reopened.close()



def test_runtime_repairs_memory_projection_from_encrypted_state_journal(tmp_path):
    queue_path = str(tmp_path / "memory-repair-outbox.sqlite3")
    runtime = _runtime(queue_path)
    runtime.install_offline_snapshot(_snapshot("exec-1"))

    def fail_memory_projection(_items):
        raise OSError("memory_projection_unavailable")

    runtime.memory.put_many = fail_memory_projection
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")
    result = runtime.run_offline(
        task, capability="compute_local",
        local_executor=lambda task: "journal-authoritative-result",
    )
    assert result["status"] == "completed"
    assert result["memory_persisted"] is False
    assert runtime.state.get("exec-1") is not None
    runtime.close()

    # Runtime startup repairs the projection before serving new work.
    reopened = _runtime(queue_path)
    assert len(reopened.memory) == 2
    repaired = reopened.reconcile_committed_memory()
    assert repaired == {
        "commits_checked": 1,
        "commits_complete": 1,
        "records_repaired": 0,
    }
    assert reopened.reconcile_committed_memory() == {
        "commits_checked": 1,
        "commits_complete": 1,
        "records_repaired": 0,
    }
    reopened.close()



def test_protected_profile_rejects_offline_commit_without_independent_semantic_evidence(tmp_path):
    from core.skill_qualification import SkillQualificationRegistry
    from core.recovery import RecoveryController

    provider = InMemoryKeyProvider({"offline-1": b"K" * 32})
    cipher = AuthenticatedCipher(provider)
    qualifications = SkillQualificationRegistry(
        sqlite_path=str(tmp_path / "protected-qualifications.sqlite3"),
    )
    recovery = RecoveryController(
        sqlite_path=str(tmp_path / "protected-recovery.sqlite3"),
    )
    runtime = NORYXRuntime(
        recovery_controller=recovery,
        state_journal_path=str(tmp_path / "protected-state.sqlite3"),
        state_journal_cipher=cipher,
        state_journal_key_id="offline-1",
        state_journal_require_encryption=True,
        memory_store_path=str(tmp_path / "protected-memory.sqlite3"),
        memory_store_cipher=cipher,
        memory_store_key_id="offline-1",
        require_persistent_memory=True,
        qualification_registry=qualifications,
        independent_verifier=lambda task, assessments: None,
        require_worker_envelope=True,
    )
    try:
        runtime.configure_offline(
            cipher=cipher,
            key_id="offline-1",
            snapshot_authenticator=lambda snapshot: snapshot.snapshot_id == "snap-1",
            clock=lambda: 100,
        )
        runtime.install_offline_snapshot(_snapshot("exec-protected"))
        task = TaskSpec(
            "task-protected", "local-analysis", "analyze", {"x": 1},
            execution_id="exec-protected",
        )
        calls = []
        result = runtime.run_offline(
            task, capability="compute_local",
            local_executor=lambda received: calls.append(received) or "local-result",
        )

        assert result["status"] == "rejected"
        assert result["reason"] == (
            "protected_profile_offline_execution_requires_independent_semantic_evidence"
        )
        assert calls == []
        assert len(runtime.state) == 0
    finally:
        runtime.close()
        recovery.close()
        qualifications.close()


def test_in_memory_offline_queue_rejects_direct_commit_and_reconciliation(tmp_path):
    import pytest
    from core.offline import OfflineExecution

    runtime = _runtime()
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    payload = b"prepared"
    execution = OfflineExecution(
        "exec-1", "exec-1", "local-analysis", "compute_local",
        hashlib.sha256(payload).hexdigest(), "0",
    )
    queue = runtime.offline.queue
    queue.enqueue(execution, payload)

    with pytest.raises(PermissionError, match="authoritative_runtime"):
        queue.mark_committed("exec-1")
    with pytest.raises(PermissionError, match="authoritative_runtime"):
        queue.reconcile(committed={"exec-1"}, not_committed=set())

    assert queue.snapshot() == ()
    assert queue.prepared_execution_ids() == ("exec-1",)
    runtime.close()


def test_runtime_offline_composes_reconnect_verifier_without_defaulting_open():
    import pytest
    from core.offline import OfflineDeniedError

    denied = _runtime()
    denied.install_offline_snapshot(_snapshot("exec-denied"))
    with pytest.raises(OfflineDeniedError, match="connector_verifier_required"):
        denied.offline.begin_reconnect()
    denied.close()

    verifier_calls = []
    verifier = lambda challenge, evidence: verifier_calls.append((challenge, evidence)) or True
    configured = _runtime(reconnect_evidence_verifier=verifier)
    configured.install_offline_snapshot(_snapshot("exec-verified"))
    challenge = configured.offline.begin_reconnect()

    assert challenge.principal_id == "exec-verified"
    assert challenge.snapshot_id == "snap-1"
    assert verifier_calls == []
    configured.close()


def test_offline_reconciliation_rejects_state_commit_with_mismatched_payload_digest(tmp_path):
    import hashlib
    import pytest
    from core.state import NORYXState
    from core.offline import OfflineExecution

    runtime = _runtime(str(tmp_path / "offline-binding-digest.sqlite3"))
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    payload = b"prepared-payload"
    execution = OfflineExecution(
        "exec-1", "exec-1", "local-analysis", "compute_local",
        hashlib.sha256(payload).hexdigest(), "0",
    )
    runtime.offline.queue.enqueue(execution, payload)
    state = NORYXState(
        input_digest=hashlib.sha256(b"different-payload").hexdigest(),
        goal="different task", final_answer="not the prepared operation",
        status="completed",
    )
    fingerprint = hashlib.sha256(b"offline-principal:exec-1").hexdigest()
    runtime.state.commit(
        state, execution_id="exec-1", task_id="other-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id="exec-1", principal_key_fingerprint=fingerprint,
    )
    with pytest.raises(RuntimeError, match="offline_state_commit_binding_conflict"):
        runtime.reconcile_offline_queue()
    assert runtime.offline.queue.prepared_execution_ids() == ("exec-1",)
    runtime.close()


def test_offline_reconciliation_rejects_state_commit_with_mismatched_principal(tmp_path):
    import hashlib
    import pytest
    from core.state import NORYXState
    from core.offline import OfflineExecution

    runtime = _runtime(str(tmp_path / "offline-binding-principal.sqlite3"))
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    payload = b"prepared-payload"
    execution = OfflineExecution(
        "exec-1", "exec-1", "local-analysis", "compute_local",
        hashlib.sha256(payload).hexdigest(), "0",
    )
    runtime.offline.queue.enqueue(execution, payload)
    principal = "another-principal"
    state = NORYXState(
        input_digest=execution.payload_digest, goal="task",
        final_answer="different principal", status="completed",
    )
    fingerprint = hashlib.sha256(f"offline-principal:{principal}".encode()).hexdigest()
    runtime.state.commit(
        state, execution_id="exec-1", task_id="other-task",
        verification_valid=True, verification_stage="runtime_result",
        principal_id=principal, principal_key_fingerprint=fingerprint,
    )
    with pytest.raises(RuntimeError, match="offline_state_commit_binding_conflict"):
        runtime.reconcile_offline_queue()
    assert runtime.offline.queue.prepared_execution_ids() == ("exec-1",)
    runtime.close()


def test_offline_admission_rejects_snapshot_state_version_mismatch():
    import pytest
    from core.offline import OfflineExecution, OfflineDeniedError

    runtime = _runtime()
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    payload = b"version-bound"
    execution = OfflineExecution(
        "exec-1", "exec-1", "local-analysis", "compute_local",
        hashlib.sha256(payload).hexdigest(), "stale-version",
    )
    with pytest.raises(OfflineDeniedError, match="offline_state_version_mismatch"):
        runtime.offline.execute(
            execution=execution, payload=payload, result="should-not-run",
            commit=lambda _execution, _result: pytest.fail("commit must not run"),
        )
    assert len(runtime.offline.queue) == 0
    runtime.close()


def test_offline_reconciliation_runs_queue_cipher_without_runtime_lock(tmp_path):
    import threading
    from core.offline import OfflineExecution

    runtime = _runtime(str(tmp_path / "offline-reconcile-lock.sqlite3"))
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    payload = b"prepared"
    execution = OfflineExecution(
        "exec-1", "exec-1", "local-analysis", "compute_local",
        hashlib.sha256(payload).hexdigest(), "0",
    )
    runtime.offline.queue.enqueue(execution, payload)
    queue = runtime.offline.queue
    delegate = queue._cipher
    offline = runtime.offline

    class LockProbeCipher:
        def encrypt(self, plaintext, *, aad):
            return delegate.encrypt(plaintext, aad=aad)

        def decrypt(self, ciphertext, *, aad):
            completed = threading.Event()
            def inspect_locks():
                offline.state
                queue.prepared_execution_ids()
                completed.set()
            worker = threading.Thread(target=inspect_locks, daemon=True)
            worker.start()
            assert completed.wait(2), "runtime_or_queue_lock_held_during_cipher_callback"
            worker.join(timeout=2)
            return delegate.decrypt(ciphertext, aad=aad)

    queue._cipher = LockProbeCipher()
    assert runtime.reconcile_offline_queue() == {"promoted": 0, "discarded": 1}
    runtime.close()


def test_offline_reconciliation_fences_concurrent_admission(tmp_path):
    import threading
    from core.offline import OfflineExecution

    runtime = _runtime(str(tmp_path / "offline-reconcile-fence.sqlite3"))
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    payload = b"prepared"
    execution = OfflineExecution(
        "exec-1", "exec-1", "local-analysis", "compute_local",
        hashlib.sha256(payload).hexdigest(), "0",
    )
    runtime.offline.queue.enqueue(execution, payload)
    queue = runtime.offline.queue
    delegate = queue._cipher
    entered, release = threading.Event(), threading.Event()

    class BlockingCipher:
        def encrypt(self, plaintext, *, aad):
            return delegate.encrypt(plaintext, aad=aad)

        def decrypt(self, ciphertext, *, aad):
            entered.set()
            assert release.wait(2)
            return delegate.decrypt(ciphertext, aad=aad)

    queue._cipher = BlockingCipher()
    outcome = {}

    def reconcile():
        try:
            outcome["value"] = runtime.reconcile_offline_queue()
        except Exception as exc:
            outcome["error"] = exc

    worker = threading.Thread(target=reconcile, daemon=True)
    worker.start()
    assert entered.wait(2)
    denied = runtime.run_offline(
        TaskSpec("task-2", "local-analysis", "analyze", {"x": 1}, execution_id="exec-2"),
        capability="compute_local",
        local_executor=lambda _task: "must-not-run",
    )
    assert denied["status"] == "rejected"
    assert denied["reason"] == "offline_reconciliation_in_progress"
    release.set()
    worker.join(timeout=3)
    assert not worker.is_alive()
    assert outcome["value"] == {"promoted": 0, "discarded": 1}
    runtime.close()


def _network_controller(*, allow_compute=True, deny_commit=False):
    import hashlib
    import hmac
    from dataclasses import replace
    from core.network_continuity import (
        AuthenticatedNetworkEvidenceVerifier,
        NetworkContinuityController,
        NetworkContinuityEvidence,
        NetworkEvidenceContext,
    )

    key = b"offline-nscl-test-key"
    used = set()
    sequence = [0]
    context = NetworkEvidenceContext(
        node_id="node-a", principal_id="exec-1", runtime_id="runtime-a",
        recovery_epoch=0, state_version="0", membership_epoch=None,
    )

    def provide():
        sequence[0] += 1
        provisional = NetworkContinuityEvidence(
            node_id="node-a", evidence_id=f"offline-evidence-{sequence[0]}",
            principal_id="exec-1", runtime_id="runtime-a", recovery_epoch=0,
            state_version="0", issued_at=100, expires_at=150,
            authenticator=b"placeholder", link_available=False,
            local_state_verified=(allow_compute and not (deny_commit and sequence[0] == 2)),
            offline_snapshot_verified=allow_compute, membership_epoch=None,
            peer_identity_verified=False, quorum_verified=False,
            reconciliation_required=False, reconciliation_complete=False,
            recipient_fence_verified=False, external_effect_receipt_verified=False,
            settlement_finality_verified=False,
        )
        tag = hmac.new(key, provisional.canonical_bytes(), hashlib.sha256).digest()
        return replace(provisional, authenticator=tag)

    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: context,
        authenticator_verifier=lambda tag, payload: hmac.compare_digest(
            tag, hmac.new(key, payload, hashlib.sha256).digest(),
        ),
        replay_guard=lambda evidence_id, expires_at: (
            False if evidence_id in used else not used.add(evidence_id)
        ),
        clock=lambda: 120, max_lifetime_seconds=60,
    )
    return NetworkContinuityController(
        evidence_provider=provide, evidence_verifier=verifier,
    )


def test_runtime_offline_requires_authenticated_network_admission_when_configured():
    runtime = _runtime(network_continuity_controller=_network_controller())
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")

    result = runtime.run_offline(
        task, capability="compute_local", local_executor=lambda task: "network-gated-result",
    )

    assert result["status"] == "completed"
    assert result["state_commit"].state.status == "committed"
    assert runtime.offline.network_continuity_gate_attached is True
    runtime.close()


def test_runtime_offline_network_gate_denies_unverified_local_snapshot():
    runtime = _runtime(network_continuity_controller=_network_controller(allow_compute=False))
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")
    calls = []

    result = runtime.run_offline(
        task, capability="compute_local",
        local_executor=lambda received: calls.append(received) or "must-not-run",
    )

    assert result["status"] == "rejected"
    assert "network_continuity_local_compute" in result["reason"]
    assert calls == []
    assert len(runtime.state) == 0
    assert len(runtime.offline.queue) == 0
    runtime.close()


def test_runtime_offline_rechecks_network_admission_at_commit_boundary():
    runtime = _runtime(
        network_continuity_controller=_network_controller(deny_commit=True),
    )
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")
    calls = []

    result = runtime.run_offline(
        task, capability="compute_local",
        local_executor=lambda received: calls.append(received) or "verified-but-not-committable",
    )

    assert result["status"] == "rejected"
    assert "network_continuity_local_commit" in result["reason"]
    assert len(calls) == 1
    assert len(runtime.state) == 0
    assert len(runtime.offline.queue) == 0
    runtime.close()


def test_runtime_offline_rejects_recovery_epoch_change_between_compute_and_commit():
    import hashlib
    import hmac
    from dataclasses import replace
    from core.network_continuity import (
        AuthenticatedNetworkEvidenceVerifier,
        NetworkContinuityController,
        NetworkContinuityEvidence,
        NetworkEvidenceContext,
    )

    key = b"offline-recovery-epoch-test-key"
    used = set()
    context = [NetworkEvidenceContext(
        node_id="node-a", principal_id="exec-1", runtime_id="runtime-a",
        recovery_epoch=0, state_version="0", membership_epoch=None,
    )]
    sequence = [0]

    def provide():
        sequence[0] += 1
        provisional = NetworkContinuityEvidence(
            node_id="node-a", evidence_id=f"epoch-drift-{sequence[0]}",
            principal_id="exec-1", runtime_id="runtime-a", recovery_epoch=0,
            state_version="0", issued_at=100, expires_at=150,
            authenticator=b"placeholder", link_available=False,
            local_state_verified=True, offline_snapshot_verified=True,
            membership_epoch=None, peer_identity_verified=False,
            quorum_verified=False, reconciliation_required=False,
            reconciliation_complete=False, recipient_fence_verified=False,
            external_effect_receipt_verified=False,
            settlement_finality_verified=False,
        )
        return replace(
            provisional,
            authenticator=hmac.new(
                key, provisional.canonical_bytes(), hashlib.sha256,
            ).digest(),
        )

    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: context[0],
        authenticator_verifier=lambda tag, payload: hmac.compare_digest(
            tag, hmac.new(key, payload, hashlib.sha256).digest(),
        ),
        replay_guard=lambda evidence_id, expires_at: (
            False if evidence_id in used else not used.add(evidence_id)
        ),
        clock=lambda: 120,
        max_lifetime_seconds=60,
    )
    controller = NetworkContinuityController(
        evidence_provider=provide, evidence_verifier=verifier,
    )
    runtime = _runtime(network_continuity_controller=controller)
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-epoch-drift", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")
    calls = []

    def executor(received):
        calls.append(received)
        context[0] = replace(context[0], recovery_epoch=1)
        return "computed-under-old-epoch"

    result = runtime.run_offline(
        task, capability="compute_local", local_executor=executor,
    )

    assert result["status"] == "rejected"
    assert "network_continuity_local_commit" in result["reason"]
    assert len(calls) == 1
    assert len(runtime.state) == 0
    assert len(runtime.offline.queue) == 0
    runtime.close()

