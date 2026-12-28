from dataclasses import replace

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from hashlib import sha256

import pytest

from core.state import StateStore
from core.offline_receipt import (
    OfflineSyncAcknowledgement,
    OfflineSyncAcknowledgementKey,
    OfflineSyncAcknowledgementTrustStore,
)
from core.offline import (
    OfflineConflictError,
    OfflineDeniedError,
    OfflineExecution,
    OfflineRuntime,
    OfflineSyncQueue,
    OfflineSnapshot,
)


class Recovery:
    def __init__(self):
        self.state = "normal"
        self.epoch = 7

    def snapshot(self):
        return self.state, self.epoch

    def run_if_normal(self, operation, expected_epoch=None):
        if self.state != "normal" or expected_epoch != self.epoch:
            raise OfflineDeniedError("recovery_gate")
        return operation()


class Policy:
    def __init__(self, allowed=True):
        self.allowed = allowed

    def authorize(self, *, principal_id, operation, offline):
        return self.allowed and offline


class Verifier:
    def __init__(self, valid=True):
        self.valid = valid

    def verify(self, result):
        return self.valid


class Cipher:
    def encrypt(self, plaintext, *, aad):
        return b"ENC:" + aad + b":" + plaintext

    def decrypt(self, ciphertext, *, aad):
        prefix = b"ENC:" + aad + b":"
        if not ciphertext.startswith(prefix):
            raise ValueError("bad_ciphertext")
        return ciphertext[len(prefix):]


def make_snapshot(now=100, snapshot_id="snap-1", state_version="state-1"):
    base = OfflineSnapshot(snapshot_id, "principal-1", now, "policy-1", "artifact-1", ("local.execute",), state_version, "0" * 64)
    return replace(base, integrity_digest=sha256(base.canonical_bytes()).hexdigest())


def make_runtime(recovery=None, policy=None, verifier=None, now=100, max_snapshot_age=86_400, authenticator=None, state_store=None, sync_acknowledgement_trust_store=None, reconnect_evidence_verifier=None, queue_path=None):
    return OfflineRuntime(
        recovery=recovery or Recovery(),
        policy=policy or Policy(),
        verifier=verifier or Verifier(),
        cipher=Cipher(),
        clock=lambda: now,
        snapshot_authenticator=authenticator or (lambda snapshot: snapshot.snapshot_id in {"snap-1", "snap-2"}),
        max_snapshot_age=max_snapshot_age,
        state_store=state_store,
        sync_acknowledgement_trust_store=sync_acknowledgement_trust_store,
        reconnect_evidence_verifier=reconnect_evidence_verifier,
        queue_path=queue_path,
    )


def make_execution(payload=b"approved"):
    return OfflineExecution("exec-1", "principal-1", "local-op", "local.execute", sha256(payload).hexdigest(), "state-1")



def make_sync_acknowledgement(envelope, private_key, *, remote_state_version="state-1", issued_at=100, expires_at=160):
    unsigned = OfflineSyncAcknowledgement(
        authority_id="sync-authority-1",
        key_id="sync-key-1",
        key_version=1,
        execution_id=envelope.execution.execution_id,
        envelope_digest=envelope.record_digest,
        sequence=envelope.sequence,
        remote_state_version=remote_state_version,
        issued_at=issued_at,
        expires_at=expires_at,
        signature=b"\x00" * 64,
    )
    return replace(unsigned, signature=private_key.sign(unsigned.statement()))


def make_sync_acknowledgement_trust_store(private_key, *, now=100, revoked=()):
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return OfflineSyncAcknowledgementTrustStore(
        (OfflineSyncAcknowledgementKey("sync-authority-1", "sync-key-1", 1, public_key),),
        revoked=revoked,
        clock=lambda: now,
    )

