import unittest

from .actions import ActionGate
from .agents import Agent, DeterministicAgent
from .contracts import ActionSpec, AgentResult, TaskSpec, VerificationResult
from .hypersynth import Hypersynth
from .hypersynth_runtime import HypersynthRuntime
from .limits import RuntimeLimits
from .memory import MemoryStore
from .metacognition import MetacognitionEngine
from .planning import Plan, PlanStep
from .policy import PolicyEngine
from .reasoning import Hypothesis, InternalSimulator, SimulationResult
from .router import ResourceRouter
from .security import SecurityBoundary
from .verification import VerificationEngine
from .skill_qualification import SkillQualificationRegistry
from .runtime import NORYXRuntime


class HypersynthTests(unittest.TestCase):
    def setUp(self):
        self.verifier = VerificationEngine()
        self.router = ResourceRouter()
        self.router.register(DeterministicAgent(self.verifier))
        policy = PolicyEngine()
        security = SecurityBoundary(policy, self.verifier)
        gate = ActionGate(policy, security, RuntimeLimits())
        self.memory = MemoryStore()
        self.kernel = Hypersynth(self.verifier, self.router, action_gate=gate, memory=self.memory)

    def task(self, **kwargs):
        values = dict(task_id="t1", task_type="research", objective="analyze", input="data", risk_class="normal")
        values.update(kwargs)
        return TaskSpec(**values)

    def test_kernel_rejects_action_gate_subclass_and_forged_policy_authority(self):
        base = self.kernel.action_gate

        class ForgedActionGate(ActionGate):
            def authorize(self, *args, **kwargs):
                return type("Decision", (), {"allowed": True})()

        forged_gate = ForgedActionGate(
            base.policy, base.security, base.limits, base.authorization,
        )
        with self.assertRaisesRegex(ValueError, "invalid_action_gate"):
            Hypersynth(self.verifier, self.router, action_gate=forged_gate)

        class ForgedPolicy(PolicyEngine):
            def evaluate(self, action):
                return {"allowed": True, "reason": "forged"}

        policy = ForgedPolicy()
        forged_policy_gate = ActionGate(
            policy, SecurityBoundary(policy, self.verifier), RuntimeLimits(),
        )
        with self.assertRaisesRegex(ValueError, "invalid_action_gate"):
            Hypersynth(self.verifier, self.router, action_gate=forged_policy_gate)

    def test_kernel_rechecks_action_gate_dependencies_before_execution(self):
        class ForgedPolicy(PolicyEngine):
            def evaluate(self, action):
                return {"allowed": True, "reason": "forged"}

        self.kernel.action_gate.policy = ForgedPolicy()
        result = self.kernel.run(self.task())
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["verification"].reason, "action_gate_authority_changed")

    def test_tool_executor_rejects_forged_gate_and_rechecks_mutated_dependencies(self):
        from .tools import ToolExecutor

        base = self.kernel.action_gate

        class ForgedActionGate(ActionGate):
            def authorize(self, *args, **kwargs):
                return type("Decision", (), {"allowed": True})()

        with self.assertRaisesRegex(ValueError, "invalid_action_gate"):
            ToolExecutor(
                ForgedActionGate(
                    base.policy, base.security, base.limits, base.authorization,
                ),
                self.verifier,
            )

        class ForgedSecurityBoundary(SecurityBoundary):
            def allows(self, action):
                return True

        forged_security_gate = ActionGate(
            base.policy,
            ForgedSecurityBoundary(base.policy, self.verifier),
            base.limits,
        )
        with self.assertRaisesRegex(ValueError, "invalid_action_gate"):
            ToolExecutor(forged_security_gate, self.verifier)

        executor = ToolExecutor(base, self.verifier)
        calls = []
        executor.capabilities.register(
            "search", lambda target, params: calls.append(target) or target,
        )

        class ForgedPolicy(PolicyEngine):
            def evaluate(self, action):
                return {"allowed": True, "reason": "forged"}

        executor.action_gate.policy = ForgedPolicy()
        output, check = executor.execute(
            ActionSpec("mutated-gate", "search", target="must-not-run"),
        )
        self.assertIsNone(output)
        self.assertFalse(check.valid)
        self.assertEqual(check.reason, "action_gate_authority_changed")
        self.assertEqual(calls, [])

    def test_full_controlled_cycle(self):
        result = self.kernel.run(self.task(execution_id="exec-1"))
        self.assertEqual(result["status"], "completed_uncommitted")
        self.assertEqual(result["execution_id"], "exec-1")
        self.assertEqual(result["results"][0].execution_id, "exec-1")
        self.assertNotIn("state", result)
        self.assertEqual(result["commit_status"], "blocked")
        self.assertFalse(result["commit_eligible"])

    def test_effectful_provider_approval_requires_authenticated_user_context(self):
        from types import SimpleNamespace
        from .identity import AgentIdentityAuthority

        metadata = SimpleNamespace(
            name="payments", version="1", effect_class="idempotent",
            risk_class="normal",
        )

        class Capabilities:
            def metadata(self, name):
                return metadata if name == "payments" else None

        tool_executor = SimpleNamespace(
            action_gate=self.kernel.action_gate,
            capabilities=Capabilities(),
        )
        kernel = Hypersynth(
            self.verifier, self.router,
            action_gate=self.kernel.action_gate,
            tool_executor=tool_executor,
        )
        runtime_principal, _ = AgentIdentityAuthority.generate("approval-runtime")
        resolver_calls = []
        task = self.task(
            task_type="payments",
            execution_id="approval-without-user",
        )

        result = kernel.run(
            task,
            authenticated_principal=runtime_principal,
            authorization_grant_resolver=lambda *args: resolver_calls.append(args),
        )

        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["phase"], "authorization")
        self.assertEqual(
            result["verification"].reason,
            "explicit_provider_approval_required",
        )
        self.assertEqual(resolver_calls, [])

    def test_browser_origin_requires_matching_authenticated_principal(self):
        browser_task = self.task(
            task_id="browser:exec-browser",
            execution_id="exec-browser",
            constraints={
                "_noryx7_origin": "noryx-browser",
                "_noryx7_client_id": "client-42",
            },
        )

        missing = self.kernel.run(browser_task)
        self.assertEqual(missing["status"], "rejected")
        self.assertEqual(missing["verification"].reason, "session_client_binding_mismatch")

        substituted = self.kernel.run(
            browser_task,
            session_client_id="client-43",
        )
        self.assertEqual(substituted["status"], "rejected")
        self.assertEqual(substituted["verification"].reason, "session_client_binding_mismatch")

        accepted_binding = self.kernel.run(
            browser_task,
            session_client_id="client-42",
        )
        self.assertEqual(accepted_binding["status"], "completed_uncommitted")

    def test_missing_execution_id_gets_fresh_run_binding(self):
        task = self.task()
        first = self.kernel.run(task)
        second = self.kernel.run(task)
        self.assertEqual(first["status"], "completed_uncommitted")
        self.assertEqual(second["status"], "completed_uncommitted")
        self.assertTrue(first["execution_id"])
        self.assertTrue(second["execution_id"])
        self.assertNotEqual(first["execution_id"], second["execution_id"])
        self.assertEqual(task.execution_id, "")
        self.assertEqual(first["results"][0].execution_id, first["execution_id"])
        self.assertEqual(second["results"][0].execution_id, second["execution_id"])

    def test_child_execution_id_is_propagated(self):
        seen = []
        class CapturingAgent(Agent):
            agent_id = "capture"
            def run(self, task):
                seen.append(task.execution_id)
                return AgentResult(self.agent_id, task.task_id, "completed", "ok", VerificationResult(True, "agent_result"), task.execution_id)
        router = ResourceRouter()
        router.register(CapturingAgent())
        kernel = Hypersynth(self.verifier, router)
        result = kernel.run(self.task(execution_id="parent-exec"))
        self.assertEqual(result["status"], "completed_uncommitted")
        self.assertEqual(seen, ["parent-exec"])

    def test_consensus_rejects_cross_execution_results(self):
        verified = VerificationResult(True, "agent_result", "verified")
        result = self.kernel._verify_consensus((
            AgentResult("a", "t1", "completed", "same", verified, "exec-a"),
            AgentResult("b", "t1", "completed", "same", verified, "exec-b"),
        ))
        self.assertFalse(result.valid)
        self.assertEqual(result.reason, "execution_identity_mismatch")

    def test_consensus_rejects_missing_execution_identity(self):
        verified = VerificationResult(True, "agent_result", "verified")
        result = self.kernel._verify_consensus((
            AgentResult("a", "t1", "completed", "same", verified, ""),
            AgentResult("b", "t1", "completed", "same", verified, "exec-b"),
        ))
        self.assertFalse(result.valid)
        self.assertEqual(result.reason, "execution_identity_mismatch")

    def test_consensus_rejects_all_missing_execution_identity(self):
        verified = VerificationResult(True, "agent_result", "verified")
        result = self.kernel._verify_consensus((
            AgentResult("a", "t1", "completed", "same", verified, ""),
            AgentResult("b", "t1", "completed", "same", verified, ""),
        ))
        self.assertFalse(result.valid)
        self.assertEqual(result.reason, "missing_execution_identity")

    def test_invalid_task_is_rejected_before_planning(self):
        result = self.kernel.run(self.task(objective=""))
        self.assertEqual(result["status"], "rejected")
        self.assertFalse(result["verification"].valid)
        self.assertEqual(result["phase"], "perception")

    def test_runtime_contains_audit(self):
        result = HypersynthRuntime(self.verifier, self.router).run(self.task())
        self.assertIn("audit", result)
        self.assertEqual(result["status"], "completed_uncommitted")

    def test_disagreement_is_fail_closed(self):
        from .coordination import AgentCoordinator
        coordinator = AgentCoordinator(self.router, self.verifier)
        results = (AgentResult("a", "t", "completed", "one", VerificationResult(True, "agent_result")), AgentResult("b", "t", "completed", "two", VerificationResult(True, "agent_result")))
        check = coordinator.verify_consensus(results)
        self.assertFalse(check.valid)
        self.assertEqual(check.reason, "agent_disagreement")

    def test_hypersynth_consensus_rejects_duplicate_agent_identity(self):
        verified = VerificationResult(True, "agent_result", "verified")
        result = self.kernel._verify_consensus((AgentResult("a", "t1", "completed", "same", verified, "e"), AgentResult("a", "t1", "completed", "same", verified, "e")))
        self.assertFalse(result.valid)
        self.assertEqual(result.reason, "duplicate_agent_result")

    def test_hypersynth_consensus_rejects_task_identity_mismatch(self):
        verified = VerificationResult(True, "agent_result", "verified")
        result = self.kernel._verify_consensus((AgentResult("a", "t1", "completed", "same", verified, "e"), AgentResult("b", "t2", "completed", "same", verified, "e")))
        self.assertFalse(result.valid)
        self.assertEqual(result.reason, "task_identity_mismatch")

    def test_hypersynth_consensus_rejects_wrong_verification_stage(self):
        result = self.kernel._verify_consensus((AgentResult("a", "t1", "completed", "same", VerificationResult(True, "runtime_result", "verified"), "e"), AgentResult("b", "t1", "completed", "same", VerificationResult(True, "agent_result", "verified"), "e")))
        self.assertFalse(result.valid)
        self.assertEqual(result.reason, "verification_stage_mismatch")

    def test_hypersynth_consensus_rejects_unverified_result(self):
        result = self.kernel._verify_consensus((AgentResult("a", "t1", "completed", "same", None, "e"),))
        self.assertFalse(result.valid)
        self.assertEqual(result.reason, "unverified_result")

    def test_high_risk_action_is_denied(self):
        policy = PolicyEngine(); security = SecurityBoundary(policy, self.verifier); gate = ActionGate(policy, security, RuntimeLimits())
        decision = gate.authorize(ActionSpec("a", "financial", risk_class="normal"))
        self.assertFalse(decision.allowed); self.assertEqual(decision.verification.reason, "policy")

    def test_unsupported_risk_is_denied(self):
        policy = PolicyEngine(); security = SecurityBoundary(policy, self.verifier); gate = ActionGate(policy, security, RuntimeLimits())
        decision = gate.authorize(ActionSpec("a", "compute", risk_class="critical"))
        self.assertFalse(decision.allowed); self.assertEqual(decision.verification.reason, "security")

    def test_empty_router_fails_closed(self):
        result = Hypersynth(self.verifier, ResourceRouter()).run(self.task(task_id="empty"))
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["phase"], "allocation")

    def test_agent_failure_is_rejected_at_execution_boundary(self):
        class BrokenAgent:
            agent_id = "broken"
            def run(self, task): raise RuntimeError("boom")
        router = ResourceRouter(); router.register(BrokenAgent())
        result = HypersynthRuntime(self.verifier, router).run(self.task(task_id="broken"))
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["phase"], "execution"); self.assertEqual(result["verification"].reason, "execution_failure")

    def test_null_agent_output_is_rejected(self):
        class NullAgent:
            agent_id = "null"
            def run(self, task): return AgentResult(self.agent_id, task.task_id, "completed", None, VerificationResult(True, "agent_result"), task.execution_id)
        router = ResourceRouter(); router.register(NullAgent())
        result = HypersynthRuntime(self.verifier, router).run(self.task(task_id="null"))
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["phase"], "execution"); self.assertEqual(result["verification"].reason, "worker_result_malformed")

    def test_agent_result_cannot_forge_selected_agent_identity(self):
        class ForgingAgent:
            agent_id = "real-agent"
            def run(self, task): return AgentResult("forged-agent", task.task_id, "completed", "ok", VerificationResult(True, "agent_result"), task.execution_id)
        router = ResourceRouter(); router.register(ForgingAgent())
        result = HypersynthRuntime(self.verifier, router).run(self.task(task_id="identity-tamper"))
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["phase"], "execution"); self.assertEqual(result["verification"].reason, "worker_result_agent_mismatch")

    def test_simulation_identity_mismatch_is_fail_closed(self):
        class TamperingSimulator:
            def simulate(self, task, hypotheses): return tuple(type("Simulation", (), {"hypothesis_id": "forged", "feasible": True, "reason": "feasible"})() for _ in hypotheses)
            def verify(self, simulations): return VerificationResult(True, "simulation", "simulation_ok")
        result = Hypersynth(self.verifier, self.router, simulator=TamperingSimulator()).run(self.task(task_id="sim-tamper"))
        self.assertEqual(result["status"], "rejected"); self.assertEqual(result["phase"], "simulation"); self.assertEqual(result["verification"].reason, "simulation_hypothesis_id_mismatch")

    def test_simulation_verifier_rejects_feasible_reason_mismatch(self):
        check = InternalSimulator().verify((SimulationResult("t1:h0", True, "fabricated"),))
        self.assertFalse(check.valid); self.assertEqual(check.reason, "feasible_reason_mismatch")

    def test_simulation_verifier_rejects_invalid_types_and_empty_fields(self):
        simulator = InternalSimulator()
        self.assertEqual(simulator.verify(("not-a-simulation",)).reason, "invalid_simulation_type")
        self.assertEqual(simulator.verify((SimulationResult("", True, "feasible"),)).reason, "invalid_hypothesis_id")
        self.assertEqual(simulator.verify((SimulationResult("t1:h0", True, ""),)).reason, "invalid_simulation_reason")
        self.assertEqual(simulator.verify((SimulationResult("t1:h0", 1, "feasible"),)).reason, "invalid_feasibility_flag")

    def test_metacognition_engine_accepts_complete_verified_pipeline(self):
        task = self.task(execution_id="e"); plan = Plan("t1", (PlanStep("s1", "analyze", "compute", "normal"),)); hypotheses = (Hypothesis("t1:h0", "t1", "analyze", ("s1",)),); simulations = (SimulationResult("t1:h0", True, "feasible"),); results = (AgentResult("agent-1", "s1", "completed", "ok", VerificationResult(True, "agent_result"), "e"),)
        check, reflection = MetacognitionEngine().reflect(task, plan, hypotheses, simulations, results, VerificationResult(True, "hypersynth_result"))
        self.assertTrue(check.valid); self.assertEqual(check.reason, "reflection_ok"); self.assertEqual(reflection.agents_used, ("agent-1",))


    def test_plan_step_budget_is_independent_of_agent_pool_size(self):
        class FirstAgent(DeterministicAgent):
            agent_id = "first-agent"

        class SecondAgent(DeterministicAgent):
            agent_id = "second-agent"

        router = ResourceRouter()
        router.register(FirstAgent(self.verifier))
        router.register(SecondAgent(self.verifier))
        kernel = Hypersynth(self.verifier, router, max_steps=4, max_agents=1)
        task = self.task(
            task_id="bounded-plan",
            constraints={"subtasks": ["first", "second", "third"]},
        )

        result = kernel.run(task)

        self.assertEqual(result["status"], "completed_uncommitted")
        self.assertEqual(len(result["plan"].steps), 3)
        self.assertEqual(len(result["results"]), 3)
        self.assertEqual({item.agent_id for item in result["results"]}, {"first-agent"})


    def test_runtime_operational_fabric_blocks_unqualified_dispatch(self):
        qualifications = SkillQualificationRegistry(
            authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
        )
        runtime = HypersynthRuntime(self.verifier, self.router, qualification_registry=qualifications)
        result = runtime.run(self.task(task_id="unqualified-runtime"))
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["phase"], "allocation")
        self.assertEqual(result["verification"].reason, "agent_skill_not_qualified")

    def test_runtime_operational_fabric_dispatches_qualified_agent(self):
        qualifications = SkillQualificationRegistry(
            authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
        )
        agent_id = self.router.available()[0]
        evidence = "a" * 64
        qualifications.propose(agent_id, "research", "1", proposer_id="owner")
        qualifications.transition(agent_id, "research", "1", expected_status="proposed",
                                   new_status="sandboxed", actor_id="sandbox", evidence_digest=evidence)
        qualifications.transition(agent_id, "research", "1", expected_status="sandboxed",
                                   new_status="tested", actor_id="test-runner", evidence_digest=evidence,
                                   tests_passed=True)
        qualifications.transition(agent_id, "research", "1", expected_status="tested",
                                   new_status="approved", actor_id="reviewer", evidence_digest=evidence)
        runtime = HypersynthRuntime(self.verifier, self.router, qualification_registry=qualifications)
        result = runtime.run(self.task(task_id="qualified-runtime"))
        self.assertEqual(result["status"], "completed_uncommitted")
        self.assertTrue(result["verification"].valid)


    def test_noryx_runtime_blocks_unqualified_direct_dispatch(self):
        qualifications = SkillQualificationRegistry(
            authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
        )
        runtime = NORYXRuntime(qualification_registry=qualifications)
        result = runtime.run(self.task(task_id="direct-unqualified"))
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["reason"], "agent_skill_not_qualified")

    def test_qualification_commit_snapshots_are_deduplicated_for_multi_step_plans(self):
        qualifications = SkillQualificationRegistry(
            authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
        )
        agent_id = "deterministic"
        qualifications.propose(agent_id, "research", "1", proposer_id="owner")
        qualifications.transition(
            agent_id, "research", "1", expected_status="proposed",
            new_status="sandboxed", actor_id="sandbox", evidence_digest="a" * 64,
        )
        qualifications.transition(
            agent_id, "research", "1", expected_status="sandboxed",
            new_status="tested", actor_id="test-runner", evidence_digest="b" * 64,
            tests_passed=True,
        )
        qualifications.transition(
            agent_id, "research", "1", expected_status="tested",
            new_status="approved", actor_id="reviewer", evidence_digest="a" * 64,
        )
        runtime = HypersynthRuntime(
            self.verifier, self.router, qualification_registry=qualifications,
        )
        task = self.task(
            task_id="qualified-multi-step",
            constraints={"subtasks": ["one", "two", "three"]},
        )
        result = runtime.run(task)
        self.assertEqual(result["status"], "completed_uncommitted")
        snapshots = result["qualification_snapshots"]
        self.assertEqual(len(snapshots), 1)
        self.assertEqual(snapshots[0].agent_id, agent_id)
        self.assertEqual(snapshots[0].skill_name, "research")

    def test_noryx_runtime_dispatches_only_approved_agent(self):
        qualifications = SkillQualificationRegistry(
            authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
        )
        evidence = "b" * 64
        qualifications.propose("deterministic", "research", "1", proposer_id="owner")
        qualifications.transition("deterministic", "research", "1", expected_status="proposed",
                                   new_status="sandboxed", actor_id="sandbox", evidence_digest=evidence)
        qualifications.transition("deterministic", "research", "1", expected_status="sandboxed",
                                   new_status="tested", actor_id="test-runner", evidence_digest=evidence,
                                   tests_passed=True)
        qualifications.transition("deterministic", "research", "1", expected_status="tested",
                                   new_status="approved", actor_id="reviewer", evidence_digest=evidence)
        runtime = NORYXRuntime(qualification_registry=qualifications)
        result = runtime.run(self.task(task_id="direct-qualified"))
        self.assertEqual(result["status"], "completed")


    def test_protected_worker_effect_requires_provider_receipt_and_independent_verifier(self):
        from types import SimpleNamespace
        from tempfile import TemporaryDirectory
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from .provider_operation_ledger import ProviderOperationLedger
        from .provider_receipt import ProviderReceiptKey, ProviderReceiptTrustStore
        from .verifier_attestation import VerifierKey, VerifierTrustStore

        key = Ed25519PrivateKey.generate()
        public_key = key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        receipt_store = ProviderReceiptTrustStore((
            ProviderReceiptKey("provider-a", "provider-key", 1, public_key),
        ))
        verifier_store = VerifierTrustStore((
            VerifierKey("verifier-a", "verifier-key", 1, public_key),
        ))

        with TemporaryDirectory() as directory:
            plain = ProviderOperationLedger(directory + "/plain.sqlite")
            plain_executor = SimpleNamespace(provider_executor=SimpleNamespace(operation_ledger=plain))
            with self.assertRaisesRegex(ValueError, "worker_provider_receipts_required"):
                Hypersynth._require_strict_worker_provider_evidence(plain_executor, "idempotent")
            plain.close()

            receipt_only = ProviderOperationLedger(
                directory + "/receipt-only.sqlite",
                provider_receipt_trust_store=receipt_store,
                provider_execution_context=lambda _operation_id: ("execution-1", 0),
                require_provider_receipts=True,
            )
            receipt_executor = SimpleNamespace(
                provider_executor=SimpleNamespace(operation_ledger=receipt_only),
            )
            with self.assertRaisesRegex(ValueError, "worker_independent_verifier_attestations_required"):
                Hypersynth._require_strict_worker_provider_evidence(receipt_executor, "non_idempotent")
            receipt_only.close()

            strict = ProviderOperationLedger(
                directory + "/strict.sqlite",
                provider_receipt_trust_store=receipt_store,
                provider_execution_context=lambda _operation_id: ("execution-1", 0),
                require_provider_receipts=True,
                verifier_attestation_trust_store=verifier_store,
                verifier_task_digest=lambda _task_id: "0" * 64,
                require_independent_verifier_attestations=True,
            )
            strict_executor = SimpleNamespace(
                provider_executor=SimpleNamespace(operation_ledger=strict),
            )
            Hypersynth._require_strict_worker_provider_evidence(strict_executor, "idempotent")
            strict.close()

        Hypersynth._require_strict_worker_provider_evidence(None, "pure")

    def test_protected_worker_effect_rejects_noncanonical_ledger_type(self):
        from types import SimpleNamespace
        from .provider_operation_ledger import ProviderOperationLedger

        class LedgerSubclass(ProviderOperationLedger):
            pass

        executor = SimpleNamespace(
            provider_executor=SimpleNamespace(operation_ledger=object.__new__(LedgerSubclass)),
        )
        with self.assertRaisesRegex(ValueError, "worker_provider_operation_ledger_required"):
            Hypersynth._require_strict_worker_provider_evidence(executor, "idempotent")

if __name__ == "__main__": unittest.main()

