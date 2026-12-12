# NORYX7 — PCTF Adoption and Runtime Integration Gates

- Status: source-audit result and implementation gate specification.
- Audit ref: PR #213 branch `integration/postit-inventory-2026-12-02`, observed HEAD `4a2a4df910b898708620653c9f469caf1abf338f`.
- Scope: W01–W12, HYPERSYNTH, gateway/deployment, offline execution, state, memory, providers and federation.
- This document does not claim that PCTF is implemented. The PCTF design remains an additive protocol proposal until the runtime emits, verifies and persists its transition evidence.

## 1. Audit conclusion

The repository has several useful primitives, but the inspected deployment path does not yet compose them into one end-to-end proof-carrying transition. The most important gap is not a missing class: it is the absence of one enforced contract spanning ingress identity, authorization, worker execution, external effect, independent verification, durable state commit and post-commit projections.

The next implementation must therefore avoid a parallel PCTF subsystem that merely duplicates existing journals. It should progressively bind existing authorities and ledgers to a canonical transition identifier and digest, while preserving their current security boundaries.

## 2. Source-grounded findings at the audit ref

| Segment | Observed implementation | Remaining integration gate |
|---|---|---|
| W01 — identity and ingress | `gateway/server.py` has optional `PrincipalProofAuthority` integration; `gateway/principal_proof.py` contains challenge/proof and key lifecycle primitives. | The inspected `web/app.py` constructs `NoryxGateway` without supplying that authority; deployment ingress still needs an explicit protected profile and end-to-end principal binding. |
| W02 — HYPERSYNTH execution | `core/hypersynth.py` runs the canonical orchestration path and reports a blocked commit when its fabric result is not commit-eligible. | Preserve ActionGate, ToolExecutor, Recovery, supervisor admission and result checks. Do not wire a second executor around those controls. |
| W03 — state and memory | `core/runtime.py` commits state before writing the memory projection and exposes reconciliation of committed memory. `core/state_journal.py` supports encryption when configured. | State and memory are separate durable stores; crash gaps require deterministic projection rebuild. The base `NORYXRuntime` default allows plaintext compatibility, so deployment profiles must explicitly require encryption and supply key custody. |
| W04 — worker/agent fabric | `core/operational_runtime.py` configures the operational fabric and optional qualification registry; `core/worker_execution.py` binds worker/task/step/capability/recovery identity in an immutable envelope. | Envelope is data, not authority. Require fresh qualification and authorization at dispatch and result admission; keep the canonical HYPERSYNTH execution path as the only side-effect route. |
| W05 — provider effects | `core/provider_operation_ledger.py` persists operation identity, request digest, attempts and effect status. | Ledger is not universal; provider-specific idempotency, status lookup, signed receipts and independently authorized reconciliation are still needed. |
| W06 — verification | `core/verification.py` rejects null/empty output and validates structural contracts. | Structural presence is not semantic correctness. A separately governed verifier must bind verdicts to exact input/output/evidence digests and policy version. |
| W07 — FINCH | Calibration and holdout gates exist in the broader branch history. | No trusted, independently sourced real-world holdout or drift authority is established by this source audit. Heuristic severity must not be presented as probability. |
| W08 — egress | Application-level egress policy and expiring leases exist in the branch. | They do not prove OS firewall, DNS/IP pinning, redirect validation, socket enforcement or physical radio control. Deployment claims must remain at application layer. |
| W09 — keys and recovery | Authenticated encryption, key IDs, key lifecycle hooks and recovery state persistence primitives exist. | External KMS/HSM, independent revocation, backup/restore drills and key compromise recovery are not established by these primitives alone. |
| W10 — qualification/governance | Skill qualification supports reviewer separation and persistent registry options. | Evidence digests are not reviewer signatures. Need signed reviewer identity, authority scope, version binding, expiry and revocation semantics. |
| W11 — federation | Durable vote evidence and fixed-epoch quorum checks exist. | This is not a complete distributed consensus protocol. Membership reconfiguration, equivocation-safe state machine replication and network-partition recovery remain separate gates. |
| W12 — financial integrity | Stable operation IDs and effect-state ledger primitives exist. | No complete settlement finality, signed provider receipt chain or end-to-end double-entry accounting proof is established. |

