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


def test_runtime_can_bind_durable_provider_executor_without_creating_second_path(tmp_path):
    from core.provider_operation_ledger import ProviderOperationLedger
    from core.provider_resilience import ResilientProviderExecutor
    from core.provider_router import Provider

    worker_registry = IdentityRegistry()
    principal_registry = IdentityRegistry()
    router = ResourceRouter(identity_registry=worker_registry)
    qualifications = SkillQualificationRegistry()
    ledger = ProviderOperationLedger(str(tmp_path / "runtime-provider-ledger.sqlite"))
    provider_executor = ResilientProviderExecutor(operation_ledger=ledger)
    provider_executor.register(Provider(
        "runtime-provider", frozenset({"charge"}),
        lambda request: {"accepted": True},
        supports_idempotency_key=True,
    ))
    runtime = HypersynthRuntime(
        router=router,
        qualification_registry=qualifications,
        principal_registry=principal_registry,
        provider_executor=provider_executor,
        require_worker_envelope=True,
    )
    assert runtime.tool_executor.provider_executor is provider_executor
    assert runtime.kernel.tool_executor is runtime.tool_executor
    ledger.close()



def test_strict_runtime_enables_explicit_capability_effect_class_gate():
    worker_registry = IdentityRegistry()
    principal_registry = IdentityRegistry()
    runtime = HypersynthRuntime(
        router=ResourceRouter(identity_registry=worker_registry),
        qualification_registry=SkillQualificationRegistry(),
        principal_registry=principal_registry,
        require_worker_envelope=True,
    )

    assert runtime.tool_executor.require_explicit_effect_class is True
