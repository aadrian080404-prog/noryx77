# NORYX7 — Convergence Pass: Current-HEAD Runtime, Cognition and Cross-Plane Source Reconciliation

**Review date:** 2026-12-01  
**Repository:** `aadrian080404-prog/noryx77`  
**Branch:** `architecture/system-wide-closure-mirror-world-2026-11-21`  
**Inspected HEAD:** `34d96b35b5d4407fcae8ec0665e3e3ac59f24e55`  
**Mode:** ARCHITECTURE-ONLY / bounded source reconciliation  
**Canonical plane count:** 18 (unchanged)  
**Workstreams:** W01–W12, all PARTIAL  
**Disposition:** no integration, implementation, test, merge, deployment or freeze authorized

## 1. Purpose and relationship to existing architecture

This pass does not create another general capability taxonomy or duplicate the existing lifecycle, capability-ownership, canonical component registry, polyglot protocol, offline semantics, specialist, MIRROR WORLD, W12 or disconnected-by-default specifications.

It performs a current-HEAD convergence check across the existing architecture and selected executable source anchors. The question is whether the documented ownership and lifecycle contracts are supported by one demonstrable set of composition roots, authority boundaries, state owners and cross-surface handoffs.

The pass has four outputs:

1. an exact repository-tree snapshot and a bounded source-anchor ledger;
2. a current composition/authority/state map for W01–W12;
3. cross-stream contradictions and unresolved ownership edges;
4. an ordered dependency graph and acceptance gates for the next architecture-only pass.

Source presence is not proof of call-site completeness, build inclusion, runtime composition, distributed enforcement or operational deployment. Findings are scoped to the exact paths and blob SHAs listed below. No repository-wide absence is inferred from an uninspected path or a failed search.

## 2. Current repository snapshot

The recursive Git tree for inspected HEAD `34d96b35b5d4407fcae8ec0665e3e3ac59f24e55` returned **595 entries**, including **514 blobs**, with `truncated=false`. The previous inventory at HEAD `918b79c9e5aed9a8ec2146d1510a6fceded6a85f` returned 594 entries / 513 blobs. Counts must always be tied to a commit; they are not timeless repository properties.

| Measure | Current exact snapshot |
|---|---:|
| Tree entries | 595 |
| Blobs | 514 |
| Tree truncated | false |
| Canonical planes | 18 |
| W01–W12 closed | 0 |
| W01–W12 frozen | 0 |

The tree contains Python core/runtime, gateway and JARVIS surfaces; Android Browser and JARVIS bridge code; iOS adapter sources; one Go gateway entry point; one Rust runtime library entry point; tests, workflows, configuration and architecture documentation. The Go/Rust file count does not establish a production polyglot deployment.

## 3. Source evidence ledger — exact current HEAD

### 3.1 Composition, ingress and identity

| Path | Blob SHA | Directly observed |
|---|---|---|
| `render.yaml` | `5d0b53c9578eb3d0cedc955cdee834faf31cb6ac` | Render web service starts `uvicorn web.app:app`; health path `/health`; Python deployment manifest |
| `web/app.py` | `a03d012d6f9f2fdbfb8a5e64397511e5ac692360` | Cached OperationalNORYXRuntime composition; separate `/v1/session`, `/v1/execute`, `/api/chat` and health handlers |
| `gateway/auth.py` | `fa456172c99b183dcb2acd0ec99303ec540d2583` | HMAC-SHA256 short-lived session over caller-provided client_id, expiry and nonce |
| `gateway/server.py` | `b434cdbe118ecea48029adcd2c954fa1ac14461c` | Gateway delegates verified session client_id to RuntimeAdapter |
| `gateway/runtime_adapter.py` | `6661fbc150c77ba79d3b1f16cc0f66742b20f935` | Browser request mapped to TaskSpec and OperationalNORYXRuntime |
| `core/identity.py` | `e6e8e5b03135251baca489643f86c7d81a755a08` | Ed25519 agent identity and identity registry primitives |
| `core/authorization_replay.py` | `52c1e3ed706b48e9ffc97f34e6b8b07c7eeed1db` | Bounded in-process single-use replay token set |

### 3.2 Runtime, state and recovery

