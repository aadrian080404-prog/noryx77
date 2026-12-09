                "_noryx7_cognitive_strategy": route.route.strategy,
                "_noryx7_cognitive_budget": route.route.budget,
                "_noryx7_route_authority": False,
            }
        )
        return constraints

    @staticmethod
    def aggregate_verification(
        task: TaskSpec,
        routes: SubtaskRouteSet,
        results: tuple[Any, ...],
    ) -> VerificationResult:
        """Use the canonical subtask evidence gate before binding execution identity."""
        if type(task) is not TaskSpec or not task.is_well_formed():
            return VerificationResult(False, "subtask_aggregate", "invalid_task")
        if type(routes) is not SubtaskRouteSet or routes.task_id != task.task_id:
            return VerificationResult(
                False, "subtask_aggregate", "subtask_routes_not_verified",
            )

        # Keep one structural/evidence gate for both the standalone verifier
        # and the aggregate commit decision; do not maintain a weaker parallel
        # implementation that accepts derived contracts or coerces output.
        from .subtask_verification import verify_subtasks

        gate = verify_subtasks(routes, results)
        if not gate.commit_eligible:
            return VerificationResult(
                False, "subtask_aggregate", gate.verification.reason,
            )

        for result in results:
            if result.execution_id != task.execution_id:
                return VerificationResult(
                    False, "subtask_aggregate",
                    "subtask_execution_identity_mismatch",
                )

        return VerificationResult(
            True, "subtask_aggregate", "subtask_aggregate_verified",
        )