def test_offline_executes_approved_local_task_and_queues_encrypted_sync():
    runtime = make_runtime()
    runtime.install_snapshot(make_snapshot())
    payload = b"approved"
    committed = []
    envelope = runtime.execute(execution=make_execution(payload), payload=payload, result={"ok": True}, commit=lambda e, r: committed.append(r))
    assert committed == [{"ok": True}]
    assert envelope.ciphertext != payload
    assert runtime.queue.decrypt("exec-1") == payload
    assert runtime.state.value == "sync_pending"


def test_cloud_only_capability_is_denied_offline():
    runtime = make_runtime()
    runtime.install_snapshot(make_snapshot())
    execution = replace(make_execution(), capability="cloud.execute")
    with pytest.raises(OfflineDeniedError, match="capability"):
        runtime.execute(execution=execution, payload=b"approved", result=True, commit=lambda *_: None)


def test_stale_or_tampered_snapshot_fails_closed():
    runtime = make_runtime(now=100, max_snapshot_age=10)
    stale = make_snapshot(now=0)
    with pytest.raises(OfflineDeniedError, match="stale"):
        runtime.install_snapshot(stale)

    runtime = make_runtime()
    tampered = replace(make_snapshot(), artifact_version="attacker")
    with pytest.raises(OfflineDeniedError, match="invalid"):
        runtime.install_snapshot(tampered)


def test_recovery_state_blocks_offline_execution_before_commit():
    recovery = Recovery()
    recovery.state = "lockdown"
    runtime = make_runtime(recovery=recovery)
    runtime.install_snapshot(make_snapshot())
    with pytest.raises(OfflineDeniedError, match="recovery"):
        runtime.execute(execution=make_execution(), payload=b"approved", result=True, commit=lambda *_: pytest.fail("commit bypassed"))


def test_unverified_result_cannot_commit_offline():
    runtime = make_runtime(verifier=Verifier(valid=False))
    runtime.install_snapshot(make_snapshot())
    with pytest.raises(OfflineDeniedError, match="unverified"):
        runtime.execute(execution=make_execution(), payload=b"approved", result=True, commit=lambda *_: pytest.fail("commit bypassed"))


def test_duplicate_enqueue_is_idempotent_and_queue_is_bounded():
    runtime = make_runtime()
    runtime.install_snapshot(make_snapshot())
    payload = b"approved"
    first = runtime.execute(execution=make_execution(payload), payload=payload, result=True, commit=lambda *_: None)
    second = runtime.queue.enqueue(make_execution(payload), payload)
    assert first.sequence == second.sequence
    assert len(runtime.queue) == 1


def _reconnect_with_test_connector(runtime):
    from core.offline import OfflineReconnectEvidence
    challenge = runtime.begin_reconnect()
    evidence = OfflineReconnectEvidence(
        nonce=challenge.nonce, principal_id=challenge.principal_id,
        snapshot_id=challenge.snapshot_id, peer_identity="test-peer",
        channel_binding_digest="a" * 64, issued_at=challenge.issued_at,
        expires_at=challenge.expires_at, proof=b"test-connector-proof",
    )
    return runtime.reconnect(challenge=challenge, evidence=evidence)


def test_reconnect_requires_composed_connector_verifier():
    runtime = make_runtime()
    runtime.install_snapshot(make_snapshot())
    with pytest.raises(OfflineDeniedError, match="connector_verifier"):
        runtime.begin_reconnect()
    runtime = make_runtime(reconnect_evidence_verifier=lambda challenge, evidence: False)
    runtime.install_snapshot(make_snapshot())
    challenge = runtime.begin_reconnect()
    from core.offline import OfflineReconnectEvidence
    evidence = OfflineReconnectEvidence(
        nonce=challenge.nonce, principal_id=challenge.principal_id,
        snapshot_id=challenge.snapshot_id, peer_identity="peer",
        channel_binding_digest="a" * 64, issued_at=challenge.issued_at,
        expires_at=challenge.expires_at, proof=b"proof",
    )
    with pytest.raises(OfflineDeniedError, match="not_authenticated"):
        runtime.reconnect(challenge=challenge, evidence=evidence)
    assert runtime.state.value == "offline_ready"
    assert runtime.begin_reconnect() is not None


