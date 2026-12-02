# NORYX7 Cross-Ingress Composition, Principal Binding and Runtime Parity Reconciliation

**Status:** source-anchored architecture audit; bounded to inspected files  
**Phase:** architecture-only; no runtime, tests, workflows, dependencies or deployment changes  
**Parent registries:** canonical component ownership registry; source-anchored component population register

## 1. Executive finding

NORYX7 currently contains multiple concrete execution compositions that are related but not proven to share one principal authority, one state authority, one lifecycle coordinator or one ingress policy boundary.

The hosted gateway path and hosted `/api/chat` path both reach `OperationalNORYXRuntime` in the inspected source, and the operational runtime binds HYPERSYNTH's supervisor to `OperationalAgentFabric`. That is meaningful local convergence. It does **not** establish global convergence across JARVIS, ecosystem dispatch, local/offline execution, browser/device surfaces or all deployment environments.

JARVIS constructs a separate `JarvisRuntime` composition, including its own verifier, policy, identity registry, authorization authority, RuntimeEngine, CanonicalSystemFabric, state store, recovery controller and audit. Its facade currently creates a request with literal principal ID `"user"`. The inspected hosted `/api/chat` handler constructs a TaskSpec and invokes the cached runtime directly; unlike the gateway execute path, that handler does not itself call gateway session verification in the inspected route body. This is a source-level difference requiring explicit route-level security review; it is not proof that external proxy controls do not exist.

The ecosystem dispatch layer performs explicit principal authorization and topology checks, but its successful receipt evidence is based on `repr(type(value))`. That is a dispatch acceptance receipt, not proof of provider effect, semantic correctness or committed state.

## 2. Source anchors and exact inspected revisions

| Surface / component | Source anchor | Blob SHA | Bounded observation |
|---|---|---|---|
| Hosted operational composition | `core/operational_runtime.py` | `0106879b43b8de90a87a11ca9c361be72ab37072` | Extends NORYXRuntime; requires ModelFabric; composes AgentRuntime and OperationalAgentFabric; binds HYPERSYNTH supervisor to the fabric; checks required agent IDs and ONLINE state. |
| Operational agent fabric | `core/operational_fabric.py` | `a2f6a46c1fdec47f3fe1f95f6c20f9848673f127` | Selects through AgentSupervisor/router, checks trusted identity on online enumeration, runs selected agent and admits result through supervisor verifier. |
| Gateway HTTP boundary | `gateway/server.py` | `b434cdbe118ecea48029adcd2c954fa1ac14461c` | SessionAuthority issues/verifies client sessions; execute forwards verified client_id to RuntimeAdapter. |
| Gateway runtime adapter | `gateway/runtime_adapter.py` | `6661fbc150c77ba79d3b1f16cc0f66742b20f935` | Converts client_id and text to TaskSpec; client_id is placed in constraints as metadata; calls heartbeat and run_hypersynth; checks completed result and verification.valid. |
| Hosted API | `web/app.py` | `a03d012d6f9f2fdbfb8a5e64397511e5ac692360` | Cached OperationalNORYXRuntime; chat route constructs TaskSpec and calls run_hypersynth directly; route body shown does not verify a gateway session. |
| JARVIS runtime | `jarvis/core/runtime.py` | `09134dbd587b118f43dfbd07a6c054eddedd1cc8` | Builds separate JARVIS state/recovery/audit and core security/identity/authorization/RuntimeEngine/SystemFabric composition; commits JARVISState after result verification. |
| JARVIS facade | `jarvis/runtime_facade.py` | `b1a50f1c8c6566804151f81daf93114205f2afb9` | Constructs Request with literal `principal_id="user"`; delegates execution to JarvisRuntime. |
| Ecosystem front adapters | `ecosystem/front_runtime.py` | `e8594cd69b271070691137ed752fc65027cb5d30` | Provides HYPERSYNTH and JARVIS handler adapters through common dispatch function. |
| Ecosystem dispatch | `ecosystem/runtime_dispatch.py` | `9f4f628c322aabb571fce64d54c3d6740cb142fd` | Checks IntentEnvelope, source/front, principal, authorizer, topology, execution ID; success receipt evidence hashes only the returned value's Python type representation. |

