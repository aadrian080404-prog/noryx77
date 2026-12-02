# NORYX7 — W01–W12 accountability and acceptance-evidence matrix

**Status:** architecture proposal; not an implementation or verification report  
**Scope:** accountable design ownership, cross-stream consumers, evidence producers/verifiers and contract-acceptance gates  
**Source basis:** bounded source reconciliations W01–W05 and W06–W12; canonical component ownership registry; cross-workstream lifecycle reconciliation; ingress/action lifecycle matrix; cross-stream gap/dependency graph.

## 1. Purpose and boundary

This matrix converts the existing owner/dependency model into explicit acceptance obligations. For each stream it names the invariant owner, upstream contracts, minimum evidence, producer, independent verifier and non-success condition. Roles are logical responsibilities: named organizations, deployed services, key custodians and independent evaluators remain unassigned until established.

Ownership assigns responsibility for an invariant; it does not grant authority to issue credentials, approve actions, attest effects or commit another domain's state. No gate below is declared passed.

## 2. W01–W12 accountability matrix

| Stream | Accountable design owner | Upstream contracts | Acceptance evidence before freeze | Producer | Independent verifier | Non-success |
|---|---|---|---|---|---|---|
| W01 Identity, trust, authority | W01 identity/policy authority | W09 trust roots/key custody; W08 device enrollment | Principal, tenant, agent and device binding; issuer scope; attenuated delegation; policy epoch; durable revocation/offline freshness; bootstrap recovery | Identity issuer and enrollment/revocation operator | Separate trust-root and revocation auditor | Unknown, stale, revoked or unbound identity/grant → DENY or INDETERMINATE |
| W02 Runtime, composition, admission | W02 canonical operation coordinator | W01 capability decision; W03 state namespace; W06 result contract; W09 audit | Constructor/call-site inventory for every ingress; operation ID; plan digest; admission receipt; cancellation/deadline; phase transitions; no bypass | Runtime composition and ingress owners | Independent call-site/lifecycle reviewer | Unmapped ingress, changed plan after approval or missing admission → reject dispatch |
| W03 State, memory, effects, recovery | W03 state/journal owners | W01 identity/epoch; W02 lifecycle; W06 evidence; W09 integrity; W11 replication | Durable outbox; execution-scoped memory query; typed EMPTY/UNAVAILABLE/DEGRADED; atomic commit; crash recovery; replica/restore proof; unknown-effect reconciliation | State-store and target-system adapter owners | Independent recovery/effect auditor | Exception after possible dispatch or missing receipt → UNKNOWN_OUTCOME; never infer no effect |
| W04 Agent Fabric | W04 agent admission/scheduling owner | W01 identity/delegation; W02 lifecycle; W03 state; W05 capacity; W06 evaluation; W09 isolation; W11 leases | Full DAG coverage; no silent truncation; bounded concurrency; authenticated worker; lease/fencing; cancellation; result admission; fairness/backpressure | Scheduler and worker operators | Separate scheduler/admission evaluator | Unqualified, stale-lease, over-budget or unadmitted worker/result → reject |
| W05 Providers, routing, resources | W05 routing/resource authority | W01 capability/data policy; W02 dispatch; W04 demand; W09 egress; W11 capacity | Separate provider/agent/scheduler/placement decisions; atomic reservations; residency constraints; composed retry budget; stable idempotency; provider receipt/reconciliation; metering | Provider adapter and resource-pool operator | Independent policy, billing and effect verifier | Generic timeout is not proof of non-dispatch; no failover after indeterminate side effect |
| W06 NEXUS, semantics, evidence | W06 semantic/evidence owner | W01 provenance; W02 task identity; W03 history; W09 integrity | Versioned claim/evidence schema; source spans/version/time; transformation lineage; uncertainty/contradiction; independence; verifier scope; calibrated evaluation with authenticated dataset/evaluator | Acquisition, evidence and evaluation operators | Independent evaluator with separate model/provider/source lineage | Structural validity, agent count, output equality or provider boolean alone is insufficient |
| W07 MIRROR WORLD, simulation, Reality Bridge | W07 world-model/simulation owner | W01 scope; W03 snapshot; W06 evidence; W09 isolation; W10 domain validity | World manifest, units/assumptions, calibration, OOD envelope, scenario provenance, sandbox isolation, holdout separation, uncertainty; separately authorized Reality Bridge | Model team and sandbox operator | Independent domain validator and isolation assessor | Synthetic output never proves real-world state/effect |
| W08 Surfaces, devices, offline, network | W08 surface/device owner | W01 enrolled device; W02 operation envelope; W03 offline state; W05 egress; W09 enforcement; W11 leases | Surface ingress parity; OS/network enforcement inventory; disconnected-by-default lease; background reconnect policy; durable offline queue; signed sync receipts; revocation/rejoin tests | Device/OS and surface owners | Independent mobile/network security tester | UI toggle, app-level deny or allowlist alone cannot prove radio/socket isolation |
| W09 Security, crypto, audit, recovery | W09 assurance owner | W01 identity; W02/W03 enforcement; W06 evidence; W11 operations | Trust-root ceremony; KMS/HSM-equivalent custody; rotation/revocation propagation; durable loss-detectable audit; independent checkpoint custody; authenticated observations; incident succession; release provenance | Security operations, key custodians, release operators | Independent auditor with separate custody/retrieval | In-memory log, local HMAC, unsigned observation or self-approved recovery is not external assurance |
| W10 Specialist/domain qualification | W10 domain-assurance owner | W01 scope; W04 agent identity; W06 evidence; W07 fidelity; W09 assurance; W12 rules | Qualification issuer/expiry; jurisdiction/scope; method/version; calibration/ground truth; escalation; conflict-of-interest controls | Specialist and qualification authority | Independent domain reviewer/accredited body | Skill label, keyword route or reputation is not qualification or action authority |
| W11 Federation, continuity, operations | W11 federation/operations owner | W01 membership; W02 composition; W03 replication; W04 leases; W05 capacity; W08 network; W09 security | Authenticated membership; lease/fencing; partition/rejoin; causal/version authority; failure-domain separation; measured SLO/RTO/RPO; capacity and replica health; recovery exercise | Region/cell operators | Independent cross-region continuity auditor | Heartbeat or replica label alone is not lease, durable replica or failover proof |
| W12 Financial ledger, governance, impact | W12 ledger/governance owner | W01 principals/consent; W03 state; W05 metering; W06 evidence; W09 audit; W10 validity; W11 continuity | Double-entry invariants; segregated custody/settlement; reconciliation; idempotent operation IDs; dispute/refund/reversal; restricted-fund controls; baseline/counterfactual; independent net-impact measurement | Ledger/settlement operator and program owner | Independent financial auditor plus domain/impact evaluator | Activity count, provider assertion or simulation is not settled value or verified impact |