## 3. Deployment profile: fail closed before expansion

At the inspected ref, `web/app.py`:
- builds an `OpenRouterAdapter` and `ModelFabric`;
- creates `OperationalNORYXRuntime` with a journal path taken from an environment variable;
- does not pass a qualification registry or set `require_worker_envelope=True`;
- constructs `NoryxGateway` without a `PrincipalProofAuthority`.

This is a wiring gap, not evidence that the underlying modules are absent. Do not silently turn on a protected profile until its required keys, principal enrollment, qualification authority, journal encryption, recovery persistence and verifier dependencies are configured. The correct deployment change is a named profile with startup validation that refuses to start when any required dependency is missing; a permissive fallback must not be selected automatically.

Acceptance tests for that profile:
1. Missing principal proof authority prevents protected startup.
2. Missing qualification authority prevents protected startup.
3. Missing journal cipher/key ID prevents protected startup.
4. Every request binds one authenticated principal to task, child step, worker envelope, ActionGate decision, state commit and audit record.
5. A changed principal, key version, capability version, recovery epoch or request digest rejects the transition.
6. No legacy bootstrap/session path can silently downgrade a protected deployment.

## 4. PCTF adoption: bind existing authorities, do not duplicate them

Adopt the protocol in narrow stages:

### Stage A — canonical intent at the existing action boundary
- Build an immutable intent only after ingress principal resolution and before ActionGate dispatch.
- Bind task/execution/step IDs, canonical action digest, capability/version, principal proof reference, policy revision, recovery epoch and provider operation ID.
- Store only references/digests for sensitive payloads; enforce explicit data classification and retention.
- ActionGate remains the authority. An intent is not a capability and cannot authorize itself.

### Stage B — effect observation and indeterminate outcomes
- The provider ledger remains the effect-state authority for provider calls.
- A dispatch receipt records the attempt and exact request digest.
- Timeout, transport loss or generic exception yields `INDETERMINATE`, never automatic success or blind replay.
- A provider receipt is evidence only after signature/identity validation and independent reconciliation.

### Stage C — independent verification and state commit
- The verifier consumes exact intent digest, observed effect digest, output digest, evidence references and verifier-policy version.
- A verdict is invalid if any bound digest differs or its verifier authority is revoked.
- StateJournal appends a commit receipt only after the required verification and Recovery fence pass.
- A state commit must not imply global finality or provider settlement.

### Stage D — memory and outbox projection
- State commit is authoritative; memory is a rebuildable projection.
- Persist an outbox item in the same local transaction as the state commit where possible.
- A projector consumes outbox items idempotently and records a projection cursor.
- On restart, replay missing projections from committed state/outbox; never reconstruct authority from memory.
- If the state and memory databases cannot share a transaction, retain the explicit repair protocol and test every crash point.

### Stage E — offline/mesh and federation
- Offline capability snapshots are expiring and locally bounded; reconnect does not upgrade an offline result into global finality.
- Transport acknowledgements, including LoRa store-and-forward acknowledgements, are not application receipts.
- Replicas exchange signed transition receipts and causal predecessor digests; conflicting histories remain explicit branches until an authorized reconciliation decision.
- Avoid one global lock or one global sequence. Use per-authority/per-object monotonic revisions plus causal links, with bounded join proofs.

## 5. Non-obvious design improvement: evidence reuse without authority reuse

The same immutable evidence bytes may be independently checked by multiple nodes, reducing repeated transfer and computation. However, each verifier must make a fresh decision using its own current trust roots, policy revision, revocation view and authority scope.