def test_reconnect_challenge_is_one_use_and_replay_is_rejected():
    runtime = make_runtime(reconnect_evidence_verifier=lambda challenge, evidence: True)
    runtime.install_snapshot(make_snapshot())
    challenge = runtime.begin_reconnect()
    from core.offline import OfflineReconnectEvidence
    evidence = OfflineReconnectEvidence(
        nonce=challenge.nonce, principal_id=challenge.principal_id,
        snapshot_id=challenge.snapshot_id, peer_identity="peer",
        channel_binding_digest="b" * 64, issued_at=challenge.issued_at,
        expires_at=challenge.expires_at, proof=b"connector-proof",
    )
    runtime.reconnect(challenge=challenge, evidence=evidence)
    with pytest.raises(OfflineDeniedError, match="evidence_required"):
        runtime.reconnect(challenge=challenge, evidence=evidence)


def test_conflicting_remote_version_never_silently_overwrites():
    runtime = make_runtime(reconnect_evidence_verifier=lambda challenge, evidence: True)
    runtime.install_snapshot(make_snapshot())
    runtime.execute(execution=make_execution(), payload=b"approved", result=True, commit=lambda *_: None)
    _reconnect_with_test_connector(runtime)
    with pytest.raises(OfflineConflictError, match="conflict"):
        runtime.acknowledge_synced("exec-1", remote_state_version="different-state")
    assert len(runtime.queue) == 1


def test_older_authenticated_snapshot_cannot_rollback_newer_snapshot():
    runtime = make_runtime(now=200)
    runtime.install_snapshot(make_snapshot(now=200, snapshot_id="snap-2", state_version="state-2"))
    with pytest.raises(OfflineDeniedError, match="rollback"):
        runtime.install_snapshot(make_snapshot(now=150, snapshot_id="snap-1", state_version="state-1"))


def test_distinct_snapshot_with_same_issuance_epoch_cannot_replace_current_one():
    runtime = make_runtime(now=200)
    runtime.install_snapshot(make_snapshot(now=200, snapshot_id="snap-1", state_version="state-1"))
    with pytest.raises(OfflineDeniedError, match="same_epoch"):
        runtime.install_snapshot(make_snapshot(now=200, snapshot_id="snap-2", state_version="state-2"))


def test_duplicate_execution_identity_cannot_change_payload_or_principal():
    runtime = make_runtime()
    runtime.install_snapshot(make_snapshot())
    payload = b"approved"
    execution = make_execution(payload)
    runtime.queue.enqueue(execution, payload)
    altered = replace(execution, principal_id="principal-2")
    with pytest.raises(OfflineConflictError, match="identity_conflict"):
        runtime.queue.enqueue(altered, payload)



def test_offline_runtime_rejects_duck_typed_authoritative_state_store():
    class ForgedStateStore:
        def list_commits(self):
            raise AssertionError("untrusted_callback_must_not_run")

    with pytest.raises(TypeError, match="offline_authoritative_state_store_required"):
        make_runtime(state_store=ForgedStateStore())


def test_commit_exception_keeps_prepared_record_out_of_sync_until_reconciliation():
    class EmptyAuthoritativeState:
        def list_commits(self):
            return ()

    runtime = make_runtime(state_store=StateStore())
    runtime.install_snapshot(make_snapshot())
    with pytest.raises(RuntimeError, match="commit_uncertain"):
        runtime.execute(
            execution=make_execution(), payload=b"approved", result=True,
            commit=lambda *_: (_ for _ in ()).throw(RuntimeError("commit_uncertain")),
        )
    assert len(runtime.queue) == 1
    assert runtime.queue.snapshot() == ()
    assert runtime.queue.prepared_execution_ids() == ("exec-1",)
    with pytest.raises(TypeError):
        runtime.reconcile_with_state(EmptyAuthoritativeState())

    assert runtime.reconcile_with_state() == {
        "promoted": 0, "discarded": 1,
    }
    assert len(runtime.queue) == 0


