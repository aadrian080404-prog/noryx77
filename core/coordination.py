from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from uuid import uuid4

from .actions import ActionGate
from .contracts import ActionSpec, AgentResult, TaskSpec, VerificationResult
from .planning import Plan
from .identity import AgentIdentity
from .limits import RuntimeLimits
from .policy import PolicyEngine
from .security import SecurityBoundary


@dataclass(frozen=True)
class AgentAssignment:
    agent_id: str
    task_id: str
    step_id: str
    execution_id: str = ""


class AgentCoordinator:
    """Coordinates bounded agent execution and accepts only verified results."""

    def __init__(self, router, verifier, max_agents: int = 2, action_gate=None, *, max_concurrency: int = 2, parallel_step_authorizer=None):
        if isinstance(max_agents, bool) or not isinstance(max_agents, int) or max_agents < 1:
            raise ValueError("max_agents must be a positive integer")
        if isinstance(max_concurrency, bool) or not isinstance(max_concurrency, int) or not 1 <= max_concurrency <= max_agents:
            raise ValueError("max_concurrency must be between one and max_agents")
        self.router = router
        self.verifier = verifier
        if parallel_step_authorizer is not None and not callable(parallel_step_authorizer):
            raise ValueError("invalid_parallel_step_authorizer")
        self.max_agents = max_agents
        self.max_concurrency = max_concurrency
        self.parallel_step_authorizer = parallel_step_authorizer
        if action_gate is None:
            policy = PolicyEngine()
            security = SecurityBoundary(policy, verifier)
            action_gate = ActionGate(policy, security, RuntimeLimits())
        if not isinstance(action_gate, ActionGate):
            raise ValueError("invalid_action_gate")
        self.action_gate = action_gate

    def assign(self, plan: Plan, execution_id: str = "") -> tuple[AgentAssignment, ...]:
        if not isinstance(plan, Plan) or not isinstance(plan.task_id, str) or not plan.task_id.strip():
            raise ValueError("invalid_plan")
        if not isinstance(plan.steps, tuple) or not plan.steps:
            raise ValueError("invalid_plan")
        if not isinstance(execution_id, str) or len(execution_id.encode("utf-8")) > 256:
            raise ValueError("invalid_execution_id")
        agent_ids = self.router.available()
        if not agent_ids:
            raise LookupError("no agents available")

        # max_agents bounds the number of distinct agents selected for this
        # plan; it must not truncate the plan or silently discard later steps.
        agent_pool = tuple(agent_ids[:self.max_agents])
        if not agent_pool:
            raise LookupError("no agents available")

        assignments = []
        for index, step in enumerate(plan.steps):
            agent_id = agent_pool[index % len(agent_pool)]
            if not isinstance(agent_id, str) or not agent_id.strip():
                raise ValueError("invalid_agent_id")
            if not isinstance(getattr(step, "step_id", None), str) or not step.step_id.strip():
                raise ValueError("invalid_step_id")
            assignments.append(AgentAssignment(agent_id, plan.task_id, step.step_id, execution_id))
        return tuple(assignments)

    def _trusted_agent(self, agent_id: str):
        try:
            agent = self.router.route(agent_id)
        except LookupError as exc:
            if "agent_identity_untrusted" in str(exc):
                raise RuntimeError(f"agent_identity_untrusted:{agent_id}") from exc
            raise LookupError(f"agent_unavailable:{agent_id}") from exc
        if agent is None:
            raise LookupError(f"agent_unavailable:{agent_id}")
        if getattr(agent, "agent_id", None) != agent_id:
            raise RuntimeError(f"agent_identity_mismatch:{agent_id}")
        registry = getattr(self.router, "identity_registry", None)
        if registry is not None:
            identity = getattr(agent, "identity", None)
            if not isinstance(identity, AgentIdentity) or identity.agent_id != agent_id or not registry.is_trusted(identity):
                raise RuntimeError(f"agent_identity_untrusted:{agent_id}")
        return agent

    def _execute_one(
        self,
        task: TaskSpec,
        assignment: AgentAssignment,
        step,
        *,
        execution_id: str,
        calls_used: int,
    ) -> AgentResult:
        agent = self._trusted_agent(assignment.agent_id)
        child = TaskSpec(
            step.step_id, task.task_type, step.objective, task.input,
            task.constraints, task.verification_requirements, step.risk_class, execution_id,
        )
        child_check = self.verifier.verify_task(child)
        if not isinstance(child_check, VerificationResult) or not child_check.is_well_formed() or not child_check.valid:
            raise RuntimeError(f"child_task_unverified:{assignment.agent_id}")
        action = ActionSpec(
            "act:" + child.task_id,
            "compute",
            risk_class=child.risk_class,
            execution_id=execution_id,
        )
        decision, result = self.action_gate.authorize_and_execute(
            action,
            lambda: agent.run(child),
            calls_used=calls_used,
            execution_id=execution_id,
        )
        if not decision.allowed:
            raise RuntimeError(f"action_gate_denied:{assignment.agent_id}:{decision.verification.reason}")
        if not isinstance(result, AgentResult):
            raise RuntimeError(f"invalid_agent_result:{assignment.agent_id}")
        self._trusted_agent(assignment.agent_id)
        if result.task_id != child.task_id or result.agent_id != assignment.agent_id:
            raise RuntimeError(f"agent_result_identity_mismatch:{assignment.agent_id}")
        if result.verification is None or not result.verification.is_well_formed() or not result.verification.valid:
            raise RuntimeError(f"agent_result_unverified:{assignment.agent_id}")
        if result.verification.stage != "agent_result":
            raise RuntimeError(f"agent_result_verification_stage_mismatch:{assignment.agent_id}")
        if result.execution_id != execution_id:
            raise RuntimeError(f"agent_result_execution_mismatch:{assignment.agent_id}")
        if result.status != "completed":
            raise RuntimeError(f"agent_result_incomplete:{assignment.agent_id}")
        output_check = self.verifier.verify_output(result.output, stage="agent_result")
        if not isinstance(output_check, VerificationResult) or not output_check.is_well_formed() or not output_check.valid or output_check.stage != "agent_result":
            raise RuntimeError(f"agent_output_invalid:{assignment.agent_id}")
        return result

    def execute(self, task: TaskSpec, plan: Plan) -> tuple[AgentResult, ...]:
        if not isinstance(task, TaskSpec) or not task.is_well_formed():
            raise ValueError("invalid_task")
        if not isinstance(plan, Plan) or plan.task_id != task.task_id or not isinstance(plan.steps, tuple) or not plan.steps:
            raise ValueError("invalid_plan")
        # This coordinator invokes agent.run directly; it is not the canonical
        # ToolExecutor/provider path. Admit compute-only steps and fail closed
        # for externally meaningful action types.
        if any(getattr(step, "action_type", None) != "compute" for step in plan.steps):
            raise ValueError("coordinator_compute_only")
        if any(getattr(step, "risk_class", None) != task.risk_class for step in plan.steps):
            raise ValueError("plan_step_risk_mismatch")
        execution_id = task.execution_id or uuid4().hex
        assignments = self.assign(plan, execution_id)
        assignment_by_step = {item.step_id: item for item in assignments}
        steps = {step.step_id: step for step in plan.steps}
        if len(steps) != len(plan.steps):
            raise ValueError("duplicate_plan_step_id")
        for index, step in enumerate(plan.steps):
            if not isinstance(step.dependencies, tuple) or any(
                dependency not in steps or dependency == step.step_id
                or dependency not in {prior.step_id for prior in plan.steps[:index]}
                for dependency in step.dependencies
            ):
                raise ValueError("invalid_plan_dependency")

        pending = list(plan.steps)
        completed: dict[str, AgentResult] = {}
        # Only steps whose declared dependencies have completed enter the same
        # bounded batch. The worker count cannot exceed the selected agent pool.
        while pending:
            ready = [
                step for step in pending
                if set(step.dependencies).issubset(completed)
            ]
            if not ready:
                raise RuntimeError("plan_dependency_deadlock")
            # Parallelism is opt-in: the caller must explicitly qualify each
            # ready step as safe to overlap. Unknown, rejected or failing
            # classifiers fall back to one-at-a-time execution.
            parallel_ready = []
            if self.parallel_step_authorizer is not None:
                for candidate in ready:
                    try:
                        if self.parallel_step_authorizer(task, candidate) is True:
                            parallel_ready.append(candidate)
                    except Exception:
                        continue
            batch = parallel_ready[:self.max_concurrency] if parallel_ready else ready[:1]
            futures = {}
            with ThreadPoolExecutor(max_workers=min(self.max_concurrency, len(batch))) as pool:
                for step in batch:
                    index = next(i for i, candidate in enumerate(plan.steps) if candidate.step_id == step.step_id)
                    assignment = assignment_by_step[step.step_id]
                    future = pool.submit(
                        self._execute_one, task, assignment, step,
                        execution_id=execution_id, calls_used=index,
                    )
                    futures[future] = step.step_id
                try:
                    for future in as_completed(futures):
                        completed[futures[future]] = future.result()
                except Exception:
                    for future in futures:
                        future.cancel()
                    raise
            batch_ids = {step.step_id for step in batch}
            pending = [step for step in pending if step.step_id not in batch_ids]

        return tuple(completed[step.step_id] for step in plan.steps)

    def verify_consensus(self, results: tuple[AgentResult, ...]) -> VerificationResult:
        if not isinstance(results, tuple) or not results:
            return VerificationResult(False, "consensus", "no_results")
        if any(not isinstance(r, AgentResult) or not r.is_well_formed() for r in results):
            return VerificationResult(False, "consensus", "malformed_result")
        if any(r.status != "completed" for r in results):
            return VerificationResult(False, "consensus", "incomplete_result")
        if any(r.verification is None or not r.verification.is_well_formed() or not r.verification.valid for r in results):
            return VerificationResult(False, "consensus", "unverified_result")
        if any(r.verification.stage != "agent_result" for r in results):
            return VerificationResult(False, "consensus", "verification_stage_mismatch")
        agent_ids = [r.agent_id for r in results]
        if len(set(agent_ids)) != len(agent_ids):
            return VerificationResult(False, "consensus", "duplicate_agent_identity")
        task_ids = [r.task_id for r in results]
        if len(set(task_ids)) != 1:
            return VerificationResult(False, "consensus", "task_identity_mismatch")
        registry = getattr(self.router, "identity_registry", None)
        if registry is not None:
            for result in results:
                try:
                    agent = self.router.get(result.agent_id)
                except Exception:
                    return VerificationResult(False, "consensus", "agent_identity_verification_failure")
                if agent is None:
                    return VerificationResult(False, "consensus", "agent_unavailable")
                if getattr(agent, "agent_id", None) != result.agent_id:
                    return VerificationResult(False, "consensus", "agent_identity_mismatch")
                identity = getattr(agent, "identity", None)
                try:
                    trusted = isinstance(identity, AgentIdentity) and identity.agent_id == result.agent_id and registry.is_trusted(identity)
                except Exception:
                    return VerificationResult(False, "consensus", "agent_identity_verification_failure")
                if not trusted:
                    return VerificationResult(False, "consensus", "agent_identity_untrusted")
        execution_ids = [r.execution_id for r in results]
        non_empty_execution_ids = [value for value in execution_ids if value]
        if non_empty_execution_ids and len(non_empty_execution_ids) != len(execution_ids):
            return VerificationResult(False, "consensus", "execution_identity_missing")
        if non_empty_execution_ids and len(set(non_empty_execution_ids)) != 1:
            return VerificationResult(False, "consensus", "execution_identity_mismatch")
        outputs = [r.output for r in results]
        if any(output != outputs[0] for output in outputs[1:]):
            return VerificationResult(False, "consensus", "agent_disagreement")
        return VerificationResult(True, "consensus", "consensus_ok")
