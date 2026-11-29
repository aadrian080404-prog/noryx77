# NORYX7 — Global composition root, authority ownership and execution-plane topology architecture

**Status:** ARCHITECTURE PROPOSAL — not implemented, not accepted as ADR, not operationally verified  
**Date:** 2026-11-29  
**Scope:** W01–W12; primary ownership W01/W02/W03/W04/W05/W06/W08/W09/W10/W11/W12  
**Change boundary:** architecture-only. No runtime/source/test/dependency/workflow/deployment or frozen-baseline changes.

## 1. Purpose

Define how the existing NORYX7 components become one coherent infrastructure without collapsing the system into one central server, one global process, one privileged orchestrator or a set of competing subsystems.

NORYX7 remains a federated, device-sovereign system: each participating device/node owns its local execution boundary; regional and cloud nodes provide optional capabilities; participation is explicit, bounded and revocable. A logical architecture can be globally coherent while execution, storage and control remain distributed.

**Core invariant:** one authoritative owner per state domain and operation class; many replaceable workers and adapters; no component receives authority merely because it is present in the composition graph.

This document defines ownership and composition semantics, not a new implementation root. It does not merge existing runtime families or assert they are already integrated.

## 2. Bounded source snapshot

Reviewed branch snapshot: architecture/system-wide-closure-mirror-world-2026-11-21, HEAD 38869ce290251ecb8e85496a7de3bea71c8202ec. Findings below are bounded to the listed source files.

| Source | Blob SHA | Bounded observation |
|---|---|---|
| web/app.py | a03d012d6f9f2fdbfb8a5e64397511e5ac692360 | Hosted API constructs cached OperationalNORYXRuntime with OpenRouterAdapter/ModelFabric; gateway adapter shares that runtime; /api/chat directly calls run_hypersynth, while /v1/execute goes through gateway/session adapter |
| core/operational_runtime.py | 0106879b43b8de90a87a11ca9c361be72ab37072 | OperationalNORYXRuntime composes AgentRuntime, OperationalAgentFabric and HYPERSYNTH planner/supervisor; requires two agent IDs and online state |
| core/operational_fabric.py | a2f6a46c1fdec47f3fe1f95f6c20f9848673f127 | Agent fabric composes router, verifier and supervisor; selects, dispatches and admits one task locally; no global durable scheduler is established here |
| core/runtime.py | 454f90e6b06ca6f013e325640a16d349b18797ae | NORYXRuntime constructs its own verifier, policy, recovery, action gate, memory, optional StateJournal, StateStore, audit, identity registry, router, HYPERSYNTH and offline runtime |
| core/system_fabric.py | cf28bd8a144480467b6bd2cf3726b510a7b7924f | CanonicalSystemFabric validates shared object identity for RuntimeEngine, ToolExecutor, verifier, authorization, principal and policy; local composition invariant, not global discovery or federation |
| jarvis/core/runtime.py | 09134dbd587b118f43dfbd07a6c054eddedd1cc8 | JARVIS constructs its own verifier/policy/security/identity/authorization/tool executor/provider gateways/RuntimeEngine/SystemFabric/bridge and separate JARVIS state/audit/recovery |
| jarvis/runtime_facade.py | b1a50f1c8c6566804151f81daf93114205f2afb9 | Facade creates Request with literal principal "user" and passes plan to JARVIS runtime; perception/front facade is distinct from gateway session path |
| jarvis/core/orchestrator.py | 393221d528343e2854582a1fae9ae9ad8d719ff3 | JARVIS validates plan/dependencies and authorizes/executes steps sequentially through its policy |
| gateway/server.py | b434cdbe118ecea48029adcd2c954fa1ac14461c | Gateway owns SessionAuthority and RuntimeAdapter reference; execute verifies session then forwards client_id to adapter |
| gateway/runtime_adapter.py | 6661fbc150c77ba79d3b1f16cc0f66742b20f935 | Adapter translates client_id/text into TaskSpec and invokes OperationalNORYXRuntime; client_id is propagated as a constraint label |
| gateway/auth.py | fa456172c99b183dcb2acd0ec99303ec540d2583 | HMAC session binds client_id, expiry and nonce; does not itself establish enrolled human/device identity or durable global revocation |
| noryx7_runtime/engine.py | 128e0522cb2234e115ae2b2e770279374a633a4d | RuntimeEngine performs bounded ordered execution, authorization/replay checks, pre-dispatch reservation, verifier callback, attestation and journal/committer steps |
| noryx7_runtime/state.py | 444aba1fb92a4bb70ee2ee31b23d3946680bb630 | StateJournal is in-process append-only state with reservations and signed attestation verification; StateStore aliases this journal within this runtime package |
| noryx7_runtime/recovery.py | ecd5743a494a150e13556e5c3932b77a6b08aaa7 | Runtime recovery validates journal sequence, identities, attestation chain and signatures for a selected execution |
| ecosystem/global_fabric.py | d0f10d09cc739616f88f3e24966e3302e4aadb30 | GlobalMemoryFabric stores bounded record metadata/digests/replica labels in process; GlobalIdentityAuthorizationFabric indexes session/identity/device/capabilities in process; not durable global services |
| ecosystem/global_scale.py | 7393cda34d4b57e2310d20cafccc0489a1ab813e | GlobalControlPlane and scale primitives model region/cell health, capacity, queues and placement; module documents provider/database/scheduler/network adapters remain external |
| ecosystem/global_closure.py | d4f84e5cb23a764c1a85527fb0cf101ebaf11457 | Closure gate checks importable modules, required symbols/paths and browser scan; structural presence does not prove runtime composition, authority ownership or external service readiness |
| ecosystem/closure_contract.py | c4cb5b27f0b05462f1bf7658e2a82455d49d19ac | Front closure lists required boundaries/invariants for JARVIS, browser, HYPERSYNTH and orchestration; shape validation does not inject dependencies or prove execution parity |
| ecosystem/boundaries.py | a42ad0bdbde8aa05ee694b6aa9f5e2891538e718 | IntentEnvelope validates front/operation/digest/principal labels; make_intent defaults principal_id to front name when omitted |
| ecosystem/front_runtime.py | e8594cd69b271070691137ed752fc65027cb5d30 | HYPERSYNTH/JARVIS adapters route through orchestration dispatch; not evidence that hosted web /api/chat, gateway, browser or device surfaces all use this path |
| ecosystem/runtime_dispatch.py | 9f4f628c322aabb571fce64d54c3d6740cb142fd | Cross-front dispatch checks principal authorizer and topology then calls handler; success evidence hashes repr(type(value)), not an external effect receipt |
| noryx7_runtime/model_fabric.py | abb8bd9bb3217fff967e898afbdc491eb5082f45 | ModelFabric has request/candidate/result integrity and model selection; it is a model execution subsystem, not global authority or overall composition root |

