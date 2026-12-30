# NORYX7 — Parallel Closure Wave and Cross-Fabric Acceptance Plan
Date: 2026-12-30
Target: PR #213 integration branch
Status: implementation contract and test plan; not a claim that the gates below are already implemented or passed.

## 1. Purpose and evidence discipline

This plan advances W01–W12 concurrently while preserving one canonical execution and evidence model. It is intentionally additive: it does not change `main`, the frozen architecture baseline, or production configuration.

The current branch contains substantial local primitives and regression coverage. Source-grounded integration contracts still identify missing deployment authorities and cross-process guarantees. A component test, a green workflow, a configuration flag, or a documentation entry must never be promoted into proof of a stronger property.

Use the following status vocabulary in every report:
- IMPLEMENTED: source code exists.
- INTEGRATED: the component is composed into the canonical operational path.
- TESTED: named tests exercise the behavior.
- ADVERSARIALLY VERIFIED: tests exercise relevant races, crashes, replay, revocation, corruption or partition conditions.
- FEDERATED: behavior is verified across independently persisted nodes and an identified trust authority.
- PRODUCTION-READY: real external authorities, platform controls, operational monitoring, recovery and deployment evidence exist.

A segment closes only at the level required by its security claim. Missing dependencies remain explicit blockers; no mock, no-op verifier, ephemeral key, in-memory registry or caller assertion may stand in for a production authority.

## 2. Shared transition contract

All protected state-changing work must be represented by one versioned, canonical transition context. The context binds:
- transition ID and stable operation ID;
- principal identity and proof reference;
- agent identity, skill ID and exact skill version, when applicable;
- capability and policy revision;
- runtime and device identity;
- Recovery epoch and state version;
- network evidence and membership epoch when network/federation is involved;
- canonical request, action and evidence digests;
- provider/recipient identity and fencing token for external effects;
- independent verifier identity and verdict;
- durable journal sequence and commit digest.

Required lifecycle:

`PROPOSED -> AUTHORIZED -> DISPATCHED -> OBSERVED -> VERIFIED -> COMMITTED`

Every transition is append-only or otherwise durably recoverable. A timeout or ambiguous external response remains INDETERMINATE. A transport acknowledgement is not an application commit. Receipt replay may recover identical evidence, but must never recreate authority or permission.

The transition context is not itself a distributed transaction. StateJournal, Recovery, ProviderOperationLedger, memory and remote recipients remain distinct durability domains until a real protocol proves their coordination.

## 3. Parallel workstream A — identity, dispatch, qualification and key authority
Segments: W01, W04, W09, W10; Android and gateway composition.

### A1. Dispatch lease
Specify a bounded, single-use dispatch lease binding principal, agent, skill/version, policy revision, identity epoch, Recovery epoch, execution ID, audience and expiry. The lease must be verified by the canonical worker adapter and result-admission path. No long-lived SQLite transaction may be held across agent execution.

### A2. Revocation and stale dispatch
Add adversarial tests for:
- identity revoked during principal authorization;
- skill suspended/revoked during authorization;
- policy revision changed before dispatch;
- Recovery epoch changed before dispatch and before result admission;
- lease expiry during delayed dispatch;
- duplicate use and cross-execution lease substitution;
- process restart with an outstanding lease;
- two independent registry instances racing lease consumption and revocation.

The required result is denial or an explicitly indeterminate execution with no unauthorized effect. A final local trust read alone does not close the check-to-invocation race; the bounded dispatch lease must be accepted at the protected execution boundary.

### A3. Trust provisioning
Production principal proof requires pinned enrollment authority, durable challenge/replay state, explicit service audience, key lifecycle and revocation distribution. Android proof pairing remains incomplete until a supported hardware-backed signer, enrollment and recovery/revocation lifecycle are composed into the actual application entrypoint and verified on target devices.

### A4. Qualification governance
Qualification evidence must bind reviewer identity, approval authority, skill digest/version, policy revision and expiry. A local callback or digest is not independent reviewer accreditation. Preserve separate qualification and action authorization.

### A5. Key custody
Define external KMS/HSM or platform-backed adapters for provision, use, rotation, revocation, backup and recovery. Startup must fail closed when a required key or trust root is unavailable. Never generate a production trust root silently.

Acceptance: identity, skill, policy, Recovery and key epochs are bound to one dispatch context; stale or revoked authority cannot dispatch or admit results.

## 4. Parallel workstream B — Recovery, provider recipient fencing and financial effects
Segments: W02, W05, W12.

### B1. Recipient-enforced fencing
Define a recipient contract that atomically checks operation ID, resource, digest, fencing token, Recovery epoch and recipient authority at the actual effect boundary. A caller-side lease preflight is insufficient. The recipient must durably reject lower/stale tokens and return an authenticated, replay-verifiable receipt.