def test_offline_queue_cannot_be_acknowledged_without_pinned_signed_receipt():
    runtime = make_runtime(reconnect_evidence_verifier=lambda challenge, evidence: True)
    runtime.install_snapshot(make_snapshot())
    envelope = runtime.execute(
        execution=make_execution(), payload=b"approved", result=True,
        commit=lambda *_: None,
    )
    _reconnect_with_test_connector(runtime)

    with pytest.raises(OfflineDeniedError, match="signed_offline_sync_acknowledgement_required"):
        runtime.acknowledge_synced(
            "exec-1", remote_state_version="state-1",
        )

    assert runtime.queue.snapshot() == (envelope,)
    assert len(runtime.queue) == 1


def test_offline_queue_accepts_acknowledgement_bound_to_exact_envelope():
    private_key = Ed25519PrivateKey.generate()
    trust_store = make_sync_acknowledgement_trust_store(private_key)
    runtime = make_runtime(sync_acknowledgement_trust_store=trust_store, reconnect_evidence_verifier=lambda challenge, evidence: True)
    runtime.install_snapshot(make_snapshot())
    envelope = runtime.execute(
        execution=make_execution(), payload=b"approved", result=True,
        commit=lambda *_: None,
    )
    _reconnect_with_test_connector(runtime)
    acknowledgement = make_sync_acknowledgement(envelope, private_key)
    with pytest.raises(OfflineDeniedError, match="snapshot_change_during_sync"):
        runtime.install_snapshot(make_snapshot())

    runtime.acknowledge_synced(
        "exec-1", remote_state_version="state-1",
        acknowledgement=acknowledgement,
    )

    assert runtime.queue.snapshot() == ()
    assert len(runtime.queue) == 0


def test_sync_acknowledgement_clock_callback_runs_outside_runtime_lock():
    import threading

    private_key = Ed25519PrivateKey.generate()
    trust_store = make_sync_acknowledgement_trust_store(private_key)
    runtime = make_runtime(
        sync_acknowledgement_trust_store=trust_store,
        reconnect_evidence_verifier=lambda challenge, evidence: True,
    )
    runtime.install_snapshot(make_snapshot())
    envelope = runtime.execute(
        execution=make_execution(), payload=b"approved", result=True,
        commit=lambda *_: None,
    )
    _reconnect_with_test_connector(runtime)
    acknowledgement = make_sync_acknowledgement(envelope, private_key)
    observed = threading.Event()

    def clock():
        worker = threading.Thread(target=lambda: (runtime.state, observed.set()))
        worker.start()
        worker.join(timeout=1)
        assert observed.is_set(), "runtime lock held while trust-store clock ran"
        return 100

    trust_store._clock = clock
    runtime.acknowledge_synced(
        "exec-1", remote_state_version="state-1",
        acknowledgement=acknowledgement,
    )
    assert runtime.queue.snapshot() == ()


def test_offline_queue_rejects_signed_acknowledgement_for_different_envelope():
    private_key = Ed25519PrivateKey.generate()
    trust_store = make_sync_acknowledgement_trust_store(private_key)
    runtime = make_runtime(sync_acknowledgement_trust_store=trust_store, reconnect_evidence_verifier=lambda challenge, evidence: True)
    runtime.install_snapshot(make_snapshot())
    envelope = runtime.execute(
        execution=make_execution(), payload=b"approved", result=True,
        commit=lambda *_: None,
    )
    _reconnect_with_test_connector(runtime)
    acknowledgement = make_sync_acknowledgement(envelope, private_key)
    altered = replace(acknowledgement, sequence=acknowledgement.sequence + 1)

    with pytest.raises(OfflineDeniedError, match="offline_sync_acknowledgement_invalid"):
        runtime.acknowledge_synced(
            "exec-1", remote_state_version="state-1",
            acknowledgement=altered,
        )

    assert runtime.queue.snapshot() == (envelope,)


