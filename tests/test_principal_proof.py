from concurrent.futures import ThreadPoolExecutor
import sqlite3

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from gateway.principal_proof import (
    PrincipalKeyRecord,
    PrincipalKeyRegistry,
    PrincipalProofAuthority,
)


def setup_authority(*, ttl=120, capacity=10, principal_capacity=32):
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry()
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    authority = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", challenge_ttl_seconds=ttl,
        max_pending_challenges=capacity,
        max_pending_challenges_per_principal=principal_capacity,
    )
    return private, registry, authority


def issue(authority, *, body=b'{"input":"hello"}'):
    return authority.issue_challenge(
        key_id="device-key-1", key_version=1, method="POST",
        target="/v1/session", body=body, session_client_id="browser-label",
    )


def test_ed25519_proof_returns_authority_derived_principal_claims(monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    private, _, authority = setup_authority()
    challenge = issue(authority)
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1001)
    claims = authority.verify_and_consume(
        challenge_id=challenge.challenge_id,
        signature=private.sign(challenge.statement),
    )
    assert claims.principal_id == "principal:alice"
    assert claims.key_id == "device-key-1"
    assert claims.key_version == 1
    assert claims.audience == "noryx7-gateway"
    assert claims.challenge_id == challenge.challenge_id
    assert claims.session_client_id == "browser-label"
    assert claims.method == "POST"
    assert claims.target == "/v1/session"
    assert claims.body_sha256 == challenge.body_sha256
    assert claims.issued_at == challenge.issued_at
    assert claims.expires_at == challenge.expires_at
    assert claims.is_well_formed()


def test_challenge_binds_request_body_method_target_audience_and_client_label():
    _, _, authority = setup_authority()
    challenge = issue(authority)
    assert challenge.method == "POST"
    assert challenge.target == "/v1/session"
    assert challenge.audience == "noryx7-gateway"
    assert challenge.session_client_id == "browser-label"
    assert len(challenge.body_sha256) == 64
    assert b'"body_sha256"' in challenge.statement
    assert b'"session_client_id":"browser-label"' in challenge.statement


def test_challenge_is_single_use_even_after_success(monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    private, _, authority = setup_authority()
    challenge = issue(authority)
    signature = private.sign(challenge.statement)
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1001)
    authority.verify_and_consume(
        challenge_id=challenge.challenge_id, signature=signature,
    )
    with pytest.raises(PermissionError, match="unknown_or_replayed"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id, signature=signature,
        )


def test_invalid_signature_consumes_challenge_and_cannot_be_retried(monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    _, _, authority = setup_authority()
    challenge = issue(authority)
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1001)
    with pytest.raises(PermissionError, match="principal_proof_invalid"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id, signature=b"x" * 64,
        )
    with pytest.raises(PermissionError, match="unknown_or_replayed"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id, signature=b"x" * 64,
        )


def test_malformed_signature_consumes_challenge_and_cannot_be_retried(monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    private, _, authority = setup_authority()
    challenge = issue(authority)
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1001)
    with pytest.raises(PermissionError, match="principal_proof_invalid"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id, signature=b"short",
        )
    with pytest.raises(PermissionError, match="unknown_or_replayed"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )


def test_expired_challenge_is_rejected(monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    private, _, authority = setup_authority(ttl=5)
    challenge = issue(authority)
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1005)
    with pytest.raises(PermissionError, match="principal_challenge_expired"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )


def test_revoked_key_cannot_complete_existing_challenge(monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    private, registry, authority = setup_authority()
    challenge = issue(authority)
    registry.revoke("device-key-1", 1)
    with pytest.raises(PermissionError, match="principal_key_not_active"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )


def test_unknown_or_revoked_key_cannot_receive_challenge():
    _, registry, authority = setup_authority()
    registry.revoke("device-key-1", 1)
    with pytest.raises(PermissionError, match="principal_key_not_active"):
        issue(authority)


def test_per_principal_challenge_capacity_is_shared_across_keys_and_isolated(monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    _, registry, authority = setup_authority(principal_capacity=1)
    same_principal_key = Ed25519PrivateKey.generate()
    same_public = same_principal_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    other_principal_key = Ed25519PrivateKey.generate()
    other_public = other_principal_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-2", 1, same_public, "admin-enrollment-1",
    ))
    registry.register(PrincipalKeyRecord(
        "principal:bob", "device-key-bob", 1, other_public, "admin-enrollment-1",
    ))
    issue(authority)
    with pytest.raises(PermissionError, match="principal_challenge_principal_capacity_exceeded"):
        authority.issue_challenge(
            key_id="device-key-2", key_version=1, method="POST",
            target="/v1/session", body=b"second-key",
        )
    bob_challenge = authority.issue_challenge(
        key_id="device-key-bob", key_version=1, method="POST",
        target="/v1/session", body=b"other-principal",
    )
    assert bob_challenge.principal_id == "principal:bob"


