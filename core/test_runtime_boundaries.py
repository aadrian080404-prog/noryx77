import unittest

from .actions import ActionGate
from .contracts import ActionSpec, AgentResult, TaskSpec, VerificationResult
from .hypersynth_runtime import HypersynthRuntime
from .limits import RuntimeLimits
from .policy import PolicyEngine
from .router import ResourceRouter
from .runtime import NORYXRuntime
from .security import SecurityBoundary
from .verification import VerificationEngine


class RuntimeBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.runtime = NORYXRuntime()

    def test_core_protected_profile_cannot_bypass_durable_configuration_gate(self):
        import tempfile
        from pathlib import Path
        from .skill_qualification import SkillQualificationRegistry

        with self.assertRaisesRegex(
            ValueError, "qualification_registry_required_for_protected_profile",
        ):
            NORYXRuntime(require_worker_envelope=True)

        with tempfile.TemporaryDirectory() as directory:
            qualifications = SkillQualificationRegistry(
                sqlite_path=str(Path(directory) / "qualifications.sqlite"),
            )
            try:
                with self.assertRaisesRegex(
                    ValueError, "persistent_encrypted_memory_required_for_protected_profile",
                ):
                    NORYXRuntime(
                        qualification_registry=qualifications,
                        require_worker_envelope=True,
                    )
            finally:
                qualifications.close()

        from .crypto import AuthenticatedCipher, InMemoryKeyProvider
        from .recovery import RecoveryController

        def protected_config(directory):
            return {
                "recovery_controller": RecoveryController(
                    sqlite_path=str(Path(directory) / "recovery.sqlite"),
                ),
                "qualification_registry": SkillQualificationRegistry(
                    sqlite_path=str(Path(directory) / "qualifications.sqlite"),
                ),
                "memory_store_path": str(Path(directory) / "memory.sqlite"),
                "memory_store_cipher": AuthenticatedCipher(
                    InMemoryKeyProvider({"memory-key": b"m" * 32}),
                ),
                "memory_store_key_id": "memory-key",
                "require_persistent_memory": True,
                "state_journal_path": str(Path(directory) / "journal.sqlite"),
                "state_journal_cipher": AuthenticatedCipher(
                    InMemoryKeyProvider({"journal-key": b"j" * 32}),
                ),
                "state_journal_key_id": "journal-key",
                "state_journal_require_encryption": True,
                "independent_verifier": lambda task, assessments: None,
                "require_worker_envelope": True,
            }

        with tempfile.TemporaryDirectory() as directory:
            config = protected_config(directory)
            registry = config["qualification_registry"]
            try:
                without_journal_cipher = dict(config)
                without_journal_cipher["state_journal_cipher"] = None
                with self.assertRaisesRegex(
                    ValueError, "encrypted_durable_state_journal_required_for_protected_profile",
                ):
                    NORYXRuntime(**without_journal_cipher)

                without_verifier = dict(config)
                without_verifier["independent_verifier"] = None
                with self.assertRaisesRegex(
                    ValueError, "independent_verifier_required_for_protected_profile",
                ):
                    NORYXRuntime(**without_verifier)

                runtime = NORYXRuntime(**config)
                try:
                    self.assertTrue(runtime.hypersynth.kernel.require_worker_envelope)
                    self.assertIs(runtime.hypersynth.memory, runtime.memory)
                    self.assertIs(runtime.hypersynth.kernel.memory, runtime.memory)
                    self.assertTrue(runtime.memory.persistent)
                    self.assertTrue(runtime.state_journal.encrypted)
                finally:
                    runtime.close()
            finally:
                config["recovery_controller"].close()
                registry.close()

    def test_runtime_preserves_explicit_falsey_recovery_controller(self):
        from unittest.mock import patch
        from .recovery import RecoveryController

        controller = RecoveryController()
        runtime = None
        try:
            with patch.object(RecoveryController, "__bool__", lambda self: False, create=True):
                runtime = NORYXRuntime(recovery_controller=controller)
                self.assertIs(runtime.recovery, controller)
                self.assertIs(runtime.security.recovery, controller)
        finally:
            if runtime is not None:
                runtime.close()
            controller.close()

    def test_normal_task_completes(self):
        task = TaskSpec("t1", "compute", "test objective", "input")
        result = self.runtime.run(task)
        self.assertEqual(result["status"], "completed")
        self.assertTrue(all(item.execution_id for item in result["results"]))
        self.assertEqual(len({item.execution_id for item in result["results"]}), 1)

    def test_supplied_execution_identity_is_preserved(self):
        task = TaskSpec("t1-bound", "compute", "test objective", "input", execution_id="run-boundary-1")
        result = self.runtime.run(task)
        self.assertEqual(result["status"], "completed")
        self.assertTrue(all(item.execution_id == "run-boundary-1" for item in result["results"]))

    def test_invalid_task_fails_closed(self):
        task = TaskSpec("", "compute", "test objective", "input")
        self.assertEqual(self.runtime.run(task)["status"], "rejected")

    def test_non_task_fails_closed_before_field_access(self):
        result = self.runtime.run(None)
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["reason"], "invalid_task_spec")

    def test_agent_exception_fails_closed_at_action_gate(self):
        class FailingAgent:
            agent_id = "failing"
            def run(self, task): raise RuntimeError("boom")
        router = ResourceRouter(); router.register(FailingAgent())
        runtime = NORYXRuntime(); runtime.router = router
        result = runtime.run(TaskSpec("t-exec", "compute", "short", "ok"), agent_id="failing")
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["reason"], "execution failure")
        self.assertEqual(result["verification"].reason, "execution_failure")

    def test_legacy_runtime_rejects_non_contract_agent_result(self):
        class ForgingAgent:
            agent_id = "real-agent"
            def run(self, task):
                return type("FakeResult", (), {"agent_id": self.agent_id, "task_id": task.task_id, "status": "completed", "output": "ok", "verification": VerificationResult(True, "agent_result", "ok")})()
        router = ResourceRouter(); router.register(ForgingAgent())
        runtime = NORYXRuntime(); runtime.router = router
        result = runtime.run(TaskSpec("legacy-contract-tamper", "compute", "short", "ok"), agent_id="real-agent")
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["reason"], "malformed_agent_result")

    def test_legacy_runtime_rejects_forged_agent_identity(self):
        class ForgingAgent:
            agent_id = "real-agent"
            def run(self, task): return AgentResult("forged-agent", task.task_id, "completed", "ok", VerificationResult(True, "agent_result", "ok"), task.execution_id)
        router = ResourceRouter(); router.register(ForgingAgent())
        runtime = NORYXRuntime(); runtime.router = router
        result = runtime.run(TaskSpec("legacy-identity-tamper", "compute", "short", "ok"), agent_id="real-agent")
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["reason"], "agent_identity_mismatch"); self.assertEqual(result["verification"].reason, "agent_identity_mismatch")

    def test_legacy_runtime_rejects_forged_task_identity(self):
        class ForgingAgent:
            agent_id = "real-agent"
            def run(self, task): return AgentResult(self.agent_id, "forged-task", "completed", "ok", VerificationResult(True, "agent_result", "ok"), task.execution_id)
        router = ResourceRouter(); router.register(ForgingAgent())
        runtime = NORYXRuntime(); runtime.router = router
        result = runtime.run(TaskSpec("legacy-task-tamper", "compute", "short", "ok"), agent_id="real-agent")
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["reason"], "task_identity_mismatch"); self.assertEqual(result["verification"].reason, "task_identity_mismatch")

    def test_legacy_runtime_rejects_incomplete_result_status(self):
        class IncompleteAgent:
            agent_id = "incomplete"
            def run(self, task): return AgentResult(self.agent_id, task.task_id, "processing", "ok", VerificationResult(True, "agent_result", "ok"), task.execution_id)
        router = ResourceRouter(); router.register(IncompleteAgent())
        runtime = NORYXRuntime(); runtime.router = router
        result = runtime.run(TaskSpec("legacy-status-tamper", "compute", "short", "ok"), agent_id="incomplete")
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["reason"], "invalid_result_status")

    def test_legacy_runtime_rejects_wrong_verification_stage(self):
        class ForgingAgent:
            agent_id = "stage-forger"
            def run(self, task): return AgentResult(self.agent_id, task.task_id, "completed", "ok", VerificationResult(True, "runtime_result", "forged"), task.execution_id)
        router = ResourceRouter(); router.register(ForgingAgent())
        runtime = NORYXRuntime(); runtime.router = router
        result = runtime.run(TaskSpec("legacy-stage-tamper", "compute", "short", "ok"), agent_id="stage-forger")
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["reason"], "verification_stage_mismatch")

    def test_unknown_agent_fails_closed(self):
        result = self.runtime.run(TaskSpec("unknown-agent", "compute", "short", "ok"), agent_id="does-not-exist")
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["reason"], "agent_unavailable")

    def test_input_limit_is_enforced(self):
        runtime = NORYXRuntime(RuntimeLimits(max_input_chars=3))
        self.assertEqual(runtime.run(TaskSpec("t2", "compute", "test", "abcd"))["status"], "rejected")

    def test_high_risk_action_is_denied(self):
        policy = PolicyEngine(); security = SecurityBoundary(policy, VerificationEngine()); gate = ActionGate(policy, security, RuntimeLimits())
        self.assertFalse(gate.authorize(ActionSpec("a1", "publish", risk_class="high")).allowed)

    def test_hypersynth_objective_limit_is_enforced(self):
        runtime = HypersynthRuntime(limits=RuntimeLimits(max_input_chars=4))
        result = runtime.run(TaskSpec("t3", "compute", "too long", "ok"))
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["verification"].reason, "objective_limit_exceeded")

    def test_hypersynth_output_limit_is_enforced(self):
        class LargeOutputAgent:
            agent_id = "large"
            def run(self, task): return AgentResult(self.agent_id, task.task_id, "completed", "x" * 20, VerificationResult(True, "agent_result", "ok"), task.execution_id)
        router = ResourceRouter(); router.register(LargeOutputAgent())
        runtime = HypersynthRuntime(router=router, limits=RuntimeLimits(max_output_chars=5))
        result = runtime.run(TaskSpec("t4", "compute", "short", "ok"))
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["verification"].reason, "output_limit_exceeded")

    def test_hypersynth_structured_output_item_limit_is_enforced(self):
        class StructuredOutputAgent:
            agent_id = "structured"
            def run(self, task): return AgentResult(self.agent_id, task.task_id, "completed", tuple(range(5)), VerificationResult(True, "agent_result", "ok"), task.execution_id)
        router = ResourceRouter(); router.register(StructuredOutputAgent())
        runtime = HypersynthRuntime(router=router, limits=RuntimeLimits(max_output_items=3))
        result = runtime.run(TaskSpec("t5", "compute", "short", "ok"))
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["verification"].reason, "output_item_limit_exceeded")

    def test_hypersynth_execution_deadline_is_propagated_into_kernel(self):
        class FakeClock:
            def __init__(self): self.now = 0.0
            def __call__(self): return self.now
        class AdvancingAgent:
            agent_id = "advancing"
            def __init__(self, clock): self.clock = clock
            def run(self, task):
                self.clock.now += 2.0
                return AgentResult(self.agent_id, task.task_id, "completed", "ok", VerificationResult(True, "agent_result", "ok"), task.execution_id)
        clock = FakeClock(); router = ResourceRouter(); router.register(AdvancingAgent(clock))
        runtime = HypersynthRuntime(router=router, limits=RuntimeLimits(max_task_seconds=1.0), clock=clock)
        result = runtime.run(TaskSpec("t6", "compute", "short", "ok"))
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["verification"].reason, "task_time_limit_exceeded"); self.assertEqual(result["phase"], "execution")

    def test_runtime_limits_reject_non_finite_deadlines(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError): RuntimeLimits(max_task_seconds=value)

    def test_top_level_runtime_exposes_bounded_hypersynth_mode(self):
        result = self.runtime.run_hypersynth(TaskSpec("hs1", "compute", "test objective", "input"))
        self.assertEqual(result["status"], "completed_uncommitted"); self.assertTrue(result["results"]); self.assertTrue(result["results"][-1].verification.valid); self.assertIn("hypersynth_start", [event["event"] for event in result["audit"]])

    def test_top_level_hypersynth_mode_uses_runtime_limits(self):
        runtime = NORYXRuntime(RuntimeLimits(max_input_chars=3))
        result = runtime.run_hypersynth(TaskSpec("hs2", "compute", "objective", "abcd"))
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["verification"].reason, "input_limit_exceeded")


    def test_top_level_runtime_injects_provider_executor_into_canonical_tool_path(self):
        import os
        import tempfile
        from .provider_operation_ledger import ProviderOperationLedger
        from .provider_resilience import ResilientProviderExecutor

        with tempfile.TemporaryDirectory() as directory:
            ledger = ProviderOperationLedger(os.path.join(directory, "provider.sqlite"))
            executor = ResilientProviderExecutor(operation_ledger=ledger)
            runtime = NORYXRuntime(provider_executor=executor)
            try:
                self.assertIs(runtime.hypersynth.tool_executor.provider_executor, executor)
                self.assertIs(runtime.tool_executor, runtime.hypersynth.tool_executor)
                self.assertIs(runtime.hypersynth.kernel.tool_executor, runtime.hypersynth.tool_executor)
            finally:
                runtime.close()
                ledger.close()


    def test_top_level_runtime_injects_independent_verifier_into_uif(self):
        def independent_verifier(task, assessments):
            return VerificationResult(
                True, "independent_semantic_verification", "external_test_verifier",
            )

        runtime = NORYXRuntime(independent_verifier=independent_verifier)
        self.assertIs(
            runtime.hypersynth.kernel.universal_intelligence.independent_verifier,
            independent_verifier,
        )
        self.assertIs(
            runtime.hypersynth.kernel.subtask_uif_router.fabric.independent_verifier,
            independent_verifier,
        )


if __name__ == "__main__":
    unittest.main()