The observations establish multiple concrete composition paths and useful local invariants. They do not prove every possible deployment lacks external proxy, platform, KMS/HSM or infrastructure controls. No runtime tests were run for this architecture review.

## 3. Architectural topology: federation, not a central mother process

NORYX7 is composed from independently owned nodes connected through authenticated contracts. The logical topology has six planes:

1. **Trust and identity plane** — principal/device/workload/agent/provider/verifier identity, credential issuance, delegation, revocation and trust policy.
2. **Intent and orchestration plane** — ingress normalization, planning, DAG scheduling, task leases, budgets, cancellation and operation lifecycle.
3. **Execution plane** — local runtime, HYPERSYNTH, JARVIS, agent workers, tools, model adapters, device actions and provider adapters.
4. **Evidence and assurance plane** — provenance, claims, verification, independent review, attestations, audit and admission decisions.
5. **State and continuity plane** — authoritative state aggregates, local journals, memory tiers, offline outbox/inbox, replication and recovery.
6. **Resource and economic plane** — device/edge/regional/cloud capacity, provider quotas/costs, settlement, governance and impact records.

These are logical responsibilities, not six mandatory servers. A device may host multiple planes; a regional node may host shared services; a private deployment may keep them local. Separation is by authority and failure boundary, not physical machine count.

### 3.1 Node classes

- **Personal/device node:** owns device identity, local user session, local policy enforcement, local memory and device actions. It can disconnect and continue only within a signed bounded offline grant.
- **Edge/community node:** provides optional local coordination, caching, validation or compute to explicitly enrolled peers; it cannot silently assume another device's identity or user consent.
- **Regional node:** coordinates regional scheduling, data residency and replication under a scoped authority epoch; it is not globally sovereign.
- **Cloud/frontier node:** offers optional burst compute, model/provider access or archival storage; it receives only minimized task-scoped data and attenuated capabilities.
- **Private/critical node:** applies stricter locality, hardware/key custody, operator approval and continuity rules; no cloud dependency is presumed.
- **External authority/provider:** identity issuer, payment rail, registry, cloud provider or physical system that is authoritative only for its own signed assertion/effect.