Blob SHAs are source anchors for the inspected branch snapshot. Any later source change requires reinspection before these observations are reused.

## 3. Ingress composition matrix

| Ingress | Principal/session input | Runtime composition | Local verification / state | Current parity disposition |
|---|---|---|---|---|
| Gateway session + execute | SessionAuthority verifies token and yields client_id | RuntimeAdapter → OperationalNORYXRuntime → OperationalAgentFabric | Operational runtime result verification; state/audit composition inherited from NORYXRuntime | **PARTIAL**: client_id is carried as TaskSpec constraint metadata; explicit mapping to canonical enrolled principal/capability is not established by this adapter alone. |
| Hosted `/api/chat` | ChatRequest message; route body shown does not call SessionAuthority | cached OperationalNORYXRuntime → run_hypersynth | Returns result, verification and agent runtime status | **PARITY GAP**: route-level principal/session binding is not visible in inspected handler. Reverse proxy/auth middleware may exist outside the file and must be audited separately. |
| JARVIS facade | AgentInput + Plan; literal `"user"` principal | JarvisFacade → JarvisRuntime → JarvisOrchestrator / RuntimeEngine / CanonicalSystemFabric | JARVIS-local verification, JarvisStateStore commit, recovery controller and audit | **PARITY GAP**: literal principal is not evidence of authenticated user identity; JARVIS has separate local state/security composition. |
| Ecosystem HYPERSYNTH front | IntentEnvelope with principal/operation; injected authorizer | front_runtime.hypersynth → dispatch → supplied runtime.run | Dispatch receipt plus handler return | **PARTIAL**: explicit authorization/topology gate exists; handler result receipt is not an effect or semantic verification receipt. |
| Ecosystem JARVIS front | IntentEnvelope with principal/operation; injected authorizer | front_runtime.jarvis → dispatch → supplied runtime.execute | Dispatch receipt plus handler return | **PARTIAL**: dispatch authorization exists; no proof this root is the same JARVIS instance or state authority as other ingress paths. |
| Browser/device/offline | Device/session/presence and local authority paths | Not fully established by the inspected ingress files in this audit | Offline local queue/commit and device controls require separate binding | **OPEN**: must be connected to the same canonical principal, capability, operation and receipt model without removing device sovereignty. |

## 4. Canonical distinctions

These values MUST NOT be conflated:

1. **Principal ID** — stable identity of the human, organization, service or device acting.
2. **Session/client ID** — transport/session locator, not automatically a principal credential.
3. **Agent ID** — executing workload identity, not the user principal.
4. **Task ID** — logical task identity.
5. **Execution ID** — one execution attempt or idempotent operation scope, with retry semantics explicitly defined.
6. **Intent ID** — authorized cross-front intent envelope.
7. **Capability/delegation ID** — bounded authorization evidence.
8. **State aggregate/version** — committed state lineage.
9. **Receipt ID** — typed evidence emitted by a designated issuer.

A client ID may map to a principal only through an authenticated, auditable binding. It must not be copied into an arbitrary constraints map and then treated as authorization. Likewise, a literal facade principal must not be treated as authenticated identity.

## 5. Canonical ingress envelope (proposed)

All external and internal ingress adapters SHOULD normalize into a versioned envelope before dispatch:

| Field | Semantics |
|---|---|
| schema_id / schema_version | Canonical protocol identity and compatibility version |
| ingress_id / deployment_id | Specific route/surface and deployment instance |
| principal_ref | Authenticated principal identity and credential reference |
| actor_ref | Device, agent or service performing the request |
| session_ref | Optional transport session; never a substitute for principal_ref |
| consent_ref | Applicable consent record and scope |
| capability_refs | Explicit bounded grants and delegation chain |
| policy_ref / policy_epoch | Policy authority and immutable policy version |
| intent_id / operation_id | Stable intent and idempotent operation identities |
| execution_attempt_id | Unique attempt identity; retry relationship explicit |
| task_ref | Task ID/type and canonical payload digest |
| requested_effects | Typed effects, resources and target scope |
| data_classification | Data sensitivity and permitted processing boundary |
| expiry / nonce | Freshness and replay controls |
| provenance | Origin, transformations and signed upstream references |
| trace_context | Correlation only; never authorization evidence |

