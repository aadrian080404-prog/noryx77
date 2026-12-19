import unittest

from .agents import Agent, DeterministicAgent
from .contracts import AgentResult, TaskSpec, VerificationResult
from .coordination import AgentCoordinator
from .identity import AgentIdentityAuthority, IdentityRegistry
from .planning import Plan, PlanStep
from .router import ResourceRouter
from .verification import VerificationEngine


class IdentityAgent(Agent):
    def __init__(self, agent_id, identity, verifier):
        self.agent_id = agent_id
        self.identity = identity
        self.verifier = verifier

    def run(self, task):
        check = self.verifier.verify_output("ok", stage="agent_result")
        return AgentResult(self.agent_id, task.task_id, "completed", "ok", check, task.execution_id)


class CoordinationBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.verifier = VerificationEngine()
        self.router = ResourceRouter()
        self.router.register(DeterministicAgent(self.verifier))
        self.coordinator = AgentCoordinator(self.router, self.verifier)
        self.task = TaskSpec("t", "research", "analyze", "data")
        self.plan = Plan("t", (PlanStep("s1", "analyze", "compute", "normal"),))

    def test_execute_accepts_agent_result_with_bound_verification_stage(self):
        results = self.coordinator.execute(self.task, self.plan)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].verification.stage, "agent_result")

    def test_execute_rejects_forged_agent_identity(self):
        class ForgingAgent(Agent):
            agent_id = "real"
            def run(self, task):
                return AgentResult("forged", task.task_id, "completed", "ok", VerificationResult(True, "agent_result"))

        router = ResourceRouter()
        router.register(ForgingAgent())
        coordinator = AgentCoordinator(router, self.verifier)
        with self.assertRaisesRegex(RuntimeError, "agent_result_identity_mismatch:real"):
            coordinator.execute(self.task, self.plan)

    def test_execute_rejects_wrong_verification_stage(self):
        class WrongStageAgent(Agent):
            agent_id = "wrong-stage"
            def run(self, task):
                return AgentResult(self.agent_id, task.task_id, "completed", "ok", VerificationResult(True, "runtime_result"))

        router = ResourceRouter()
        router.register(WrongStageAgent())
        coordinator = AgentCoordinator(router, self.verifier)
        with self.assertRaisesRegex(RuntimeError, "agent_result_verification_stage_mismatch:wrong-stage"):
            coordinator.execute(self.task, self.plan)

    def test_consensus_rejects_wrong_verification_stage(self):
        result = AgentResult("agent", "s1", "completed", "ok", VerificationResult(True, "runtime_result", "forged"))
        check = self.coordinator.verify_consensus((result,))
        self.assertFalse(check.valid)
        self.assertEqual(check.reason, "verification_stage_mismatch")

    def test_consensus_rejects_duplicate_agent_identity(self):
        verified = VerificationResult(True, "agent_result", "verified")
        results = (
            AgentResult("same-agent", "s1", "completed", "ok", verified),
            AgentResult("same-agent", "s2", "completed", "ok", verified),
        )
        check = self.coordinator.verify_consensus(results)
        self.assertFalse(check.valid)
        self.assertEqual(check.reason, "duplicate_agent_identity")

    def test_consensus_rejects_unknown_agent_when_identity_registry_enabled(self):
        registry = IdentityRegistry()
        trusted, _ = AgentIdentityAuthority.generate("trusted")
        registry.register(trusted)
        router = ResourceRouter(registry)
        router.register(IdentityAgent("trusted", trusted, self.verifier))
        coordinator = AgentCoordinator(router, self.verifier)
        verified = VerificationResult(True, "agent_result", "verified")
        result = AgentResult("unknown", "t", "completed", "same", verified)
        check = coordinator.verify_consensus((result,))
        self.assertFalse(check.valid)
        self.assertEqual(check.reason, "agent_unavailable")

    def test_consensus_rejects_revoked_agent(self):
        registry = IdentityRegistry()
        identity, _ = AgentIdentityAuthority.generate("trusted")
        registry.register(identity)
        router = ResourceRouter(registry)
        router.register(IdentityAgent("trusted", identity, self.verifier))
        coordinator = AgentCoordinator(router, self.verifier)
        verified = VerificationResult(True, "agent_result", "verified")
        result = AgentResult("trusted", "t", "completed", "same", verified)
        registry.revoke("trusted")
        check = coordinator.verify_consensus((result,))
        self.assertFalse(check.valid)
        self.assertEqual(check.reason, "agent_identity_untrusted")

    def test_result_issued_before_revocation_is_rejected_after_revocation(self):
        registry = IdentityRegistry()
        identity, _ = AgentIdentityAuthority.generate("trusted")
        registry.register(identity)
        router = ResourceRouter(registry)
        router.register(IdentityAgent("trusted", identity, self.verifier))
        coordinator = AgentCoordinator(router, self.verifier)
        result = IdentityAgent("trusted", identity, self.verifier).run(TaskSpec("t", "research", "analyze", "data", execution_id="exec-1"))
        registry.revoke("trusted")
        check = coordinator.verify_consensus((result,))
        self.assertFalse(check.valid)
        self.assertEqual(check.reason, "agent_identity_untrusted")

    def test_consensus_rejects_same_task_id_from_different_executions(self):
        verified = VerificationResult(True, "agent_result", "verified")
        results = (
            AgentResult("agent-a", "t", "completed", "same", verified, "exec-a"),
            AgentResult("agent-b", "t", "completed", "same", verified, "exec-b"),
        )
        check = self.coordinator.verify_consensus(results)
        self.assertFalse(check.valid)
        self.assertEqual(check.reason, "execution_identity_mismatch")

    def test_execute_rejects_revocation_during_agent_execution(self):
        registry = IdentityRegistry()
        identity, _ = AgentIdentityAuthority.generate("revoked-midflight")
        registry.register(identity)

        class RevokingAgent(IdentityAgent):
            def run(self, task):
                result = super().run(task)
                registry.revoke(self.agent_id)
                return result

        router = ResourceRouter(registry)
        router.register(RevokingAgent("revoked-midflight", identity, self.verifier))
        coordinator = AgentCoordinator(router, self.verifier)
        plan = Plan("t", (PlanStep("s1", "analyze", "compute", "normal"),))
        with self.assertRaisesRegex(RuntimeError, "agent_identity_untrusted:revoked-midflight"):
            coordinator.execute(self.task, plan)

    def test_assign_preserves_all_plan_steps_when_agent_pool_is_bounded(self):
        plan = Plan(
            "t",
            tuple(
                PlanStep(f"s{index}", f"objective-{index}", "compute", "normal")
                for index in range(5)
            ),
        )
        coordinator = AgentCoordinator(self.router, self.verifier, max_agents=2)
        assignments = coordinator.assign(plan, execution_id="exec-all-steps")

        self.assertEqual(len(assignments), 5)
        self.assertEqual(
            [assignment.step_id for assignment in assignments],
            ["s0", "s1", "s2", "s3", "s4"],
        )
        self.assertLessEqual(len({assignment.agent_id for assignment in assignments}), 2)
        self.assertTrue(all(assignment.execution_id == "exec-all-steps" for assignment in assignments))



    def test_independent_plan_steps_execute_concurrently_with_bounded_workers(self):
        import threading

        barrier = threading.Barrier(2, timeout=3)

        class ParallelAgent(Agent):
            def __init__(self, agent_id):
                self.agent_id = agent_id

            def run(self, task):
                barrier.wait()
                check = self_outer.verifier.verify_output(task.task_id, stage="agent_result")
                return AgentResult(self.agent_id, task.task_id, "completed", task.task_id, check, task.execution_id)

        self_outer = self
        router = ResourceRouter()
        router.register(ParallelAgent("agent-a"))
        router.register(ParallelAgent("agent-b"))
        coordinator = AgentCoordinator(
            router, self.verifier, max_agents=2, max_concurrency=2,
            parallel_step_authorizer=lambda task, step: step.action_type == "compute" and step.risk_class == "normal",
        )
        task = TaskSpec("parallel", "research", "analyze", "data", execution_id="parallel-exec")
        plan = Plan(
            "parallel",
            (
                PlanStep("parallel:one", "first independent branch", "compute", "normal"),
                PlanStep("parallel:two", "second independent branch", "compute", "normal"),
            ),
        )

        results = coordinator.execute(task, plan)
        self.assertEqual([result.task_id for result in results], ["parallel:one", "parallel:two"])
        self.assertEqual({result.agent_id for result in results}, {"agent-a", "agent-b"})

    def test_dependency_blocks_later_step_until_prerequisite_finishes(self):
        import threading

        first_finished = threading.Event()

        class DependencyAgent(Agent):
            agent_id = "dependency-agent"

            def run(self, task):
                if task.task_id == "dep:one":
                    result = AgentResult(
                        self.agent_id, task.task_id, "completed", "first",
                        self_outer.verifier.verify_output("first", stage="agent_result"), task.execution_id,
                    )
                    first_finished.set()
                    return result
                if task.task_id == "dep:two":
                    if not first_finished.is_set():
                        raise AssertionError("dependency step ran before prerequisite")
                    output = "second"
                else:
                    output = "independent"
                return AgentResult(
                    self.agent_id, task.task_id, "completed", output,
                    self_outer.verifier.verify_output(output, stage="agent_result"), task.execution_id,
                )

        self_outer = self
        router = ResourceRouter()
        router.register(DependencyAgent())
        coordinator = AgentCoordinator(router, self.verifier, max_agents=1, max_concurrency=1)
        task = TaskSpec("dep", "research", "analyze", "data", execution_id="dep-exec")
        plan = Plan(
            "dep",
            (
                PlanStep("dep:one", "prerequisite", "compute", "normal"),
                PlanStep("dep:two", "dependent", "compute", "normal", ("dep:one",)),
            ),
        )
        results = coordinator.execute(task, plan)
        self.assertEqual([result.task_id for result in results], ["dep:one", "dep:two"])

    def test_coordinator_rejects_non_compute_actions_before_direct_agent_execution(self):
        task = TaskSpec("pay", "payments", "make a payment", "data", risk_class="high")
        plan = Plan("pay", (PlanStep("pay:1", "make a payment", "payments", "high"),))
        with self.assertRaisesRegex(ValueError, "coordinator_compute_only"):
            self.coordinator.execute(task, plan)

    def test_parallel_execution_defaults_to_sequential_when_not_explicitly_qualified(self):
        import threading
        import time

        active = 0
        peak = 0
        lock = threading.Lock()

        class MeasuringAgent(Agent):
            def __init__(self, agent_id):
                self.agent_id = agent_id

            def run(self, task):
                nonlocal active, peak
                with lock:
                    active += 1
                    peak = max(peak, active)
                time.sleep(0.03)
                with lock:
                    active -= 1
                check = self_outer.verifier.verify_output(task.task_id, stage="agent_result")
                return AgentResult(self.agent_id, task.task_id, "completed", task.task_id, check, task.execution_id)

        self_outer = self
        router = ResourceRouter()
        router.register(MeasuringAgent("agent-a"))
        router.register(MeasuringAgent("agent-b"))
        coordinator = AgentCoordinator(router, self.verifier, max_agents=2, max_concurrency=2)
        task = TaskSpec("serial", "research", "analyze", "data", execution_id="serial-exec")
        plan = Plan("serial", (
            PlanStep("serial:one", "first", "compute", "normal"),
            PlanStep("serial:two", "second", "compute", "normal"),
        ))
        coordinator.execute(task, plan)
        self.assertEqual(peak, 1)

    def test_coordinator_rejects_concurrency_larger_than_agent_pool(self):
        with self.assertRaises(ValueError):
            AgentCoordinator(self.router, self.verifier, max_agents=2, max_concurrency=3)


if __name__ == "__main__":
    unittest.main()