def test_sqlite_per_principal_challenge_capacity_is_atomic_across_instances(tmp_path, monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    path = str(tmp_path / "principal-capacity.sqlite3")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(sqlite_path=path)
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    same_key = Ed25519PrivateKey.generate()
    same_public = same_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    other_key = Ed25519PrivateKey.generate()
    other_public = other_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-2", 1, same_public, "admin-enrollment-1",
    ))
    registry.register(PrincipalKeyRecord(
        "principal:bob", "device-key-bob", 1, other_public, "admin-enrollment-1",
    ))
    first = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", max_pending_challenges=10,
        max_pending_challenges_per_principal=1, sqlite_path=path,
    )
    second = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", max_pending_challenges=10,
        max_pending_challenges_per_principal=1, sqlite_path=path,
    )
    issue(first)
    with pytest.raises(PermissionError, match="principal_challenge_principal_capacity_exceeded"):
        second.issue_challenge(
            key_id="device-key-2", key_version=1, method="POST",
            target="/v1/session", body=b"second-key",
        )
    bob = second.issue_challenge(
        key_id="device-key-bob", key_version=1, method="POST",
        target="/v1/session", body=b"other-principal",
    )
    assert bob.principal_id == "principal:bob"
    first.close()
    second.close()
    registry.close()


def test_challenge_capacity_fails_closed(monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    _, _, authority = setup_authority(capacity=1)
    issue(authority)
    with pytest.raises(PermissionError, match="capacity_exceeded"):
        issue(authority)


@pytest.mark.parametrize("body", [bytearray(b"x"), "x", None])
def test_request_body_must_be_exact_bytes(body):
    _, _, authority = setup_authority()
    with pytest.raises(ValueError, match="request_body_must_be_bytes"):
        authority.issue_challenge(
            key_id="device-key-1", key_version=1, method="POST",
            target="/v1/session", body=body,
        )


def test_registry_rejects_derived_record_and_invalid_public_key():
    registry = PrincipalKeyRegistry()

    class DerivedRecord(PrincipalKeyRecord):
        pass

    with pytest.raises(ValueError, match="invalid_principal_key_record"):
        registry.register(DerivedRecord(
            "principal:alice", "key", 1, b"x" * 32, "admin",
        ))
    with pytest.raises(ValueError, match="invalid_principal_key_record"):
        registry.register(PrincipalKeyRecord(
            "principal:alice", "key", 1, b"x", "admin",
        ))


def test_registry_rejects_noncanonical_configuration():
    registry = PrincipalKeyRegistry()
    with pytest.raises(ValueError, match="principal_registry_required"):
        PrincipalProofAuthority(object(), audience="noryx7-gateway")
    with pytest.raises(ValueError, match="invalid_challenge_ttl"):
        PrincipalProofAuthority(registry, audience="noryx7-gateway", challenge_ttl_seconds=True)

def test_registry_requires_monotonic_versions_for_same_key_id():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry()
    registry.register(PrincipalKeyRecord("principal:alice", "device-key", 2, public, "admin"))
    with pytest.raises(ValueError, match="principal_key_version_not_monotonic"):
        registry.register(PrincipalKeyRecord("principal:alice", "device-key", 1, public, "admin"))
    with pytest.raises(ValueError, match="principal_key_binding_conflict"):
        registry.register(PrincipalKeyRecord("principal:bob", "device-key", 3, public, "admin"))



def test_sqlite_registry_persists_enrollment_and_cross_instance_revocation(tmp_path):
    path = str(tmp_path / "principal-authority.sqlite3")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    first = PrincipalKeyRegistry(sqlite_path=path)
    first.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    second = PrincipalKeyRegistry(sqlite_path=path)
    assert second.get_active("device-key-1", 1).principal_id == "principal:alice"
    second.revoke("device-key-1", 1)
    with pytest.raises(PermissionError, match="principal_key_not_active"):
        first.get_active("device-key-1", 1)
    first.close()
    second.close()


def test_sqlite_challenge_survives_restart_and_is_consumed_across_instances(tmp_path, monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    path = str(tmp_path / "principal-authority.sqlite3")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry_one = PrincipalKeyRegistry(sqlite_path=path)
    registry_one.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    authority_one = PrincipalProofAuthority(
        registry_one, audience="noryx7-gateway", sqlite_path=path,
    )
    challenge = issue(authority_one)

    # Close both original connections to exercise a genuine process restart.
    authority_one.close()
    registry_one.close()

    registry_two = PrincipalKeyRegistry(sqlite_path=path)
    authority_two = PrincipalProofAuthority(
        registry_two, audience="noryx7-gateway", sqlite_path=path,
    )
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1001)
    claims = authority_two.verify_and_consume(
        challenge_id=challenge.challenge_id,
        signature=private.sign(challenge.statement),
    )
    assert claims.principal_id == "principal:alice"

    registry_three = PrincipalKeyRegistry(sqlite_path=path)
    authority_three = PrincipalProofAuthority(
        registry_three, audience="noryx7-gateway", sqlite_path=path,
    )
    with pytest.raises(PermissionError, match="unknown_or_replayed"):
        authority_three.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )
    authority_two.close()
    authority_three.close()
    registry_two.close()
    registry_three.close()