| Path | Blob SHA | Directly observed |
|---|---|---|
| `core/runtime.py` | `454f90e6b06ca6f013e325640a16d349b18797ae` | NORYXRuntime composition imports ActionGate, policy, security, HYPERSYNTH, offline, memory, state, audit and recovery |
| `core/operational_runtime.py` | `0106879b43b8de90a87a11ca9c361be72ab37072` | Operational subclass binds AgentRuntime and OperationalAgentFabric to NORYXRuntime and injects operational fabric as HYPERSYNTH supervisor |
| `core/hypersynth_runtime.py` | `8df911b42f558274e2e560be66846a2dba4c35e9` | HYPERSYNTH facade constructs policy, recovery, verification, routing and tool dependencies |
| `core/state.py` | `f1dd791359038d799a63852ea850ce7f3d738148` | StateStore optionally writes verified state commits to StateJournal; requires runtime_result verification stage and principal key fingerprint |
| `core/state_journal.py` | `4ea3419cb05a4edbb228966ea2584894197caa83` | SQLite WAL/FULL append-only state journal with replay/tamper digest checks |
| `core/recovery.py` | `226193d08b0b8c57f275125e25b7823886ea163d` | Local recovery state machine and epoch guard |
| `noryx7_runtime/engine.py` | `128e0522cb2234e115ae2b2e770279374a633a4d` | Separate execution engine with scheduler, identity, authorization proof, replay guard, lifecycle, reservation and attestation hooks |
| `noryx7_runtime/state.py` | `444aba1fb92a4bb70ee2ee31b23d3946680bb630` | Separate in-process step journal, signed attestation verification and pre-dispatch reservation |
| `noryx7_runtime/lifecycle.py` | `71d1079f0cf1aa9cd70a097ad2a9e6365dce38b5` | Immutable execution lifecycle with CREATED/RUNNING and terminal states |

### 3.3 Agents, providers, memory and assurance

| Path | Blob SHA | Directly observed |
|---|---|---|
| `core/agent_core.py` | `f9ad4e3e7bc03e03ddcce4df563e551d4226d747` | Local agent cognitive phase model and bounded input/plan contracts |
| `core/agent_fabric.py` | `3704dd7bf66815274cc319c9583c45ae575f3d36` | Identity/skill-bound native fabric; principal authorization callback; sorted candidate selection |
| `core/agent_mesh.py` | `25c9162750708e53742862f9f413fdf5200ca08f` | Role-only mesh selects first lexicographic role match |
| `core/agent_runtime.py` | `c6e0b0edd40fdcfc2264e8dc19ba5ae43b0187da` | Local hosted-agent status and heartbeat registry |
| `core/operational_fabric.py` | `a2f6a46c1fdec47f3fe1f95f6c20f9848673f127` | Operational supervisor/router/live-agent selection and result-admission facade |
| `core/coordination.py` | `c5743872a5b50765db04e4a42739e9ad238ad983` | ActionGate-backed sequential execution; assignment uses first `max_agents` plan steps; consensus requires exact output equality |
| `core/provider_router.py` | `9bd085ddaf660ac53039dd80eb6c822cb9226eba` | Registration-order capability selection and provider dispatch |
| `core/provider_resilience.py` | `a678329d5b29a184a7b26ca9bc71ff0a232df136` | Bounded failover with per-provider/attempt action identifier; retry semantics need indeterminate-effect protection |
| `core/secure_storage.py` | `0fd726f2bad1ff6e133b46c04039ae2c943d350f` | EncryptedRecordStore stores ciphertext in an in-process dictionary |
| `core/secure_memory.py` | `27727ce69802f3ad4f082bf4b9bc4ef013fa7812` | Encrypted memory adapter over the encrypted record store |
| `core/finch.py` | `4de84c583ba41faa6ff169dd7ed28f2306ed1d09` | Bounded observation/relevance/anomaly/hypothesis primitives |
| `core/evaluation.py` | `df35992d09ffb2a9a82e0c1c739b4de3f1b7dd4e` | Local evaluation result accumulator accepting caller-provided pass/score/evidence fields |
| `core/cyber_range.py` | `2896f5b5fc95d7e2653d380fa40c4f0dc772e4be` | Synthetic sandbox-only cyber-range target and symbolic action contract |
| `core/egress.py` | `e50095f8a0265adfcac4812aa06778cece58fe83` | In-process explicit egress allow-list primitive |
| `core/supply_chain.py` | `4cf383541d1623a3fbb9cecd70f4d4dd8cfbb9f5` | Ed25519 signed artifact-manifest digest verification primitive |

### 3.4 JARVIS and polyglot surfaces

