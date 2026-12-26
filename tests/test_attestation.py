import hashlib
import time
import pytest

from core.attestation import Attestation, AttestationVerifier, RuntimeIdentity


class AcceptingVerifier(AttestationVerifier):
    def verify(self, attestation):
        return True


class RejectingVerifier(AttestationVerifier):
    def verify(self, attestation):
        return False


def test_runtime_identity_rejects_derived_attestation_objects():
    class DerivedAttestation(Attestation):
        pass

    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=lambda: 100)
    derived = DerivedAttestation(
        "runtime-a", hashlib.sha256(b"measurement").hexdigest(), 90, 110, "derived-attestation"
    )
    with pytest.raises(TypeError, match="attestation_required"):
        identity.bind(derived)
    assert not identity.is_bound()


def test_runtime_identity_rejects_derived_integer_attestation_timestamps():
    class DerivedInt(int):
        pass

    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=lambda: 100)
    measurement = hashlib.sha256(b"measurement").hexdigest()
    for issued_at, expires_at in (
        (DerivedInt(90), 110),
        (90, DerivedInt(110)),
    ):
        with pytest.raises(ValueError, match="invalid_attestation_window"):
            identity.bind(Attestation(
                "runtime-a", measurement, issued_at, expires_at,
                f"derived-timestamp-{issued_at}-{expires_at}",
            ))
    assert not identity.is_bound()


def test_runtime_identity_requires_valid_external_attestation():
    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=lambda: 100)
    attestation = Attestation("runtime-a", hashlib.sha256(b"measurement").hexdigest(), 90, 110, "nonce-a")
    identity.bind(attestation)
    assert identity.is_bound()
    assert identity.runtime_id == "runtime-a"
    assert len(identity.binding_digest()) == 64


def test_runtime_identity_rejects_expired_attestation_at_use():
    class MutableClock:
        value = 100

        def __call__(self):
            return self.value

    clock = MutableClock()
    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=clock)
    attestation = Attestation(
        "runtime-expiry", hashlib.sha256(b"expiry").hexdigest(),
        90, 110, "expiry-nonce",
    )
    identity.bind(attestation)
    binding = identity.binding_digest()
    clock.value = 110

    with pytest.raises(PermissionError, match="runtime_attestation_expired"):
        identity.run_if_bound(binding, lambda: "must-not-run")
    assert not identity.is_bound()


def test_runtime_identity_rejects_clock_rollback_after_attestation():
    class MutableClock:
        value = 100

        def __call__(self):
            return self.value

    clock = MutableClock()
    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=clock)
    attestation = Attestation(
        "runtime-clock-rollback", hashlib.sha256(b"rollback").hexdigest(),
        90, 120, "rollback-nonce",
    )
    identity.bind(attestation)
    binding = identity.binding_digest()
    clock.value = 99

    with pytest.raises(PermissionError, match="attestation_clock_rollback"):
        identity.run_if_bound(binding, lambda: "must-not-run")
    assert not identity.is_bound()


def test_runtime_identity_rechecks_external_attestation_authority_on_use():
    class MutableVerifier(AttestationVerifier):
        accepted = True

        def verify(self, attestation):
            return self.accepted

    verifier = MutableVerifier()
    identity = RuntimeIdentity(verifier=verifier, clock=lambda: 100)
    attestation = Attestation(
        "runtime-revocation", hashlib.sha256(b"revocation").hexdigest(),
        90, 120, "revocation-nonce",
    )
    identity.bind(attestation)
    binding = identity.binding_digest()
    verifier.accepted = False

    with pytest.raises(PermissionError, match="attestation_verification_failed"):
        identity.run_if_bound(binding, lambda: "must-not-run")
    assert not identity.is_bound()


def test_rejected_attestation_fails_closed():
    identity = RuntimeIdentity(verifier=RejectingVerifier(), clock=lambda: 100)
    attestation = Attestation("runtime-a", hashlib.sha256(b"measurement").hexdigest(), 90, 110, "nonce-a")
    with pytest.raises(PermissionError, match="attestation_verification_failed"):
        identity.bind(attestation)



def test_runtime_identity_rejects_replayed_attestation_nonce():
    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=lambda: 100)
    measurement = hashlib.sha256(b"measurement").hexdigest()
    attestation = Attestation("runtime-a", measurement, 90, 110, "single-use-nonce")
    identity.bind(attestation)
    with pytest.raises(PermissionError, match="attestation_nonce_replayed"):
        identity.bind(attestation)
    assert identity.runtime_id == "runtime-a"


