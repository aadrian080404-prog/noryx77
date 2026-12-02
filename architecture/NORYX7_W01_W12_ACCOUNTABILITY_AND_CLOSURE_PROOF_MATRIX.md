# NORYX7 — W01–W12 accountability and closure-proof matrix

**Status:** source-aligned architecture proposal; pending accountable-owner review and ADR disposition  
**Scope:** all twelve workstreams, shared operation lifecycle, evidence gates and federation/ledger convergence  
**Authority:** this document allocates architectural accountability; it does not grant runtime, issuer, financial, safety or deployment authority.  
**Baseline:** PR #212 branch; source ownership cross-checked against `NORYX7_CANONICAL_COMPONENT_OWNERSHIP_DEPENDENCY_AND_AUTHORITY_REGISTRY.md` and `NORYX7_CROSS_WORKSTREAM_DEPENDENCY_AND_CANONICAL_OWNERSHIP_RECONCILIATION.md`.

## 1. Rules for accountability

1. Every canonical issue has exactly one accountable primary workstream. Other streams are affected parties, dependency owners or evidence contributors, not co-owners by default.
2. Ownership of an architecture contract is not permission to issue credentials, approve actions, write another stream's aggregate or certify one's own implementation.
3. The implementation/evidence producer and independent verifier are separate roles for high-risk claims. Independence must be demonstrated by identity, control, provider/source lineage and failure-domain analysis, not by using two agent IDs.
4. A document, schema, green structural gate or passing workflow proves only its declared scope. Operational closure requires exact build/configuration/environment, negative and fault-injection evidence, and measured behavior.
5. Where a stream cannot yet prove its invariant, it remains PARTIAL and names the blocker; it does not inherit completion from a dependent stream.

## 2. Primary accountability and minimum closure proof

| Stream | Single accountable owner | Owns | Minimum closure proof (not merely a document) |
|---|---|---|---|
| W01 — Identity, trust and authority | W01 | Human/service/agent/device principal identity; enrollment and binding; issuer scope; consent/delegation; capability and revocation semantics | Durable enrolled-principal/device/agent registry; authenticated issuer chain; scoped grants bound to subject, target, action, epoch and expiry; revocation/replay tests across restart, partition, offline expiry and recovery; proof that caller-supplied labels cannot become identity |
| W02 — Runtime, ingress and operation lifecycle | W02 | Canonical composition root per deployment; ingress parity; lifecycle coordinator; admission, cancellation, deadline and cross-plane dispatch orchestration | Enumerated constructor/call-site graph; every ingress maps to a declared composition manifest; same authorization/admission semantics across web/API, gateway, JARVIS, Browser/device, offline and internal paths; transition and bypass tests; plan mutation invalidates approval |
| W03 — State, memory and commit | W03 | Aggregate ownership; authoritative journal; outbox/inbox; commit/recovery epochs; memory scope, admission and promotion | Durable restart/recovery and schema migration tests; single-writer/quorum policy per aggregate; operation/attempt/effect/commit linkage; UNKNOWN_OUTCOME recovery without duplicate effect; execution/tenant scope isolation; memory promotion only after verified commit |
| W04 — Agent Fabric | W04 | Agent identity binding at dispatch; qualification references; delegation; supervision; leases; DAG scheduling/concurrency; result admission | Full-plan coverage (no silent truncation); bounded concurrent DAG execution, cancellation and lease fencing; authorization re-check at dispatch; independent result admission; duplicate delivery, stale worker, partial result and uncertain side-effect tests |
| W05 — Routing, providers and resources | W05 | Separate model/provider selection, agent allocation, scheduler, node/region placement, reservation, budgets and provider transport | Hard constraints distinguished from ranking; atomic capacity reservation/release; residency/privacy/egress enforcement; composed retry budget; stable logical idempotency key and unique attempt IDs; provider failover only when policy permits and prior effect is reconciled |
| W06 — NEXUS/FRL, semantics and evidence | W06 | Canonical claims, evidence/provenance, source lineage, temporal validity, contradiction, uncertainty, reasoning and verification contracts | Source-bound claim graph with immutable artifact/version/locator and transformation lineage; calibrated uncertainty and contradiction tests; independent verifier identity; proof/semantic/empirical validity distinguished; stale, adversarial and correlated-source cases |
| W07 — MIRROR WORLD and Reality Bridge | W07 | World/scenario/model lifecycle; fidelity and calibration; synthetic/observed distinction; sandbox; controlled bridge to reality | Model card with units, assumptions, calibration set, OOD envelope and uncertainty; isolated sandbox/egress evidence; holdout integrity; model-specific validation; every real-world bridge is a new target-bound action with fresh authorization, safety review and effect receipt |
| W08 — Surfaces, devices and offline network presence | W08 | Browser/JARVIS/mobile/desktop/device adapters; device sovereignty; offline-safe behavior; disconnected-by-default network lease and local enforcement | Device enrollment/attestation and revocation; explicit user opt-in and revocable participation; OS/socket-level network deny-by-default evidence; short-lived authenticated presence lease; offline freshness and replay tests; reconnect/rejoin conflict preservation |
| W09 — Security, crypto, audit and release assurance | W09 | Trust-root governance; key lifecycle/custody; secure boot/supply chain; cryptographic controls; durable audit anchors; incident and recovery assurance | Independent root/key custody and rotation/revocation tests; anti-rollback and signed build provenance; durable append-only audit with external checkpoint custody/trusted time; incident evidence preservation; recovery approval by authority independent of the recovering component |
| W10 — Specialist and domain assurance | W10 | Domain methods, specialist qualification, jurisdiction/scope, domain model limits, escalation and human review | Issuer-verified credentials and current jurisdiction/scope; qualification distinct from role/skill; domain-specific benchmark and calibration; conflict-of-interest and expiry checks; explicit human escalation for unsupported/high-impact cases |
| W11 — Federation and global operations | W11 | Region/cell membership; placement and capacity operations; time/causal order; continuity, partition, rejoin, SLO/RTO/RPO and operator controls | Authenticated membership and lease/fencing protocol; split-brain and partition fault injection; causal watermark/rejoin tests; independent failure-domain measurements; capacity/SLO/RTO/RPO evidence; recovery cannot restore revoked authority |
| W12 — Economy, ledger, governance and impact | W12 | Financial/domain ledgers; posting/settlement; marketplace and fund restrictions; governance and impact measurement | Double-entry invariants and reconciliation; segregated posting/approval/settlement issuers; idempotent settlement and dispute/chargeback; beneficiary/purpose restrictions; independent baselines, counterfactuals and net-impact evidence; no impact or reputation score grants authority |