| Path | Blob SHA | Directly observed |
|---|---|---|
| `jarvis/runtime_facade.py` | `b1a50f1c8c6566804151f81daf93114205f2afb9` | Facade constructs Request with literal principal_id=`user` |
| `jarvis/core/runtime.py` | `09134dbd587b118f43dfbd07a6c054eddedd1cc8` | JARVIS runtime composes Core ActionGate/identity/verification plus RuntimeEngine and provider paths |
| `noryx-browser/.../NoryxGatewayClient.kt` | `c759625005c13cc706f36aa91160267bff25b8ca` | Android Browser client obtains short-lived session using bootstrap token and client ID |
| `android/.../AudioWakeBridge.kt` | `8aaddb910f122f60df8a8cdce87d0b91a735f87b` | Audio wake bridge interface |
| `services/jarvis-gateway-go/main.go` | `1d9baa84b229ad8056be69f3a0955ead3d1f981e` | Minimal health and body SHA-256 digest handlers |
| `services/jarvis-runtime-rs/src/lib.rs` | `035960c0d08f1db5825f01a78ce314f7055516c0` | Three-field ExecutionEnvelope, serde JSON digest and deny-by-default helper |

## 4. W01–W12 current convergence matrix

The ownership labels below follow the existing W01–W12 model. Findings are source observations or open architecture requirements, not accepted ADR decisions.

| Stream | Current source-backed picture | Convergence gap / next proof | Status |
|---|---|---|---|
| **W01 Identity and authority** | Ed25519 agent identity exists; gateway session HMAC authenticates possession of bootstrap secret and binds a caller-provided client_id | Define one principal model across human, device, agent, service and provider; bind client/device to enrollment, audience, issuer, scopes, policy epoch and revocation; persist replay/revocation state | PARTIAL |
| **W02 Runtime and lifecycle** | Render starts `web.app:app`; web composition creates OperationalNORYXRuntime; separate JARVIS facade and noryx7_runtime RuntimeEngine remain in source | Map every ingress and constructor to a single selected operation coordinator or explicitly bounded adapter; decide whether RuntimeEngine is a library, service or separate plane; no silent runtime merge | PARTIAL |
| **W03 State, memory and recovery** | Core StateStore can use SQLite WAL/FULL; noryx7_runtime journal/reservations are separate in-process structures; secure memory encrypts records into a dictionary backend | One declared authority per aggregate; durable outbox and provider inbox; cross-journal transaction/namespace; memory consent/tenant/retention/tombstone; crash and partition reconciliation | PARTIAL |
| **W04 Agent Fabric** | Native AgentFabric, OperationalAgentFabric/Supervisor, AgentCoordinator, AgentMesh and AgentRuntime have distinct semantics | Canonicalize dispatch and admission; preserve full DAG coverage; define concurrency, lease/fencing, cancellation, fairness, stale result handling and independent-agent provenance | PARTIAL |
| **W05 Provider and resource routing** | ProviderRouter chooses first registered capable provider; ResilientProviderExecutor retries/fails over; ModelFabric is composed in hosted runtime | Separate provider choice from agent choice and placement; bind stable operation/attempt/idempotency; prohibit blind failover after unknown remote effect; durable usage/cost receipts | PARTIAL |
| **W06 NEXUS/FRL and evidence** | Verification and evaluation primitives exist; EvaluationMatrix accepts supplied evidence strings/pass flags; FINCH produces bounded relevance/anomaly hypotheses | Define authenticated evidence custody, semantic entailment, independent verifier provenance, uncertainty calibration, proof formats and admission policy; do not treat scores as truth | PARTIAL |
| **W07 MIRROR WORLD** | CyberRange explicitly restricts targets to synthetic sandbox and symbolic simulation | Define domain-specific model manifests, units, calibration, holdout/independent validation, OOD envelope and non-actuating Reality Bridge; simulation completion is not reality evidence | PARTIAL |
| **W08 Devices, Browser and offline** | Web exposes separate `/api/chat` and `/v1/session`+`/v1/execute`; Android client uses bootstrap/client_id session; JARVIS facade uses literal user principal | Establish ingress parity, enrolled device principal, voice consent/session binding, offline queue durability, remote receipt, rejoin and platform-enforced network lease | PARTIAL |
| **W09 Security and release assurance** | Ed25519 identity/manifest, replay guard, local egress allow-list, recovery epoch and audit primitives exist | External trust/key custody, durable replay/revocation, DNS/IP/socket enforcement, signed provider receipts, SBOM/build provenance, release authorization and independent audit custody | PARTIAL |
| **W10 Specialist assurance** | Skill registry and role/capability routing exist | Skill tags and agent IDs are not qualification; require domain/jurisdiction/standard/unit/method/validity manifests, evidence of competence, reviewer independence and escalation | PARTIAL |
| **W11 Federation and continuity** | Architecture describes node/edge/region/cell and disconnected-by-default leases; source primitives are largely local registries, queues and policy objects | Prove durable distributed broker/store, membership authority, quorum/fencing, residency, RTO/RPO, partition behavior, lease expiry and safe rejoin | PARTIAL |
| **W12 Economy and governance** | W12 has a detailed lifecycle architecture audit; no payment/settlement/impact implementation is established by the source anchors in this pass | Identify concrete ledger/payment/escrow/provider integrations; segregate authorization, custody, settlement, ledger posting, dispute and independent impact evidence | PARTIAL |