def test_failed_attestation_does_not_consume_nonce():
    class FlakyVerifier(AttestationVerifier):
        def __init__(self):
            self.calls = 0

        def verify(self, attestation):
            self.calls += 1
            return self.calls > 1

    identity = RuntimeIdentity(verifier=FlakyVerifier(), clock=lambda: 100)
    attestation = Attestation(
        "runtime-a", hashlib.sha256(b"measurement").hexdigest(), 90, 110, "retryable-nonce"
    )
    with pytest.raises(PermissionError, match="attestation_verification_failed"):
        identity.bind(attestation)
    identity.bind(attestation)
    assert identity.is_bound()


def test_runtime_identity_fails_closed_when_nonce_replay_cache_is_full():
    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=lambda: 100)
    identity._max_used_nonces = 1
    measurement = hashlib.sha256(b"measurement").hexdigest()
    identity.bind(Attestation("runtime-a", measurement, 90, 110, "nonce-1"))
    with pytest.raises(PermissionError, match="attestation_nonce_capacity_exhausted"):
        identity.bind(Attestation("runtime-a", measurement, 90, 110, "nonce-2"))



def test_runtime_identity_nonce_replay_is_blocked_across_restart(tmp_path):
    path = str(tmp_path / "runtime-attestation-nonces.sqlite")
    measurement = hashlib.sha256(b"measurement").hexdigest()
    attestation = Attestation("runtime-a", measurement, 90, 110, "persistent-single-use")
    first = RuntimeIdentity(verifier=AcceptingVerifier(), clock=lambda: 100, sqlite_path=str(path))
    first.bind(attestation)
    first.close()

    reopened = RuntimeIdentity(verifier=AcceptingVerifier(), clock=lambda: 100, sqlite_path=str(path))
    with pytest.raises(PermissionError, match="attestation_nonce_replayed"):
        reopened.bind(attestation)
    reopened.close()


def test_runtime_identity_persistent_nonce_capacity_is_fail_closed(tmp_path):
    path = str(tmp_path / "runtime-attestation-capacity.sqlite")
    measurement = hashlib.sha256(b"measurement").hexdigest()
    first = RuntimeIdentity(
        verifier=AcceptingVerifier(), clock=lambda: 100,
        sqlite_path=str(path), max_used_nonces=1,
    )
    first.bind(Attestation("runtime-a", measurement, 90, 110, "persistent-1"))
    first.close()

    reopened = RuntimeIdentity(
        verifier=AcceptingVerifier(), clock=lambda: 100,
        sqlite_path=str(path), max_used_nonces=1,
    )
    with pytest.raises(PermissionError, match="attestation_nonce_capacity_exhausted"):
        reopened.bind(Attestation("runtime-a", measurement, 90, 110, "persistent-2"))
    reopened.close()


def test_runtime_identity_close_revokes_in_memory_binding_and_blocks_reads():
    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=lambda: 100)
    measurement = hashlib.sha256(b"measurement").hexdigest()
    identity.bind(Attestation("runtime-a", measurement, 90, 110, "close-nonce"))
    assert identity.is_bound()
    identity.close()

    with pytest.raises(RuntimeError, match="runtime_identity_closed"):
        _ = identity.runtime_id
    with pytest.raises(RuntimeError, match="runtime_identity_closed"):
        identity.is_bound()
    with pytest.raises(RuntimeError, match="runtime_identity_closed"):
        identity.binding_digest()
    with pytest.raises(RuntimeError, match="runtime_identity_closed"):
        identity.bind(Attestation("runtime-b", measurement, 90, 110, "another-nonce"))


@pytest.mark.parametrize("clock_value", [False, 100.0, "100"])
def test_runtime_identity_rejects_non_integer_clock_without_consuming_nonce(clock_value):
    class MutableClock:
        value = clock_value

        def __call__(self):
            return self.value

    clock = MutableClock()
    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=clock)
    attestation = Attestation(
        "runtime-a", hashlib.sha256(b"measurement").hexdigest(), 90, 110, "strict-clock-nonce"
    )
    with pytest.raises(PermissionError, match="attestation_clock_invalid"):
        identity.bind(attestation)
    clock.value = 100
    identity.bind(attestation)
    assert identity.is_bound()