def test_sqlite_authority_enforces_challenge_capacity_across_instances(tmp_path, monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    path = str(tmp_path / "principal-authority.sqlite3")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(sqlite_path=path)
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    first = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", max_pending_challenges=1,
        sqlite_path=path,
    )
    second = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", max_pending_challenges=1,
        sqlite_path=path,
    )
    issue(first)
    with pytest.raises(PermissionError, match="capacity_exceeded"):
        issue(second)
    first.close()
    second.close()
    registry.close()



def test_sqlite_challenge_consumption_is_atomic_across_concurrent_authorities(tmp_path, monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    path = str(tmp_path / "principal-authority.sqlite3")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(sqlite_path=path)
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    registries = [PrincipalKeyRegistry(sqlite_path=path) for _ in range(2)]
    authorities = [
        PrincipalProofAuthority(
            item, audience="noryx7-gateway", sqlite_path=path,
        )
        for item in registries
    ]
    challenge = issue(authorities[0])
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1001)

    def consume(authority):
        try:
            return authority.verify_and_consume(
                challenge_id=challenge.challenge_id,
                signature=private.sign(challenge.statement),
            )
        except PermissionError as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(consume, authorities))
    successes = [item for item in results if not isinstance(item, str)]
    failures = [item for item in results if isinstance(item, str)]
    assert len(successes) == 1
    assert len(failures) == 1
    assert failures[0] == "principal_challenge_unknown_or_replayed"

    for authority in authorities:
        authority.close()
    for item in registries:
        item.close()
    registry.close()



def test_durable_challenge_store_requires_durable_key_registry(tmp_path):
    with pytest.raises(ValueError, match="durable_principal_registry_required"):
        PrincipalProofAuthority(
            PrincipalKeyRegistry(),
            audience="noryx7-gateway",
            sqlite_path=str(tmp_path / "challenge-only.sqlite3"),
        )


def test_sqlite_challenge_rejects_tampered_signed_metadata(tmp_path, monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    path = str(tmp_path / "principal-tamper.sqlite3")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(sqlite_path=path)
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    authority = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", sqlite_path=path,
    )
    challenge = issue(authority)
    authority._db.execute(
        "UPDATE principal_challenges SET audience=? WHERE challenge_id=?",
        ("attacker-controlled-audience", challenge.challenge_id),
    )
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1001)
    with pytest.raises(PermissionError, match="principal_challenge_record_integrity_failure"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )
    with pytest.raises(PermissionError, match="unknown_or_replayed"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )
    authority.close()
    registry.close()