## 3. Shared operation identity and lifecycle contract

The following identifiers are separate typed identities, not interchangeable strings. Fields are required only where their action class applies; absence must be explicit in the typed schema, never silently replaced by a fabricated identifier.

| Identifier | Stable meaning | Required invariant |
|---|---|---|
| `request_id` | One ingress request | Binds ingress origin, receipt time and submitted intent |
| `principal_id` / `device_id` | Authenticated actor and enrolled execution surface | Caller-provided display labels are not credentials |
| `operation_id` | One logical operation across retries and recovery | Stable for the logical effect; never regenerated to bypass deduplication |
| `plan_digest` | Exact authorized plan/version | Any material plan or target mutation invalidates prior approval |
| `capability_grant_id` + `policy_epoch` | Authority to perform a scoped action | Subject, action, target, scope, issuer, expiry and revocation state are checked at admission and dispatch |
| `attempt_id` | One dispatch attempt | Unique per attempt and bound to operation, worker/provider and fencing epoch |
| `idempotency_key` | One logical external effect | Stable across retries of that effect; provider support and retention window are explicit |
| `effect_receipt_id` | Authenticated statement about external effect | Provider response text or success boolean is not independently verified effect proof |
| `verification_id` | Independent evaluation of a named claim/effect | Binds verifier identity, method, evidence and independence rationale |
| `commit_id` | Authoritative local/domain state commit | Commit occurs only after required verification and authority re-check |
| `causal_version` / `trust_epoch` | Ordering and trust freshness | Partition/rejoin and restore cannot roll authority backwards |

Canonical lifecycle:

`RECEIVED → PRINCIPAL_BOUND → UNDERSTOOD → PLANNED → DELIBERATED → AUTHORIZED → ADMITTED → DISPATCHED → EFFECT_REPORTED or UNKNOWN_OUTCOME → VERIFIED → COMMIT_PENDING → COMMITTED → MEMORY_ADMITTED → CLOSED`

- `DENIED`, `CANCELLED_BEFORE_DISPATCH`, `EXPIRED` and `FAILED_BEFORE_EFFECT` are distinct terminal or recoverable outcomes.
- Once dispatch may have occurred, timeout/connection loss is `UNKNOWN_OUTCOME`, not proof of failure. No blind retry of a non-idempotent effect is allowed.
- A provider receipt is an input to verification, not the verification result.
- Local commit, remote acknowledgement and federated convergence are distinct milestones.
- Simulation completion is not a real-world effect. A Reality Bridge operation gets its own authorization and receipt.
- Memory/learning promotion follows verified commit; failed, denied, ambiguous or uncommitted outputs cannot become authoritative memory.

## 4. Nine system-wide proof gates

