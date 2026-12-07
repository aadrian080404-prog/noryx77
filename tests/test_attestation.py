import hashlib
import pytest

from core.attestation import Attestation, AttestationVerifier, RuntimeIdentity


class AcceptingVerifier(AttestationVerifier):
    def verify(self, attestation):
        return True


class RejectingVerifier(AttestationVerifier):
    def verify(self, attestation):
        return False


def test_runtime_identity_requires_valid_external_attestation():
    identity = RuntimeIdentity(verifier=AcceptingVerifier(), clock=lambda: 100)
    attestation = Attestation("runtime-a", hashlib.sha256(b"measurement").hexdigest(), 90, 110, "nonce-a")
    identity.bind(attestation)
    assert identity.is_bound()
    assert identity.runtime_id == "runtime-a"
    assert len(identity.binding_digest()) == 64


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