## 5. Composition roots and ingress parity

### 5.1 Hosted Python service

The inspected deployment manifest starts `uvicorn web.app:app`. In `web/app.py`:
- `get_runtime()` creates an OpenRouterAdapter, ModelFabric and OperationalNORYXRuntime;
- `get_gateway()` wraps that runtime in RuntimeAdapter and NoryxGateway;
- `/v1/session` issues a signed session token;
- `/v1/execute` validates the bearer session through NoryxGateway and dispatches to RuntimeAdapter;
- `/api/chat` constructs a TaskSpec and calls `runtime.run_hypersynth(task)` directly.

This is an important ingress-parity boundary: the direct chat path does not traverse the same NoryxGateway session path shown for `/v1/execute`. It may have other controls in the runtime; this source inspection does not establish equivalence of caller identity, consent, rate limiting, egress, audit or authorization across the two paths. The parity matrix must compare every control, not just response shape.

### 5.2 Session authority is not full principal enrollment

SessionAuthority signs `client_id`, expiry and nonce using HMAC-SHA256 after bootstrap-token comparison. It does not, in the inspected implementation, resolve client_id to an enrolled human/device principal, bind a device key/attestation, include an explicit audience/scope/issuer/policy epoch, or consult a durable revocation registry. Therefore:
- HMAC validity proves token integrity under the shared signing secret;
- expiry limits lifetime;
- the nonce is present but no durable one-time replay consumption is shown in this gateway path;
- client_id remains a caller-provided label, not a cryptographically enrolled device identity.

The separate Core Ed25519 agent identity registry must not be conflated with end-user/device session identity.

### 5.3 JARVIS and runtime boundary

JarvisFacade currently creates a request principal with literal `user`. JarvisRuntime composes Core and RuntimeEngine components, but this does not automatically make the JARVIS facade's user principal equivalent to an authenticated gateway principal. The source establishes component construction, not one shared external identity authority across Browser, voice, API, JARVIS and agents.

## 6. Cognitive and execution convergence

The current architecture has multiple useful local stage models:
- HYPERSYNTH separates understanding, decomposition, planning, collaboration and runtime execution;
- AgentCore exposes cognitive phases including understanding, planning, authorizing, acting, observing and verifying;
- AgentCoordinator checks child task/result identity and verification;
- RuntimeEngine has a CREATED → RUNNING → terminal lifecycle, scheduler, action envelope, reservation and attestation;
- Core StateStore accepts only a `runtime_result` verification stage with principal key fingerprint.

These are not yet one end-to-end operation protocol. The canonical operation graph must bind all stages to the same immutable operation identity and explicit parent/child attempt identities. Each stage receipt must name the exact input digest, output digest, authority reference, policy/trust epoch, producer and next-stage preconditions.

### 6.1 Scheduling is not concurrent execution

RuntimeEngine deterministically topologically orders steps and iterates through them sequentially. AgentCoordinator also executes assignments in a loop and its `assign` method takes only `plan.steps[:max_agents]`. These implementations do not establish parallel DAG execution or complete handling of plans larger than max_agents. A configured agent capacity of 90 or 1,000 is not evidence that the scheduler can use that many workers concurrently.

### 6.2 Agent paths are not interchangeable

- AgentFabric: identity/skill/principal-authorized native dispatch.
- OperationalAgentFabric: supervisor/router/live-agent path injected as HYPERSYNTH supervisor in OperationalNORYXRuntime.
- AgentCoordinator: bounded assignment, sequential ActionGate execution and exact-output consensus.
- AgentMesh: role-only lookup, deterministic lexicographic first match.
- AgentRuntime: local hosted-agent online status and heartbeat.

These may be useful at different layers, but the canonical owner, call sites, trust semantics and migration/adapter boundaries are not yet fully reconciled. A heartbeat timestamp is not a distributed lease or failure detector. Exact output equality is not a universal evidence consensus rule.

### 6.3 Provider failover and unknown effects