| Gate | Accountable streams | Required evidence | Fail-closed condition |
|---|---|---|---|
| G1 — Identity | W01, W09 | Enrolled principal/device/agent; issuer chain; scope/epoch/expiry; revocation and replay proof | Unknown, stale, revoked or unbound identity |
| G2 — Admission | W02, W01, W08 | Ingress manifest; exact plan digest; capability decision; target/action/scope binding | Missing route parity, changed plan, ambiguous consent or policy |
| G3 — Effects | W03, W05, W02 | Durable operation/attempt ledger; idempotency; authenticated provider receipt; unknown-outcome reconciliation | Timeout after possible dispatch or unqueryable non-idempotent effect |
| G4 — Scheduling | W04, W05, W11 | DAG coverage; leases/fencing; atomic reservations; fairness/backpressure; result admission | Stale lease, truncated plan, capacity overcommit or unqualified worker |
| G5 — Evidence | W06, W09, W10 | Source lineage; independent verifier; calibration; contradiction and uncertainty report | Shared failure domain disguised as independent corroboration |
| G6 — Reality boundary | W07, W06, W09, W10 | Model fidelity/calibration; sandbox proof; bridge authorization; target-specific real-effect receipt | Synthetic evidence used as real-world proof or unauthorized bridge |
| G7 — Device/network | W08, W01, W05, W09, W11 | Device attestation; user-controlled presence lease; OS/socket egress tests; offline freshness | Default-open connectivity, expired lease or stale revocation state |
| G8 — Recovery/federation | W11, W03, W01, W09 | Partition/rejoin fault injection; causal state; fencing; key/revocation freshness; RTO/RPO | Split brain, stale authority, rollback or unresolved aggregate conflict |
| G9 — Finance/domain | W12, W10, W06, W03, W09 | Double-entry reconciliation; segregated issuers; qualification; independent impact evidence | Unreconciled posting, self-approved settlement or unsupported impact claim |

Evidence production, verification and authority issuance must be separately identified in every gate packet. A gate can be structurally specified while its implementation evidence remains ABSENT, PARTIAL or UNASSESSED.

## 5. Dependency and cycle resolution

The dependency graph is a freeze constraint, not a serial work schedule. Discovery, threat modelling, source tracing and contract drafting continue concurrently across W01–W12. The following dependencies govern whether a contract can be frozen:

- W01 → W02/W04/W08/W09/W11: principal, device, agent and issuer identity precede admission, delegation, device presence and membership.
- W02 + W03 → W04/W05/W08/W11/W12: lifecycle and authoritative state precede agent dispatch, external effects, offline replay, federation and financial posting.
- W06 + W09 → W07/W10/W12: evidence quality and trust roots precede simulation claims, specialist assurance and impact/financial attestations.
- W05 + W08 + W09 → W11: placement, connectivity and assurance precede federated capacity and continuity claims.
- W11 + W03 + W01 + W09 → W12: ledger continuity must preserve aggregate authority, identity, revocation and audit state.

Potential circular dependencies require an explicit bootstrap protocol rather than implicit trust:
1. W09 governs independently provisioned trust roots and key custody.
2. W01 uses those roots to enroll principals, devices, agents and issuers.
3. W11 admits nodes/regions only with W01 identity plus W09 attestation and bounded trust/time epochs.
4. W09 consumes independently verifiable federation/audit evidence without allowing W11 membership to rewrite trust roots.
5. During partition, local authority is limited by signed leases and freshness bounds; rejoin cannot resurrect revoked or superseded authority.

## 6. Closure packet required for every canonical issue

Each issue record must carry: immutable issue ID; original GAP occurrence IDs; one accountable owner; affected streams; invariant; trigger/failure mode; source snapshot/path/symbol/call site; duplicate/overlap relation; linked ADR; dependency and deferral status; implementation commit/configuration/environment; positive, negative, boundary and fault-injection cases; evidence producer; independent verifier and independence rationale; exact receipt/commit references; measured performance/recovery where relevant; residual risk and retest trigger.

Normalization rules:
- `SAME_ISSUE` only if invariant, failure trigger, authority/data boundary, observable consequence and closure proof all match.
- `SHARED_PREREQUISITE` is a dependency, not a duplicate.
- `PARENT_CHILD` preserves the parent roll-up and independently closable children.
- `INTERSECTING_SCOPE`, `CONFLICTING_PROPOSAL`, `SUPERSEDED` and `NOT_DUPLICATE` preserve provenance and rationale.
- No unique-defect count or completion percentage is published until every in-scope occurrence has a disposition.

## 7. Current blockers and disposition

The cross-stream blockers with the greatest fan-out are:

1. Canonical principal/device/agent enrollment, issuer authority, revocation and recovery epoch (W01/W09).
2. Declared runtime composition roots and ingress-to-ActionGate parity (W02).
3. Stable operation identity, provider idempotency, unknown-outcome reconciliation and atomic commit boundary (W02/W03/W05).
4. Execution-scoped memory, durable storage, provenance and post-commit promotion (W03/W06/W09).
5. Independent semantic/effect verification with source lineage and calibrated uncertainty (W06/W09/W10).
6. Device-local network enforcement, offline freshness, authenticated membership and fenced rejoin (W08/W09/W11).
7. Segregated financial issuers, double-entry settlement and independent impact evidence (W10/W12).

These are prioritization findings, not claims that downstream discovery should stop. All W01–W12 remain **PARTIAL**. This matrix is not an ADR approval, implementation, test result, production assurance or architecture freeze.
