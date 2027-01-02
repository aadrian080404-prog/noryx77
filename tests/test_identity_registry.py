import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from core.identity import AgentIdentityAuthority, IdentityRegistry


def test_authorization_nonce_is_single_use_across_independent_identity_registries(tmp_path):
    path = str(tmp_path / "identity-authorization-replay.sqlite3")
    first = IdentityRegistry(sqlite_path=path)
    second = IdentityRegistry(sqlite_path=path)
    identity, _private_key = AgentIdentityAuthority.generate("agent-authorization-replay")
    nonce = "A" * 43
    barrier = threading.Barrier(2)

    try:
        first.register(identity)

        def consume(registry):
            barrier.wait(timeout=5)
            try:
                registry.consume_authorization_nonce(identity, nonce)
                return "consumed"
            except PermissionError as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(consume, (first, second)))

        assert outcomes.count("consumed") == 1
        assert outcomes.count("authorization_grant_replayed") == 1
        assert first.authorization_nonce_consumed(nonce) is True
        assert second.authorization_nonce_consumed(nonce) is True
    finally:
        first.close()
        second.close()


def test_authorization_nonce_replay_survives_identity_registry_restart(tmp_path):
    path = str(tmp_path / "identity-authorization-restart.sqlite3")
    identity, _private_key = AgentIdentityAuthority.generate("agent-authorization-restart")
    nonce = "B" * 43

    registry = IdentityRegistry(sqlite_path=path)
    registry.register(identity)
    registry.consume_authorization_nonce(identity, nonce)
    registry.close()

    reopened = IdentityRegistry(sqlite_path=path)
    try:
        assert reopened.authorization_nonce_consumed(nonce) is True
        with pytest.raises(PermissionError, match="authorization_grant_replayed"):
            reopened.consume_authorization_nonce(identity, nonce)
    finally:
        reopened.close()


def test_authorization_consumption_and_identity_revocation_serialize_across_registries(tmp_path):
    path = str(tmp_path / "identity-revocation-race.sqlite3")
    first = IdentityRegistry(sqlite_path=path)
    second = IdentityRegistry(sqlite_path=path)
    identity, _private_key = AgentIdentityAuthority.generate("agent-revocation-race")
    nonce = "C" * 43
    barrier = threading.Barrier(2)

    try:
        first.register(identity)

        def consume():
            barrier.wait(timeout=5)
            try:
                first.consume_authorization_nonce(identity, nonce)
                return "consumed"
            except PermissionError as exc:
                return str(exc)

        def revoke():
            barrier.wait(timeout=5)
            second.revoke(identity.agent_id)
            return "revoked"

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = [pool.submit(consume), pool.submit(revoke)]
            observed = [future.result(timeout=10) for future in outcomes]

        assert observed.count("revoked") == 1
        assert observed.count("consumed") + observed.count("agent_identity_not_trusted") == 1
        assert first.is_trusted(identity) is False
        assert second.is_trusted(identity) is False
        assert first.authorization_nonce_consumed(nonce) is (
            "consumed" in observed
        )
        with pytest.raises(PermissionError, match="agent_identity_not_trusted"):
            first.consume_authorization_nonce(identity, "D" * 43)
    finally:
        first.close()
        second.close()



def test_trusted_identity_callback_serializes_against_cross_instance_revocation(tmp_path):
    path = str(tmp_path / "identity-trusted-callback-revocation.sqlite3")
    first = IdentityRegistry(sqlite_path=path)
    second = IdentityRegistry(sqlite_path=path)
    identity, _private_key = AgentIdentityAuthority.generate("agent-trusted-callback")
    callback_entered = threading.Event()
    release_callback = threading.Event()
    revoke_started = threading.Event()
    revoke_finished = threading.Event()

    try:
        first.register(identity)

        def protected_callback(trusted_identity):
            assert trusted_identity == identity
            callback_entered.set()
            assert release_callback.wait(timeout=5)
            return trusted_identity.public_key

        def run_callback():
            return first.with_trusted_identity(identity.agent_id, protected_callback)

        def revoke():
            assert callback_entered.wait(timeout=5)
            revoke_started.set()
            second.revoke(identity.agent_id)
            revoke_finished.set()

        with ThreadPoolExecutor(max_workers=2) as pool:
            callback_future = pool.submit(run_callback)
            revoke_future = pool.submit(revoke)

            assert callback_entered.wait(timeout=5)
            assert revoke_started.wait(timeout=5)
            # BEGIN IMMEDIATE in the first registry must keep the second
            # registry's revocation from committing during the protected
            # callback. This is a local SQLite serialization guarantee only.
            assert revoke_finished.wait(timeout=0.1) is False
            release_callback.set()

            assert callback_future.result(timeout=5) == identity.public_key
            revoke_future.result(timeout=5)

        assert revoke_finished.is_set()
        assert first.is_trusted(identity) is False
        assert second.is_trusted(identity) is False
    finally:
        release_callback.set()
        first.close()
        second.close()