A node is not trusted because it is on a preferred tier. Every cross-node request is authenticated, scoped, leased, auditable and revocable.

## 4. Composition roots and authority ownership

A **composition root** is the deployment-specific constructor that wires concrete implementations for a bounded runtime boundary. It is not a global singleton and does not become an authority merely by constructing objects.

Required composition roots:
- device-local root;
- hosted API root;
- standalone gateway root;
- JARVIS root;
- browser/device-surface root;
- offline/recovery root;
- regional control-plane root;
- private/critical deployment root.

Each root MUST publish a versioned **CompositionManifest** containing:
- deployment_id, node_id, node_class, composition_version;
- component IDs, versions, artifact digests and implementation language;
- interface/schema versions and adapter mapping IDs;
- authority-domain IDs and state aggregate ownership;
- ingress routes and exact authentication/authorization chain;
- trust roots, key IDs, revocation source and freshness policy;
- provider/model/tool adapters and their failure domains;
- data residency/classification and egress policy;
- journal/outbox/inbox and durable-store bindings;
- health, readiness and degraded-mode dependencies;
- startup dependency graph and shutdown/drain order;
- capability grants, resource ceilings and operator approval requirements;
- evidence required to claim that each component is ready.

The manifest is signed by a deployment authority and bound to exact artifact and policy digests. It is descriptive and attestable; it does not itself grant authority or prove that a running process matches the manifest. Runtime measurement/attestation and observed dependency state must be reconciled against it.

### 4.1 Single-writer authority per aggregate

Every mutable authoritative aggregate has exactly one current write authority at a time, identified by authority domain, epoch and fencing token. Replicas may read, cache, propose or append local observations but cannot commit the same aggregate concurrently without the declared quorum/consensus contract.

Examples:
- device settings and local credentials: device authority;
- user consent and personal profile: user/device authority under applicable policy;
- agent registration and qualification: designated identity/qualification authority;
- execution operation: operation coordinator/lease owner;
- memory claim/evidence admission: namespace authority;
- financial ledger account: ledger authority with double-entry controls;
- regional capacity reservation: regional scheduler authority;
- global policy/revocation epoch: policy issuer/authority.

Authority may transfer only through explicit handoff: incremented epoch, fenced previous writer, signed transfer record, state watermark and recovery proof. A network partition does not create two valid writers.

### 4.2 Ownership is not dependency injection

The composition root supplies interfaces and adapters. It cannot manufacture trust by sharing an object reference. Object identity assertions are useful local wiring checks, but global authority requires authenticated identities, policy, scope, epoch and durable state. Conversely, two separate objects may be valid replicas if their ownership and consistency contract is explicit.

## 5. Canonical component ownership matrix

| Capability | Canonical logical owner | May delegate to | Must never be inferred from |
|---|---|---|---|
| Principal/device identity | W01 identity authority | enrolled identity agents | client_id, front label, model name |
| Policy and authorization | W01 policy authority + scoped local enforcement | attenuated policy evaluators | component presence or successful dispatch |
| Intent admission | ingress boundary for originating node | validated ingress adapters | direct runtime call without ingress evidence |
| Operation lifecycle | W02 operation coordinator/lease owner | step schedulers | execution_id string alone |
| Plan and DAG | W02 planner/scheduler | worker agents | plan being accepted as authorization |
| Agent identity/qualification | W04 identity + W10 qualification authority | bounded agent workers | registry membership or heartbeat alone |
| Tool/provider invocation | W05 adapter under W01 grant | isolated tool worker | handler callable or adapter availability |
| External effect | actual effect-owning provider/device/system | its authenticated API | dispatch receipt, model output or local handler return |
| Evidence and verification | W06 evidence authority/verifier | qualified independent verifiers | digest, boolean or agent consensus alone |
| State and memory commit | W03 namespace/aggregate owner | storage replicas | in-memory object or replica metadata |
| Security posture/release | W09 security/release authority | measured components | structural module presence |
| Simulation vs reality | W07 simulation authority and separate real-world owner | sandbox workers | simulation report as physical evidence |
| Resource placement | W11 regional/node scheduler | local resource agents | static tier label or advertised capacity |
| Financial settlement | W12 ledger/regulated provider authority | licensed/payment adapters | internal task completion or accepted payment request |
| Governance/impact admission | W12 designated governance/impact authority | audited local operators | participation count or unverified self-report |