def test_offline_queue_rejects_revoked_sync_acknowledgement_key():
    private_key = Ed25519PrivateKey.generate()
    trust_store = make_sync_acknowledgement_trust_store(
        private_key, revoked=(("sync-authority-1", "sync-key-1", 1),),
    )
    runtime = make_runtime(sync_acknowledgement_trust_store=trust_store, reconnect_evidence_verifier=lambda challenge, evidence: True)
    runtime.install_snapshot(make_snapshot())
    envelope = runtime.execute(
        execution=make_execution(), payload=b"approved", result=True,
        commit=lambda *_: None,
    )
    _reconnect_with_test_connector(runtime)
    acknowledgement = make_sync_acknowledgement(envelope, private_key)

    with pytest.raises(OfflineDeniedError, match="offline_sync_acknowledgement_invalid"):
        runtime.acknowledge_synced(
            "exec-1", remote_state_version="state-1",
            acknowledgement=acknowledgement,
        )

    assert runtime.queue.snapshot() == (envelope,)



def test_reconnect_rejects_truthy_non_boolean_connector_verification():
    runtime = make_runtime(reconnect_evidence_verifier=lambda challenge, evidence: 1)
    runtime.install_snapshot(make_snapshot())
    challenge = runtime.begin_reconnect()
    from core.offline import OfflineReconnectEvidence
    evidence = OfflineReconnectEvidence(
        nonce=challenge.nonce, principal_id=challenge.principal_id,
        snapshot_id=challenge.snapshot_id, peer_identity="peer",
        channel_binding_digest="c" * 64, issued_at=challenge.issued_at,
        expires_at=challenge.expires_at, proof=b"test-connector-proof",
    )
    with pytest.raises(OfflineDeniedError, match="not_authenticated"):
        runtime.reconnect(challenge=challenge, evidence=evidence)


def test_offline_runtime_rejects_concurrent_execution_and_snapshot_replacement():
    import threading

    runtime = make_runtime()
    runtime.install_snapshot(make_snapshot())
    entered = threading.Event()
    release = threading.Event()
    errors = []

    def execute():
        entered.set()
        assert release.wait(timeout=2)
        return {"ok": True}

    worker = threading.Thread(target=lambda: _capture_error(
        errors,
        lambda: runtime.execute(
            execution=make_execution(),
            payload=b"approved",
            execute=execute,
            commit=lambda *_: None,
        ),
    ))
    worker.start()
    assert entered.wait(timeout=1)
    second_payload = b"second"
    second_execution = replace(
        make_execution(second_payload),
        execution_id="exec-2",
    )
    with pytest.raises(OfflineDeniedError, match="execution_already_in_progress"):
        runtime.execute(
            execution=second_execution,
            payload=second_payload,
            result={"ok": True},
            commit=lambda *_: None,
        )
    with pytest.raises(OfflineDeniedError, match="snapshot_change_during_execution"):
        runtime.install_snapshot(make_snapshot(snapshot_id="snap-2"))
    with pytest.raises(OfflineDeniedError, match="disconnect_during_execution"):
        runtime.disconnect()
    with pytest.raises(OfflineDeniedError, match="acknowledgement_during_execution"):
        runtime.acknowledge_synced("exec-1", remote_state_version="state-1")
    release.set()
    worker.join(timeout=2)
    assert not worker.is_alive()
    assert not errors
    assert runtime.state.value == "sync_pending"


