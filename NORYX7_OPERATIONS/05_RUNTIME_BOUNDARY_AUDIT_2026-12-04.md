# NORYX7 Runtime Boundary Audit — 2026-12-04

Audit base: PR #213 branch `integration/postit-inventory-2026-12-02`,
parent HEAD `5b1cd100a58ac3c72c705394103c0e74c5dcf9e6`.

This is a source inspection record. It does not claim that a new runtime
integration or test execution has occurred.

## 1. Canonical execution path observed

The current `core/hypersynth.py` path:
1. binds an execution ID and captures the recovery epoch;
2. builds and verifies the plan, hypotheses and simulations;
3. routes each planned subtask through the Universal Intelligence Fabric;
4. selects each agent through AgentSupervisor;
5. builds an ActionSpec for the planned action;
6. resolves a ToolExecutor capability when one exists, otherwise invokes
   `agent.run` behind ActionGate and optional interaction context;
7. wraps each operation in `RecoveryController.run_if_normal` when recovery
   is configured;
8. admits each result through AgentSupervisor;
9. verifies cross-step evidence, subtask aggregation, UIF eligibility,
   final output and metacognitive reflection.

The execution loop is sequential. The same recovery critical-section method
currently wraps each operation. It serializes the operation with recovery
transitions; it is not the concurrent admission API.

## 2. Why the standalone coordinator is not a drop-in replacement

`core/coordination.py` currently:
- bounds a worker pool and validates a dependency-ordered plan;
- uses a caller-supplied parallel authorizer as an opt-in gate;
- verifies child tasks and agent result identity;
- invokes `agent.run(child)` directly inside its own ActionGate;
- does not carry the full HYPERSYNTH interaction-context, ToolExecutor,
  UIF-route, specialist qualification, provider reconciliation and
  commit-projection sequence.

Therefore, wiring it directly into HYPERSYNTH would create a second execution
path with a narrower set of controls. It must not be used as the canonical
worker until it delegates to a shared kernel-owned adapter.

## 3. Recovery concurrency boundary

`RecoveryController.run_concurrent_if_normal` is bounded in-process admission:
it closes admission during transitions, waits for admitted work to drain, and
rejects stale epochs. It cannot undo external side effects. It is not a
distributed lease.

Do not wrap non-idempotent provider operations in concurrent admission and
assume that cancellation or exceptions roll them back. External operations
must retain their durable operation ID and enter reconciliation on uncertain
outcomes.

## 4. State commit and memory projection

The runtime orchestration path in `core/runtime.py` commits verified state
through StateStore before attempting memory persistence. The post-commit
memory failure path records `memory_post_commit_persistence_failure` and
returns `memory_persisted = false`; it does not pretend the durable state
commit was rolled back.

This is an important invariant to preserve in any worker adapter:
- state commit is authoritative;
- memory is a post-commit projection;
- a projection failure must be visible and recoverable;
- replay must not duplicate or silently replace the committed state.

## 5. Encryption configuration boundary

The runtime requires an authenticated cipher and non-empty key ID when a
persistent encrypted memory store is configured. The StateJournal path,
however, currently permits a path with no cipher/key ID, preserving a
plaintext-compatible mode. This is a configuration distinction, not proof of
an exploit. A future fail-closed change must inventory all callers and
migration/test compatibility before changing the default.

External KMS/HSM custody, key rotation/revocation/recovery, and independently
anchored security-event delivery remain unproven.

## 6. Cross-workstream consequences

- W01/W10: preserve principal, agent identity, skill/version qualification and
  admission checks both before dispatch and before accepting results.
- W02/W04: one kernel-owned adapter must be used by sequential and parallel
  scheduling. It must not expose a bypass around ToolExecutor or ActionGate.
- W03/W09: state commit precedes memory projection; key lifecycle remains an
  external trust dependency.
- W05/W12: provider timeout after dispatch is indeterminate until provider
  reconciliation; provider completion must remain bound to dispatch identity.
- W06/W07: per-agent structural verification and FINCH estimates are evidence,
  not independent semantic proof or execution authorization.
- W08: application egress leases are not OS/socket/radio enforcement.
- W11: fixed-epoch quorum checks are not a complete distributed-consensus
  protocol under partitions or membership changes.

## 7. Required adapter contract before concurrency

A kernel-owned adapter must accept an immutable execution envelope containing
task/execution identity, recovery epoch, principal, selected agent identity,
qualified skill/version, routed subtask, interaction context, ActionSpec,
resolved capability, and stable provider operation identity when applicable.

Its output must contain:
- the original execution and subtask identities;
- the admitted agent identity;
- the ActionGate decision and capability evidence;
- the provider operation state when an external effect was requested;
- the independently checked result;
- an explicit terminal/indeterminate status.

The scheduler may parallelize only operations whose concurrency contract is
derived from trusted capability metadata, not from a planner-provided label.
Unknown operations remain sequential. Side-effecting operations require their
own idempotency/reconciliation contract. The adapter must not update memory.

## 8. Required tests before enabling the adapter

1. Sequential and parallel paths produce identical authorization and admission
   evidence for the same pure task.
2. Missing/forged principal, agent, skill version or execution ID is rejected.
3. ActionGate denial prevents worker invocation.
4. Missing capability metadata defaults to sequential execution.
5. A planner label alone cannot authorize parallel execution.
6. Dependency DAG scheduling never starts a dependent step early.
7. Worker count never exceeds the configured bound.
8. Recovery transition closes admission and stale epochs cannot enter.
9. Worker exceptions release admission without converting external effects to
   rollback claims.
10. Provider timeout remains indeterminate and is reconciled before retry.
11. State commit succeeds independently of a later memory projection failure.
12. Result admission and memory projection cannot occur before the required
    verification and commit boundaries.

## Status at this audit

- Source-level boundary review: completed for the paths described above.
- Runtime adapter implementation: not performed in this audit.
- New test execution: not performed in this audit.
- CI on this audit commit: pending observation.
- No production-readiness or distributed-scale claim is made.
- `main` and the frozen architecture baseline are not targets.