def test_challenge_expiry_is_checked_after_key_authority_lock(tmp_path, monkeypatch):
    now = {"value": 1000}
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: now["value"])
    path = str(tmp_path / "principal-expiry-lock.sqlite3")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(sqlite_path=path)
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    authority = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", challenge_ttl_seconds=10,
        sqlite_path=path,
    )
    challenge = issue(authority)
    original_with_active_key = registry.with_active_key

    def delayed_authority_acquisition(key_id, key_version, callback):
        # Model time spent waiting for the key authority's SQLite write lock.
        now["value"] = challenge.expires_at
        return original_with_active_key(key_id, key_version, callback)

    monkeypatch.setattr(registry, "with_active_key", delayed_authority_acquisition)
    with pytest.raises(PermissionError, match="principal_challenge_expired"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )
    with pytest.raises(PermissionError, match="unknown_or_replayed"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )
    authority.close()
    registry.close()



def test_principal_key_registry_rejects_unencodable_utf8_identity():
    _, registry, authority = setup_authority()
    record = PrincipalKeyRecord(
        "bad" + chr(0xD800), "key-2", 1, b"x" * 32, "authority",
    )
    with pytest.raises(ValueError, match="invalid_principal_key_record"):
        registry.register(record)
    authority.close()
    registry.close()


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("public_key", "not-a-binary-key"),
        ("revoked", 2),
        ("key_version", -1),
    ],
)
def test_durable_key_registry_rejects_malformed_persisted_rows(tmp_path, column, value):
    path = tmp_path / "principal-keys.sqlite3"
    registry = PrincipalKeyRegistry(sqlite_path=str(path))
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, b"k" * 32, "admin-enrollment-1",
    ))
    registry.close()

    with sqlite3.connect(path) as db:
        db.execute(
            f"UPDATE principal_keys SET {column}=? WHERE key_id=? AND key_version=1",
            (value, "device-key-1"),
        )

    with pytest.raises(RuntimeError, match="persisted_principal_key_malformed"):
        PrincipalKeyRegistry(sqlite_path=str(path))


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("statement", "not-binary"),
        ("key_version", -1),
        ("body_sha256", "not-a-digest"),
    ],
)
def test_sqlite_challenge_rejects_malformed_persisted_rows(
    tmp_path, monkeypatch, column, value,
):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    path = str(tmp_path / "principal-challenge-malformed.sqlite3")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(sqlite_path=path)
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    authority = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", sqlite_path=path,
    )
    challenge = issue(authority)
    authority._db.execute(
        f"UPDATE principal_challenges SET {column}=? WHERE challenge_id=?",
        (value, challenge.challenge_id),
    )
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1001)

    with pytest.raises(RuntimeError, match="persisted_principal_challenge_malformed"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )
    with pytest.raises(PermissionError, match="unknown_or_replayed"):
        authority.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )
    authority.close()
    registry.close()


@pytest.mark.parametrize("operation", ["get_active", "with_active_key"])
def test_sqlite_registry_rejects_live_malformed_trust_anchor(tmp_path, operation):
    path = str(tmp_path / "live-principal-key.sqlite")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(sqlite_path=path)
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE principal_keys SET public_key=? WHERE key_id=?",
            ("not-binary", "device-key-1"),
        )
    with pytest.raises(RuntimeError, match="persisted_principal_key_malformed"):
        if operation == "get_active":
            registry.get_active("device-key-1", 1)
        else:
            registry.with_active_key("device-key-1", 1, lambda _record: True)
    registry.close()


def test_sqlite_key_authority_rolls_back_on_base_exception(tmp_path):
    path = str(tmp_path / "principal-base-exception.sqlite")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(sqlite_path=path)
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))

    def interrupt(_record):
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        registry.with_active_key("device-key-1", 1, interrupt)

    assert registry._db.in_transaction is False
    assert registry.get_active("device-key-1", 1).principal_id == "principal:alice"
    registry.close()



@pytest.mark.parametrize(
    "path, message",
    [
        ("bad-" + chr(0xD800) + ".sqlite", "durable_principal_registry_path_invalid_unicode"),
        ("x" * 4097, "durable_principal_registry_path_invalid"),
    ],
)
def test_principal_key_registry_rejects_malformed_or_oversized_sqlite_paths(path, message):
    with pytest.raises(ValueError, match=message):
        PrincipalKeyRegistry(sqlite_path=path)