No single component owns every row. The same process may host multiple owners, but each owner has separate identity, storage, policy and audit boundary.

## 6. Canonical request and execution path

Every surface follows the same semantic sequence, with local adapters allowed to differ:

1. **Ingress capture:** identify originating surface/node, capture raw request digest and consent/purpose; reject malformed or oversized input.
2. **Principal binding:** authenticate principal and device/workload; resolve session to credential and revocation epoch. Display labels are metadata only.
3. **Intent normalization:** create IntentRecord with tenant, audience, constraints, data classification and idempotency scope.
4. **Admission:** apply policy, rate/resource limits, risk classification and permitted data/egress scope.
5. **Planning:** produce versioned WorkSpec/Plan DAG, with verification obligations and resource estimates.
6. **Delegation:** issue attenuated task capabilities to selected agents/tools/providers, each bound to exact operation/step/target.
7. **Reservation:** reserve capacity and durable operation/step idempotency before dispatch; assign lease and fencing token.
8. **Execution:** local worker executes within sandbox/egress policy; remote worker receives only required data and capability.
9. **Effect observation:** effect-owning system emits its typed EffectReceipt; timeout yields EFFECT_UNKNOWN.
10. **Verification:** independent or appropriately qualified verifier checks exact output/evidence/effect digests and dependency independence.
11. **Commit:** authoritative state owner commits exact verified receipt references and advances aggregate version.
12. **Memory admission:** only committed and policy-admissible records are promoted to canonical memory/knowledge.
13. **Audit and closure:** append lineage receipts, update health/telemetry separately, release leases and resources, preserve recovery evidence.

A request may stop at any stage with typed rejection, pending state or reconciliation requirement. The system must not synthesize success to make surfaces look uniform.

## 7. Surface parity without forcing identical UI or implementation

- **/api/chat:** current hosted path directly invokes HYPERSYNTH. Architecture target is ingress/principal/policy/operation admission parity with /v1/execute, not necessarily the same HTTP response or UI.
- **/v1/session + /v1/execute:** retain gateway session boundary but bind it to enrolled principal/device/workload and policy epoch, not just client_id.
- **JARVIS:** keep its specialist orchestration and user-facing behavior while injecting approved canonical trust, action, provider and evidence contracts; its local state/audit remain separate aggregates unless an explicit migration/ownership decision is approved.
- **Browser:** browser surface remains a restricted device client; browser navigation, subresources, network lease and gateway API calls each pass through declared egress/identity boundaries.
- **HYPERSYNTH:** remains cognitive/planning runtime; it can propose plans and delegate tasks but cannot mint identity, authorize itself or declare external effects committed.
- **Offline:** local operation authority is bounded by snapshot/grant; local journal and outbox have pending-global-commit status until remote reconciliation.
- **Regional/global fabric:** provides discovery, scheduling, capacity and replication interfaces; it does not become a hidden global database or implicit root of trust.

Parity means equivalent security obligations and typed receipts, not identical internal call stacks.

## 8. State ownership and avoiding duplicate canonical stores

Existing code contains multiple state abstractions: Core StateStore/SQLite StateJournal, RuntimeEngine StateJournal, JARVIS state store, local memory, GlobalMemoryFabric metadata and offline queue/anchor. They are not interchangeable.

Create an **AggregateOwnershipRegistry** as a logical contract (not yet a central service) with:
- aggregate type and ID namespace;
- canonical owner authority and current epoch;
- authoritative store and commit protocol;
- replica/read model list;
- consistency/availability contract;
- event/commit watermark;
- backup/retention/deletion rules;
- migration/transfer state;
- recovery and reconciliation procedure.

Rules:
- one canonical writer per aggregate/epoch;
- read models and caches are explicitly non-authoritative;
- journals are append/evidence history, not automatically the canonical current state;
- memory indexes and replica labels do not imply payload durability;
- local commits during partition are labelled local/pending;
- migration is copy → verify → freeze writes → watermark → authority transfer → resume; never dual-write silently;
- conflicting stores are reconciled by explicit authority and lineage, never timestamp-only last-write-wins.

## 9. Control plane vs data plane vs assurance plane

**Control plane** publishes policy epochs, node enrollment, topology, placement constraints, capacity and revocation. It does not execute user actions by default.

