from dataclasses import dataclass
from typing import Any
from uuid import uuid4
import inspect

from .actions import ActionGate, ActionSpec
from .audit import AuditLog
from .context import ContextManager
from .contracts import AuthenticatedUserPrincipal, AgentResult, TaskSpec, VerificationResult
from .decomposition import Subtask, TaskDecomposer
from .limits import RuntimeLimits
from .planning import Planner
from .policy import PolicyEngine
from .reasoning import CrossChecker, HypothesisEngine, InternalSimulator
from .security import SecurityBoundary
from .supervisor import AgentSupervisor
from .operational_fabric import OperationalAgentFabric
from .metacognition import MetacognitionEngine
from .recovery import RecoveryController
from .subtask_uif import SubtaskUIFRouter
from .subtask_verification import verify_subtasks
from .universal_intelligence import DomainAssessment, Evidence, UniversalIntelligenceFabric
from .worker_execution import CanonicalWorkerAdapter, WorkerExecutionEnvelope
from .tools import provider_operation_id
from .provider_operation_ledger import ProviderOperationLedger


@dataclass(frozen=True)
class CognitiveState:
    phase: str
    task_id: str
    context: Any = None
    confidence: float = 0.0
    execution_id: str = ""


class Hypersynth:
    """Bounded cognitive kernel with one immutable execution identity per run."""
    PHASES = ("perception", "context", "planning", "hypothesis", "simulation", "allocation", "execution", "verification", "metacognition")

    def __init__(self, verifier, router, *, planner=None, decomposer=None, context_manager=None, action_gate=None, supervisor=None, memory=None, audit=None, max_steps=8, max_agents=2, hypothesis_engine=None, simulator=None, cross_checker=None, metacognition=None, recovery=None, tool_executor=None, universal_intelligence=None, subtask_uif_router=None, operational_fabric=None, require_worker_envelope=False, principal_registry=None):
        if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps < 1: raise ValueError("max_steps must be a positive integer")
        if isinstance(max_agents, bool) or not isinstance(max_agents, int) or max_agents < 1: raise ValueError("max_agents must be a positive integer")
        self.verifier, self.router, self.max_steps, self.max_agents = verifier, router, max_steps, max_agents
        bounded_steps = max_steps  # plan-step budget is independent of the participating-agent pool
        self.planner = planner if planner is not None else Planner(max_steps=bounded_steps)
        self.decomposer = decomposer if decomposer is not None else TaskDecomposer()
        self.context_manager = context_manager if context_manager is not None else ContextManager(memory=memory)
        if action_gate is None:
            policy = PolicyEngine()
            security = SecurityBoundary(policy, verifier)
            action_gate = ActionGate(policy, security, RuntimeLimits(max_actions_per_task=bounded_steps))
        if type(action_gate) is not ActionGate or not action_gate.is_canonical_for(verifier, require_builtin_policy=True): raise ValueError("invalid_action_gate")
        self.action_gate = action_gate
        self.audit = audit if audit is not None else AuditLog()
        self.authorization_grant_resolver = None
        self.require_authorization_grant_resolver = False
        self.supervisor = supervisor if supervisor is not None else AgentSupervisor(router, verifier, audit=self.audit)
        if operational_fabric is not None and not isinstance(operational_fabric, OperationalAgentFabric): raise TypeError("invalid_operational_agent_fabric")
        self.operational_fabric = operational_fabric
        if type(require_worker_envelope) is not bool:
            raise TypeError("invalid_worker_envelope_policy")
        from .identity import IdentityRegistry
        if principal_registry is not None and type(principal_registry) is not IdentityRegistry:
            raise TypeError("invalid_worker_principal_registry")
        if require_worker_envelope and principal_registry is None:
            raise ValueError("worker_principal_registry_required")
        self.require_worker_envelope = require_worker_envelope
        self.principal_registry = principal_registry
        self.memory = memory
        self.hypothesis_engine = hypothesis_engine if hypothesis_engine is not None else HypothesisEngine()
        self.simulator = simulator if simulator is not None else InternalSimulator()
        self.cross_checker = cross_checker if cross_checker is not None else CrossChecker()
        self.metacognition = metacognition if metacognition is not None else MetacognitionEngine()
        if recovery is not None and type(recovery) is not RecoveryController:
            raise TypeError("invalid_recovery_controller")
        self.recovery = recovery
        self.tool_executor = tool_executor
        # Direct-agent and capability execution must share one canonical gate.
        # Otherwise a caller could compose a worker with gate A and a ToolExecutor
        # internally bound to gate B, creating two different authorization paths.
        if tool_executor is not None and getattr(tool_executor, "action_gate", None) is not self.action_gate:
            raise ValueError("worker_tool_action_gate_mismatch")
        self.worker_adapter = CanonicalWorkerAdapter(
            self.action_gate, tool_executor=tool_executor, recovery=recovery,
            identity_registry=getattr(router, "identity_registry", None),
        )
        self.universal_intelligence = universal_intelligence if universal_intelligence is not None else UniversalIntelligenceFabric()
        if not isinstance(self.universal_intelligence, UniversalIntelligenceFabric): raise TypeError("invalid_universal_intelligence_fabric")
        self.subtask_uif_router = subtask_uif_router if subtask_uif_router is not None else SubtaskUIFRouter(self.universal_intelligence)
        if not isinstance(self.subtask_uif_router, SubtaskUIFRouter): raise TypeError("invalid_subtask_uif_router")

    @staticmethod
    def _require_strict_worker_provider_evidence(tool_executor, effect_class: str) -> None:
        """Require independently verifiable evidence before protected side effects."""
        if effect_class == "pure":
            return
        provider_executor = getattr(tool_executor, "provider_executor", None)
        ledger = getattr(provider_executor, "operation_ledger", None)
        if type(ledger) is not ProviderOperationLedger:
            raise ValueError("worker_provider_operation_ledger_required")
        if ledger.requires_provider_receipts is not True:
            raise ValueError("worker_provider_receipts_required")
        if ledger.requires_independent_verifier_attestations is not True:
            raise ValueError("worker_independent_verifier_attestations_required")

    def _state(self, phase, task, context, confidence=0.0): return CognitiveState(phase, task.task_id, context=context, confidence=confidence, execution_id=task.execution_id)
    def _reject(self, phase, task, check, **extra):
        self.audit.record("hypersynth_rejected", task_id=getattr(task, "task_id", None), phase=phase, reason=check.reason, execution_id=getattr(task, "execution_id", ""))
        result = {
            "status": "rejected",
            "phase": phase,
            "verification": check,
            "execution_id": getattr(task, "execution_id", ""),
        }; result.update(extra); return result
    @staticmethod
    def _accepts_verification(check, stage: str) -> bool: return isinstance(check, VerificationResult) and check.is_well_formed() and check.valid and check.stage == stage
    def _deadline_rejection(self, task, phase, deadline_check):
        if deadline_check is not None and deadline_check(): return self._reject(phase, task, VerificationResult(False, "limits", "task_time_limit_exceeded"))
        return None
    @staticmethod
    def _bind_execution(task: TaskSpec) -> TaskSpec:
        if not isinstance(task, TaskSpec): return task
        if task.execution_id: return task
        return TaskSpec(task.task_id, task.task_type, task.objective, task.input, task.constraints, task.verification_requirements, task.risk_class, uuid4().hex)

    def run(
        self, task: TaskSpec, *, deadline_check=None, preferred_agent=None,
        interaction_context=None, session_client_id: str | None = None,
        authenticated_principal=None,
        authenticated_user_principal: AuthenticatedUserPrincipal | None = None,
        authorization_grant_resolver=None,
    ):
        if type(self.action_gate) is not ActionGate or not self.action_gate.is_canonical_for(self.verifier, require_builtin_policy=True):
            return self._reject(
                "authorization", task,
                VerificationResult(False, "action_gate", "action_gate_authority_changed"),
            )
        configured_resolver = self.authorization_grant_resolver
        if configured_resolver is not None:
            if authorization_grant_resolver is not None and authorization_grant_resolver is not configured_resolver:
                return self._reject(
                    "authorization", task,
                    VerificationResult(False, "authorization", "external_authorization_resolver_override_denied"),
                )
            authorization_grant_resolver = configured_resolver
        elif self.require_authorization_grant_resolver is True:
            return self._reject(
                "authorization", task,
                VerificationResult(False, "authorization", "user_action_approval_resolver_unavailable"),
            )
        if authorization_grant_resolver is not None and not callable(authorization_grant_resolver):
            return self._reject(
                "authorization", task,
                VerificationResult(False, "authorization", "authorization_grant_resolver_invalid"),
            )
        task = self._bind_execution(task)
        constraints = getattr(task, "constraints", {})
        browser_origin = (
            isinstance(constraints, dict)
            and constraints.get("_noryx7_origin") == "noryx-browser"
        )
        if session_client_id is not None and (
            type(session_client_id) is not str
            or not session_client_id.strip()
        ):
            return self._reject(
                "perception", task,
                VerificationResult(False, "identity", "session_client_id_invalid"),
            )
        if browser_origin and (
            session_client_id is None
            or session_client_id != constraints.get("_noryx7_client_id")
        ):
            return self._reject(
                "perception", task,
                VerificationResult(False, "identity", "session_client_binding_mismatch"),
            )
        if authenticated_user_principal is not None and (
            type(authenticated_user_principal) is not AuthenticatedUserPrincipal
            or not authenticated_user_principal.is_well_formed()
            or authenticated_user_principal.session_client_id != session_client_id
        ):
            return self._reject(
                "perception", task,
                VerificationResult(False, "identity", "authenticated_user_principal_invalid"),
            )
        if authenticated_user_principal is not None and authenticated_user_principal.is_gateway_verified() is not True:
            return self._reject(
                "perception", task,
                VerificationResult(False, "identity", "authenticated_user_principal_unverified"),
            )
        if browser_origin and self.require_worker_envelope and authenticated_user_principal is None:
            return self._reject(
                "perception", task,
                VerificationResult(False, "identity", "authenticated_user_principal_required"),
            )
        if authenticated_user_principal is not None:
            self.audit.record(
                "authenticated_user_principal_bound",
                task_id=task.task_id,
                execution_id=task.execution_id,
                principal_id=authenticated_user_principal.principal_id,
                key_id=authenticated_user_principal.key_id,
                key_version=authenticated_user_principal.key_version,
                challenge_id=authenticated_user_principal.challenge_id,
            )
        recovery_epoch = self.recovery.epoch if self.recovery is not None else None
        self.audit.record("hypersynth_start", task_id=getattr(task, "task_id", None), execution_id=getattr(task, "execution_id", ""))
        try: task_check = self.verifier.verify_task(task)
        except Exception: return self._reject("perception", task, VerificationResult(False, "contract", "task_verification_failure"))
        if not self._accepts_verification(task_check, "contract"):
            check = task_check if isinstance(task_check, VerificationResult) and task_check.is_well_formed() else VerificationResult(False, "contract", "invalid_task_verification")
            return self._reject("perception", task, check)
        timeout = self._deadline_rejection(task, "perception", deadline_check)
        if timeout: return timeout
        if self.recovery is not None:
            try: self.recovery.require_normal(expected_epoch=recovery_epoch)
            except PermissionError as exc: return self._reject("perception", task, VerificationResult(False, "recovery", str(exc)))
        try:
            specialist_route = self.universal_intelligence.route(task)
        except Exception:
            return self._reject("perception", task, VerificationResult(False, "universal_intelligence", "specialist_route_failure"))
        self.audit.record("universal_intelligence_route", task_id=task.task_id, execution_id=task.execution_id, domain=specialist_route.domain, strategy=specialist_route.strategy, budget=specialist_route.budget, rationale=specialist_route.rationale)
        routed_constraints = dict(task.constraints)
        routed_constraints.update({
            "_noryx7_specialist_domain": specialist_route.domain,
            "_noryx7_cognitive_strategy": specialist_route.strategy,
            "_noryx7_cognitive_budget": specialist_route.budget,
        })
        routed_task = TaskSpec(task.task_id, task.task_type, task.objective, task.input, routed_constraints, task.verification_requirements, task.risk_class, task.execution_id)
        subtasks = self._decompose(routed_task)
        if isinstance(subtasks, dict): return subtasks
        try:
            subtask_routes = self.subtask_uif_router.route(routed_task, subtasks)
        except Exception:
            return self._reject("context", routed_task, VerificationResult(False, "subtask_routing", "subtask_route_failure"))
        if not subtask_routes.verification.is_well_formed() or not subtask_routes.verification.valid:
            return self._reject("context", routed_task, subtask_routes.verification, subtask_routes=subtask_routes)
        route_by_id = {item.subtask_id: item for item in subtask_routes.routes}
        if tuple(route_by_id) != tuple(s.subtask_id for s in subtasks):
            return self._reject("context", routed_task, VerificationResult(False, "subtask_routing", "subtask_route_coverage_invalid"), subtask_routes=subtask_routes)
        self.audit.record("subtask_uif_routes", task_id=routed_task.task_id, execution_id=routed_task.execution_id, routes=tuple({"subtask_id": item.subtask_id, "domain": item.route.domain, "strategy": item.route.strategy, "budget": item.route.budget, "route_authority": item.route_authority} for item in subtask_routes.routes))
        timeout = self._deadline_rejection(routed_task, "context", deadline_check)
        if timeout: return timeout
        context = self.context_manager.build(
            routed_task.task_id,
            {"input": routed_task.input, "objective": routed_task.objective, "subtasks": tuple(s.subtask_id for s in subtasks), "specialist_route": specialist_route, "subtask_routes": subtask_routes},
            source_ids=(routed_task.task_id,),
            execution_id=routed_task.execution_id,
        )
        timeout = self._deadline_rejection(routed_task, "planning", deadline_check)
        if timeout: return timeout
        try: plan = self.planner.build(routed_task); plan_check = self.planner.verify(plan, routed_task)
        except Exception: plan_check, plan = VerificationResult(False, "planning", "planner_failure"), None
        if not self._accepts_verification(plan_check, "plan"): return self._reject("planning", routed_task, plan_check if isinstance(plan_check, VerificationResult) and plan_check.is_well_formed() else VerificationResult(False, "plan", "invalid_plan_verification"))
        if not plan.steps or len(plan.steps) > self.max_steps: return self._reject("planning", routed_task, VerificationResult(False, "planning", "plan_exceeds_execution_bound"))

        # Legacy/custom planners may materialize more execution steps than the
        # decomposer emitted when the task has no explicit structured subtasks.
        # Preserve the canonical decomposition contract for explicit subtasks,
        # while deriving bounded subtask identities from the verified plan for
        # legacy planners. Every executable plan step must still receive its own
        # UIF route before allocation.
        planned_subtask_ids = tuple(step.step_id for step in plan.steps)
        decomposed_subtask_ids = tuple(item.subtask_id for item in subtasks)
        if planned_subtask_ids != decomposed_subtask_ids:
            if routed_task.constraints.get("subtasks") is not None:
                return self._reject(
                    "planning",
                    routed_task,
                    VerificationResult(False, "planning", "subtask_plan_coverage_invalid"),
                    subtask_routes=subtask_routes,
                )
            try:
                planned_subtasks = tuple(
                    Subtask(step.step_id, step.objective, routed_task.task_type, step.dependencies)
                    for step in plan.steps
                )
                subtask_routes = self.subtask_uif_router.route(routed_task, planned_subtasks)
            except Exception:
                return self._reject(
                    "planning",
                    routed_task,
                    VerificationResult(False, "subtask_routing", "subtask_plan_route_failure"),
                )
            if not subtask_routes.verification.is_well_formed() or not subtask_routes.verification.valid:
                return self._reject("planning", routed_task, subtask_routes.verification, subtask_routes=subtask_routes)
            subtasks = planned_subtasks
            route_by_id = {item.subtask_id: item for item in subtask_routes.routes}
            self.audit.record(
                "subtask_uif_legacy_planner_reconciled",
                task_id=routed_task.task_id,
                execution_id=routed_task.execution_id,
                planned_subtasks=planned_subtask_ids,
            )
            context = self.context_manager.build(
                routed_task.task_id,
                {
                    "input": routed_task.input,
                    "objective": routed_task.objective,
                    "subtasks": planned_subtask_ids,
                    "specialist_route": specialist_route,
                    "subtask_routes": subtask_routes,
                },
                source_ids=(routed_task.task_id,),
                execution_id=routed_task.execution_id,
            )
        timeout = self._deadline_rejection(routed_task, "hypothesis", deadline_check)
        if timeout: return timeout
        try: hypotheses = self.hypothesis_engine.generate(routed_task, plan); hypothesis_check = self.hypothesis_engine.verify(hypotheses, routed_task)
        except Exception: return self._reject("hypothesis", routed_task, VerificationResult(False, "hypothesis", "hypothesis_failure"))
        if not self._accepts_verification(hypothesis_check, "hypothesis"): return self._reject("hypothesis", routed_task, hypothesis_check if isinstance(hypothesis_check, VerificationResult) and hypothesis_check.is_well_formed() else VerificationResult(False, "hypothesis", "invalid_hypothesis_verification"))
        if len(hypotheses) != len(plan.steps): return self._reject("hypothesis", routed_task, VerificationResult(False, "hypothesis", "hypothesis_plan_mismatch"))
        timeout = self._deadline_rejection(routed_task, "simulation", deadline_check)
        if timeout: return timeout
        try: simulations = self.simulator.simulate(routed_task, hypotheses); simulation_check = self.simulator.verify(simulations)
        except Exception: return self._reject("simulation", routed_task, VerificationResult(False, "simulation", "simulation_failure"))
        if not self._accepts_verification(simulation_check, "simulation"): return self._reject("simulation", routed_task, simulation_check if isinstance(simulation_check, VerificationResult) and simulation_check.is_well_formed() else VerificationResult(False, "simulation", "invalid_simulation_verification"))
        if tuple(s.hypothesis_id for s in simulations) != tuple(h.hypothesis_id for h in hypotheses): return self._reject("simulation", routed_task, VerificationResult(False, "simulation", "simulation_hypothesis_id_mismatch"))
        if len(simulations) != len(hypotheses): return self._reject("simulation", routed_task, VerificationResult(False, "simulation", "simulation_hypothesis_mismatch"))
        timeout = self._deadline_rejection(routed_task, "allocation", deadline_check)
        if timeout: return timeout
        agents = self.router.available()
        if not agents: return self._reject("allocation", routed_task, VerificationResult(False, "allocation", "no_agents_available"))
        assignments = []
        if preferred_agent is not None and preferred_agent not in agents:
            return self._reject("allocation", routed_task, VerificationResult(False, "allocation", "preferred_agent_unavailable"))
        ordered_agents = list(agents)
        if preferred_agent is not None:
            ordered_agents.remove(preferred_agent)
            ordered_agents.insert(0, preferred_agent)
        # Bound the participating pool independently from the plan-step budget.
        ordered_agents = ordered_agents[:self.max_agents]
        for index, step in enumerate(plan.steps):
            agent_id = ordered_agents[index % len(ordered_agents)]
            route = route_by_id.get(step.step_id)
            if route is None:
                return self._reject("allocation", routed_task, VerificationResult(False, "subtask_routing", "subtask_route_missing"), subtask_routes=subtask_routes)
            try:
                child_constraints = self.subtask_uif_router.constraints_for(routed_task, route)
            except Exception:
                return self._reject("allocation", routed_task, VerificationResult(False, "subtask_routing", "subtask_route_constraints_failure"), subtask_routes=subtask_routes)
            child = TaskSpec(step.step_id, routed_task.task_type, step.objective, routed_task.input, child_constraints, routed_task.verification_requirements, step.risk_class, routed_task.execution_id)
            fabric = self.operational_fabric
            if fabric is None and isinstance(self.supervisor, OperationalAgentFabric):
                fabric = self.supervisor
            try:
                selected, decision = (fabric.select(child, preferred=agent_id) if fabric is not None else self.supervisor.select(child, preferred=agent_id))
            except Exception:
                return self._reject("allocation", routed_task, VerificationResult(False, "allocation", "agent_selection_failure"))
            if not decision.accepted or selected is None:
                return self._reject("allocation", routed_task, VerificationResult(False, "allocation", decision.reason))
            try:
                qualification_snapshot = (
                    fabric.qualification_snapshot(child, selected.agent_id)
                    if fabric is not None else None
                )
            except Exception:
                return self._reject("allocation", routed_task, VerificationResult(False, "allocation", "qualification_snapshot_unavailable"))
            assignments.append((selected, child, step, qualification_snapshot, fabric))
        qualification_snapshot_by_key = {}
        for _, _, _, snapshot, _ in assignments:
            if snapshot is not None:
                key = (snapshot.agent_id, snapshot.skill_name, snapshot.version)
                previous_snapshot = qualification_snapshot_by_key.get(key)
                if previous_snapshot is not None and previous_snapshot != snapshot:
                    return self._reject(
                        "allocation", routed_task,
                        VerificationResult(False, "qualification", "qualification_changed_during_plan_admission"),
                    )
                qualification_snapshot_by_key[key] = snapshot
        qualification_snapshots = tuple(qualification_snapshot_by_key.values())
        results = []
        for index, (agent, child, step, qualification_snapshot, fabric) in enumerate(assignments):
            timeout = self._deadline_rejection(routed_task, "execution", deadline_check)
            if timeout: return dict(timeout, results=tuple(results))
            capability_metadata = (
                self.tool_executor.capabilities.metadata(step.action_type)
                if self.tool_executor is not None else None
            )
            requires_authorization = (
                capability_metadata is not None
                and capability_metadata.effect_class in {"idempotent", "non_idempotent"}
            )
            action = ActionSpec(
                "act:" + child.task_id, step.action_type,
                target=step.objective,
                parameters={
                    "input": routed_task.input,
                    "constraints": dict(child.constraints),
                    "task_id": child.task_id,
                    "task_type": child.task_type,
                    "verification_requirements": tuple(child.verification_requirements),
                    "risk_class": child.risk_class,
                    "execution_id": routed_task.execution_id,
                },
                risk_class=step.risk_class,
                execution_id=routed_task.execution_id,
                requires_authorization=requires_authorization,
            )
            authorization_grant = None
            if requires_authorization:
                from .actions import AuthorizationGrant
                from .identity import AgentIdentity
                if (
                    authorization_grant_resolver is None
                    or type(authenticated_principal) is not AgentIdentity
                    or not authenticated_principal.is_well_formed()
                    or authenticated_user_principal is None
                    or session_client_id is None
                ):
                    return self._reject(
                        "authorization", routed_task,
                        VerificationResult(False, "authorization", "explicit_provider_approval_required"),
                        results=tuple(results),
                    )
                # A verified user session is a necessary identity context, not
                # proof of consent for this action. The injected resolver must
                # independently validate approval bound to this exact ActionSpec,
                # execution and runtime principal before issuing the one-shot grant.
                try:
                    authorization_grant = authorization_grant_resolver(
                        action, authenticated_principal,
                        authenticated_user_principal,
                    )
                except Exception:
                    return self._reject(
                        "authorization", routed_task,
                        VerificationResult(False, "authorization", "authorization_approval_failed"),
                        results=tuple(results),
                    )
                if type(authorization_grant) is not AuthorizationGrant:
                    return self._reject(
                        "authorization", routed_task,
                        VerificationResult(False, "authorization", "authorization_grant_missing_or_invalid"),
                        results=tuple(results),
                    )
            envelope = None
            envelope_bindings = None
            if self.require_worker_envelope:
                try:
                    from .context import ContextSnapshot
                    from .evidence_digest import action_spec_digest, context_snapshot_digest
                    from .identity import AgentIdentity
                    from .universal_intelligence import SpecialistRoute
                    if (
                        type(authenticated_principal) is not AgentIdentity
                        or not authenticated_principal.is_well_formed()
                        or self.principal_registry.is_trusted(authenticated_principal) is not True
                    ):
                        raise PermissionError("worker_authenticated_principal_not_trusted")
                    if (
                        fabric is None
                        or fabric.qualification_registry is None
                        or qualification_snapshot is None
                        or self.recovery is None
                        or recovery_epoch is None
                    ):
                        raise ValueError("worker_strict_authorities_incomplete")
                    worker_identity = getattr(agent, "identity", None)
                    identity_registry = getattr(self.router, "identity_registry", None)
                    if (
                        type(worker_identity) is not AgentIdentity
                        or type(identity_registry) is not type(self.principal_registry)
                        or identity_registry.is_trusted(worker_identity) is not True
                    ):
                        raise PermissionError("worker_agent_identity_not_trusted")
                    if capability_metadata is None:
                        raise ValueError("worker_capability_metadata_required")
                    if capability_metadata.effect_class == "unknown":
                        raise ValueError("worker_capability_effect_class_required")
                    self._require_strict_worker_provider_evidence(
                        self.tool_executor, capability_metadata.effect_class,
                    )
                    if type(route.route) is not SpecialistRoute:
                        raise ValueError("worker_uif_route_required")
                    worker_context_snapshot = ContextSnapshot(
                        task_id=context.task_id,
                        values={
                            "execution_id": routed_task.execution_id,
                            "input": routed_task.input,
                            "objective": routed_task.objective,
                            "constraints": dict(child.constraints),
                            "step_id": child.task_id,
                            "uif_route": {
                                "route_id": route.route.route_id,
                                "domain": route.route.domain,
                                "strategy": route.route.strategy,
                                "budget": route.route.budget,
                            },
                        },
                        source_ids=context.source_ids,
                        version=context.version,
                    )
                    envelope = WorkerExecutionEnvelope(
                        task_id=routed_task.task_id,
                        execution_id=routed_task.execution_id,
                        step_id=child.task_id,
                        principal_id=authenticated_principal.agent_id,
                        agent_id=agent.agent_id,
                        required_skill=child.task_type,
                        skill_version=qualification_snapshot.version,
                        qualification_revision=str(qualification_snapshot.revision),
                        qualification_evidence_digest=qualification_snapshot.evidence_digest,
                        recovery_epoch=recovery_epoch,
                        uif_route_id=route.route.route_id,
                        interaction_context_digest=context_snapshot_digest(worker_context_snapshot),
                        action_spec_digest=action_spec_digest(action),
                        capability_id=capability_metadata.name,
                        capability_version=capability_metadata.version,
                        effect_class=capability_metadata.effect_class,
                        provider_operation_id=(
                            provider_operation_id(routed_task.execution_id, action.action_id)
                            if capability_metadata.effect_class != "pure" else None
                        ),
                        user_principal_id=(
                            authenticated_user_principal.principal_id
                            if authenticated_user_principal is not None else None
                        ),
                        user_key_id=(
                            authenticated_user_principal.key_id
                            if authenticated_user_principal is not None else None
                        ),
                        user_key_version=(
                            authenticated_user_principal.key_version
                            if authenticated_user_principal is not None else None
                        ),
                        user_challenge_id=(
                            authenticated_user_principal.challenge_id
                            if authenticated_user_principal is not None else None
                        ),
                        user_session_client_id=(
                            authenticated_user_principal.session_client_id
                            if authenticated_user_principal is not None else None
                        ),
                        user_request_body_sha256=(
                            authenticated_user_principal.body_sha256
                            if authenticated_user_principal is not None else None
                        ),
                        user_audience=(
                            authenticated_user_principal.audience
                            if authenticated_user_principal is not None else None
                        ),
                        user_method=(
                            authenticated_user_principal.method
                            if authenticated_user_principal is not None else None
                        ),
                        user_target=(
                            authenticated_user_principal.target
                            if authenticated_user_principal is not None else None
                        ),
                        user_issued_at=(
                            authenticated_user_principal.issued_at
                            if authenticated_user_principal is not None else None
                        ),
                        user_expires_at=(
                            authenticated_user_principal.expires_at
                            if authenticated_user_principal is not None else None
                        ),
                    )
                    envelope_bindings = {
                        "principal_id": authenticated_principal.agent_id,
                        "principal_registry": self.principal_registry,
                        "parent_task": routed_task,
                        "context_snapshot": worker_context_snapshot,
                        "capability_metadata": capability_metadata,
                        "recovery_epoch": recovery_epoch,
                        "specialist_route": route.route,
                        "qualification_snapshot": qualification_snapshot,
                        "qualification_registry": fabric.qualification_registry,
                        "user_principal_binding": authenticated_user_principal,
                    }
                except Exception as exc:
                    reason = str(exc).strip() or "worker_envelope_construction_failed"
                    return self._reject("execution", routed_task, VerificationResult(False, "execution", reason), results=tuple(results))
            execution = self.worker_adapter.execute(
                agent, child, action,
                calls_used=index,
                execution_id=routed_task.execution_id,
                recovery_epoch=recovery_epoch,
                interaction_context=interaction_context,
                session_client_id=session_client_id,
                authenticated_principal=authenticated_principal,
                authorization_grant=authorization_grant,
                execution_envelope=envelope,
                envelope_bindings=envelope_bindings,
            )
            result = execution.result
            if not execution.verification.valid:
                return self._reject("execution", routed_task, execution.verification, results=tuple(results))
            if result is None:
                return self._reject("execution", routed_task, VerificationResult(False, "execution", "worker_result_missing"), results=tuple(results))
            timeout = self._deadline_rejection(routed_task, "execution", deadline_check)
            if timeout: return dict(timeout, results=tuple(results))
            admission = (
                fabric.admit(
                    child, result, selected_agent_id=agent.agent_id,
                    qualification_snapshot=qualification_snapshot,
                )
                if fabric is not None
                else self.supervisor.admit(child, result, selected_agent_id=agent.agent_id)
            )
            if not admission.valid: return self._reject("verification", routed_task, admission, results=tuple(results))
            if not isinstance(result, AgentResult): return self._reject("verification", routed_task, VerificationResult(False, "agent_result", "malformed_agent_result"), results=tuple(results))
            if result.execution_id != routed_task.execution_id: return self._reject("verification", routed_task, VerificationResult(False, "agent_result", "execution_identity_mismatch"), results=tuple(results))
            results.append(result)
        timeout = self._deadline_rejection(routed_task, "verification", deadline_check)
        if timeout: return dict(timeout, results=tuple(results))
        if self.recovery is not None:
            try: self.recovery.require_normal(expected_epoch=recovery_epoch)
            except PermissionError as exc: return self._reject("verification", routed_task, VerificationResult(False, "recovery", str(exc)), results=tuple(results))
        cross_check = self.cross_checker.verify(routed_task, tuple(results), hypotheses)
        if not cross_check.valid: return self._reject("verification", routed_task, cross_check, results=tuple(results), hypotheses=hypotheses)
        if len({r.task_id for r in results}) == 1:
            consensus = self._verify_consensus(tuple(results))
            if not consensus.valid: return self._reject("verification", routed_task, consensus, results=tuple(results))
        subtask_gate = verify_subtasks(subtask_routes, tuple(results))
        self.audit.record("subtask_uif_aggregate", task_id=routed_task.task_id, execution_id=routed_task.execution_id, evidence=tuple({"subtask_id": item.subtask_id, "agent_id": item.agent_id, "verified": item.verified} for item in subtask_gate.evidence), commit_eligible=subtask_gate.commit_eligible, verification_reason=subtask_gate.verification.reason)
        if not subtask_gate.commit_eligible:
            return self._reject("verification", routed_task, subtask_gate.verification, results=tuple(results), hypotheses=hypotheses, simulations=simulations, subtask_routes=subtask_routes, subtask_verification=subtask_gate)
        # A local structural gate proves result shape and identity, not semantic
        # truth or calibrated probability. Keep this evidence uncalibrated and
        # fail closed until an independent calibrated verifier supplies provenance.
        evidence = tuple(Evidence(f"{item.agent_id}:{item.subtask_id}", item.agent_id, item.output, 0.0) for item in subtask_gate.evidence)
        uif_assessment = DomainAssessment(specialist_route.domain, str(results[-1].output), evidence=evidence, confidence=0.0, uncertainty=1.0, contradictions=(), risk_level=routed_task.risk_class, strategy=specialist_route.strategy)
        fabric_result = self.universal_intelligence.assess(routed_task, (uif_assessment,), budget=specialist_route.budget, recovery_epoch=recovery_epoch)
        self.audit.record("universal_intelligence_assessed", task_id=routed_task.task_id, execution_id=routed_task.execution_id, domain=specialist_route.domain, evidence_coverage=fabric_result.evidence_coverage, evidence_provenance="structural_only_uncalibrated", commit_eligible=fabric_result.commit_eligible, verification_reason=fabric_result.verification.reason)

        timeout = self._deadline_rejection(routed_task, "metacognition", deadline_check)
        if timeout: return dict(timeout, results=tuple(results))
        final_output = results[-1].output
        try: output_check = self.verifier.verify_output(final_output, stage="hypersynth_result")
        except Exception: return self._reject("verification", routed_task, VerificationResult(False, "hypersynth_result", "output_verification_failure"), results=tuple(results))
        if not self._accepts_verification(output_check, "hypersynth_result"): return self._reject("verification", routed_task, output_check if isinstance(output_check, VerificationResult) and output_check.is_well_formed() else VerificationResult(False, "hypersynth_result", "invalid_output_verification"), results=tuple(results))
        metacognitive_check, reflection = self.metacognition.reflect(routed_task, plan, hypotheses, simulations, tuple(results), output_check)
        if not isinstance(metacognitive_check, VerificationResult) or not metacognitive_check.is_well_formed() or not metacognitive_check.valid: return self._reject("metacognition", routed_task, metacognitive_check if isinstance(metacognitive_check, VerificationResult) else VerificationResult(False, "metacognition", "invalid_metacognition_result"), results=tuple(results), hypotheses=hypotheses, simulations=simulations)
        if metacognitive_check.stage != "metacognition": return self._reject("metacognition", routed_task, VerificationResult(False, "metacognition", "metacognition_stage_mismatch"), results=tuple(results), hypotheses=hypotheses, simulations=simulations)
        if self.recovery is not None:
            try: self.recovery.require_normal(expected_epoch=recovery_epoch)
            except PermissionError as exc: return self._reject("metacognition", routed_task, VerificationResult(False, "recovery", str(exc)), results=tuple(results), hypotheses=hypotheses, simulations=simulations)
        if not fabric_result.commit_eligible:
            self.audit.record("hypersynth_execution_completed_uncommitted", task_id=routed_task.task_id, execution_id=routed_task.execution_id, reason="independent_calibrated_verification_required")
            return {"status": "completed_uncommitted", "phase": "verification", "commit_status": "blocked", "commit_eligible": False, "commit_block_reason": "independent_calibrated_verification_required", "context": context, "plan": plan, "hypotheses": hypotheses, "simulations": simulations, "results": tuple(results), "qualification_snapshots": qualification_snapshots, "verification": output_check, "reflection": reflection, "execution_id": routed_task.execution_id, "universal_intelligence": fabric_result, "specialist_route": specialist_route, "subtask_routes": subtask_routes, "subtask_verification": subtask_gate, "audit": self.audit.snapshot()}
        final_state = self._state("metacognition", routed_task, context, confidence=reflection.confidence)
        return {"status": "completed", "phase": final_state.phase, "state": final_state, "context": context, "plan": plan, "hypotheses": hypotheses, "simulations": simulations, "results": tuple(results), "qualification_snapshots": qualification_snapshots, "verification": output_check, "reflection": reflection, "execution_id": routed_task.execution_id, "universal_intelligence": fabric_result, "specialist_route": specialist_route, "subtask_routes": subtask_routes, "subtask_verification": subtask_gate, "audit": self.audit.snapshot()}

    def _decompose(self, task):
        try: subtasks = self.decomposer.decompose(task)
        except Exception: return self._reject("context", task, VerificationResult(False, "decomposition", "decomposition_failure"))
        if not isinstance(subtasks, tuple) or not subtasks: return self._reject("context", task, VerificationResult(False, "decomposition", "invalid_subtask_collection"))
        seen = set()
        for subtask in subtasks:
            if not isinstance(subtask, Subtask): return self._reject("context", task, VerificationResult(False, "decomposition", "invalid_subtask_type"))
            if not isinstance(subtask.subtask_id, str) or not subtask.subtask_id.strip() or subtask.subtask_id in seen: return self._reject("context", task, VerificationResult(False, "decomposition", "invalid_subtask_identity"))
            if not subtask.subtask_id.startswith(task.task_id + ":"): return self._reject("context", task, VerificationResult(False, "decomposition", "subtask_task_identity_mismatch"))
            if not isinstance(subtask.objective, str) or not subtask.objective.strip(): return self._reject("context", task, VerificationResult(False, "decomposition", "invalid_subtask_objective"))
            if not isinstance(subtask.task_type, str) or not subtask.task_type.strip() or subtask.task_type != task.task_type: return self._reject("context", task, VerificationResult(False, "decomposition", "subtask_task_type_mismatch"))
            seen.add(subtask.subtask_id)
        return subtasks

    def _verify_consensus(self, results: tuple[AgentResult, ...]) -> VerificationResult:
        if not isinstance(results, tuple) or not results: return VerificationResult(False, "consensus", "no_results")
        if any(not isinstance(r, AgentResult) or not r.is_well_formed() for r in results): return VerificationResult(False, "consensus", "malformed_result")
        if any(r.status != "completed" for r in results): return VerificationResult(False, "consensus", "incomplete_result")
        if len({r.agent_id for r in results}) != len(results): return VerificationResult(False, "consensus", "duplicate_agent_result")
        if len({r.task_id for r in results}) != 1: return VerificationResult(False, "consensus", "task_identity_mismatch")
        if any(r.execution_id != results[0].execution_id for r in results): return VerificationResult(False, "consensus", "execution_identity_mismatch")
        if not results[0].execution_id: return VerificationResult(False, "consensus", "missing_execution_identity")
        if any(r.verification is None or not r.verification.is_well_formed() or not r.verification.valid for r in results): return VerificationResult(False, "consensus", "unverified_result")
        if any(r.verification.stage != "agent_result" for r in results): return VerificationResult(False, "consensus", "verification_stage_mismatch")
        outputs = [r.output for r in results]
        if any(output != outputs[0] for output in outputs[1:]): return VerificationResult(False, "consensus", "agent_disagreement")
        return VerificationResult(True, "consensus", "consensus_ok")
