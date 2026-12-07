import pytest

from core.hypersynth_runtime import HypersynthRuntime
from core.identity import IdentityRegistry
from core.router import ResourceRouter
from core.skill_qualification import SkillQualificationRegistry


def test_strict_worker_envelope_runtime_requires_separate_principal_trust_registry():
    with pytest.raises(ValueError, match="worker_strict_authorities_required"):
        HypersynthRuntime(require_worker_envelope=True)


def test_strict_worker_envelope_runtime_rejects_wrong_principal_registry_type():
    with pytest.raises(TypeError, match="invalid_worker_principal_registry"):
        HypersynthRuntime(principal_registry=object())


def test_strict_worker_envelope_runtime_accepts_explicit_identity_and_qualification_authorities():
    worker_registry = IdentityRegistry()
    principal_registry = IdentityRegistry()
    router = ResourceRouter(identity_registry=worker_registry)
    qualifications = SkillQualificationRegistry()
    runtime = HypersynthRuntime(
        router=router,
        qualification_registry=qualifications,
        principal_registry=principal_registry,
        require_worker_envelope=True,
    )
    assert runtime.require_worker_envelope is True
    assert runtime.principal_registry is principal_registry
    assert runtime.kernel.require_worker_envelope is True
