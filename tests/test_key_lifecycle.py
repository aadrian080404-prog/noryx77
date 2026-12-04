import pytest

from core.key_lifecycle import KeyLifecycle, KeyState


def test_key_rotation_and_revocation_are_monotonic():
    lifecycle = KeyLifecycle()
    assert lifecycle.register("prod") == lifecycle.snapshot()[0]
    assert lifecycle.rotate("prod") == lifecycle.snapshot()[0]
    assert lifecycle.require_active("prod").version == 2
    assert lifecycle.retire("prod").state is KeyState.RETIRING
    with pytest.raises(PermissionError, match="key_not_active"):
        lifecycle.require_active("prod")
    lifecycle.revoke("prod")
    with pytest.raises(PermissionError, match="revoked_key_cannot_rotate"):
        lifecycle.rotate("prod")


def test_rotation_preserves_prior_key_version_as_retiring():
    lifecycle = KeyLifecycle()
    first = lifecycle.register("storage")
    second = lifecycle.rotate("storage")
    assert first.version == 1 and second.version == 2
    assert lifecycle.get_version("storage", 1).state is KeyState.RETIRING
    assert lifecycle.get_version("storage", 2).state is KeyState.ACTIVE
    assert lifecycle.snapshot() == (second,)
    assert len(lifecycle.history()) == 2


def test_revocation_updates_current_version_history_without_erasing_older_versions():
    lifecycle = KeyLifecycle()
    lifecycle.register("journal")
    lifecycle.rotate("journal")
    revoked = lifecycle.revoke("journal")
    assert revoked.version == 2
    assert lifecycle.get_version("journal", 1).state is KeyState.RETIRING
    assert lifecycle.get_version("journal", 2).state is KeyState.REVOKED
    with pytest.raises(PermissionError, match="key_not_active"):
        lifecycle.require_active("journal")