def test_concurrent_reconnect_starts_cannot_replace_live_challenge():
    import threading

    runtime = make_runtime(reconnect_evidence_verifier=lambda challenge, evidence: True)
    runtime.install_snapshot(make_snapshot())
    first_clock_entered = threading.Event()
    release_first_clock = threading.Event()
    calls_lock = threading.Lock()
    calls = {"count": 0}

    def clock():
        with calls_lock:
            calls["count"] += 1
            call_number = calls["count"]
        if call_number == 1:
            first_clock_entered.set()
            assert release_first_clock.wait(timeout=2)
        return 100

    runtime._clock = clock
    first_errors = []
    first = threading.Thread(target=lambda: _capture_error(
        first_errors, runtime.begin_reconnect,
    ))
    first.start()
    assert first_clock_entered.wait(timeout=1)
    second_challenge = runtime.begin_reconnect()
    release_first_clock.set()
    first.join(timeout=2)
    assert not first.is_alive()
    assert first_errors and isinstance(first_errors[0], OfflineDeniedError)
    assert runtime._pending_reconnect_challenge == second_challenge
    assert runtime.state.value == "reconnecting"


def test_reconnect_clock_callback_runs_outside_runtime_lock():
    import threading

    runtime = make_runtime(reconnect_evidence_verifier=lambda challenge, evidence: True)
    runtime.install_snapshot(make_snapshot())
    challenge = runtime.begin_reconnect()
    from core.offline import OfflineReconnectEvidence

    evidence = OfflineReconnectEvidence(
        nonce=challenge.nonce, principal_id=challenge.principal_id,
        snapshot_id=challenge.snapshot_id, peer_identity="peer",
        channel_binding_digest="e" * 64, issued_at=challenge.issued_at,
        expires_at=challenge.expires_at, proof=b"connector-proof",
    )
    observed = threading.Event()

    def clock():
        worker = threading.Thread(target=lambda: (runtime.state, observed.set()))
        worker.start()
        worker.join(timeout=1)
        assert observed.is_set(), "runtime lock held while clock callback ran"
        return 100

    runtime._clock = clock
    runtime.reconnect(challenge=challenge, evidence=evidence)
    assert runtime.state.value == "syncing"


def test_reconnect_connector_verifier_runs_outside_runtime_lock():
    import threading

    runtime = make_runtime(reconnect_evidence_verifier=lambda challenge, evidence: True)
    runtime.install_snapshot(make_snapshot())
    challenge = runtime.begin_reconnect()
    from core.offline import OfflineReconnectEvidence
    evidence = OfflineReconnectEvidence(
        nonce=challenge.nonce, principal_id=challenge.principal_id,
        snapshot_id=challenge.snapshot_id, peer_identity="peer",
        channel_binding_digest="c" * 64, issued_at=challenge.issued_at,
        expires_at=challenge.expires_at, proof=b"connector-proof",
    )
    observed = threading.Event()
    original_verifier = runtime._reconnect_evidence_verifier

    def verifier(challenge, evidence):
        def read_state():
            runtime.state
            observed.set()
        worker = threading.Thread(target=read_state)
        worker.start()
        worker.join(timeout=1)
        assert observed.is_set(), "runtime lock held while connector verifier ran"
        return original_verifier(challenge, evidence)

    runtime._reconnect_evidence_verifier = verifier
    runtime.reconnect(challenge=challenge, evidence=evidence)
    assert runtime.state.value == "syncing"


def test_reconnect_rejects_snapshot_change_during_external_verification():
    import threading

    entered = threading.Event()
    release = threading.Event()
    runtime = make_runtime(reconnect_evidence_verifier=lambda challenge, evidence: (
        entered.set() or release.wait(timeout=2) or True
    ))
    runtime.install_snapshot(make_snapshot())
    challenge = runtime.begin_reconnect()
    from core.offline import OfflineReconnectEvidence
    evidence = OfflineReconnectEvidence(
        nonce=challenge.nonce, principal_id=challenge.principal_id,
        snapshot_id=challenge.snapshot_id, peer_identity="peer",
        channel_binding_digest="d" * 64, issued_at=challenge.issued_at,
        expires_at=challenge.expires_at, proof=b"connector-proof",
    )
    errors = []
    worker = threading.Thread(target=lambda: _capture_error(
        errors, lambda: runtime.reconnect(challenge=challenge, evidence=evidence)
    ))
    worker.start()
    assert entered.wait(timeout=1)
    runtime.install_snapshot(make_snapshot())  # fresh authenticated instance of the same snapshot
    release.set()
    worker.join(timeout=2)
    assert not worker.is_alive()
    assert errors and isinstance(errors[0], OfflineDeniedError)
    assert "state_changed" in str(errors[0])
    assert runtime.state.value == "offline_ready"