@pytest.mark.parametrize(
    "path, message",
    [
        ("bad-" + chr(0xD800) + ".sqlite", "durable_principal_challenge_path_invalid_unicode"),
        ("x" * 4097, "durable_principal_challenge_path_invalid"),
    ],
)
def test_principal_proof_authority_rejects_malformed_or_oversized_sqlite_paths(
    tmp_path, path, message,
):
    registry_path = str(tmp_path / "principal-registry.sqlite")
    registry = PrincipalKeyRegistry(sqlite_path=registry_path)
    with pytest.raises(ValueError, match=message):
        PrincipalProofAuthority(
            registry, audience="noryx7-gateway", sqlite_path=path,
        )
    registry.close()


def test_authenticated_principal_requires_complete_authority_derived_request_bindings():
    from gateway.principal_proof import AuthenticatedPrincipal

    incomplete = AuthenticatedPrincipal(
        "principal:alice", "device-key-1", 1, "challenge-1",
        "noryx7-gateway", 1001,
    )
    assert not incomplete.is_well_formed()

    complete = AuthenticatedPrincipal(
        "principal:alice", "device-key-1", 1, "challenge-1",
        "noryx7-gateway", 1001, "browser-label", "POST", "/v1/session",
        "a" * 64, 1000, 1120,
    )
    assert complete.is_well_formed()


@pytest.mark.parametrize(
    "field,value",
    [
        ("method", "get"),
        ("target", "//attacker.example"),
        ("body_sha256", "not-a-digest"),
        ("key_version", True),
        ("expires_at", 1000),
    ],
)
def test_authenticated_principal_rejects_malformed_request_bindings(field, value):
    from gateway.principal_proof import AuthenticatedPrincipal

    values = {
        "principal_id": "principal:alice",
        "key_id": "device-key-1",
        "key_version": 1,
        "challenge_id": "challenge-1",
        "audience": "noryx7-gateway",
        "authenticated_at": 1001,
        "session_client_id": "browser-label",
        "method": "POST",
        "target": "/v1/session",
        "body_sha256": "a" * 64,
        "issued_at": 1000,
        "expires_at": 1120,
    }
    values[field] = value
    assert not AuthenticatedPrincipal(**values).is_well_formed()


def test_active_principal_lease_serializes_cross_connection_revocation(tmp_path):
    import threading
    import time

    path = str(tmp_path / "principal-revocation-lease.sqlite3")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(sqlite_path=path)
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment-1",
    ))
    authority = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", sqlite_path=path,
    )
    other_registry = PrincipalKeyRegistry(sqlite_path=path)
    entered = threading.Event()
    release = threading.Event()
    revoked = threading.Event()
    failures = []

    def protected_dispatch():
        try:
            with authority.active_principal_lease(
                principal_id="principal:alice",
                key_id="device-key-1",
                key_version=1,
            ):
                entered.set()
                assert release.wait(timeout=3)
        except BaseException as exc:
            failures.append(exc)

    def revoke():
        try:
            other_registry.revoke("device-key-1", 1)
            revoked.set()
        except BaseException as exc:
            failures.append(exc)

    dispatch_thread = threading.Thread(target=protected_dispatch)
    dispatch_thread.start()
    assert entered.wait(timeout=3)
    revoke_thread = threading.Thread(target=revoke)
    revoke_thread.start()
    time.sleep(0.1)
    assert not revoked.is_set(), "revocation must wait for protected dispatch lease"
    release.set()
    dispatch_thread.join(timeout=3)
    revoke_thread.join(timeout=3)
    assert not dispatch_thread.is_alive()
    assert not revoke_thread.is_alive()
    assert not failures
    assert revoked.is_set()
    with pytest.raises(PermissionError, match="principal_key_not_active"):
        registry.get_active("device-key-1", 1)
    other_registry.close()
    authority.close()
    registry.close()