def test_runtime_identity_rejects_clock_exception_without_consuming_nonce():
    class MutableClock:
        fail = True

        def __call__(self):
            if self.fail:
                raise OSError("clock unavailable")
            return 100

    clock = MutableClock()
    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=clock)
    attestation = Attestation(
        "runtime-a", hashlib.sha256(b"measurement").hexdigest(), 90, 110, "clock-error-nonce"
    )
    with pytest.raises(PermissionError, match="attestation_clock_invalid"):
        identity.bind(attestation)
    clock.fail = False
    identity.bind(attestation)
    assert identity.is_bound()


@pytest.mark.parametrize("runtime_id", ["x" * 257, "bad" + chr(0xD800)])
def test_runtime_identity_rejects_invalid_or_oversized_runtime_identifier(runtime_id):
    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=lambda: 100)
    attestation = Attestation(
        runtime_id, hashlib.sha256(b"measurement").hexdigest(), 90, 110, "runtime-id-validation"
    )
    with pytest.raises(ValueError, match="invalid_attestation_(identity|runtime_id)"):
        identity.bind(attestation)
    assert not identity.is_bound()

def test_runtime_identity_default_clock_accepts_current_epoch_attestation():
    now = int(time.time())
    identity = RuntimeIdentity(verifier=AcceptingVerifier())
    identity.bind(Attestation(
        "runtime-default-clock", hashlib.sha256(b"default-clock").hexdigest(),
        now - 5, now + 30, "default-clock-nonce",
    ))
    assert identity.is_bound()
    assert identity.runtime_id == "runtime-default-clock"
    identity.close()



def test_runtime_identity_nonce_is_single_use_across_concurrent_instances(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    import threading

    path = str(tmp_path / "runtime-attestation-concurrent.sqlite")
    measurement = hashlib.sha256(b"concurrent-measurement").hexdigest()
    attestation = Attestation(
        "runtime-concurrent", measurement, 90, 110, "concurrent-single-use-nonce",
    )
    first = RuntimeIdentity(
        verifier=AcceptingVerifier(), clock=lambda: 100, sqlite_path=path,
    )
    second = RuntimeIdentity(
        verifier=AcceptingVerifier(), clock=lambda: 100, sqlite_path=path,
    )
    barrier = threading.Barrier(2)

    def bind(identity):
        barrier.wait(timeout=5)
        try:
            identity.bind(attestation)
            return "accepted"
        except PermissionError as exc:
            assert str(exc) == "attestation_nonce_replayed"
            return "rejected"

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(bind, (first, second)))
        assert sorted(outcomes) == ["accepted", "rejected"]
        assert sum(identity.is_bound() for identity in (first, second)) == 1
    finally:
        first.close()
        second.close()


def _bind_attestation_in_subprocess(path, barrier, result_queue):
    identity = RuntimeIdentity(
        verifier=AcceptingVerifier(), clock=lambda: 100, sqlite_path=path,
    )
    try:
        barrier.wait(timeout=10)
        attestation = Attestation(
            "runtime-process-concurrent",
            hashlib.sha256(b"process-concurrent-measurement").hexdigest(),
            90, 110, "process-single-use-nonce",
        )
        try:
            identity.bind(attestation)
            result_queue.put("accepted")
        except PermissionError as exc:
            if str(exc) != "attestation_nonce_replayed":
                result_queue.put("unexpected:" + str(exc))
            else:
                result_queue.put("rejected")
    except BaseException as exc:
        result_queue.put("error:" + type(exc).__name__ + ":" + str(exc))
        raise
    finally:
        identity.close()


def test_runtime_identity_nonce_is_single_use_across_os_processes(tmp_path):
    import multiprocessing

    context = multiprocessing.get_context("spawn")
    path = str(tmp_path / "runtime-attestation-processes.sqlite")
    barrier = context.Barrier(2)
    result_queue = context.Queue()
    processes = [
        context.Process(
            target=_bind_attestation_in_subprocess,
            args=(path, barrier, result_queue),
        )
        for _ in range(2)
    ]
    try:
        for process in processes:
            process.start()
        outcomes = [result_queue.get(timeout=20) for _ in processes]
        for process in processes:
            process.join(timeout=20)
        assert all(process.exitcode == 0 for process in processes)
        assert sorted(outcomes) == ["accepted", "rejected"]
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
        result_queue.close()
