# NORYX7 Cross-Workstream Integration Gate — 2026-12-04

## Scope and evidence boundary

This document records a source-level integration gate for PR #213 at HEAD
`a99d6dece2a17f1706fcc491ad5674abf4f7dd87`. It is an engineering plan and
inspection record, not a claim that the integrations below are implemented or
production-ready.

Protected refs: `main` and `architecture-freeze-2026-09-06` are not targets.

## Exact-head CI observation

At inspection, the following pull-request workflows had completed successfully:
- NORYX7 tests
- Core Verification
- JARVIS Polyglot Verification
- Source Secrecy
- Runner Smoke

Foundation Verification was still `in_progress`. No overall Foundation
success is claimed for this observation. CI results are scoped to the exact
HEAD above and must be refreshed after any subsequent commit.

## Cross-workstream source findings

### W02 / W04 — canonical HYPERSYNTH execution

The current HYPERSYNTH run loop still executes its assignment list sequentially.
The standalone AgentCoordinator has bounded concurrency, but its worker path
executes `agent.run(child)` directly. Directly replacing the kernel loop with
that path would not preserve the complete kernel boundary.

Required integration: introduce one canonical worker adapter owned by the
HYPERSYNTH execution path. It must preserve:
- immutable task, principal, session and execution identity;
- supervisor selection and result admission;
- skill/version qualification at dispatch and result admission;
- ActionGate and ToolExecutor capability resolution;
- interaction context;
- RecoveryController epoch and concurrent admission;
- provider operation identity and durable reconciliation for external effects;
- ordered result reconstruction and independent aggregate verification.

No second executor may gain independent authority.

### Parallel eligibility contract

Every plan step must be classified explicitly as one of:
1. pure deterministic computation;
2. read-only external operation;
3. idempotent side effect with a stable operation ID;
4. non-idempotent or unknown side effect.

Unknown classifications remain sequential and cannot be speculatively retried.
Parallel batches require proven DAG independence and an explicit operation
contract authorizing concurrency. A generic action label is not proof of purity.
Worker cancellation is not rollback. A dispatched external operation remains
indeterminate until provider-specific reconciliation establishes its outcome.

### W03 / W09 — memory and key lifecycle

Encrypted memory and encrypted state persistence exist, but key custody remains
caller-managed. External KMS/HSM integration, rotation, revocation, recovery,
and independent security-event delivery remain open. State commit must be
authoritative before memory projection; memory projection failure must be
surfaced without rewriting the committed state as failed.

### W05 / W12 — provider and financial integrity

The provider operation ledger provides durable operation identity and replay
fencing, and completion is bound to the provider recorded at dispatch. This
does not establish provider-specific reconciliation for every integration,
settlement finality, double-entry accounting, or coverage of every execution
entrypoint. Retries must reuse the stable operation ID and require proof of
not-applied before redispatch.

### W06 / W07 — verification and FINCH

Structural result admission is not independent semantic correctness proof.
FINCH calibration has training/holdout separation and evidence identity checks,
but validated real-world holdout coverage, drift monitoring, and independent
recalibration governance remain required. FINCH scores are evidence inputs,
never authorization to execute an effect.

### W01 / W10 — identity and qualification

Qualification and skill-version matching are enforced at dispatch/admission in
the operational fabric. The approval callback remains a configured trust
boundary; signed independent reviewer attestations and externally verifiable
authority/revocation are not established by the current source.

### W08 — connectivity

Persisted application-level egress leases exist and are fail-closed. They do
not establish OS firewall enforcement, DNS/IP pinning, redirect validation,
socket-level enforcement, or physical radio control. On-demand connectivity
must be enforced at the actual network boundary, not inferred from an
application lease alone.

### W11 — federation

Fixed-epoch membership and signed-vote/quorum checks exist. They do not by
themselves establish membership-change safety, partition recovery, distributed
consensus liveness/safety, or replicated payload availability.

## Acceptance gates for the next implementation cycle

1. Canonical adapter tests prove that every kernel worker uses the same
   identity, qualification, ActionGate, ToolExecutor, recovery and result
   admission path as sequential execution.
2. DAG tests prove independent eligible steps overlap within the configured
   worker bound and dependent steps never start early.
3. Unknown, non-idempotent and side-effecting steps are not parallelized absent
   explicit contracts.
4. Recovery transition tests prove new admissions stop, admitted work drains,
   stale epochs are rejected, and exceptions release capacity.
5. Provider tests prove timeout-after-dispatch remains indeterminate, duplicate
   delivery does not redispatch, provider mismatch cannot complete an operation,
   and reconciliation is separately authorized.
6. State/memory tests prove state commit precedes memory projection and a
   projection failure cannot erase or misrepresent the committed state.
7. Identity/qualification tests prove revocation or suspension during execution
   blocks result admission.
8. FINCH tests include disjoint train/holdout evidence, independent real-world
   evaluation datasets, drift alerts and explicit unvalidated status when data
   quality or sample thresholds are insufficient.
9. Egress tests distinguish application policy from OS/socket enforcement and
   prove no alternate execution path bypasses egress controls.
10. Federation tests cover stale epochs, duplicate/non-member votes, membership
    transition and partition recovery before any distributed-safety claim.
11. Financial tests prove provider receipt, reconciliation evidence and
    accounting journal are separately represented and auditable.
12. The complete CI matrix passes on the exact new HEAD; pending workflows are
    never reported as successful.

## Execution order and parallel ownership

Work may proceed concurrently across all twelve workstreams, but integration
dependencies remain explicit:

- W01 + W10: identity and specialist qualification.
- W02 + W04: canonical scheduler/worker adapter.
- W03 + W09: encrypted state, memory projection and key lifecycle.
- W05 + W12: provider journal, reconciliation and accounting.
- W06 + W07: independent verification and empirical calibration.
- W08: enforced egress and on-demand connectivity.
- W11: federation membership, quorum and recovery.

The cross-cutting integration gate is W02/W04 first at the execution boundary;
all other workstreams must bind to that single authority path rather than
creating parallel execution or authorization paths.

## Status

- Source inspection: completed for the current HEAD and the listed core paths.
- Integration architecture and acceptance gates: recorded here.
- Canonical HYPERSYNTH/AgentCoordinator integration: not yet implemented.
- Production readiness, distributed consensus, 90–1000-agent scaling, external
  key custody, OS-level network enforcement and universal financial settlement:
  not claimed.
- Protected refs: untouched by this change.
