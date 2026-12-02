# NORYX7 — Ingress × Action-Class Lifecycle Conformance Matrix

**Status:** architecture-only conformance specification; proposal, not accepted ADR  
**Scope:** W01–W12; all external and internal ingress paths and consequential action classes  
**Parent contracts:** unified cognitive–decision–action lifecycle; cross-ingress composition/principal parity; issuer/receipt ownership; canonical operation identity and retry/commit semantics  
**Change boundary:** architecture documentation only. No runtime, test, workflow, dependency, deployment or frozen-baseline change.

## 1. Purpose

The unified lifecycle defines the stages an operation must traverse. The cross-ingress audit identifies multiple ingress compositions. This matrix binds those two views: every ingress/action-class pair must either satisfy the canonical lifecycle or declare a narrowly scoped, reviewed exception.

The governing invariant is:

> An ingress adapter may normalize and transport an intent. It cannot grant itself authority, claim an external effect, replace independent verification, commit another plane's state, or admit unverified learning.

A skipped stage is legal only where the action class makes it inapplicable and a typed policy decision records why. Absence of a receipt is never evidence that a stage succeeded.

## 2. Ingress classes and current bounded disposition

| Ingress class | Known composition/evidence | Required conformance boundary | Current disposition |
|---|---|---|---|
| Hosted web/API (`web.app`) | Render starts the FastAPI web composition; `/api/chat` and gateway session/execute routes are distinct handlers | Resolve an authenticated principal before protected work; normalize into the canonical envelope; use the same operation/receipt semantics | PARTIAL: direct chat route and gateway route do not demonstrate identical session/principal checks |
| Gateway session + execute | Session token verification and RuntimeAdapter path are present | Bind session/client locator to enrolled principal, device/service actor, scope, audience, expiry and revocation epoch | PARTIAL: a client/session label is not itself an enrolled principal credential |
| JARVIS facade/runtime | Separate JARVIS runtime, policy, state and RuntimeEngine composition; one inspected facade uses a literal `user` principal | Require caller-authenticated principal; link JARVIS state and RuntimeEngine attempt/effect records through one operation lineage | PARTIAL: local policy/state do not prove cross-store atomic commit or external principal binding |
| Browser/device | Android Browser v0.1 is intentionally standalone; future bridge is a separate contract | Keep WebView unprivileged; use explicit native broker and short-lived scoped grants for any future privileged action | OPEN for privileged bridge; standalone browser boundary remains separate |
| Offline/device-local | Offline snapshot, queue, local execution and later sync are distinct paths | Preserve operation identity and outbox evidence through partition; never erase a dispatched/uncertain effect before receipt-bound reconciliation | PARTIAL: current queue/ack behavior does not establish durable unknown-outcome recovery |
| Internal agent/tool/provider | Agent fabrics, coordinators, tool protocol and provider adapters are multiple execution paths | Child authority must attenuate parent authority; every attempt has a stable operation parent, unique attempt identity and typed result/effect receipts | PARTIAL: dispatch, provider result and effect proof remain distinct; cross-path identity/receipt parity is not established |
| Polyglot service surfaces | Go gateway and Rust runtime entry points expose bounded primitives | Share canonical versioned encoding, issuer identity, audience, operation/attempt lineage and signature profile | PARTIAL: helper endpoints/digest serialization do not establish the full canonical signed protocol |

These are bounded source observations, not a claim that uninspected reverse proxies, platform policy or external infrastructure do not exist. Reinspect changed source before reusing a disposition.

## 3. Action classes and mandatory lifecycle profile

The canonical stages are S00 intent receipt, S01 normalization/identity, S02 understanding, S03 decomposition, S04 deliberation, S05 plan, S06 policy/delegation, S07 qualification/admission/reservation, S08 dispatch, S09 effect observation/reconciliation, S10 verification, S11 state commit, S12 learning/memory admission and S13 closure/audit.

