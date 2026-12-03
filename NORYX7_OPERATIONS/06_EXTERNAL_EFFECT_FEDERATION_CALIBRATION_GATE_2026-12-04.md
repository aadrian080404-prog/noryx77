# NORYX7 External-Effect, Federation and Calibration Gate — 2026-12-04

Audit base: PR #213 parent HEAD
`e5719b0426361435aa08e1197b495d129ef17b18`.

This review records concrete source boundaries across W05/W07/W08/W11/W12 and
their dependencies on W01/W03/W06/W09/W10. It does not claim deployment,
external provider integration, distributed consensus, or real-world
calibration.

## W05 / W12 — provider operation lifecycle

Source inspected: `core/provider_operation_ledger.py` and
`core/provider_resilience.py`.

Confirmed safeguards:
- stable operation IDs are required when a durable ledger is configured;
- request digests prevent reusing an operation ID for a different request;
- dispatch records the provider identity and increments an attempt count;
- completion is accepted only from the provider recorded at dispatch;
- an exception classified as unknown/applied becomes indeterminate rather
  than triggering failover;
- reconciliation accepts only dispatched/indeterminate operations and
  requires a different actor plus an authorization callback and receipt digest;
- provider failover proceeds only after explicit not-applied evidence.

Remaining integration gates:
1. prove every externally effectful HYPERSYNTH path routes through this
   executor/ledger rather than directly through an agent or generic tool;
2. define provider-specific receipt schemas and verify their provenance,
   freshness, operation binding and amount/target binding;
3. represent settlement separately from provider execution success;
4. post balanced double-entry accounting records idempotently and bind them
   to provider receipts and reconciliation decisions;
5. prove restart/replay behavior across every state transition, including
   crash-after-provider-effect and crash-before-ledger-finish;
6. prevent a generic caller-controlled authorization callback from being
   treated as independent authority without an explicit configured trust root.

A provider's `succeeded` state means the provider reported success; it is not
by itself proof of final settlement or accounting completion.

## W08 — egress and connectivity

The current architecture distinguishes persisted application egress leases
from actual network enforcement. The inspected material does not prove:
- OS firewall or packet-filter enforcement;
- DNS resolution pinning and rebinding resistance;
- redirect target revalidation;
- socket-level binding of a lease to the actual connection;
- enforcement across alternate processes or native networking stacks;
- physical Wi-Fi/cellular radio disablement.

Required boundary design:
- lease grants bind principal, process/device identity, destination policy,
  protocol/port, purpose, issue time, expiry and nonce;
- the enforcement point validates the lease at connection establishment,
  not only before an application-level request;
- redirects and DNS answers are revalidated before following/connecting;
- expiry/revocation closes or denies new connections according to explicit
  semantics;
- default-deny is verified from a second process and after restart;
- device radio control is a separate privileged adapter and is never inferred
  from application egress state.

Until an OS/network enforcement adapter exists and is tested, describe this as
application-level egress gating, not system-wide connectivity shutdown.

## W11 — federation

Sources inspected: `core/federation_quorum.py` and
`core/federation_vote_journal.py`.

Confirmed safeguards:
- immutable membership epoch is checked during evaluation;
- votes must bind to the proposal digest and epoch;
- non-members and duplicate voters are rejected;
- signatures are checked through the configured verifier;
- vote journal persists evidence and re-evaluates persisted votes.

Still missing for a distributed safety/liveness claim:
1. authenticated membership epoch creation and transition protocol;
2. quorum intersection proof across old/new membership configurations;
3. partition and delayed-message model;
4. replay protection across proposal lifecycle and epoch transitions;
5. deterministic conflict handling and recovery after partial replication;
6. liveness behavior when a quorum is unavailable;
7. durable proposal/payload replication and availability guarantees;
8. independent key revocation and membership authority.

The local quorum evaluator is a validation primitive, not a consensus transport
or a complete distributed consensus protocol.

## W07 — FINCH empirical validity

Source inspected: `core/finch_calibration.py`.

Confirmed safeguards:
- training and holdout sets require minimum sample counts;
- evidence IDs must be unique within a set;
- train/holdout evidence overlap is rejected;
- the holdout result is compared with a baseline Brier score;
- calibration is labelled validated only when the calibrated score improves
  the baseline.

Remaining gates:
- dataset provenance and outcome-label quality must be independently audited;
- holdout must represent the intended deployment population and time period;
- confidence intervals and subgroup performance must be reported;
- drift monitoring must be continuous and have explicit alert/disable thresholds;
- recalibration must use a new versioned dataset/model record with audit history;
- insufficient or stale evidence must return unvalidated, never silently retain
  a prior validated label;
- FINCH output must remain non-authorizing evidence.

A Brier improvement on one holdout does not prove calibration across future
populations, adversarial inputs or distribution shifts.

## W03 / W09 — durable state and encryption mode

Source inspected: `core/state_journal.py` and `core/runtime.py`.

The journal intentionally preserves plaintext compatibility when no cipher/key
ID is supplied. When encryption is configured, both cipher and non-empty key
ID are required, and encrypted envelopes bind the key ID and associated data.

This is an explicit compatibility mode, not evidence that all deployments
persist encrypted state. Deployment configuration must therefore state
whether plaintext compatibility is permitted. A future secure-profile mode
should reject plaintext journal construction, while preserving an explicit,
versioned migration path for existing journals.

External KMS/HSM custody, rotation, revocation, recovery and independent audit
anchoring remain separate integrations.

## W01 / W10 / W02 — qualification and execution boundary

Source inspected: `core/operational_fabric.py` and
`core/hypersynth.py`.

OperationalAgentFabric checks skill/version eligibility before dispatch and
again at result admission. HYPERSYNTH currently uses its supervisor selection
and admission path; the standalone coordinator is not wired into that
operational-fabric lifecycle.

The next adapter must carry the qualification context and re-check eligibility
at result admission, rather than relying on a dispatch-time check only.

## Cross-workstream release gates

- No side-effecting operation may bypass the provider ledger when a ledger is
  configured as mandatory for that capability.
- Provider success, settlement finality and accounting commit are distinct
  states.
- Application egress policy is not reported as OS-level network isolation.
- Local quorum evaluation is not reported as distributed consensus.
- FINCH calibration is not reported as universally predictive or authoritative.
- Plaintext journal compatibility is an explicit deployment decision.
- Qualification is checked at both dispatch and result admission.
- All release claims must cite the exact commit and completed CI run.

## Status

- Source inspection: completed for the named files.
- New provider, settlement, egress, federation or calibration code: not
  implemented in this audit.
- External integrations and deployment enforcement: not verified.
- CI on any follow-on commit: pending.
- Protected refs `main` and `architecture-freeze-2026-09-06`: untouched.