def test_durable_principal_proof_stores_use_shared_bounded_wal_initializer(tmp_path, monkeypatch):
    import gateway.principal_proof as principal_proof

    calls = []
    original = principal_proof.enable_wal

    def record_initializer(db, *, timeout_seconds=30.0):
        calls.append(db)
        return original(db, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(principal_proof, "enable_wal", record_initializer)
    path = str(tmp_path / "principal-proof-shared-wal.sqlite3")
    registry = PrincipalKeyRegistry(sqlite_path=path)
    authority = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", sqlite_path=path,
    )
    try:
        assert len(calls) == 2
        assert calls[0] is registry._db
        assert calls[1] is authority._db
        assert all(db.execute("PRAGMA journal_mode").fetchone() == ("wal",) for db in calls)
    finally:
        authority.close()
        registry.close()


def test_authority_signed_enrollment_requires_pinned_out_of_band_key():
    issuer = Ed25519PrivateKey.generate()
    device = Ed25519PrivateKey.generate()
    public = device.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    record = PrincipalKeyRecord(
        "principal:alice", "device-key-authorized", 1, public, "enrollment-42",
    )
    registry = PrincipalKeyRegistry()
    with pytest.raises(PermissionError, match="principal_enrollment_authority_not_configured"):
        registry.register_from_authority(
            record, signature=issuer.sign(PrincipalKeyRegistry.enrollment_statement(record)),
        )


def test_authority_signed_enrollment_verifies_canonical_record_and_pinned_key():
    issuer = Ed25519PrivateKey.generate()
    other_issuer = Ed25519PrivateKey.generate()
    device = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    device_public = device.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    record = PrincipalKeyRecord(
        "principal:alice", "device-key-authorized", 1, device_public, "enrollment-42",
    )
    statement = PrincipalKeyRegistry.enrollment_statement(record)
    signature = issuer.sign(statement)
    registry = PrincipalKeyRegistry(enrollment_authority_public_key=issuer_public)

    with pytest.raises(PermissionError, match="principal_enrollment_signature_invalid"):
        registry.register_from_authority(record, signature=other_issuer.sign(statement))
    changed = PrincipalKeyRecord(
        "principal:bob", record.key_id, record.key_version, record.public_key,
        record.authority_ref,
    )
    with pytest.raises(PermissionError, match="principal_enrollment_signature_invalid"):
        registry.register_from_authority(
            changed, signature=signature,
        )
    registry.register_from_authority(record, signature=signature)
    assert registry.get_active(record.key_id, record.key_version) == record


def test_authority_signed_enrollment_rejects_malformed_signature_and_key():
    issuer = Ed25519PrivateKey.generate()
    device = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    device_public = device.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    record = PrincipalKeyRecord(
        "principal:alice", "device-key-authorized", 1, device_public, "enrollment-42",
    )
    with pytest.raises(ValueError, match="invalid_enrollment_authority_public_key"):
        PrincipalKeyRegistry(enrollment_authority_public_key=b"short")
    registry = PrincipalKeyRegistry(enrollment_authority_public_key=issuer_public)
    with pytest.raises(PermissionError, match="principal_enrollment_signature_invalid"):
        registry.register_from_authority(record, signature=b"short")


def test_authority_signed_enrollment_persists_and_is_visible_after_registry_restart(tmp_path):
    issuer = Ed25519PrivateKey.generate()
    device = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    device_public = device.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    record = PrincipalKeyRecord(
        "principal:alice", "device-key-durable", 1, device_public, "enrollment-durable-1",
    )
    path = str(tmp_path / "authority-enrollment.sqlite3")
    first = PrincipalKeyRegistry(
        sqlite_path=path, enrollment_authority_public_key=issuer_public,
    )
    first.register_from_authority(
        record, signature=issuer.sign(PrincipalKeyRegistry.enrollment_statement(record)),
    )
    first.close()

    second = PrincipalKeyRegistry(
        sqlite_path=path, enrollment_authority_public_key=issuer_public,
    )
    assert second.get_active(record.key_id, record.key_version) == record
    second.close()


