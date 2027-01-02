import pytest
import unittest

from .contracts import TaskSpec, VerificationResult
from .hypersynth_runtime import HypersynthRuntime


class ForgedVerifier:
    def verify_task(self, task):
        return object()


class RuntimeResultContractTests(unittest.TestCase):
    def test_runtime_rejects_forged_task_verification(self):
        runtime = HypersynthRuntime(verifier=ForgedVerifier())

        result = runtime.run(TaskSpec("t1", "search", "objective", "input"))

        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["phase"], "perception")
        self.assertEqual(result["verification"].reason, "invalid_task_verification")

    def test_runtime_rejects_malformed_completed_kernel_result(self):
        runtime = HypersynthRuntime()
        runtime.kernel.run = lambda task, deadline_check=None: {"status": "completed", "results": ()}

        result = runtime.run(TaskSpec("t2", "search", "objective", "input"))

        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["phase"], "verification")
        self.assertEqual(result["verification"].reason, "invalid_kernel_verification")

    def test_runtime_rejects_non_mapping_kernel_result(self):
        runtime = HypersynthRuntime()
        runtime.kernel.run = lambda task, deadline_check=None: object()

        result = runtime.run(TaskSpec("t3", "search", "objective", "input"))

        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["phase"], "execution")
        self.assertEqual(result["verification"].reason, "malformed_kernel_result")


    def test_independent_verifier_is_injected_into_canonical_uif(self):
        def independent_verifier(task, assessments):
            return VerificationResult(
                True, "independent_semantic_verification", "external_test_verifier",
            )

        runtime = HypersynthRuntime(independent_verifier=independent_verifier)
        self.assertIs(
            runtime.kernel.universal_intelligence.independent_verifier,
            independent_verifier,
        )

    def test_invalid_independent_verifier_is_rejected_at_composition_root(self):
        with self.assertRaises(TypeError):
            HypersynthRuntime(independent_verifier=object())


if __name__ == "__main__":
    unittest.main()


def test_hypersynth_runtime_rejects_recovery_controller_subclasses():
    from .recovery import RecoveryController

    class ForgedRecovery(RecoveryController):
        def require_normal(self, expected_epoch=None):
            return None

        def snapshot(self):
            from .recovery import RecoveryState
            return (RecoveryState.NORMAL, 0)

    with pytest.raises(TypeError, match="invalid_recovery_controller"):
        HypersynthRuntime(recovery=ForgedRecovery())


def test_hypersynth_kernel_rejects_recovery_controller_subclasses_directly():
    from .hypersynth import Hypersynth
    from .recovery import RecoveryController

    class ForgedRecovery(RecoveryController):
        def require_normal(self, expected_epoch=None):
            return None

        def snapshot(self):
            from .recovery import RecoveryState
            return (RecoveryState.NORMAL, 0)

    runtime = HypersynthRuntime()
    with pytest.raises(TypeError, match="invalid_recovery_controller"):
        Hypersynth(runtime.verifier, runtime.router, recovery=ForgedRecovery())


def test_hypersynth_rejects_tool_executor_bound_to_different_action_gate():
    from .actions import ActionGate
    from .hypersynth import Hypersynth

    runtime = HypersynthRuntime()
    alternate_gate = ActionGate(runtime.policy, runtime.security, runtime.limits)

    with pytest.raises(ValueError, match="worker_tool_action_gate_mismatch"):
        Hypersynth(
            runtime.verifier,
            runtime.router,
            action_gate=alternate_gate,
            recovery=runtime.recovery,
            tool_executor=runtime.tool_executor,
        )


def test_canonical_worker_adapter_rejects_mismatched_tool_executor_gate():
    from .actions import ActionGate
    from .worker_execution import CanonicalWorkerAdapter

    runtime = HypersynthRuntime()
    alternate_gate = ActionGate(runtime.policy, runtime.security, runtime.limits)

    with pytest.raises(ValueError, match="worker_tool_action_gate_mismatch"):
        CanonicalWorkerAdapter(
            alternate_gate,
            tool_executor=runtime.tool_executor,
            recovery=runtime.recovery,
        )


def test_hypersynth_runtime_shares_one_action_gate_across_worker_paths():
    runtime = HypersynthRuntime()

    assert runtime.kernel.action_gate is runtime.action_gate
    assert runtime.kernel.tool_executor is runtime.tool_executor
    assert runtime.kernel.worker_adapter.action_gate is runtime.action_gate
    assert runtime.tool_executor.action_gate is runtime.action_gate


def test_hypersynth_runtime_preserves_empty_memory_store_instance():
    from .memory import MemoryStore

    memory = MemoryStore()
    runtime = HypersynthRuntime(memory=memory)
    assert runtime.memory is memory
    assert runtime.kernel.memory is memory


def test_hypersynth_runtime_accepts_only_authority_bound_to_exact_principal_registry():
    from .actions import AuthorizationAuthority
    from .identity import IdentityRegistry

    registry = IdentityRegistry()
    authority = AuthorizationAuthority(b"a" * 32, identity_registry=registry)
    runtime = HypersynthRuntime(
        principal_registry=registry,
        authorization_authority=authority,
    )
    assert runtime.action_gate.authorization is authority

    other_registry = IdentityRegistry()
    mismatched_authority = AuthorizationAuthority(
        b"b" * 32,
        identity_registry=other_registry,
    )
    with pytest.raises(ValueError, match="authorization_authority_registry_mismatch"):
        HypersynthRuntime(
            principal_registry=registry,
            authorization_authority=mismatched_authority,
        )


def test_hypersynth_runtime_rejects_authority_without_principal_registry():
    from .actions import AuthorizationAuthority

    authority = AuthorizationAuthority(b"c" * 32)
    with pytest.raises(ValueError, match="authorization_authority_registry_mismatch"):
        HypersynthRuntime(authorization_authority=authority)
