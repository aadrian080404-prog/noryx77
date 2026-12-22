import unittest

from .actions import ActionGate
from .contracts import ActionSpec
from .limits import RuntimeLimits
from .policy import PolicyEngine
from .security import SecurityBoundary
from .tools import ToolExecutor
from .verification import VerificationEngine


class ToolExecutorGateTests(unittest.TestCase):
    def setUp(self):
        self.verifier = VerificationEngine()
        self.policy = PolicyEngine()
        self.security = SecurityBoundary(self.policy, self.verifier)
        self.gate = ActionGate(self.policy, self.security, RuntimeLimits(max_actions_per_task=1))
        self.executor = ToolExecutor(self.gate, self.verifier)

    def test_constructor_requires_canonical_gate_or_policy(self):
        with self.assertRaises(ValueError):
            ToolExecutor(object(), self.verifier)

    def test_gate_denial_prevents_handler_execution(self):
        calls = []

        def handler(target, params):
            calls.append(target)
            return target

        self.executor.capabilities.register("publish", handler)
        action = ActionSpec("a1", "publish", target="blocked", risk_class="high")
        output, check = self.executor.execute(action)
        self.assertIsNone(output)
        self.assertFalse(check.valid)
        self.assertEqual(calls, [])

    def test_gate_budget_prevents_handler_execution(self):
        calls = []
        self.executor.capabilities.register("search", lambda target, params: calls.append(target) or target)
        action = ActionSpec("a2", "search", target="blocked")
        output, check = self.executor.execute(action, calls_used=1)
        self.assertIsNone(output)
        self.assertFalse(check.valid)
        self.assertEqual(calls, [])

    def test_allowed_execution_is_verified_after_gate(self):
        self.executor.capabilities.register("search", lambda target, params: target)
        output, check = self.executor.execute(ActionSpec("a3", "search", target="ok"))
        self.assertEqual(output, "ok")
        self.assertTrue(check.valid)
        self.assertEqual(check.stage, "tool_result")

    def test_authorized_tool_requires_execution_identity_grant_and_principal(self):
        calls = []
        self.executor.capabilities.register("publish", lambda target, params: calls.append(target) or target)
        action = ActionSpec(
            "a4",
            "publish",
            target="protected",
            execution_id="exec-4",
            requires_authorization=True,
        )
        output, check = self.executor.execute(action, execution_id="exec-4")
        self.assertIsNone(output)
        self.assertFalse(check.valid)
        self.assertEqual(check.reason, "authorization_required")
        self.assertEqual(calls, [])



    def test_action_spec_subclass_cannot_reach_capability_handler(self):
        class ForgedActionSpec(ActionSpec):
            def is_well_formed(self):
                return True

        calls = []
        self.executor.capabilities.register(
            "search", lambda target, params: calls.append(target) or target,
        )
        forged = ForgedActionSpec("forged-tool-action", "search", target="must-not-run")
        output, check = self.executor.execute(forged)
        self.assertIsNone(output)
        self.assertFalse(check.valid)
        self.assertEqual(check.reason, "invalid_action")
        self.assertEqual(calls, [])

if __name__ == "__main__":
    unittest.main()