## 3. Shared acceptance gates

| Gate | Versioned contract artifact | Minimum adversarial/failure evidence | Owner |
|---|---|---|---|
| G1 Identity | Principal/issuer/delegation/revocation matrix | Spoofed principal, revoked key, stale epoch, lost trust root, offline expiry | W01 |
| G2 Admission | Ingress-to-operation binding and action-class matrix | Alternate ingress, replay, plan mutation, missing approval, policy denial | W02 |
| G3 Effects/commit | Operation/effect state machine, receipt schema, recovery protocol | Effect succeeds but response is lost; duplicate retry; crash before/after commit; contradictory receipt | W03 |
| G4 Scheduling | Agent DAG, lease, capacity and result-admission contract | Worker partition, stale worker, partial DAG, overload, cancellation race | W04 |
| G5 Routing | Provider/resource/egress/retry composition contract | Provider timeout after effect; residency violation; nested retry; capacity race | W05 |
| G6 Evidence | Claim/evidence/provenance and verifier-independence schema | Correlated sources, stale evidence, forged provenance, contradiction, holdout leakage | W06 |
| G7 Reality | World manifest, calibration dossier, Reality Bridge permit | OOD input, model drift, sandbox escape attempt, synthetic/real confusion | W07 |
| G8 Device/network | Device enrollment and network-presence lease | Background reconnect, direct socket bypass, DNS/IPv6 path, revoked device, offline conflict | W08 |
| G9 Assurance/recovery | Key custody, audit anchor, incident/release bundle | Key compromise, audit truncation, unavailable anchor, recovery self-approval | W09 |
| G10 Domain | Qualification and domain-method manifest | Expired qualification, jurisdiction mismatch, calibration drift, missing human escalation | W10 |
| G11 Federation | Membership, causal state, lease and continuity contract | Split brain, partition, stale leader, replica loss, region isolation, rejoin | W11 |
| G12 Finance/impact | Ledger, settlement and impact-measurement contract | Duplicate payment, replay, reconciliation mismatch, restricted-fund breach, counterfactual failure | W12 |

A gate is accepted only for an explicitly bounded scope and version. Evidence must name producer, verifier, environment, commit/configuration, timestamp/epoch, inputs, outcome and limitations. A green local test cannot satisfy an operational or federated gate by implication.

## 4. Cross-stream blockers (contract acceptance, not work sequencing)