def _capture_error(errors, operation):
    try:
        operation()
    except Exception as exc:
        errors.append(exc)


def test_snapshot_authenticator_runs_outside_runtime_lock_for_reconnect():
    import threading

    runtime = make_runtime(reconnect_evidence_verifier=lambda challenge, evidence: True)
    runtime.install_snapshot(make_snapshot())
    observed = threading.Event()

    def authenticator(snapshot):
        worker = threading.Thread(target=lambda: (runtime.state, observed.set()))
        worker.start()
        worker.join(timeout=1)
        assert observed.is_set(), "runtime lock held while snapshot authenticator ran"
        return True

    runtime._snapshot_authenticator = authenticator
    runtime.begin_reconnect()


def test_offline_policy_and_recovery_callbacks_run_outside_runtime_lock():
    import threading

    runtime = make_runtime()
    runtime.install_snapshot(make_snapshot())
    observed = []

    def assert_lock_free(label):
        completed = threading.Event()
        worker = threading.Thread(target=lambda: (runtime.state, completed.set()))
        worker.start()
        worker.join(timeout=1)
        assert completed.is_set(), f"runtime lock held during {label}"
        observed.append(label)

    class LockCheckingPolicy:
        def authorize(self, **kwargs):
            assert_lock_free("policy authorization")
            return True

    class LockCheckingRecovery(Recovery):
        def snapshot(self):
            assert_lock_free("recovery snapshot")
            return super().snapshot()

    runtime._policy = LockCheckingPolicy()
    runtime._recovery = LockCheckingRecovery()
    runtime.execute(
        execution=make_execution(), payload=b"approved", result=True,
        commit=lambda *_: None,
    )
    assert observed == ["policy authorization", "recovery snapshot"]


def test_offline_runtime_refuses_to_close_durable_queue_during_active_execution(tmp_path):
    import threading

    runtime = make_runtime(queue_path=str(tmp_path / "offline-close-fence.sqlite3"))
    runtime.install_snapshot(make_snapshot())
    entered, release = threading.Event(), threading.Event()
    outcome = {}

    def execute():
        entered.set()
        assert release.wait(3)
        return {"ok": True}

    def run():
        try:
            outcome["envelope"] = runtime.execute(
                execution=make_execution(),
                payload=b"approved",
                execute=execute,
                commit=lambda _execution, _result: None,
            )
        except Exception as exc:
            outcome["error"] = exc

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    assert entered.wait(3)

    with pytest.raises(RuntimeError, match="offline_runtime_close_during_active_operation"):
        runtime.close()

    release.set()
    worker.join(timeout=5)
    assert not worker.is_alive()
    assert "error" not in outcome
    assert outcome["envelope"].execution.execution_id == "exec-1"
    assert runtime.state.value == "sync_pending"
    assert len(runtime.queue) == 1
    runtime.close()


def test_offline_runtime_close_is_terminal_and_idempotent():
    runtime = make_runtime()
    queue = runtime.queue
    runtime.close()
    runtime.close()

    with pytest.raises(RuntimeError, match="offline_runtime_closed"):
        _ = runtime.state
    with pytest.raises(RuntimeError, match="offline_runtime_closed"):
        _ = runtime.queue
    with pytest.raises(RuntimeError, match="offline_runtime_closed"):
        runtime.disconnect()
    with pytest.raises(RuntimeError, match="offline_sync_queue_closed"):
        queue.snapshot()
    with pytest.raises(RuntimeError, match="offline_runtime_closed"):
        runtime.reconcile_with_state()

