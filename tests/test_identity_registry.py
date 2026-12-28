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