- W01 blocks privileged admission in W02 and identity binding consumed by W04/W08/W11/W12.
- W02 and W03 jointly block trustworthy effect/commit semantics; W03 also blocks authoritative memory promotion and offline reconciliation.
- W04 and W05 jointly block scalable execution: worker admission without capacity is unsafe; capacity without identity/lease is untrusted.
- W06 blocks evidence-backed acceptance in W07/W10/W12; W09 blocks assurance claims across production-facing streams.
- W08 and W11 jointly block device-to-federation continuity; local connectivity policy is not a distributed lease.
- W10 and W06 jointly block domain and impact claims; W12 cannot self-certify financial or impact evidence.
- W11 consumes upstream contracts; availability policy cannot repair identity, state or policy conflicts.

All streams continue discovery, source reconciliation and threat analysis concurrently. Only acceptance/freeze of dependent contracts is gated by upstream decisions.

## 5. Deduplication and traceability disposition

Keep separate: original GAP token and occurrence; proposed canonical issue; primary owner and affected streams; dependency; ADR/decision; acceptance gate and proof bundle.

Use SAME_ISSUE only when invariant, trigger/failure mode, authority/data boundary, observable consequence and closure proof all match. A shared gate, owner or dependency is SHARED_PREREQUISITE, not a duplicate. Preserve original IDs and wording.

## 6. Current status and next actions

- W01–W12 remain **PARTIAL**. This matrix is a proposal, not acceptance.
- W01–W05 and W06–W12 source reconciliations are bounded; complete constructor/call-site coverage and production composition are not established.
- All 93 PR #212 changed filenames are now reconciled: 64 were already mentioned in earlier ledger material and 29 additional filenames were fetched and scanned. This is not a fresh same-commit content scan of all 93 files; earlier blob hashes and wave overlaps remain separately recorded.
- The 234 canonical register identifiers and 143 identifiers in the bounded cross-document extraction are lexical inventories, not counts of unique semantic defects.
- Before freeze: reconcile all changed paths; map every occurrence to source snapshot; assign canonical issue IDs only after semantic comparison; link ADR disposition; define producer/verifier and evidence bundle for each acceptance criterion.
- No runtime, test, workflow, dependency, deployment or frozen-baseline change is included.

## 7. Source anchors

- NORYX7_SOURCE_RECONCILIATION_W01_W05.md
- NORYX7_SOURCE_RECONCILIATION_W06_W12.md
- NORYX7_CANONICAL_COMPONENT_OWNERSHIP_DEPENDENCY_AND_AUTHORITY_REGISTRY.md
- NORYX7_CROSS_WORKSTREAM_DEPENDENCY_AND_CANONICAL_OWNERSHIP_RECONCILIATION.md
- NORYX7_CROSS_STREAM_GAP_DEPENDENCY_DEDUPLICATION_AND_ARCHITECTURE_CLOSURE_GRAPH.md
- NORYX7_INGRESS_ACTION_CLASS_LIFECYCLE_CONFORMANCE_MATRIX.md
- NORYX7_CROSS_DOCUMENT_GAP_OCCURRENCE_LEDGER.md
- NORYX7_CANONICAL_GAP_REGISTER_OCCURRENCE_LEDGER.md


## 7. Shared operation identity and lifecycle contract (cross-stream extension)

The following identifiers are separate typed identities, not interchangeable strings. Fields apply according to action class; absence must be explicit in the typed schema, not silently replaced by a fabricated identifier.

| Identifier | Stable meaning | Required invariant |
|---|---|---|
| `request_id` | One ingress request | Binds ingress origin, receipt time and submitted intent |
| `principal_id` / `device_id` | Authenticated actor and enrolled execution surface | Caller-provided display labels are not credentials |
| `operation_id` | One logical operation across retries and recovery | Stable for the logical effect; never regenerated to bypass deduplication |
| `plan_digest` | Exact authorized plan/version | Any material plan or target mutation invalidates prior approval |
| `capability_grant_id` + `policy_epoch` | Authority to perform a scoped action | Subject, action, target, scope, issuer, expiry and revocation are checked at admission and dispatch |
| `attempt_id` | One dispatch attempt | Unique per attempt and bound to operation, worker/provider and fencing epoch |
| `idempotency_key` | One logical external effect | Stable across retries of that effect; provider support and retention window are explicit |
| `effect_receipt_id` | Authenticated statement about external effect | Provider response text or success boolean is not independently verified effect proof |
| `verification_id` | Independent evaluation of a named claim/effect | Binds verifier identity, method, evidence and independence rationale |
| `commit_id` | Authoritative local/domain state commit | Commit occurs only after required verification and authority re-check |
| `causal_version` / `trust_epoch` | Ordering and trust freshness | Partition/rejoin and restore cannot roll authority backwards |

Canonical lifecycle:

`RECEIVED → PRINCIPAL_BOUND → UNDERSTOOD → PLANNED → DELIBERATED → AUTHORIZED → ADMITTED → DISPATCHED → EFFECT_REPORTED or UNKNOWN_OUTCOME → VERIFIED → COMMIT_PENDING → COMMITTED → MEMORY_ADMITTED → CLOSED`

- `DENIED`, `CANCELLED_BEFORE_DISPATCH`, `EXPIRED` and `FAILED_BEFORE_EFFECT` are distinct outcomes.
- Once dispatch may have occurred, timeout/connection loss is `UNKNOWN_OUTCOME`, not proof of failure. No blind retry of a non-idempotent effect is allowed.
- A provider receipt is an input to verification, not the verification result.
- Local commit, remote acknowledgement and federated convergence are distinct milestones.
- Simulation completion is not a real-world effect. A Reality Bridge operation gets its own authorization and receipt.
- Memory/learning promotion follows verified commit; failed, denied, ambiguous or uncommitted outputs cannot become authoritative memory.

## 8. Nine cross-system proof gates and mapping to the twelve acceptance gates

| Cross-system gate | Primary streams | Minimum proof | Fail-closed condition |
|---|---|---|---|
| Identity | W01, W09 | Enrolled principal/device/agent; issuer chain; scope/epoch/expiry; revocation and replay proof | Unknown, stale, revoked or unbound identity |
| Admission | W02, W01, W08 | Ingress manifest; exact plan digest; capability decision; target/action/scope binding | Missing route parity, changed plan, ambiguous consent or policy |
| Effects | W03, W05, W02 | Durable operation/attempt ledger; idempotency; authenticated provider receipt; unknown-outcome reconciliation | Timeout after possible dispatch or unqueryable non-idempotent effect |
| Scheduling | W04, W05, W11 | DAG coverage; leases/fencing; atomic reservations; fairness/backpressure; result admission | Stale lease, truncated plan, capacity overcommit or unqualified worker |
| Evidence | W06, W09, W10 | Source lineage; independent verifier; calibration; contradiction and uncertainty report | Shared failure domain disguised as independent corroboration |
| Reality boundary | W07, W06, W09, W10 | Model fidelity/calibration; sandbox proof; bridge authorization; target-specific real-effect receipt | Synthetic evidence used as real-world proof or unauthorized bridge |
| Device/network | W08, W01, W05, W09, W11 | Device attestation; user-controlled presence lease; OS/socket egress tests; offline freshness | Default-open connectivity, expired lease or stale revocation state |
| Recovery/federation | W11, W03, W01, W09 | Partition/rejoin fault injection; causal state; fencing; key/revocation freshness; RTO/RPO | Split brain, stale authority, rollback or unresolved aggregate conflict |
| Finance/domain | W12, W10, W06, W03, W09 | Double-entry reconciliation; segregated issuers; qualification; independent impact evidence | Unreconciled posting, self-approved settlement or unsupported impact claim |

These nine cross-system gates are roll-ups across the existing twelve stream-specific gates, not replacements for them. Each gate packet must identify evidence producer, independent verifier, environment, exact commit/configuration, inputs, trust epoch, outcome and limitations.

## 9. Trust bootstrap and cycle resolution

The W01/W09/W11 relationship is not allowed to become a circular implicit trust assumption:

1. W09 governs independently provisioned trust roots and key custody.
2. W01 uses those roots to enroll principals, devices, agents and issuers.
3. W11 admits nodes/regions only with W01 identity plus W09 attestation and bounded trust/time epochs.
4. W09 consumes independently verifiable federation/audit evidence without allowing W11 membership to rewrite trust roots.
5. During partition, local authority is limited by signed leases and freshness bounds; rejoin cannot resurrect revoked or superseded authority.

The dependency graph remains a freeze constraint, not a serial work schedule. Discovery, threat modelling, source tracing and contract drafting continue concurrently across W01–W12.

## 10. Cross-stream blockers and current disposition

The highest-fan-out contract blockers are: (1) principal/device/agent enrollment, issuer authority, revocation and recovery epoch; (2) declared runtime composition roots and ingress-to-admission parity; (3) stable operation identity, provider idempotency, unknown-outcome reconciliation and atomic commit; (4) execution-scoped memory, durable storage and post-commit promotion; (5) independent semantic/effect verification with source lineage and calibrated uncertainty; (6) device-local network enforcement, offline freshness and fenced rejoin; (7) segregated financial issuers, double-entry settlement and independent impact evidence.

These are priorities, not a reason to stop parallel discovery. All W01–W12 remain **PARTIAL**. This matrix is a proposal, not an accepted ADR, implementation, test result, production assurance or architecture freeze.