ProviderRouter chooses the first registered capable provider. ResilientProviderExecutor wraps a provider call in an execution attempt and catches failures for failover. The action identifier includes principal/provider/capability/attempt ordinal, but no stable logical operation identifier is visible in that API. A timeout or exception after dispatch cannot prove that a provider did not perform the effect. Blind retry/failover can duplicate externally visible actions.

Required rule: preserve one logical operation ID; issue a new attempt ID for each dispatch; require provider idempotency key or authoritative reconciliation; record UNKNOWN_OUTCOME when effect certainty is absent; block retry until the effect policy resolves the uncertainty.

## 7. State, memory and recovery convergence

There are distinct state mechanisms:
- Core StateStore, optionally backed by SQLite StateJournal;
- noryx7_runtime StateJournal with in-memory reservations and signed attestation entries;
- JARVIS state and audit composition;
- MemoryStore working data;
- EncryptedMemoryStore over EncryptedRecordStore, whose inspected backing records are a process-local dictionary.

SQLite WAL/FULL is a meaningful local durability primitive, but it does not automatically make the second journal, offline queue, memory store, external provider state and federation one transaction. Encrypted in-memory records are encrypted but not durable. The system needs a single declared aggregate/commit authority and an outbox/inbox reconciliation protocol across external effects.

Memory admission must bind:
- source and claim/evidence lineage;
- operation and commit receipt;
- principal/tenant and consent;
- memory purpose, classification and scope;
- retention, deletion, tombstone and correction lineage;
- encryption key ID and rotation/recovery metadata;
- replica and residency policy.

A successful local state commit is not automatically a globally replicated commit, and a committed result is not automatically eligible for long-term memory.

## 8. Cross-language contract convergence

Current Go entry point exposes a health response and computes SHA-256 over an HTTP request body. Rust serializes a small ExecutionEnvelope with serde_json and hashes those bytes. Kotlin Browser speaks the Python gateway's JSON/session interface. Python has richer in-process contracts.

These are different protocol surfaces, not yet one canonical polyglot runtime. A digest endpoint is not a signed operation receipt; serde JSON bytes are not proven byte-identical to Python canonical JSON; Kotlin's JSON payload shape is not proof of common schema validation.

The existing canonical wire protocol audit remains the source of detailed design. This pass requires every adapter to bind:
- schema ID/version and canonicalization profile;
- operation, attempt, causation and correlation IDs;
- issuer, subject, audience and policy/trust epochs;
- payload digest and classification;
- authority and provenance references;
- signature/key ID or explicitly local-only profile;
- idempotency/retry semantics and explicit unknown-outcome behavior.

Shared conformance vectors must cover Unicode, null/omission, numeric boundaries, unknown fields, signatures, audience, expiry/revocation, replay, schema negotiation, oversized payloads, duplicate delivery, cancellation and indeterminate external effects.

## 9. Security, Mirror World, specialist and economic boundaries

### W07/W09 — simulation and security

CyberRange is explicitly a synthetic sandbox with symbolic actions and owner authorization. It is not a live penetration-test framework and its completion status cannot validate a real system. The EgressPolicy source is a local allow-list data structure; it does not by itself prove enforcement at DNS resolution, socket creation, redirects, proxy, VPN, QUIC or operating-system firewall boundaries. SupplyChainVerifier validates a signed artifact manifest/digest against configured trust; this is not by itself an SBOM, reproducible build provenance, signer-role authorization or staged release approval.

### W10 — specialist qualification

AgentSkillRegistry, role routing and declared capabilities are routing metadata. A skill name or selected specialist is not proof of domain qualification. Each specialist manifest must include scope, jurisdiction, standards, units, method, qualification evidence, validity/expiry, conflicts, uncertainty limits, reviewer and escalation policy. High-impact recommendations and verification require independent review.

### W11 — disconnected-by-default and federation

The disconnected-by-default architecture is retained as a target. The current EgressPolicy primitive does not prove that connectivity is disabled at the device/OS/hardware boundary or that a purpose-bound lease is enforced for every egress path. Local heartbeat, process memory queues and replica labels do not establish regional consensus, durable replication or safe rejoin. Connectivity lease expiry blocks new network authority but cannot erase or reverse an already dispatched external effect.

### W12 — economy and public impact

W12 remains governed by its existing financial-ledger lifecycle audit. This source pass does not identify a production ledger/payment/settlement path. Budget reservation, provider usage, payment authorization, settlement, ledger posting, beneficiary validation, dispute, compensation and impact measurement remain distinct capabilities. Activity counts and successful task completion are not proof of financial settlement or net environmental/social impact.

