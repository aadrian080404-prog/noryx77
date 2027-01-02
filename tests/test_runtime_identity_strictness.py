import pytest

from core.runtime import NORYXRuntime


def test_runtime_principal_binding_rejects_truthy_non_boolean_identity_trust():
    runtime = NORYXRuntime()
    runtime.identity_registry.is_trusted = lambda _identity: 1

    with pytest.raises(PermissionError, match="agent_identity_untrusted"):
        runtime._principal_binding("deterministic")

    runtime.close()


def test_runtime_principal_binding_accepts_exact_boolean_identity_trust():
    runtime = NORYXRuntime()

    principal_id, fingerprint = runtime._principal_binding("deterministic")

    assert principal_id == "deterministic"
    assert isinstance(fingerprint, str)
    assert len(fingerprint) == 64
    runtime.close()