Consequences:
- cache the evidence object by digest, not the authorization decision;
- cache a verdict only with verifier identity, verifier version, policy revision, trust-root revision, expiry and evidence digest;
- never let a cached positive verdict bypass current revocation or policy checks;
- allow offline nodes to retain evidence while marking its authority freshness as stale/unknown;
- reconcile stale verdicts when connectivity returns without rewriting the original evidence.

This separates expensive evidence transport from mutable authority, and avoids treating a replicated signature as a timeless permission.

## 6. Cross-workstream acceptance suite

The first end-to-end conformance test should use a harmless, deterministic, explicitly authorized local action. It must assert the complete causal chain:

`intent_created → principal_verified → action_authorized → worker_dispatched → effect_observed → independently_verified → state_committed → memory_projected`

Inject a crash or exception after every arrow. For each restart, prove:
- no duplicate non-idempotent provider effect;
- no unverified state commit;
- no memory promotion before commit;
- no stale-epoch worker can enter or commit;
- no revoked principal or skill can complete;
- no receipt can be replayed as authority;
- every indeterminate effect remains visible until reconciliation;
- every projection can be rebuilt without changing the authoritative commit.

Required adversarial dimensions:
- duplicate JSON keys, non-finite numbers and canonicalization mismatch;
- same operation ID with a different request digest;
- timeout after provider application;
- provider receipt with wrong provider identity or wrong operation ID;
- recovery transition during worker execution;
- qualification/key/policy revocation between dispatch and result admission;
- clock rollback, expired offline snapshot and reconnect after long partition;
- two valid but conflicting replica histories;
- verifier using stale trust roots or a different evidence digest.

## 7. Rollout order and stop conditions

1. **Protected deployment profile** — ingress identity, worker envelope, qualification, encrypted journal and recovery dependencies all required at startup.
2. **One local vertical transition** — canonical intent and receipt through existing ActionGate/provider/verifier/StateJournal.
3. **Crash-safe outbox projection** — state-to-memory recovery with idempotent replay.
4. **Provider reconciliation** — signed receipts and provider-specific status queries for each effect class.
5. **Offline receipt exchange** — bounded capability snapshots, durable queue and explicit conflict handling.
6. **Federated verification** — independent trust roots, signed reviewer/verifier authority, revocation and membership transitions.
7. **Scale qualification** — load, partition, recovery, key rotation, abuse and adversarial tests on representative hardware.

Stop rollout on any silent downgrade, ambiguous external effect, missing receipt, stale authority, failed independent verification, unbounded queue, unrepairable projection gap or loss of audit continuity. Passing unit tests is necessary but does not establish production readiness.

## 8. Explicit non-claims

This audit does not establish global deployment, billions of users, distributed consensus, OS-level network control, physical radio isolation, invulnerability, zero traces, independent semantic truth, financial settlement finality or production readiness. Each requires its own implementation, threat model, authority model and reproducible evidence.


## 9. Machine-readable protocol artifacts

The PCTF v1 contract now has a machine-readable structural schema and example fixtures:

- `architecture/schemas/pctf-transition-v1.schema.json` — Draft 2020-12 structural schema for Intent and Receipt envelopes. It rejects unknown fields and constrains status-specific receipt fields. Schema acceptance does not verify signatures, authority freshness, canonical digests or causal correctness.
- `architecture/schemas/pctf-transition-v1-vectors.json` — positive structural examples and negative semantic cases for parser, schema and runtime conformance.
- `architecture/PCTF_V1_SEMANTIC_CONFORMANCE.md` — required parsing, canonicalization, cryptographic, authority, causal, effect and commit validation layers, plus legal transitions and cross-language test gates.

These artifacts define a protocol target only. They are not yet imported by the Python runtime, do not produce receipts during execution, and have not yet been validated by a JSON Schema engine or cross-language golden-byte test suite.
