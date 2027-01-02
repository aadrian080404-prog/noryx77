from dataclasses import replace
import hashlib

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.provider_receipt import (
    ProviderEffectReceipt,
    ProviderReceiptKey,
    ProviderReceiptTrustStore,
)


PROVIDER = "payments-east"
OPERATION = "op-2026-0042"
REQUEST = hashlib.sha256(b"request").hexdigest()
RESULT = hashlib.sha256(b"provider-result").hexdigest()
EXECUTION = "execution-0042"
NOW = 1_800_000_000


def setup_receipt(*, outcome="applied", issued_at=NOW - 5, expires_at=NOW + 60):
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key = ProviderReceiptKey(PROVIDER, "provider-signing-key", 4, public)
    unsigned = ProviderEffectReceipt(
        PROVIDER, "provider-signing-key", 4, OPERATION, REQUEST, RESULT,
        EXECUTION, 7, outcome, issued_at, expires_at, b"\x00" * 64,
    )
    signed = replace(unsigned, signature=private.sign(unsigned.statement()))
    store = ProviderReceiptTrustStore((key,), clock=lambda: NOW)
    return private, key, signed, store


def expected(receipt, **overrides):
    values = {
        "provider_id": PROVIDER,
        "operation_id": OPERATION,
        "request_sha256": REQUEST,
        "result_sha256": RESULT,
        "execution_id": EXECUTION,
        "recovery_epoch": 7,
        "outcome": receipt.outcome,
    }
    values.update(overrides)
    return values


def test_provider_receipt_authenticates_exact_effect_binding():
    _, _, receipt, store = setup_receipt()
    assert store.verify(receipt, **expected(receipt))


@pytest.mark.parametrize(
    "override",
    [
        {"provider_id": "different-provider"},
        {"operation_id": "different-operation"},
        {"request_sha256": "a" * 64},
        {"result_sha256": "b" * 64},
        {"execution_id": "different-execution"},
        {"recovery_epoch": 8},
        {"outcome": "not_applied"},
    ],
)
def test_provider_receipt_rejects_binding_substitution(override):
    _, _, receipt, store = setup_receipt()
    assert not store.verify(receipt, **expected(receipt, **override))


def test_provider_receipt_rejects_tampering_and_unpinned_provider():
    _, key, receipt, store = setup_receipt()
    assert not store.verify(
        replace(receipt, result_sha256="c" * 64),
        **expected(receipt),
    )
    other = ProviderReceiptTrustStore(
        (replace(key, provider_id="different-provider"),),
        clock=lambda: NOW,
    )
    assert not other.verify(receipt, **expected(receipt))


def test_provider_receipt_rejects_revoked_key():
    _, key, receipt, _ = setup_receipt()
    store = ProviderReceiptTrustStore(
        (key,),
        revoked=((PROVIDER, "provider-signing-key", 4),),
        clock=lambda: NOW,
    )
    assert not store.verify(receipt, **expected(receipt))


def test_provider_receipt_rejects_expired_and_overlong_validity():
    _, key, expired, _ = setup_receipt(expires_at=NOW)
    store = ProviderReceiptTrustStore((key,), clock=lambda: NOW)
    assert not store.verify(expired, **expected(expired))

    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    long_key = ProviderReceiptKey(PROVIDER, "long-lived-key", 1, public)
    unsigned = ProviderEffectReceipt(
        PROVIDER, "long-lived-key", 1, OPERATION, REQUEST, RESULT,
        EXECUTION, 7, "applied", NOW - 400, NOW + 100, b"\x00" * 64,
    )
    long_receipt = replace(unsigned, signature=private.sign(unsigned.statement()))
    long_store = ProviderReceiptTrustStore((long_key,), clock=lambda: NOW)
    assert not long_store.verify(long_receipt, **expected(long_receipt))


def test_provider_receipt_rejects_duplicate_and_malformed_pinned_keys():
    _, key, _, _ = setup_receipt()
    with pytest.raises(ValueError, match="duplicate_pinned_provider_receipt_key"):
        ProviderReceiptTrustStore((key, key), clock=lambda: NOW)
    with pytest.raises(ValueError, match="invalid_pinned_provider_receipt_key"):
        ProviderReceiptTrustStore(
            (replace(key, public_key=b"short"),), clock=lambda: NOW,
        )


def test_provider_receipt_rejects_unsigned_and_malformed_envelopes():
    _, _, receipt, store = setup_receipt()
    assert not store.verify(
        replace(receipt, signature=b"\x00" * 64),
        **expected(receipt),
    )
    assert not store.verify(
        replace(receipt, key_version=True),
        **expected(receipt),
    )


def test_provider_receipt_supports_signed_no_effect_outcome():
    _, _, receipt, store = setup_receipt(outcome="not_applied")
    assert store.verify(receipt, **expected(receipt))