| Action class | Examples | Mandatory gates | Effect/commit rule |
|---|---|---|---|
| A0 — Read-only local | Local lookup, local explanation, cached read | S00–S02; S06 data-access policy; S10 provenance/answer checks; S13 audit as policy requires | No external effect receipt; do not imply persistent state change |
| A1 — Read-only external | Web/provider/database read | A0 plus S07 egress lease and data-egress classification; S08 request attempt; S09 source/response custody | A timeout may leave retrieval status unknown, but must not be represented as a successful read |
| A2 — Local reversible write | Local draft, reversible setting or staged file change | S00–S07; S08; S10; S11 durable local commit; S13 | Commit only after verification; rollback/compensation path and version precondition required |
| A3 — External reversible effect | Create/update remote resource with reliable undo | A2 plus external effect issuer and receipt; S09 reconciliation; compensation authorization | Provider acceptance is not local commit; compensation is a new authorized operation |
| A4 — External irreversible/high-impact | Payment initiation, deletion, public release, critical command | Full S00–S13; explicit human confirmation where policy requires; separation of duties; independent verifier; authenticated effect receipt | UNKNOWN_OUTCOME is holding state; no blind retry, duplicate action or automatic memory promotion |
| A5 — Data movement/replication | Upload, sync, replication, cross-region transfer | S00–S07 including consent, tenant, residency, retention and destination policy; S08 transfer; S09 recipient receipt; S10 integrity; S11 custody/manifest commit | Sender completion is not recipient acceptance; deletion/tombstone propagation requires its own acknowledged lifecycle |
| A6 — Agent delegation/concurrent work | Specialist task, multi-agent DAG, distributed execution | S03 DAG and branch lineage; S06 attenuated delegation; S07 qualification/lease/fencing; S08 per-attempt dispatch; S10 independent/adversarial result admission | Agent count is not concurrency proof; child result cannot inherit parent authority or self-certify |
| A7 — Simulation/research | MIRROR WORLD, cyber range, model experiment | S02 provenance; S03 scenario graph; S06 sandbox authorization; S07 isolation/capacity; S08 simulated run; S10 calibration/OOD/independent review | SimulationReceipt is never an EffectReceipt or empirical real-world claim |
| A8 — Device/network privileged action | Connectivity lease, sensor/camera/microphone, device configuration | Authenticated device actor; explicit user consent; S06 scoped capability; S07 platform enforcement/lease; S08 action; S09 device attestation/observation; S10 verification | Do not claim physical radio control from app-level policy; revoke lease and prove mediated path closure |
| A9 — Financial/governance/community action | Ledger posting, settlement, vote, fund allocation, impact claim | Full S00–S13 plus legal/domain qualification, double-entry ledger, quorum/mandate and independent impact evidence | A vote is not settlement; activity count is not verified impact; posting and provider settlement need separate receipts |

## 4. Ingress × action-class conformance rules

This is a gate matrix, not an assertion that every action is currently enabled on every ingress.

| Ingress | A0/A1 read | A2/A3 reversible write | A4/A9 consequential | A5 data movement | A6 agent delegation | A7 simulation | A8 device/network |
|---|---|---|---|---|---|---|---|
| Hosted web/API | Principal + source provenance; external reads need egress lease | Explicit capability, target and commit receipt | Human/dual approval and effect reconciliation | Tenant/residency/recipient receipt | Attenuated child grants and attempt lineage | Sandbox-only; simulation typed separately | Device-bound grant, never inherited from web session |
| Gateway | Session-to-principal binding and scope | ActionGate plus stable operation ID | Non-replayable confirmation and provider receipt | Destination-bound transfer lease | Parent/child delegation chain | Isolated target and model version | Enrolled device and presence lease |
| JARVIS | Authenticated Request principal; provenance | Reconcile JARVIS and RuntimeEngine state owners | Separate JARVIS approval, provider effect and state commit | Custody/consent receipt | Agent identity/qualification and bounded assignment | Scenario/run receipt | Device actor and explicit platform authority |
| Browser/device | Local safe browsing; external read lease | Native broker only; no direct WebView privileged bridge | Deny unless a separately reviewed native workflow exists | Native broker, user-visible destination and recipient receipt | No implicit agent authority from page content | Isolated preview only | OS-enforced capability where available; app-level lease otherwise |
| Offline/device-local | Local data scope and freshness | Durable local journal/outbox and recovery epoch | Hold irreversible external effects until authorized connectivity and reconciliation | Queue with stable lineage and remote sync receipt | Offline delegation must be bounded and revocable on rejoin | Local sandbox, no real-world actuation | Local device policy; external network remains denied absent lease |
| Internal agent/tool/provider | Provenance and data-class policy | Tool capability + operation/attempt identity | Independent effect receipt; unknown outcome blocks failover | Explicit destination and data handling contract | Qualification, lease, fencing and DAG semantics | Synthetic-only evidence | Device capability broker; agent cannot self-grant |
| Polyglot service | Canonical signed request/response | Canonical operation and commit receipts | Cross-language signature/audience/epoch validation | Canonical transfer manifest | Canonical delegation and attempt schemas | Typed simulation receipt | Signed device/presence records |

Any cell without a reviewed implementation and acceptance evidence remains unavailable for privileged production use. An architecture row does not authorize an ingress to execute an action.

## 5. Cross-cutting invariants

