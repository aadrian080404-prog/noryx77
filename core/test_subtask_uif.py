import unittest

from .contracts import TaskSpec
from .decomposition import Subtask
from .subtask_uif import SubtaskUIFRouter


class SubtaskUIFRoutingTests(unittest.TestCase):
    def task(self):
        return TaskSpec(
            "compound-uif",
            "research",
            "Execute a compound objective.",
            "Provide the supporting context.",
            constraints={},
            verification_requirements=("agent_result",),
            risk_class="normal",
            execution_id="execution-compound-uif",
        )

    def test_each_subtask_is_routed_from_its_own_objective(self):
        task = self.task()
        subtasks = (
            Subtask("compound-uif:0", "Implement the Python code and tests.", task.task_type),
            Subtask("compound-uif:1", "Analyze the financial market and revenue.", task.task_type),
        )
        result = SubtaskUIFRouter().route(task, subtasks)
        self.assertTrue(result.verification.valid)
        self.assertEqual(result.routes[0].route.domain, "software_engineering")
        self.assertEqual(result.routes[1].route.domain, "finance_economics")
        self.assertNotEqual(result.routes[0].route.domain, result.routes[1].route.domain)

    def test_route_constraints_are_subtask_specific_and_never_authority(self):
        task = self.task()
        subtask = Subtask("compound-uif:0", "Review the financial market revenue.", task.task_type)
        routed = SubtaskUIFRouter().route(task, (subtask,))
        constraints = SubtaskUIFRouter.constraints_for(task, routed.routes[0])
        self.assertEqual(constraints["_noryx7_subtask_id"], "compound-uif:0")
        self.assertEqual(constraints["_noryx7_specialist_domain"], "finance_economics")
        self.assertEqual(constraints["_noryx7_cognitive_budget"], "specialist")
        self.assertFalse(constraints["_noryx7_route_authority"])

    def test_invalid_subtask_identity_fails_closed(self):
        task = self.task()
        subtask = Subtask("foreign:0", "Review the financial market.", task.task_type)
        result = SubtaskUIFRouter().route(task, (subtask,))
        self.assertFalse(result.verification.valid)
        self.assertEqual(result.verification.reason, "subtask_identity_invalid")


    def test_aggregate_gate_delegates_to_canonical_subtask_evidence_validation(self):
        from .contracts import AgentResult, VerificationResult

        task = self.task()
        route_set = SubtaskUIFRouter().route(
            task,
            (Subtask("compound-uif:0", "Review the software engineering plan.", task.task_type),),
        )
        valid = AgentResult(
            "agent-a", "compound-uif:0", "completed", "verified output",
            VerificationResult(True, "agent_result", "ok"), task.execution_id,
        )
        result = SubtaskUIFRouter.aggregate_verification(task, route_set, (valid,))
        self.assertTrue(result.valid)
        self.assertEqual(result.reason, "subtask_aggregate_verified")

        class DerivedAgentResult(AgentResult):
            def is_well_formed(self):
                return True

        derived = DerivedAgentResult(
            valid.agent_id, valid.task_id, valid.status, valid.output,
            valid.verification, valid.execution_id,
        )
        rejected = SubtaskUIFRouter.aggregate_verification(
            task, route_set, (derived,),
        )
        self.assertFalse(rejected.valid)
        self.assertEqual(rejected.reason, "malformed_subtask_result")

    def test_aggregate_gate_rejects_empty_and_mismatched_execution_evidence(self):
        from .contracts import AgentResult, VerificationResult

        task = self.task()
        route_set = SubtaskUIFRouter().route(
            task,
            (Subtask("compound-uif:0", "Review the software engineering plan.", task.task_type),),
        )
        empty = AgentResult(
            "agent-a", "compound-uif:0", "completed", " ",
            VerificationResult(True, "agent_result", "ok"), task.execution_id,
        )
        rejected_empty = SubtaskUIFRouter.aggregate_verification(
            task, route_set, (empty,),
        )
        self.assertFalse(rejected_empty.valid)

        wrong_execution = AgentResult(
            "agent-a", "compound-uif:0", "completed", "verified output",
            VerificationResult(True, "agent_result", "ok"), "other-execution",
        )
        rejected_identity = SubtaskUIFRouter.aggregate_verification(
            task, route_set, (wrong_execution,),
        )
        self.assertFalse(rejected_identity.valid)
        self.assertEqual(
            rejected_identity.reason, "subtask_execution_identity_mismatch",
        )


if __name__ == "__main__":
    unittest.main()