## 10. Normalized cross-stream dependency graph

The critical dependency order is:

1. **W01 identity and authority** supplies principals, issuers, delegation, consent, revocation and trust epochs.
2. **W02 operation lifecycle** binds all ingress to one operation identity and coordinates stage transitions.
3. **W03 state/commit/recovery** owns authoritative state, journal, outbox, memory admission and correction.
4. **W04 agent dispatch** and **W05 provider/resource routing** consume W01/W02 authority and W03 operation lineage.
5. **W06 evidence** consumes outputs from W04/W05 and independent source/verification custody.
6. **W07 simulation** consumes W06 evidence and domain-calibrated models but cannot actuate production state.
7. **W08 surfaces/offline** bind device consent and network presence to W01/W02/W03.
8. **W09 security/release** independently constrains every stream's trust, egress, keys, receipts and deployment.
9. **W10 specialist assurance** depends on W06/W09 qualification evidence and independent review.
10. **W11 federation** coordinates W01/W02/W03/W04/W05/W08/W09 across failure domains.
11. **W12 economy/governance** consumes verified W03 outcomes, W06 evidence and W09 trust while maintaining independent authority.

A dependency cycle or duplicate capability is not resolved by assigning it to multiple owners. Every capability has one accountable primary owner; contributing streams are consumers or reviewers. A shared implementation may serve several owners only through explicit contracts and authority boundaries.

## 11. Consolidated blockers and closure evidence

| Blocker | Primary owner(s) | Required architecture evidence |
|---|---|---|
| End-user/device principal binding and ingress parity | W01/W02/W08 | Principal/issuer matrix, enrollment protocol, route-control parity matrix, revocation and audience profile |
| Runtime composition and duplicate execution authorities | W02/W03/W08 | Constructor/registration/caller graph for all roots; chosen canonical coordinator; adapter and migration table |
| State/journal/outbox ownership | W03/W09/W11 | Store inventory, writer/reader graph, namespace authority, atomicity model, crash/partition matrix |
| Agent DAG coverage and leases | W04/W05/W09/W11 | Complete task-to-worker coverage, concurrency model, lease/fencing/cancel/fairness and stale-result rules |
| Provider retry/effect certainty | W02/W05/W03/W09 | Stable operation ID, per-attempt ID, idempotency, provider receipt and UNKNOWN_OUTCOME reconciliation |
| Evidence and semantic verification | W06/W07/W09/W10 | Evidence custody graph, verifier independence, proof/semantic criteria, calibration and OOD tests specified |
| Offline and network lease | W01/W03/W08/W09/W11 | Durable outbox/inbox, signed remote commit receipt, OS-level egress enforcement and safe rejoin |
| Cross-language interoperability | W02/W05/W08/W09 | One schema catalog, canonicalization vectors, compatibility negotiation and error mapping |
| Specialist qualification | W06/W09/W10 | Domain manifest and independent qualification/expiry/reviewer matrix |
| Ledger, settlement and impact | W03/W06/W09/W12 | Executable-vs-planned map, authority segregation, double-entry/reconciliation, dispute and independent outcome proof |
| Architecture closure and release | All W01–W12 | Every capability owner, contract, dependency, failure mode, decision and reproducible acceptance evidence |

## 12. Next architecture-only execution plan — all streams in parallel

**Pass A — exhaustive population**
- Enumerate every registered component, constructor, factory, dependency-injection binding, route handler, CLI/worker entrypoint, test fixture, store, reader, writer and external adapter.
- Bind every occurrence to exact source path, symbol, blob SHA, inspected commit and evidence scope.
- Mark uninspected occurrences UNKNOWN; never convert a missing search result to ABSENT.

**Pass B — authority and state graph**
- Trace human/device/agent/service/provider identities through every ingress and delegation edge.
- Trace each state aggregate from creation through commit, memory promotion, replica, correction, deletion and recovery.
- Identify all parallel journals and decide whether they are separate bounded authorities or adapters to one authority.

**Pass C — semantic contract reconciliation**
- Compare existing schemas and ADRs field-by-field; classify equivalent, compatible, conflicting, superseded candidate or unknown.
- Resolve operation/attempt/effect/verification/commit identities and their signatures.
- Produce common Python/Kotlin/Go/Rust fixture catalog and adapter conformance obligations.

**Pass D — distributed and domain closure**
- Map node membership, network leases, egress enforcement, replica health, quorum, fencing, residency, RTO/RPO and rejoin.
- Bind specialist/domain models to qualification, calibration and independent evidence.
- Map W12 economic capabilities to concrete code or explicitly mark them architecture-only/external.