### B2. Indeterminate outcome rules
Exercise crashes and timeouts at:
1. before provider dispatch;
2. after dispatch but before provider acknowledgement;
3. after provider effect but before receipt delivery;
4. after receipt delivery but before local ledger persistence;
5. after ledger persistence but before verification;
6. after verification but before journal commit;
7. after journal commit but before memory publication.

Only independently evidenced NOT_APPLIED may permit retry or failover. Unknown outcomes remain fenced and require reconciliation. Identical replay may recover the same receipt; different request, resource, digest, token or epoch must be rejected.

### B3. Universal effect coverage
Inventory every external-effect entrypoint and prove that non-idempotent effects pass through the durable operation ledger and canonical ActionGate. Provider-declared idempotency is not proof that the remote provider durably honors the key.

### B4. Financial close
Keep provider execution, provider receipt, settlement finality and accounting reconciliation distinct. W12 closes only with independently verifiable settlement evidence, double-entry invariants, unique operation identity and a documented reconciliation authority. Local receipt checksums are not signatures or settlement attestations.

Acceptance: no stale worker or ambiguous retry can cause a duplicate or unauthorized effect; every claimed settlement is supported by independently authenticated evidence.

## 5. Parallel workstream C — state, journal, memory and crash recovery
Segments: W03, W09, W12.

### C1. Crash matrix
Add deterministic fault injection at each boundary: journal append, journal fsync/commit, provider ledger update, Recovery transition, memory batch publication, key retrieval and startup reconciliation. Restart must reconstruct only committed state and must not silently overwrite conflicting records.

### C2. Cross-store reconciliation
Specify durable, idempotent reconciliation records with explicit states (pending, applied, conflict, quarantined). Each projection must bind the authoritative journal sequence and digest. A stale writer must reload or fail with a conflict; no implicit last-write-wins merge for security or finance.

### C3. Memory integrity
Verify atomic batch publication within the memory store, exact replay, conflict detection, record provenance, rollback detection and encrypted persistence. Memory must never become authoritative over StateJournal. Key unavailability or integrity failure must fail closed for protected data.

Acceptance: every crash point yields either a recoverable committed state or an explicit conflict/indeterminate state; no uncommitted memory or effect is presented as committed.

## 6. Parallel workstream D — network continuity, device substrate and federation
Segments: W08, W11; device/offline fabric.

### D1. Evidence composition
Compose authenticated network evidence with the same principal, node, runtime, Recovery epoch, state version and membership epoch used by the operational runtime. Recheck expiry, revocation and live policy after authenticator callbacks and immediately before admission.

### D2. Egress enforcement
Keep application policy distinct from OS/socket enforcement. Specify supported platform adapters for DNS/IP binding, redirects, rebinding, connected peer, socket lifetime and radio/transport restrictions. A local allowlist does not prove universal egress control. Unsupported channels must remain explicitly unsupported.

### D3. Offline and reconnect
Test loss of all uplinks, delayed/reordered delivery, replay, restart, divergent state, stale snapshots and reconnect conflicts. Offline nodes may perform only locally authorized work within an authenticated, expiring capability snapshot. Reconnection is reconciliation, never blind merge.

### D4. Federation
Define membership transition, quorum handoff, split-brain prevention, replicated state and authority revocation. Votes must bind one membership digest and epoch. Fixed-epoch local vote journaling is not distributed consensus. Test equivocation, stale membership, concurrent reconfiguration, partition and rejoin across at least two independently persisted nodes.

Acceptance: disconnected nodes retain bounded local autonomy but cannot infer federated or external-effect authority; partition/rejoin cannot silently promote stale state.

## 7. Parallel workstream E — independent verification, FINCH and intelligence governance
Segments: W06, W07; HYPERSYNTH output admission.

### E1. Verification separation
Keep structural, semantic, policy, identity, provenance, effect and commit verification as distinct verdict dimensions. The producer cannot approve its own result. A structural output-present check cannot be upgraded to semantic correctness.

### E2. Attested evidence
Bind verifier identity, verifier version, trust root, task/action/evidence digests, policy revision and Recovery epoch. Missing, stale, malformed, contradictory or wrong-stage evidence blocks commit. Verifier failure must not mutate lease or commit state.

### E3. FINCH governance
Use independently sourced, provenance-tracked and representative datasets. Preserve strict train/validation/holdout separation, temporal split, data-leakage checks, per-domain calibration, drift detection, rollback and independent validation. A calibrated score remains a score with a measured scope, not a universal truth probability.

Acceptance: no protected commit relies solely on producer output or caller-supplied attestation; FINCH claims are bounded by independently validated dataset and domain evidence.