def test_authority_signed_revocation_requires_pinned_authority_and_exact_key_binding():
    issuer = Ed25519PrivateKey.generate()
    other_issuer = Ed25519PrivateKey.generate()
    device = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    device_public = device.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    record = PrincipalKeyRecord(
        "principal:alice", "device-key-revocable", 1, device_public, "enrollment-42",
    )
    registry = PrincipalKeyRegistry(enrollment_authority_public_key=issuer_public)
    registry.register_from_authority(
        record, signature=issuer.sign(PrincipalKeyRegistry.enrollment_statement(record)),
    )
    statement = PrincipalKeyRegistry.revocation_statement(
        record.key_id, record.key_version, record.authority_ref,
    )
    with pytest.raises(PermissionError, match="principal_revocation_signature_invalid"):
        registry.revoke_from_authority(
            record.key_id, record.key_version, authority_ref=record.authority_ref,
            signature=other_issuer.sign(statement),
        )
    with pytest.raises(PermissionError, match="principal_revocation_authority_binding_mismatch"):
        altered = PrincipalKeyRegistry.revocation_statement(
            record.key_id, record.key_version, "different-authority",
        )
        registry.revoke_from_authority(
            record.key_id, record.key_version, authority_ref="different-authority",
            signature=issuer.sign(altered),
        )
    registry.revoke_from_authority(
        record.key_id, record.key_version, authority_ref=record.authority_ref,
        signature=issuer.sign(statement),
    )
    with pytest.raises(PermissionError, match="principal_key_not_active"):
        registry.get_active(record.key_id, record.key_version)


def test_authority_signed_revocation_is_durable_across_registry_restart(tmp_path):
    issuer = Ed25519PrivateKey.generate()
    device = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    device_public = device.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    record = PrincipalKeyRecord(
        "principal:alice", "device-key-revoked-durable", 1, device_public, "enrollment-43",
    )
    path = str(tmp_path / "authority-revocation.sqlite3")
    registry = PrincipalKeyRegistry(
        sqlite_path=path, enrollment_authority_public_key=issuer_public,
    )
    registry.register_from_authority(
        record, signature=issuer.sign(PrincipalKeyRegistry.enrollment_statement(record)),
    )
    statement = PrincipalKeyRegistry.revocation_statement(
        record.key_id, record.key_version, record.authority_ref,
    )
    registry.revoke_from_authority(
        record.key_id, record.key_version, authority_ref=record.authority_ref,
        signature=issuer.sign(statement),
    )
    registry.close()
    restarted = PrincipalKeyRegistry(
        sqlite_path=path, enrollment_authority_public_key=issuer_public,
    )
    with pytest.raises(PermissionError, match="principal_key_not_active"):
        restarted.get_active(record.key_id, record.key_version)
    restarted.close()



def test_challenge_issuance_is_rate_limited_per_key_and_window(monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1000)
    _, _, authority = setup_authority()
    authority._key_rate_limit = 2
    issue(authority)
    issue(authority)
    with pytest.raises(PermissionError, match="principal_challenge_rate_limited"):
        issue(authority)
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 1060)
    renewed = issue(authority)
    assert renewed.issued_at == 1060


def test_durable_challenge_rate_limit_is_shared_across_authority_instances(tmp_path, monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 2000)
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(
        sqlite_path=str(tmp_path / "principal-rate-registry.sqlite"),
    )
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-shared", 1, public, "admin-enrollment-1",
    ))
    database = str(tmp_path / "principal-rate-challenges.sqlite")
    first = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", sqlite_path=database,
        max_challenges_per_key_window=2,
    )
    second = PrincipalProofAuthority(
        registry, audience="noryx7-gateway", sqlite_path=database,
        max_challenges_per_key_window=2,
    )
    try:
        for authority in (first, second):
            authority.issue_challenge(
                key_id="device-key-shared", key_version=1, method="POST",
                target="/v1/session", body=b"{}", session_client_id="browser",
            )
        with pytest.raises(PermissionError, match="principal_challenge_rate_limited"):
            first.issue_challenge(
                key_id="device-key-shared", key_version=1, method="POST",
                target="/v1/session", body=b"{}", session_client_id="browser",
            )
    finally:
        first.close()
        second.close()
        registry.close()


def test_challenge_rate_limiter_fails_closed_on_wall_clock_rollback(monkeypatch):
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 3000)
    _, _, authority = setup_authority()
    issue(authority)
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: 2999)
    with pytest.raises(PermissionError, match="principal_challenge_rate_clock_rollback"):
        issue(authority)