The adapter MUST reject missing or malformed required fields. Compatibility adapters may translate old request shapes, but must emit the canonical envelope and preserve the original source identity and provenance.

## 6. Canonical operation lifecycle and receipt chain

The shared lifecycle is:

`INGRESS_AUTHENTICATED → NORMALIZED → POLICY_ADMITTED → RESERVED → DISPATCHED → EFFECT_PENDING → EFFECT_OBSERVED → VERIFIED → STATE_COMMITTED → MEMORY_ELIGIBLE → AUDIT_ANCHORED`

This is a target state machine, not a claim that every current ingress implements it.

Required receipt types and issuers:
- IngressAuthenticationReceipt — session/device authenticator.
- PrincipalBindingReceipt — identity authority.
- ConsentReceipt — consent authority.
- PolicyDecisionReceipt — policy authority.
- CapabilityAdmissionReceipt — authorization/admission authority.
- ResourceReservationReceipt — resource-pool authority.
- DispatchReceipt — runtime coordinator; proves dispatch attempt only.
- ProviderEffectReceipt — provider or independently observed external system.
- VerificationReceipt — verifier authority independent for the claim risk.
- StateCommitReceipt — aggregate writer/quorum.
- MemoryAdmissionReceipt — memory authority after commit and verification.
- AuditAnchorReceipt — independent audit anchor.

A receipt's type, issuer role, scope, epoch, key ID, validity and revocation status MUST be checked. A successful dispatch receipt cannot substitute for ProviderEffectReceipt, VerificationReceipt or StateCommitReceipt.

## 7. Concrete reconciliation findings

### 7.1 OperationalNORYXRuntime and OperationalAgentFabric

The operational runtime has a meaningful local composition invariant: HYPERSYNTH's supervisor is assigned the same OperationalAgentFabric instance that performs selection, dispatch and admission. Required agent IDs are checked at startup, and agent runtime status is checked for ONLINE state.

Remaining gaps:
- This proves a local two-agent startup condition, not 1,000 active concurrent agents.
- ONLINE heartbeat does not establish durable lease, fencing epoch, worker reservation or failure-domain independence.
- AgentFabric's result admission is not a semantic proof of external effects.
- The canonical principal/capability envelope is not established by this runtime constructor alone.

### 7.2 Gateway session and client identity

Gateway verifies its session token and passes client_id to RuntimeAdapter. The adapter rejects blank client_id and stores it in task constraints. The inspected adapter does not itself resolve that client ID to an enrolled principal, validate consent, or attach a typed capability/delegation chain.

Required change at architecture level: make client_id a transport reference, resolve it through W01 identity binding, and pass an authenticated principal plus capability/consent references into the canonical envelope. Do not treat metadata constraints as authority.

### 7.3 Hosted chat route

The inspected `/api/chat` body creates a task and invokes the cached runtime directly. It does not show a SessionAuthority verification call in that handler. This creates a source-visible ingress difference relative to gateway execute.

Required investigation: enumerate route decorators, middleware, deployment ingress, reverse proxy and identity propagation. Until all layers are inspected, mark route authentication as UNRESOLVED—not absent globally, and not proven present.

### 7.4 JARVIS runtime

JARVIS has its own composition root and local state lifecycle. Its facade's literal `"user"` principal is a critical identity-binding gap. JARVIS also has a distinct state store/recovery/audit path from the operational runtime composition.

Required architecture: use a shared principal-reference contract and issuer model, while preserving JARVIS as a separate execution domain if needed. Cross-runtime state must be synchronized through typed operation/commit receipts, not by assuming shared in-memory objects or similar class names.

### 7.5 Ecosystem dispatch receipt

The dispatch function requires an authorizer and topology check before invoking the handler. That is a valuable boundary. However, the successful receipt's evidence is `repr(type(value)).encode()`, which only records the return value's type representation. It cannot prove the handler's semantic success, external effect, verification or commit.

Required architecture: rename/retain it as a DispatchReceipt with narrow semantics. Add separate typed receipts for effect, verification and commit, each with a distinct issuer and evidence contract.

## 8. Required parity matrix for every ingress