**Data plane** executes user-authorized work and emits operation/effect records. It must remain functional in explicitly allowed degraded modes without silently expanding authority.

**Assurance plane** verifies composition manifests, artifacts, identities, receipts, evidence, runtime posture and release provenance. It can deny admission or mark a component untrusted; telemetry alone cannot change security state.

No plane can unilaterally certify itself:
- control-plane health does not prove a worker is trustworthy;
- data-plane completion does not prove an external effect;
- assurance-plane green status does not prove real-world outcomes absent authoritative evidence.

## 10. Startup, readiness, shutdown and degraded operation

Startup is a dependency DAG, not a single healthy=true:
1. verify artifact/manifest and trust roots;
2. establish node identity and secure clock/revocation freshness;
3. load policy and authority epochs;
4. open durable state/journal/outbox and recover pending operations;
5. establish local execution sandbox and egress enforcement;
6. initialize only approved adapters/providers;
7. qualify agents and verifier dependencies;
8. expose each ingress route only after its own readiness contract passes.

Readiness is per capability and per route: READY, DEGRADED, DISCONNECTED, QUARANTINED, DRAINING or UNAVAILABLE. A healthy local runtime does not imply gateway, provider, memory, regional scheduler or offline recovery is healthy.

Shutdown/drain:
- stop new admission;
- revoke or expire leases and stop dispatch;
- reconcile in-flight effects or mark UNKNOWN;
- persist outbox/journal and release only safe reservations;
- emit signed shutdown/recovery checkpoint;
- preserve local sovereignty when remote control plane is unreachable.

Degraded behavior is predeclared by risk class. Loss of telemetry cannot block containment; loss of identity/revocation or policy cannot permit high-risk execution; provider outage cannot cause duplicate side effects; no remote authority is inferred from cached health.

## 11. Composition manifest and runtime conformance

The manifest has two related but distinct records:
- **DeclaredComposition:** signed desired graph, interfaces, owners, policies, artifact digests and route bindings.
- **ObservedComposition:** measured running graph, loaded versions, active connections, current leases, policy/authority epochs and readiness evidence.

A conformance evaluator compares them and returns:
- MATCH;
- MATCH_WITH_DECLARED_DEGRADATION;
- MISSING_COMPONENT;
- UNDECLARED_COMPONENT;
- VERSION_OR_DIGEST_MISMATCH;
- AUTHORITY_OWNER_CONFLICT;
- ROUTE_PARITY_FAILURE;
- POLICY_OR_EPOCH_STALE;
- EVIDENCE_INSUFFICIENT;
- QUARANTINED.

Structural closure (import, symbol and path presence) is only one input. Operational closure additionally requires observed composition, exercised paths, signed receipts, state ownership checks, failure injection, recovery, external service evidence and independent review.

## 12. Cross-stream obligations W01–W12

- **W01:** authority domains, identity issuers, principal/device enrollment, policy and delegation.
- **W02:** operation coordinator, DAG, ingress parity, task leases, cancellation and outcome reconciliation.
- **W03:** aggregate ownership, durable journals, memory/state migration, outbox/inbox and recovery.
- **W04:** agent worker composition, identity/qualification, leases and capability attenuation.
- **W05:** provider/tool/model adapter ownership, secret custody, budgets and effect receipts.
- **W06:** evidence/verification authority, claim admission and independent assurance.
- **W07:** simulation/Reality Bridge separation and evidence custody.
- **W08:** device/browser/offline roots, local policy, network presence leases and sync.
- **W09:** signed composition manifests, artifact/release provenance, key lifecycle, runtime measurements and audit.
- **W10:** specialist domain authority, credentials, jurisdiction and escalation.
- **W11:** node federation, regional scheduler ownership, fencing, replication and partition modes.
- **W12:** ledger, settlement, governance and impact authority boundaries.

## 13. Proposed gap additions