def test_offline_close_fences_admission_waiting_in_external_policy_callback():
    import threading

    entered = threading.Event()
    release = threading.Event()

    class BlockingPolicy:
        def authorize(self, **_kwargs):
            entered.set()
            assert release.wait(3)
            return True

    runtime = make_runtime(policy=BlockingPolicy())
    runtime.install_snapshot(make_snapshot())
    outcome = {}

    def execute():
        try:
            runtime.execute(
                execution=make_execution(), payload=b"approved", result=True,
                commit=lambda *_: pytest.fail("closed runtime must not commit"),
            )
        except Exception as exc:
            outcome["error"] = exc

    worker = threading.Thread(target=execute, daemon=True)
    worker.start()
    assert entered.wait(2)
    runtime.close()
    release.set()
    worker.join(timeout=3)

    assert not worker.is_alive()
    assert isinstance(outcome.get("error"), RuntimeError)
    assert str(outcome["error"]) == "offline_runtime_closed"

def test_in_memory_offline_queue_cipher_callbacks_run_without_queue_lock():
    import threading

    delegate = Cipher()
    queue = OfflineSyncQueue(delegate)

    class LockProbeCipher:
        def _assert_unlocked(self):
            acquired = threading.Event()
            def probe():
                if queue._lock.acquire(timeout=1):
                    acquired.set()
                    queue._lock.release()
            worker = threading.Thread(target=probe, daemon=True)
            worker.start()
            worker.join(timeout=2)
            assert acquired.is_set(), "queue_lock_held_during_cipher_callback"

        def encrypt(self, plaintext, *, aad):
            self._assert_unlocked()
            return delegate.encrypt(plaintext, aad=aad)

        def decrypt(self, ciphertext, *, aad):
            self._assert_unlocked()
            return delegate.decrypt(ciphertext, aad=aad)

    queue._cipher = LockProbeCipher()
    payload = b"lock-free-cipher"
    execution = OfflineExecution(
        "lock-free-exec", "principal-1", "local-op", "local.execute",
        sha256(payload).hexdigest(), "state-1",
    )
    envelope = queue.enqueue(execution, payload)
    assert envelope.sequence == 1
    assert queue.decrypt("lock-free-exec") == payload

def test_in_memory_offline_queue_snapshot_preserves_reserved_sequence_order():
    import threading

    entered = threading.Event()
    release = threading.Event()
    delegate = Cipher()

    class ReorderingCipher:
        def encrypt(self, plaintext, *, aad):
            if aad.endswith(b"first-exec"):
                entered.set()
                assert release.wait(2)
            return delegate.encrypt(plaintext, aad=aad)

        def decrypt(self, ciphertext, *, aad):
            return delegate.decrypt(ciphertext, aad=aad)

    queue = OfflineSyncQueue(ReorderingCipher())
    first_payload, second_payload = b"first", b"second"
    first = OfflineExecution(
        "first-exec", "principal-1", "local-op", "local.execute",
        sha256(first_payload).hexdigest(), "state-1",
    )
    second = OfflineExecution(
        "second-exec", "principal-1", "local-op", "local.execute",
        sha256(second_payload).hexdigest(), "state-1",
    )
    outcome = {}
    worker = threading.Thread(
        target=lambda: outcome.setdefault("first", queue.enqueue(first, first_payload)),
        daemon=True,
    )
    worker.start()
    assert entered.wait(2)
    second_envelope = queue.enqueue(second, second_payload)
    release.set()
    worker.join(timeout=2)
    assert not worker.is_alive()
    first_envelope = outcome["first"]
    assert first_envelope.sequence < second_envelope.sequence
    # Mark as committed only to exercise the externally visible sync ordering.
    queue._statuses["first-exec"] = "committed"
    queue._statuses["second-exec"] = "committed"
    assert [item.execution.execution_id for item in queue.snapshot()] == [
        "first-exec", "second-exec",
    ]
