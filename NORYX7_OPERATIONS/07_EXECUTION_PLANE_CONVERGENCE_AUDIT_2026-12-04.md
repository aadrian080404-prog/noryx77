# NORYX7 Execution-Plane Convergence Audit — 2026-12-04

Audit base: `09f870afc316f3af8b67fd99c3518af820e2073a` (PR #213).

This audit follows the actual execution entrypoints rather than treating similarly
named fabrics as one already-integrated runtime.

## 1. Distinct execution planes confirmed

### HYPERSYNTH kernel
`core/hypersynth.py` selects through `AgentSupervisor`, constructs an
`ActionSpec`, then uses either `ToolExecutor` or `ActionGate` around
`agent.run`. It admits results through the supervisor and continues through
cross-check, UIF aggregation, output verification and metacognition.

The loop is sequential. It captures one recovery epoch and wraps each action
with `RecoveryController.run_if_normal`. This preserves a simple in-process
recovery fence but does not yet exploit the independent-step concurrency
mechanism.

### Standalone AgentCoordinator
`core/coordination.py` has bounded worker concurrency and optional
parallel-step authorization, but invokes `agent.run` directly behind its own
ActionGate. It does not carry the full HYPERSYNTH route, interaction context,
UIF, qualification, provider reconciliation and commit lifecycle.

It must not be installed as a second executor beside HYPERSYNTH.

### OperationalAgentFabric
`core/operational_fabric.py` checks skill/version eligibility at selection and
again at result admission. It is not constructed by `HypersynthRuntime` in
`core/hypersynth_runtime.py`; HYPERSYNTH currently owns a supervisor directly.
The qualification gate therefore cannot be assumed to cover the default
runtime unless explicitly wired through a tested integration.

### AgentFabric
`core/agent_fabric.py` is a distinct AgentCore-oriented fabric. It binds
identity, skills, principal authorization and bounded registration, then calls
`binding.agent.run` directly. It is not the same execution plane as the
TaskSpec/AgentResult HYPERSYNTH router.

### ExecutionFabric and provider entrypoints
`core/execution_fabric.py` authorizes a ProposedAction before calling a
registered adapter. `core/provider_execution.py` creates a per-call
ExecutionFabric and invokes a ProviderRouter-selected provider.

Separately, `core/provider_resilience.py` implements
`ResilientProviderExecutor` with provider attempt semantics and an optional
`ProviderOperationLedger`. These APIs are not interchangeable. The
ProviderExecutionGateway path does not accept a stable operation ID or ledger,
so it cannot be treated as replay-safe financial/provider execution.

## 2. Required convergence boundary

The canonical worker adapter must be kernel-owned and invoked only after
HYPERSYNTH has produced a fully bound assignment. Its immutable execution
envelope must bind at minimum:

- task ID, execution ID and step ID;
- principal identity and agent identity;
- required skill and exact skill version, plus qualification evidence/version;
- recovery epoch and current policy context;
- UIF route and interaction-context reference/digest;
- immutable ActionSpec and resolved capability identity/version;
- provider operation ID and effect/idempotency classification where relevant.

The adapter must not accept planner-provided strings as proof of trust or
parallel eligibility. Qualification, identity and capability metadata must
come from their registries and be revalidated at admission.

## 3. Safe parallelism conditions

A step may enter a concurrent batch only when all of the following hold:

1. dependency predecessors are completed and admitted;
2. a trusted capability record classifies the operation as pure or otherwise
   explicitly concurrency-safe;
3. no shared mutable interaction context, supervisor cursor, audit sequence,
   memory projection or non-thread-safe provider client is concurrently mutated;
4. recovery admission is bounded and fenced by the captured epoch;
5. action budgets are reserved atomically before dispatch;
6. every result is independently verified and admitted against the same
   execution identity;
7. a failure cancels work that has not started, while already-running work is
   drained and its external effects reconciled rather than assumed rolled back.

Unknown classifications remain sequential. A cancellation request does not
prove that a running thread or external provider stopped.

## 4. Implementation order and release blockers

1. Introduce and test the immutable worker envelope as a data contract.
2. Extract the existing HYPERSYNTH single-step path into one kernel-owned
   adapter without changing its authorization or verification semantics.
3. Add a sequential equivalence test proving identical ActionGate,
   ToolExecutor, UIF, supervisor, recovery and result-admission behavior.
4. Wire qualification checks at dispatch and admission.
5. Add trusted capability metadata and atomic action-budget reservation.
6. Enable concurrency only for verified independent pure steps; keep all other
   work sequential.
7. Route all provider side effects requiring replay safety through the
   ledger-aware executor; deprecate or explicitly constrain the non-ledger
   gateway for such capabilities.
8. Add cross-plane integration tests before exposing the adapter to other
   fabrics.

## 5. Status and non-claims

- Source-boundary inspection: completed for the files named above.
- Canonical worker adapter implementation: not yet performed.
- Runtime wiring of OperationalAgentFabric: not demonstrated.
- Provider gateway replay safety: not demonstrated.
- Parallel HYPERSYNTH execution: not enabled.
- Distributed leases, thread-safety, rollback and external effect cancellation:
  not inferred from in-process primitives.
- No production-readiness or 90–1000-agent throughput claim is made.
- CI on this audit commit must be checked separately.
- `main` and `architecture-freeze-2026-09-06` remain untouched.