1. **Principal parity:** session ID, client ID, agent ID, task ID, operation ID and device ID are distinct. Only a trusted identity binding can map them.
2. **Operation continuity:** one logical operation survives retries, provider changes, process restart and offline rejoin. Each attempt remains separately identifiable.
3. **Authority attenuation:** child task/agent/provider scopes are subsets of the parent grant. A retry is not a new authorization.
4. **Effect certainty:** DISPATCHED, ACCEPTED, EFFECT_CONFIRMED, VERIFIED and COMMITTED are different facts. A transport exception after dispatch yields UNKNOWN_OUTCOME unless non-dispatch is proven.
5. **Receipt ownership:** every authoritative receipt names its issuer, authority domain, subject, operation, attempt, audience, policy/trust epoch, time quality, payload digest and signature/custody reference.
6. **Independent verification:** the executor cannot be the sole verifier for high-impact results. Structural shape checks do not prove semantic truth.
7. **Commit discipline:** state and memory promotion require their designated authority and durable commit receipt. Learning is downstream of commit, never a side effect of generation.
8. **Offline safety:** outbox evidence persists across ambiguous outcomes; local success does not imply remote sync or federated commit.
9. **Network lease:** device power-on does not imply network permission. Outbound access is purpose/destination/data/time-bound; inbound reachability is separately denied by default.
10. **Failure containment:** degraded dependencies may reduce availability but cannot silently widen authority or downgrade verification.
11. **Simulation separation:** simulated observations never satisfy real-world effect or empirical evidence requirements.
12. **Closure honesty:** documentation presence, source path existence, structural gate PASS and CI success are separate evidence classes.

## 6. Required conformance packet for each ingress/action pair

Before an ingress/action pair can be marked IMPLEMENTED or FROZEN, its evidence packet must contain:

- source path, blob SHA, composition root and deployment binding;
- authenticated principal/actor/session mapping and revocation test;
- canonical envelope/schema version and compatibility behavior;
- exact operation/attempt/idempotency identities and replay behavior;
- policy decision, delegation chain, capability scope and human approval evidence;
- resource/network admission and fencing evidence where applicable;
- dispatch log plus provider/device effect receipt or explicit UNKNOWN_OUTCOME;
- independent verification procedure, verifier identity/version and limitations;
- authoritative state commit receipt, recovery behavior and cross-store reconciliation;
- memory/learning admission proof, retention/deletion/tombstone behavior;
- failure-injection evidence for timeout-after-effect, process crash, partition, stale grant, replay, provider failover and conflicting versions;
- exact commit SHA, CI run IDs, test results and operator/reviewer sign-off for the final integrated implementation.

A missing packet item leaves the pair PARTIAL or BLOCKED; it cannot be inferred from a neighboring ingress or action class.

## 7. Parallel W01–W12 obligations

| Workstream | Conformance obligation added by this matrix |
|---|---|
| W01 Identity/authority | Principal parity, issuer authority, consent, revocation and human approval |
| W02 Intent/cognition | Intent receipts, canonical operation identity and task lineage |
| W03 Memory/state | Execution/tenant scope, durable commit, deletion and learning admission |
| W04 Agent Fabric | Qualification, attenuated delegation, DAG and per-attempt lineage |
| W05 Execution/routing | Effect certainty, idempotency, leases, failover and compensation |
| W06 NEXUS/evidence | Source provenance, claim/evidence distinction and custody |
| W07 FRL/verification | Independent verifier, semantic validity, formal proof limits |
| W08 Surfaces/devices/offline | Ingress parity, native broker, local-first operation and safe rejoin |
| W09 Security/continuity | Network leases, replay protection, failure containment and recovery |
| W10 Domain/MIRROR WORLD | Qualification, calibration, OOD/drift and simulation/real-world separation |
| W11 Operations/release | Durable telemetry, incident authority, rollback and exact-release evidence |
| W12 Economy/governance/impact | Ledger/settlement separation, quorum, legal scope and independent impact receipts |

## 8. Decision status and next dependency order

This matrix does not create a new canonical plane, replace ADR-002–005, accept an ADR, or close existing gap families. It binds existing contracts into one testable conformance unit: **(ingress, action class, policy profile, runtime composition, receipt chain)**.

The next architecture decisions should resolve, in dependency order:

1. canonical principal and issuer binding across every ingress;
2. operation/attempt identity and UNKNOWN_OUTCOME semantics;
3. authoritative state/commit and cross-store recovery ownership;
4. provider/tool/device/network receipt issuers and independent verification;
5. data custody, retention, deletion and federated sync;
6. human/domain/financial approval profiles;
7. per-pair acceptance packets and only then implementation/freeze sequencing.

All W01–W12 remain **PARTIAL**. This document is a proposal and mapping aid; it does not claim implementation, passing tests, production readiness, complete call-site coverage or architecture freeze.