## 8. Parallel workstream F — DefenseGate, ARTeX and isolation architecture
Cross-segment: W01–W12.

### F1. DefenseGate composition
Compose DefenseGate into the canonical protected runtime, not only as a standalone policy helper. It must bind identity, policy, Recovery epoch, component/zone authorization, network posture and action context. A component-zone recheck failure after policy authorization must deny.

### F2. Mirror and deception environments
Treat mirror worlds and decoys as isolated verification/observation environments with separate identities, state, resource quotas and policies. No mirror or decoy may hold authority to mutate production state. Test cross-boundary reference leakage, data contamination, privilege escalation and promotion of decoy observations into unverified facts.

### F3. ARTeX and fractal properties
For each proposed geometric/fractal representation, define measurable invariants, canonicalization, collision/tamper assumptions, versioning and independent verification. Geometry may provide structural diversity or anomaly signals; it does not replace cryptographic authentication, authorization or OS isolation.

### F4. Adaptive defense
Agents may propose, test and recommend defense changes, but may not grant themselves privileges or silently alter trust roots. Policy changes require independent approval, versioned rollout, rollback and audit evidence.

Acceptance: defense controls are integrated into real execution paths; isolated environments cannot cross-write; adaptation cannot expand authority.

## 9. Cross-segment adversarial acceptance matrix

| Test family | Segments | Required outcome |
|---|---|---|
| Identity/skill revocation during dispatch | W01/W04/W10 | No stale dispatch or result admission |
| Lease expiry/restart/duplicate consumption | W01/W02/W04 | One valid bounded authority; stale use denied |
| Recipient fencing and replay | W02/W05/W12 | Stale token and changed payload rejected |
| Provider timeout/crash windows | W03/W05/W12 | Indeterminate retained; no blind retry |
| Journal/memory crash and conflict | W03/W09 | Journal authoritative; projection recoverable |
| Verifier callback failure/stale evidence | W06/W07 | No commit or lease mutation |
| Dataset leakage/drift | W07 | Invalid evaluation rejected; calibrated scope disclosed |
| Resolver expiry/revocation/rebind | W08 | Peer authorization denied |
| Offline partition/reconnect conflict | W08/W11 | Local bounded work; explicit reconciliation |
| Membership equivocation/reconfiguration | W11 | Conflicting authority rejected |
| DefenseGate zone revocation | W01/W08 + Defense | Deny before protected effect |
| Mirror/decoy boundary escape | Defense/W03/W08 | No production authority or state mutation |
| Key loss/revocation/rotation | W09/W01 | Protected operation fails closed |
| Financial receipt/settlement mismatch | W05/W12 | No settlement claim or duplicate posting |

Every test must name the trust authority, durable store, exact transition context, expected state after restart and evidence artifact. For federated claims, run against at least two independently persisted node instances; mocks may test protocol logic but do not establish deployment federation.

## 10. Exact-head and change-control requirements

1. Preserve `main` and `architecture-freeze-2026-09-06` as read-only.
2. Keep changes on the integration branch and retain draft PR status until the gates are evidenced.
3. For each implementation slice, record exact commit SHA, changed paths, test names, workflow run IDs and limitations.
4. Run all six workflows on the exact resulting HEAD; never transfer a pass from an earlier SHA.
5. Keep Foundation/Android verification explicit. A cancelled, pending or jobless run is not a pass.
6. Re-run targeted adversarial tests and the full suite after cross-fabric changes.
7. Do not mark any W01–W12 segment production-closed without its external trust, platform and operational dependencies.
8. Do not enable distributed concurrent effects until recipient fencing and durable lease admission are proven.
9. Do not claim production protected readiness until real authority provisioning and deployment self-tests succeed.

## 11. Parallel execution order and dependency resolution

Execute the six workstreams concurrently behind shared contracts:
- A establishes the authority and dispatch context.
- B consumes that context at the actual effect recipient.
- C commits and reconciles the resulting durable state.
- D binds network and federation evidence to the same context.
- E independently verifies evidence before commit.
- F protects the whole path and isolates its test/deception environments.

The critical end-to-end acceptance path is:

`Principal Proof -> Qualified Agent -> Dispatch Lease -> ActionGate -> Recipient Fence -> Provider Evidence -> Independent Verification -> StateJournal Commit -> Memory Reconciliation`

Network continuity and membership evidence must be bound where applicable. Every boundary needs revocation, expiry, replay, crash/restart and conflict tests. A path is not closed because its individual components pass in isolation.

## 12. Current disposition

This plan is an additive engineering artifact. It does not claim that the listed implementation work has been performed, that tests have passed, that external authorities are provisioned, or that NORYX7 is production-ready. It establishes a common, testable closure contract for concurrent work across all twelve segments while preserving fail-closed behavior and repository integrity.
