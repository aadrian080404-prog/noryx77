from dataclasses import replace

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.verifier_attestation import (
    VerifierAttestation,
    VerifierKey,
    VerifierTrustStore,
)


TASK = "a" * 64
ASSESSMENTS = "b" * 64
EXECUTION = "execution-42"
NOW = 1_800_000_000


def setup_attestation(*, verdict=True, issued_at=NOW - 5, expires_at=NOW + 60):
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key = VerifierKey("verifier-east", "signing-key", 3, public)
    unsigned = VerifierAttestation(
        "verifier-east", "signing-key", 3, TASK, ASSESSMENTS,
        EXECUTION, 0, issued_at, expires_at, verdict, b"\x00" * 64,
    )
    signed = replace(unsigned, signature=private.sign(unsigned.statement()))
    store = VerifierTrustStore((key,), clock=lambda: NOW)
    return private, key, signed, store


def test_signed_attestation_accepts_exact_task_assessment_and_execution_binding():
    _, _, attestation, store = setup_attestation()
    assert store.verify(
        attestation,
        task_sha256=TASK,
        assessments_sha256=ASSESSMENTS,
        execution_id=EXECUTION, recovery_epoch=0,
        recovery_epoch=0,
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"task_sha256": "c" * 64},
        {"assessments_sha256": "d" * 64},
        {"execution_id": "different-execution"},
        {"recovery_epoch": 1},
    ],
)
def test_signed_attestation_rejects_binding_substitution(kwargs):
    _, _, attestation, store = setup_attestation()
    expected = {
        "task_sha256": TASK,
        "assessments_sha256": ASSESSMENTS,
        "execution_id": EXECUTION,
        "recovery_epoch": 0,
    }
    expected.update(kwargs)
    assert not store.verify(attestation, **expected)


def test_signed_attestation_rejects_tampering_and_unpinned_issuer():
    _, key, attestation, store = setup_attestation()
    tampered = replace(attestation, verdict=False)
    assert not store.verify(
        tampered, task_sha256=TASK,
        assessments_sha256=ASSESSMENTS, execution_id=EXECUTION, recovery_epoch=0,
    )
    other = VerifierTrustStore(
        (replace(key, verifier_id="different-verifier"),),
        clock=lambda: NOW,
    )
    assert not other.verify(
        attestation, task_sha256=TASK,
        assessments_sha256=ASSESSMENTS, execution_id=EXECUTION, recovery_epoch=0,
    )


def test_signed_attestation_rejects_revoked_key():
    _, key, attestation, _ = setup_attestation()
    store = VerifierTrustStore(
        (key,),
        revoked=(("verifier-east", "signing-key", 3),),
        clock=lambda: NOW,
    )
    assert not store.verify(
        attestation, task_sha256=TASK,
        assessments_sha256=ASSESSMENTS, execution_id=EXECUTION, recovery_epoch=0,
    )


def test_signed_attestation_rejects_expired_or_overlong_validity():
    _, key, expired, _ = setup_attestation(expires_at=NOW)
    store = VerifierTrustStore((key,), clock=lambda: NOW)
    assert not store.verify(
        expired, task_sha256=TASK,
        assessments_sha256=ASSESSMENTS, execution_id=EXECUTION, recovery_epoch=0,
    )

    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    long_key = VerifierKey("verifier-east", "long-key", 1, public)
    unsigned = VerifierAttestation(
        "verifier-east", "long-key", 1, TASK, ASSESSMENTS,
        EXECUTION, 0, NOW - 400, NOW + 100, True, b"\x00" * 64,
    )
    long_lived = replace(unsigned, signature=private.sign(unsigned.statement()))
    long_store = VerifierTrustStore((long_key,), clock=lambda: NOW)
    assert not long_store.verify(
        long_lived, task_sha256=TASK,
        assessments_sha256=ASSESSMENTS, execution_id=EXECUTION, recovery_epoch=0,
    )


def test_trust_store_rejects_duplicate_and_malformed_pinned_keys():
    _, key, _, _ = setup_attestation()
    with pytest.raises(ValueError, match="duplicate_pinned_verifier_key"):
        VerifierTrustStore((key, key), clock=lambda: NOW)
    with pytest.raises(ValueError, match="invalid_pinned_verifier_key"):
        VerifierTrustStore((replace(key, public_key=b"short"),), clock=lambda: NOW)


def test_unsigned_or_noncanonical_attestation_fails_closed():
    _, _, attestation, store = setup_attestation()
    unsigned = replace(attestation, signature=b"\x00" * 64)
    assert not store.verify(
        unsigned, task_sha256=TASK,
        assessments_sha256=ASSESSMENTS, execution_id=EXECUTION, recovery_epoch=0,
    )
    malformed = replace(attestation, key_version=True)
    assert not store.verify(
        malformed, task_sha256=TASK,
        assessments_sha256=ASSESSMENTS, execution_id=EXECUTION, recovery_epoch=0,
    )