1. **GAP-W01-W02-UNIFIED-INGRESS-AND-PRINCIPAL-BINDING** — route parity across chat, gateway, JARVIS, browser and device surfaces.
2. **GAP-W02-W04-CANONICAL-OPERATION-COORDINATOR-AND-LEASE-OWNER** — durable owner for operation/step lifecycle and dispatch leases.
3. **GAP-W01-W03-W09-AGGREGATE-AUTHORITY-AND-STATE-OWNERSHIP-REGISTRY** — canonical writer, epoch, fencing, replica and transfer semantics.
4. **GAP-W02-W03-W09-DECLARED-AND-OBSERVED-COMPOSITION-MANIFEST** — signed deployment graph and runtime conformance.
5. **GAP-W01-W05-W06-COMPOSITION-TRUST-AND-RECEIPT-ISSUER-MATRIX** — no composition component may self-assign authority.
6. **GAP-W02-W05-UNIFIED-PROVIDER-AND-MODEL-ADAPTER-BOUNDARY** — one governed adapter contract and external effect semantics.
7. **GAP-W03-W08-LOCAL-AND-REMOTE-COMMIT-OWNERSHIP** — device-local commit vs globally committed state.
8. **GAP-W04-W10-AGENT-QUALIFICATION-AND-COMPOSITION-ADMISSION** — worker admission by measured qualification and scoped capabilities.
9. **GAP-W07-W09-SIMULATION-AND-REALITY-ISSUER-SEPARATION** — simulator cannot issue physical-world evidence.
10. **GAP-W08-W11-DEVICE-SOVEREIGN-FEDERATION-AND-REVOCABLE-MEMBERSHIP** — voluntary node membership and bounded remote control.
11. **GAP-W09-W11-PER-CAPABILITY-READINESS-AND-DEGRADED-ROUTE-GATES** — readiness evidence per route, service and risk class.
12. **GAP-W03-W09-STATE-MIGRATION-AND-DUAL-WRITER-PREVENTION** — fenced migration and recovery across existing stores.
13. **GAP-W05-W11-RESOURCE-AND-SECRET-CUSTODY-COMPOSITION** — placement, quota, secrets and residency bound to deployment manifest.
14. **GAP-W12-COMPOSITION-OF-LEDGER-GOVERNANCE-AND-IMPACT-AUTHORITY** — actual issuer/provider boundaries and separation of duties.

These are proposed architecture closure requirements, not accepted ADRs or proof that all external deployments lack controls.

## 14. Decisions left OPEN

- Whether to standardize a composition-manifest schema before or alongside canonical operation schemas.
- Which component owns operation coordination per deployment and how authority transfers.
- Aggregate namespace/owner registry implementation and fencing protocol.
- Which state stores remain canonical, become read models or are migrated; no migration is authorized here.
- Whether JARVIS and HYPERSYNTH share a process, service or only contracts; no forced merger.
- Hosted /api/chat ingress authentication and parity design, including external proxy assumptions.
- Device enrollment and principal federation across personal/edge/regional nodes.
- Deployment attestation and observed-composition measurement source.
- Readiness SLOs and degraded capabilities per risk class.
- Regional scheduler, replication, consensus and partition policies.
- Secret/KMS/HSM, durable store, queue, event bus and telemetry technologies.
- Operator/human approval and emergency override authority for private/critical nodes.
- Data residency, purpose, retention and deletion authority across tiers.

No database, orchestrator, service mesh, broker, cloud provider, consensus protocol, deployment platform or vendor is selected by this proposal.

## 15. Acceptance criteria for later integration and validation

1. Every deployment root emits a signed, versioned declared composition manifest.
2. Observed composition is measured and reconciled with declared components, versions, artifact digests and active routes.
3. Every ingress path binds authenticated principal/device/workload, policy epoch, operation ID and audience before execution.
4. Exactly one fenced authority owns each mutable aggregate at any instant.
5. Existing Core, RuntimeEngine, JARVIS and offline state stores have explicit owner/read-model/migration classification.
6. No service is marked globally healthy from a local heartbeat or structural import check alone.
7. All route paths emit canonical typed receipts and distinguish dispatch, effect, verification and commit.
8. HYPERSYNTH/JARVIS/agent workers cannot self-issue authority or bypass declared policy and evidence gates.
9. Device nodes remain locally sovereign and can revoke federation membership without silently losing local data/authority.
10. Startup, shutdown, partition, provider timeout, stale revocation and regional failover preserve fail-closed semantics.
11. Structural closure, integration closure and operational assurance are separate reports with evidence provenance.
12. W01–W12 composition conformance tests prove no duplicate authority, state owner, route bypass or undeclared dependency.

**Closure statement:** This document defines a candidate federated composition and authority-ownership architecture based on bounded source inspection. It does not merge runtime roots, select technologies, migrate state, implement a global control plane or claim operational closure. W01–W12 remain PARTIAL pending architecture consolidation, decision approval, implementation, integration and evidence-backed verification.