**Pass E — architecture decision and freeze preparation**
- Deduplicate gaps by invariant, failure mode, authority boundary and acceptance evidence while preserving every source occurrence.
- Reconcile existing ADR-CAP, ADR-LC, ADR-OP, ADR-OWN, ADR-ING, ADR-FED, ADR-KG and B-series entries without creating duplicate decision authorities.
- Require explicit decision owners and accepted residual risks. Freeze and integration remain separate approvals.

## 13. Explicit non-claims and disposition

- This is a bounded current-HEAD source reconciliation, not exhaustive call-site proof.
- No tests, builds, CI, benchmarks, fault injection, external provider calls or deployment checks were run in this pass.
- Source paths and local primitives do not prove composition, external authority, distributed persistence or production enforcement.
- No new ADR series is introduced; existing decisions remain subject to their own owners and statuses.
- No runtime, test, dependency, workflow, deployment or frozen-baseline file is changed by this document.
- W01–W12 remain **PARTIAL**. No stream is DECIDED, FROZEN or OPERATIONALLY VERIFIED by this pass.
- PR #212 remains a draft and unmerged. The 2026-09-06 frozen baseline is untouched.

**Disposition: CURRENT-HEAD SOURCE RECONCILIATION / ARCHITECTURE-ONLY / W01–W12 PARTIAL / INTEGRATION NOT AUTHORIZED.**


## Addendum — offline outbox, context isolation, provider effects and audit custody (2026-12-01; inspected HEAD 9f06235f4ffb65550f746f05e13c337a76559420)

This addendum narrows earlier bounded findings against the current PR head. It does not create a new architecture authority or change W01–W12 status.

### Additional exact source anchors

| Path | Blob SHA | Direct observation |
|---|---|---|
| `core/offline.py` | `6d0c5a76134fa679279406da1a514e628240debd` | OfflineSyncQueue stores encrypted envelopes in a process-local dict; OfflineRuntime acknowledges/removes the queued record in a broad exception handler after execute/verify/commit/recovery failures |
| `core/context.py` | `cb144c19ac92c1526c548889b716abdb87b49b62` | ContextManager.build accepts execution_id but _memory_values calls memory.list() without it; memory exceptions become empty context |
| `core/memory.py` | `1fc3ca97ab6239d045964b55c3d13f2fc7e6d9cd` | MemoryStore.list supports execution_id filtering; current MemoryStore is process-local |
| `core/provider_execution.py` | `93e63c085321e2b4413dbcf4878a4c4f6a82953e` | ProviderExecutionGateway routes through ExecutionFabric, but action_id is deterministic from principal/provider/capability and has no logical operation/attempt identity |
| `core/provider_resilience.py` | `a678329d5b29a184a7b26ca9bc71ff0a232df136` | ResilientProviderExecutor retries on generic exceptions with per-provider attempt ordinal; no stable logical operation/idempotency receipt is exposed in this API |
| `core/provider_router.py` | `9bd085ddaf660ac53039dd80eb6c822cb9226eba` | Registration-order provider selection; direct execute catches generic exceptions and tries another provider |
| `core/secure_storage.py` | `0fd726f2bad1ff6e133b46c04039ae2c943d350f` | EncryptedRecordStore retains ciphertext in process-local dict; snapshot_ciphertext is a backend handoff, not persistence |
| `core/secure_memory.py` | `27727ce69802f3ad4f082bf4b9bc4ef013fa7812` | EncryptedMemoryStore serializes MemoryItem and delegates to EncryptedRecordStore; current backing remains in-memory |
| `core/audit.py` | `61deb17b4e9afba8b2b5a582de79d8089d3b51b8` | AuditLog maintains events/digests in process-local lists; authenticated HMAC checkpoint can be created/verified through KeyProvider |
| `core/key_lifecycle.py` | `9cdb83a93dc75df6b1fc9041f75894cf960328a5` | KeyLifecycle tracks ACTIVE/RETIRING/REVOKED metadata locally; ExternalKeyBoundary is an interface for external KMS/HSM |
| `core/http_provider.py` | `d40c9e4ffb9c830dc3307fe8a9b4c7bcf34c307f` | HTTPS by default, redirects rejected, bounded timeout/response; DNS/IP/socket-level egress enforcement is not demonstrated here |
| `core/tool_protocol.py` | `1c529fbbf5352469be8ab6633edc48113da8a3bf` | ToolSpec/ToolResult registry and caller-supplied authorization callback; provenance is a text field |
| `core/verification.py` | `ca80253776bd66a1c0ff4ef32f019c85bf510927` | Structural task/output verification helpers; semantic/domain truth remains a separate proof obligation |
| `core/evaluation_campaign.py` | `44db107096abf02f0cde62ba0393f87eda465753` | Deterministic generated cases and holdout manifest; not an authenticated external evaluator or proof that results were executed |
| `core/execution_trace.py` | `19396327126a6e9692c71adbb77417adf4015ca1` | Per-execution in-memory hash-chain trace |