Every ingress must fill all rows below. UNKNOWN is a valid state; silent assumptions are not.

| Control | Required evidence | Failure behavior |
|---|---|---|
| Principal authentication | Credential/session/device proof bound to principal_ref | Deny privileged operation |
| Client/device mapping | Signed or auditable binding with expiry/revocation | Quarantine unknown mapping |
| Consent | Consent scope, subject, purpose and validity | Deny disallowed processing |
| Capability/delegation | Typed grant, attenuated scope, epoch and revocation check | Fail closed |
| Policy | Policy issuer, version, effective time and decision receipt | Deny on stale/unknown policy |
| Idempotency/replay | Operation ID, nonce and durable replay state | Reject duplicate or reconcile same operation |
| Resource reservation | Capacity, placement, lease and fencing proof | No dispatch without reservation where required |
| Provider effect | Provider receipt or independent observation | UNKNOWN_PENDING_RECONCILIATION |
| Semantic verification | Claim-specific verifier and independence proof | Do not mark verified |
| State commit | Aggregate writer/quorum receipt and version | Retain tentative state distinctly |
| Memory promotion | Committed claim, provenance and verification receipts | No promotion |
| Audit/incident | Authenticated durable event and anchor state | Apply risk-bounded buffering or block |

## 9. ADRs opened by this reconciliation

| ADR | Decision | Owners | Current disposition |
|---|---|---|---|
| ADR-ING-001 | One canonical PrincipalRef and authenticated client/device mapping | W01, W08, W09 | OPEN |
| ADR-ING-002 | Hosted route authentication parity, including `/api/chat` and gateway execute | W01, W02, W08, W11 | OPEN; inspect deployment middleware/proxy |
| ADR-ING-003 | Shared operation envelope and idempotency/retry semantics across runtimes | W02, W03, W08 | OPEN |
| ADR-ING-004 | JARVIS identity and state authority binding to canonical operation receipts | W01, W02, W03 | OPEN |
| ADR-ING-005 | Typed dispatch/effect/verification/commit receipts and issuer separation | W02, W05, W06, W09, W12 | OPEN |
| ADR-ING-006 | Ingress parity certification and evidence packet format | W06, W09, W11 | OPEN |
| ADR-ING-007 | Agent online status versus lease, fencing and concurrency semantics | W04, W05, W11 | OPEN |

## 10. Stream impact and closure work

| Stream | Required architecture closure from this audit |
|---|---|
| W01 | Canonical PrincipalRef, client/device binding, consent and capability resolution at every ingress |
| W02 | Shared operation envelope/lifecycle; explicit composition-root registry and ingress parity |
| W03 | Cross-runtime state aggregate ownership, commit receipt and recovery/reconciliation contract |
| W04 | Agent execution identity, lease/fencing, concurrency and scheduler receipt |
| W05 | Reservation and provider effect receipts; provider outcome reconciliation |
| W06 | Claim-specific verification and verifier independence; dispatch receipt semantics narrowed |
| W07 | Simulation and real-world effect receipts remain disjoint across all ingress paths |
| W08 | Browser/device/offline principal, consent, presence lease and sync receipt parity |
| W09 | Issuer registry, key lifecycle, audit evidence and independent anchors |
| W10 | Specialist qualification and evidence provenance bound to canonical principal/task scope |
| W11 | Deployment/middleware inventory, federation identity propagation and partition behavior |
| W12 | Ledger posting and settlement must consume only authorized, verified, committed operation receipts |

## 11. Disposition

- Source-level convergence exists between hosted gateway execution and the OperationalNORYXRuntime/OperationalAgentFabric path.
- JARVIS remains a separate composition and local state lifecycle in the inspected source.
- Hosted `/api/chat` and gateway execute have a source-visible authentication-path difference that requires middleware/proxy audit before a global security conclusion.
- Ecosystem dispatch authorizes before handler invocation, but its receipt is not proof of effect, verification or commit.
- No global ingress parity, shared principal authority, distributed state writer or independent receipt issuer is newly claimed as implemented.
- This is a bounded audit, not a complete route/proxy/callsite inventory.
- W01–W12 remain **PARTIAL**.
- Architecture-only scope remains in force.