def test_pinned_enrollment_authority_blocks_unsigned_direct_registration():
    issuer = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    device = Ed25519PrivateKey.generate()
    device_public = device.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry(enrollment_authority_public_key=issuer_public)
    record = PrincipalKeyRecord(
        "principal:unsigned", "device-key-unsigned", 1, device_public, "enrollment-unsigned",
    )
    with pytest.raises(PermissionError, match="principal_enrollment_signature_required"):
        registry.register(record)
    with pytest.raises(PermissionError, match="principal_key_not_active"):
        registry.get_active(record.key_id, record.key_version)


def test_pinned_enrollment_authority_blocks_unsigned_direct_revocation():
    issuer = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    device = Ed25519PrivateKey.generate()
    device_public = device.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    record = PrincipalKeyRecord(
        "principal:alice", "device-key-signed-revoke", 1, device_public, "enrollment-signed",
    )
    registry = PrincipalKeyRegistry(enrollment_authority_public_key=issuer_public)
    registry.register_from_authority(
        record, signature=issuer.sign(PrincipalKeyRegistry.enrollment_statement(record)),
    )
    with pytest.raises(PermissionError, match="principal_revocation_signature_required"):
        registry.revoke(record.key_id, record.key_version)
    assert registry.get_active(record.key_id, record.key_version) == record
    statement = PrincipalKeyRegistry.revocation_statement(
        record.key_id, record.key_version, record.authority_ref,
    )
    registry.revoke_from_authority(
        record.key_id, record.key_version, authority_ref=record.authority_ref,
        signature=issuer.sign(statement),
    )
    with pytest.raises(PermissionError, match="principal_key_not_active"):
        registry.get_active(record.key_id, record.key_version)

def test_pinned_enrollment_authority_cannot_be_removed_on_registry_restart(tmp_path):
    issuer = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    path = str(tmp_path / "pinned-authority-restart.sqlite3")
    first = PrincipalKeyRegistry(
        sqlite_path=path, enrollment_authority_public_key=issuer_public,
    )
    first.close()
    with pytest.raises(PermissionError, match="principal_enrollment_authority_required"):
        PrincipalKeyRegistry(sqlite_path=path)


def test_pinned_enrollment_authority_cannot_be_replaced_on_registry_restart(tmp_path):
    issuer = Ed25519PrivateKey.generate()
    other_issuer = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    other_public = other_issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    path = str(tmp_path / "pinned-authority-mismatch.sqlite3")
    first = PrincipalKeyRegistry(
        sqlite_path=path, enrollment_authority_public_key=issuer_public,
    )
    first.close()
    with pytest.raises(PermissionError, match="principal_enrollment_authority_mismatch"):
        PrincipalKeyRegistry(
            sqlite_path=path, enrollment_authority_public_key=other_public,
        )

def test_registry_mode_persists_bootstrap_without_allowing_implicit_promotion(tmp_path):
    path = str(tmp_path / "registry-bootstrap-mode.sqlite3")
    first = PrincipalKeyRegistry(sqlite_path=path)
    first.close()
    reopened = PrincipalKeyRegistry(sqlite_path=path)
    reopened.close()
    issuer = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    with pytest.raises(PermissionError, match="principal_enrollment_authority_mode_mismatch"):
        PrincipalKeyRegistry(
            sqlite_path=path, enrollment_authority_public_key=issuer_public,
        )


def test_registry_rejects_missing_authority_pin_when_existing_keys_are_present(tmp_path):
    issuer = Ed25519PrivateKey.generate()
    issuer_public = issuer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    path = str(tmp_path / "registry-missing-pin.sqlite3")
    device = Ed25519PrivateKey.generate()
    device_public = device.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    record = PrincipalKeyRecord(
        "principal:alice", "device-key-pin-loss", 1, device_public, "enrollment-pin-loss",
    )
    registry = PrincipalKeyRegistry(
        sqlite_path=path, enrollment_authority_public_key=issuer_public,
    )
    registry.register_from_authority(
        record, signature=issuer.sign(PrincipalKeyRegistry.enrollment_statement(record)),
    )
    registry._db.execute(
        "DELETE FROM principal_registry_config WHERE config_key='registry_mode'"
    )
    registry._db.execute(
        "DELETE FROM principal_registry_config WHERE config_key='enrollment_authority_sha256'"
    )
    registry.close()
    with pytest.raises(PermissionError, match="principal_enrollment_authority_pin_missing"):
        PrincipalKeyRegistry(sqlite_path=path)