### Critical offline effect-certainty finding

OfflineRuntime enqueues an encrypted outbox record, then runs the caller-supplied execution, verifies its result and calls the commit callback under the recovery epoch guard. Its broad exception handler acknowledges/removes the outbox entry for any exception, including one raised by the commit callback or recovery wrapper after the effect may already have occurred. The state changes to RECOVERY, but queue removal loses the operation evidence needed to determine whether the effect happened.

Required state machine: PREPARED → DISPATCHED → VERIFIED → COMMIT_PENDING → COMMITTED → SYNC_PENDING → REMOTE_ACKNOWLEDGED, with a durable UNKNOWN_OUTCOME branch. Never delete the outbox entry merely because an exception occurred after dispatch. Only an authenticated reconciliation/commit receipt or explicit proof of non-dispatch may resolve uncertainty. Queue acknowledgement must bind remote receipt ID, payload digest, operation ID and committed state version.

### Context isolation finding

ContextManager.build validates and accepts execution_id but does not pass it to _memory_values; _memory_values calls memory.list() without execution_id, then filters only by source == task_id. MemoryStore itself supports execution_id filtering. Thus context hydration does not enforce the execution isolation available in the storage API. It also swallows every memory exception and returns an empty tuple, making degraded/unavailable memory indistinguishable from a legitimate no-memory result.

Required contract: propagate execution_id to the memory query when present; define explicit task-level/shared-memory policy when absent; distinguish EMPTY from UNAVAILABLE/DEGRADED; record provenance and scope for every hydrated item; test two executions with the same task/source and different memory records.

### Provider idempotency distinction

ProviderExecutionGateway and ResilientProviderExecutor are separate paths. ProviderExecutionGateway's action ID is deterministic across repeated calls for the same principal/provider/capability and lacks caller-supplied logical operation and attempt IDs. ResilientProviderExecutor includes an attempt ordinal but does not expose a stable logical operation identity or provider-side idempotency receipt. ProviderRouter direct execute also fails over on generic exceptions. A timeout/transport exception cannot distinguish a pre-dispatch failure from a remote effect followed by a lost response.

Required contract: immutable operation_id and idempotency_key supplied by caller; unique attempt_id per dispatch; provider adapter carries both; authenticated effect receipt returns operation/attempt/provider/effect state; indeterminate dispatch enters UNKNOWN_OUTCOME and is not retried until reconciled. Policy denial remains terminal and never triggers failover.

### Audit/key custody distinction

AuditLog's hash chain and HMAC checkpoint are integrity primitives, but event/digest lists are in process memory. Checkpoint creation is not durable external anchoring: KeyProvider can supply a key, but this source does not establish immutable remote storage, trusted timestamping, append-only external custody or independent checkpoint retrieval. KeyLifecycle is metadata-only; it does not implement KMS/HSM key custody, durable distributed revocation or trust epoch propagation.

### Test evidence boundary

The inspected provider-resilience test asserts failover after a generic exception and successful authorization denial. It does not model a provider that commits an effect and then times out, nor assert no duplicate side effect after failover. The inspected ContextBoundaryTests cover deep-copy isolation and version increments, not execution_id propagation or degraded-memory signaling. These are test-coverage observations from inspected files only; no tests were run in this pass.

### W01–W12 impact

- W01/W03/W08/W11: offline queue removal after ambiguous commit; durable outbox and remote receipt reconciliation remain blockers.
- W02/W03/W06: memory hydration scope and failure-state provenance must be part of the cognitive context contract.
- W03/W05/W09/W11: provider operation identity, retry idempotency and effect receipts are not closed.
- W03/W09/W11: audit-chain integrity, external checkpoint custody, key lifecycle metadata and durable revocation remain distinct.
- W06/W07/W10: structural verification and generated evaluation cases do not establish semantic truth or qualified domain review.

All observations are scoped to these source anchors at the stated HEAD. W01–W12 remain PARTIAL. No code/tests/workflows/dependencies/deployment were changed; no test or CI result is claimed.
