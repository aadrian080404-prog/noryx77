# NORYX7 Canonical Component Ownership, Dependency and Authority Registry

**Status:** architecture proposal; inventory is intentionally bounded and partially populated  
**Scope:** W01–W12, cross-plane composition, authority, dependency and lifecycle ownership  
**Phase:** architecture-only; no runtime, tests, workflows, deployment or configuration changes  
**Branch:** `architecture/system-wide-closure-mirror-world-2026-11-21`

## 1. Purpose

This registry defines how NORYX7 identifies a component, assigns its logical and technical owners, records its composition roots and authorities, and exposes dependencies without confusing source-code proximity with operational control.

It is a governance and integration contract. It does not assert that the described services, issuers, distributed authorities, schedulers or receipts already exist. Existing source paths are evidence anchors, not proof of global deployment or operational completeness.

## 2. Normative ownership vocabulary

Every component record MUST distinguish the following roles. One organization or process may hold multiple roles only when the separation is explicit and the resulting risk is accepted through an ADR.

| Role | Meaning | Must not be inferred from |
|---|---|---|
| Domain owner | Accountable workstream for semantics, invariants and lifecycle | Import graph or directory name |
| Source owner | Maintainer responsible for a code/document artifact | Runtime authority |
| Composition root | Explicit boundary that constructs and binds collaborating instances | A module that merely imports them |
| State authority | Sole writer or quorum-defined authority for a named aggregate | Cache, replica or local journal |
| Issuer authority | Principal authorized to issue a typed credential, decision, grant or receipt | Possession of a signing key alone |
| Policy authority | Authority that publishes and versions policy | Executor or provider |
| Operational operator | Entity operating a deployment, node, region or service | Domain ownership |
| Independent verifier | Verifier whose trust/failure domain is sufficiently separate for the claim | A second call to the same implementation |

**Ownership is not authority.** A workstream may own a component's design without being entitled to authorize an action or commit its state.

## 3. Canonical component record

Each registered component MUST have a stable `component_id` and the following fields. Unknown values are explicit (`UNASSIGNED`, `UNKNOWN`, `NOT_ESTABLISHED`), never silently inferred.

| Field | Requirement |
|---|---|
| `component_id` | Immutable namespaced identifier |
| `canonical_name` | Human-readable name and bounded responsibility |
| `owning_workstream` | One primary W01–W12 owner; additional streams are consumers/contributors |
| `domain_owner` | Accountable role or governance body |
| `source_owner` | Repository/path maintainer, when known |
| `source_anchors` | Exact path and symbol; snapshot/commit required for audit claims |
| `composition_roots` | Explicit constructors/binders; distinguish local, hosted, device and federated roots |
| `state_authority` | Aggregate, writer/quorum, epoch/version and recovery authority |
| `issuer_roles` | Typed records it may issue; key custody and delegation reference |
| `policy_authority` | Policy publisher, version and effective-time rules |
| `interfaces` | Versioned contracts, schemas and transport bindings |
| `upstream_dependencies` | Required components and minimum contract versions |
| `downstream_consumers` | Known consumers; not an exhaustive usage claim unless callsites audited |
| `trust_boundary` | Principals, secrets, data classification and external boundary |
| `deployment_scope` | Process/device/edge/region/cloud/federation; actual status separately stated |
| `lifecycle_owner` | Provision, rotate, suspend, revoke, retire and recovery owner |
| `failure_contract` | Fail-closed/open rule, degraded mode, timeout and reconciliation |
| `evidence_status` | PROPOSED / SOURCE_OBSERVED / COMPOSED / INTEGRATION_VERIFIED / OPERATIONALLY_VERIFIED |
| `evidence_refs` | Immutable commit, source path, test/evidence receipt and verifier identity |
| `adr_refs` | Decisions governing conflicts or deviations |
| `record_version` | Registry schema and component record version |

A component MUST NOT be marked `COMPOSED` because its classes exist or because a unit test instantiates it. Composition evidence must identify the actual root, the bound instances, and the ingress paths that reach it. `OPERATIONALLY_VERIFIED` additionally requires runtime evidence from the claimed deployment scope.

## 4. Workstream ownership map

The table assigns primary design accountability, not unilateral authority over other streams.

| Stream | Canonical responsibility | Principal dependencies | Authority boundary |
|---|---|---|---|
| W01 Identity / trust / authorization | Principal, device, agent identity; enrollment; consent; delegation; capability and revocation | W09 trust roots; W02 admission; W08 device presence | Issues identity and authorization records only within explicit issuer scope |
| W02 Runtime / orchestration | Canonical operation lifecycle, composition roots, dispatch and commit coordination | W01 admission; W05 routing; W06 verification; W09 audit | Coordinates execution; cannot self-authorize or self-certify its effects |
| W03 Memory / state / recovery | State aggregates, provenance, promotion, replication, recovery and rejoin | W01 authority; W02 lifecycle; W06 evidence; W09 integrity; W11 topology | Owns memory/state semantics; writes only under aggregate authority |
| W04 Agent fabric | Agent identity binding, qualification, scheduling, leases, coordination and concurrency | W01 credentials; W02 runtime; W05 capacity; W06 evaluation; W09 isolation; W11 placement | Agent registration is not admission, qualification or execution authority |
| W05 Routing / providers / resources | Model/tool/provider selection, resource reservation, locality and egress | W01 capability; W02 dispatch; W09 policy; W11 capacity | Routes only authorized requests; provider output is untrusted input |
| W06 NEXUS / FRL / evidence / reasoning / evaluation | Branching reasoning, evidence graphs, falsification, semantic verification and calibration | W01 provenance; W02 task lifecycle; W03 history; W07 simulation; W09 evidence integrity | Verifies bounded claims; does not issue authorization or commit state |
| W07 MIRROR WORLD / simulation / Reality Bridge | World models, simulation, synthetic/observed distinction and controlled transition to reality | W01 scope; W02 orchestration; W06 evidence; W09 cyber range; W10 domain models | Simulation receipts never imply real-world effects |
| W08 Surfaces / devices / browser / offline | Device substrate, user surfaces, network presence leases, local policy and offline continuity | W01 device identity; W02 operation protocol; W03 state; W05 egress; W09 security; W11 sync | Device consent and local safety constraints remain enforceable at the edge |
| W09 Security / crypto / audit / release | Trust roots, key lifecycle, secure bootstrapping, audit, incident and release assurance | All streams consume its contracts; W01 owns principal semantics | Security assurance is independent of the component being assessed |
| W10 Specialist / domain intelligence | Domain-specific models, constraints, qualification and specialist evidence | W01 scopes; W04 qualification; W06 verification; W07 simulation; W12 domain rules | Expertise/skill claims require qualification evidence and bounded scope |
| W11 Global distribution / operations | Federation, regions, cells, placement, capacity, time, continuity and operator control | W01 trust; W02 composition; W03 replication; W04 leases; W05 capacity; W08 connectivity; W09 assurance | Operators control infrastructure, not user intent or domain truth |
| W12 Economy / governance / impact | Financial ledger, settlement, marketplace, governance and impact claims | W01 principals/consent; W02 lifecycle; W03 records; W06 evidence; W09 audit; W11 operations | Financial and governance issuers are segregated; impact claims require independent evidence |

## 5. Cross-plane canonical component families

This is a bounded initial registry of architectural families. It is not a complete source inventory.

| Component family | Primary owner | Composition / state boundary | Issuer or verifier boundary | Key dependencies |
|---|---|---|---|---|
| Principal & Device Identity | W01 | Identity authority; enrolled principal/device records | Credential issuer; independent revocation authority | W09 trust roots; W08 enrollment |
| Consent & Delegation | W01 | Consent/delegation aggregate | Consent issuer; attenuated grant issuer | Identity; policy; audit |
| Policy Decision & Capability Admission | W01 (policy semantics), W02 (admission integration) | Policy authority separate from runtime admission | Policy decision issuer; admission receipt issuer | Identity; capability; runtime |
| Canonical Operation Coordinator | W02 | Composition root for operation lifecycle | No authority to fabricate provider effect or verification receipt | W01, W05, W06, W09 |
| Effect Adapter / Provider Boundary | W05 | Provider-specific adapter; external effect remains provider-owned | Provider receipt plus independent reconciliation | W02 dispatch; W09 egress |
| State Aggregate & Committer | W03 | Aggregate-specific writer/quorum and epoch | State commit receipt issuer | W01 authority; W02 lifecycle; W09 integrity |
| Memory Admission & Promotion | W03 | Memory claim/evidence graph and promotion policy | Evidence-backed memory admission receipt | W06 verification; W01 provenance; W09 |
| Agent Admission / Lease / Scheduler | W04 | Fleet scheduler and lease authority | Qualification issuer separate from lease issuer | W01; W05; W11 |
| Resource Reservation & Routing | W05 | Reservation authority scoped to resource pool | Reservation issuer; provider output is not trusted proof | W02; W04; W09; W11 |
| Evidence Graph & Semantic Verifier | W06 | Evidence lineage and verifier composition | Verifier attestation; independence constraints | W01 provenance; W03 history; W07 |
| Simulation Environment & Reality Bridge | W07 | Isolated simulation root; explicit transition boundary | Simulation receipt distinct from real effect receipt | W02; W06; W09; W10 |
| Device Presence & Network Lease | W08 | Device-local presence controller; lease authority | Device-signed presence/egress receipt | W01; W05; W09; W11 |
| Trust Root / Key Lifecycle / Audit Anchor | W09 | Root governance, key custody, durable audit anchor | Key issuer, revoker, auditor are segregated | W01–W12 |
| Specialist Qualification Registry | W10 | Qualification authority and domain scope | Qualification attestation issuer | W04; W06; W07 |
| Federation / Region / Time Authority | W11 | Region/cell membership, placement, temporal authority | Membership, placement and time attestations | W01; W03; W04; W05; W09 |
| Ledger / Settlement / Governance | W12 | Ledger aggregate and settlement state authority | Posting, settlement and governance decision issuers | W01; W02; W03; W06; W09; W11 |

## 6. Dependency direction and cycle control

1. Dependencies are directed from consumer to prerequisite. A dependency edge MUST name the required contract, minimum version, criticality and degraded behavior.
2. A component MUST NOT depend on a downstream receipt that it is itself responsible for issuing.
3. Authorization precedes dispatch; dispatch precedes provider effect; provider effect precedes independent verification; verification precedes state commit; commit precedes memory promotion.
4. Audit records are emitted throughout the lifecycle but audit anchoring MUST NOT be used as a substitute for authorization, verification or commit.
5. Federation distributes and reconciles authority; it does not erase domain-specific ownership or create a universal superuser.
6. Cross-stream cycles are resolved by extracting a narrow contract or assigning an explicit coordinator. They are not resolved by granting all participants mutual write authority.
7. Every strongly connected dependency cluster requires an ADR describing why the cycle is unavoidable, the protocol that breaks runtime deadlock, and the authority that resolves disagreement.

## 7. Single-writer and multi-authority rules

- Every mutable aggregate has one logical writer or an explicitly defined quorum protocol. Replicas and caches are not writers by implication.
- Authority is typed: credential, consent, policy, admission, delegation, effect, verification, commit, sync, audit, incident, recovery, simulation, qualification, ledger, settlement and governance authorities are not interchangeable.
- A signing key proves control of a key, not entitlement to issue every record type. Issuer role, scope, epoch, validity, delegation and revocation status MUST be checked.
- The same component MUST NOT both create an external effect and be the sole independent verifier of that effect.
- A runtime coordinator MUST NOT manufacture a successful effect receipt from a local return value, type name, digest or transport acknowledgement.
- Unknown outcomes remain UNKNOWN_PENDING_RECONCILIATION. They MUST NOT be silently converted into failure or success.
- Memory promotion requires a committed, provenance-bound claim and its admissible verification evidence. A plan, model response or simulation output alone is insufficient.
- Recovery authority MUST be separate from ordinary execution authority and MUST produce a traceable recovery decision and post-recovery reconciliation evidence.

## 8. Composition-root register and ingress parity

Each deployment scope MUST declare its composition root(s), including:
- hosted API and gateway;
- local runtime and offline runtime;
- browser and device surfaces;
- agent workers and specialist runtimes;
- regional/federated control planes;
- simulation/cyber-range environments;
- financial/ledger and governance services.

For each ingress, record the path from authenticated principal and request envelope to policy decision, operation coordinator, resource/provider adapter, verifier, state committer, memory admission and audit sink. Two ingress paths are not equivalent merely because they share a library or adapter.

A parity claim requires an ingress matrix with:
- principal binding and session/device proof;
- consent, policy and capability evaluation;
- canonical request and idempotency key;
- dispatch and reservation semantics;
- effect receipt provenance;
- independent verification;
- commit and memory-promotion semantics;
- audit and incident behavior;
- cancellation, timeout, replay and unknown-outcome reconciliation.

## 9. Lifecycle and ownership transfer

Provisioning, rotation, suspension, revocation, migration, ownership transfer, recovery and retirement are separate lifecycle events. Each event MUST specify:
- initiating authority and permitted principal;
- preconditions and quorum, if applicable;
- monotonic epoch/version change;
- affected credentials, leases, capabilities, replicas and caches;
- propagation and freshness bounds;
- behavior during partitions or stale authority;
- receipt(s) emitted and their issuer;
- reconciliation and rollback/compensation semantics.

Ownership transfer MUST be atomic at the authority boundary or use a documented handoff protocol. The old owner MUST lose write/issue authority after the handoff's effective epoch; merely changing a registry label is insufficient.

## 10. Failure and degraded-mode contract

| Condition | Required behavior |
|---|---|
| Authority issuer unavailable | Fail closed for new privileged operations; allow only explicitly pre-authorized bounded offline actions |
| Revocation freshness unknown | Deny or quarantine operations whose safety depends on current revocation |
| Dependency contract mismatch | Reject admission; do not silently coerce schemas |
| Scheduler lease expires | Fence the worker; stale worker output cannot commit |
| Provider outcome ambiguous | Hold operation in reconciliation state; query provider or independent evidence |
| Verifier unavailable | Do not mark the claim verified; retain pending evidence |
| State quorum unavailable | Do not claim globally committed state; retain local tentative state distinctly |
| Audit anchor unavailable | Apply declared bounded buffer policy; high-risk actions may be blocked |
| Federation partition | Preserve local sovereignty and scoped operation; prohibit conflicting global commits |
| Recovery authority contested | Freeze irreversible transitions pending independent resolution |

## 11. Source anchors and evidence discipline

Existing implementation evidence must be recorded with exact commit SHA, path, symbol and inspected behavior. The following known anchors are illustrative and bounded to previously inspected source snapshots:

- `core/system_fabric.py`: local shared-instance composition invariant; not proof of global federation.
- `core/agent_fabric.py`: local registration ceiling; not proof of active distributed worker concurrency.
- `core/coordination.py`: bounded sequential coordination; not proof of parallel fleet scheduling.
- `core/agent_mesh.py`: local agent selection; not proof of capacity/fairness/locality scheduling.
- `core/resource_router.py`: static DEVICE/EDGE/CLOUD selection; not live reservation proof.
- `core/identity.py`: local identity/trust primitives; not distributed revocation freshness.
- `core/state_journal.py`: local SQLite journal; not distributed causal merge.
- `core/memory.py`: bounded local memory; not global evidence-backed memory authority.
- `noryx7_runtime/engine.py`: bounded execution lifecycle; its presence does not establish parity across all ingress surfaces.
- `ecosystem/global_fabric.py` and `ecosystem/global_scale.py`: in-process metadata/placement primitives; not durable global services.
- `gateway/auth.py`: session binding primitive; not complete enrollment, identity or global revocation.
- `web/app.py`: hosted API composition; each route still requires explicit ingress parity evidence.
- `jarvis/core/runtime.py`: separate JARVIS composition root; shared package availability does not prove shared runtime authority.

These anchors MUST be rechecked against the current source snapshot before any implementation or integration claim. This document does not mark any listed family as operationally verified.

## 12. Initial ownership decisions (proposed ADRs)

| ADR | Decision to ratify | Accountable stream(s) | Blocking question |
|---|---|---|---|
| ADR-OWN-001 | One canonical component ID and immutable ownership history | W01, W09, W11 | Which governance authority approves transfers and disputes? |
| ADR-OWN-002 | One writer/quorum per mutable aggregate | W03, W11, W12 | Which aggregates require global serialization versus regional ownership? |
| ADR-OWN-003 | Typed issuer roles and no key-implies-authority rule | W01, W09 | Which trust roots and issuer delegations are external? |
| ADR-OWN-004 | Composition roots declared per ingress and deployment scope | W02, W08, W11 | Which roots are canonical versus compatibility adapters? |
| ADR-OWN-005 | Independent verifier/failure-domain requirements by claim risk | W06, W09, W10 | What qualifies as independent for each domain? |
| ADR-OWN-006 | Worker leases, fencing tokens and scheduler ownership | W04, W05, W11 | Which control plane owns lease epochs during partitions? |
| ADR-OWN-007 | Unknown provider outcomes require reconciliation | W02, W05, W12 | Which providers expose queryable idempotency/effect receipts? |
| ADR-OWN-008 | Memory promotion only after committed evidence-backed claims | W03, W06 | Which claim classes require multi-source corroboration? |
| ADR-OWN-009 | Offline/device sovereignty with bounded presence and revocation freshness | W01, W08, W11 | What is the maximum acceptable offline authority window? |
| ADR-OWN-010 | Financial posting, settlement and governance issuers are segregated | W09, W12 | What independent controls and dispute process are mandatory? |

These are proposed decisions, not ratified governance resolutions. No ADR is considered closed until its decision, rationale, alternatives, consequences, owner and required evidence are recorded in the decision backlog.

## 13. Architecture completion gates

A workstream may move from PARTIAL to ARCHITECTURE_DEFINED only when:
1. all in-scope component families have stable IDs and named owners;
2. source ownership and logical/domain ownership are separated;
3. composition roots and ingress paths are enumerated;
4. dependency edges are versioned and cycle-checked;
5. state and issuer authorities are assigned or explicitly marked unresolved;
6. lifecycle, revocation, recovery and failure contracts exist;
7. all cross-stream conflicts have ADRs or explicit unresolved blockers;
8. the closure index, traceability ledger, gap register and workstream register agree.

Implementation, integration and operational verification remain separate gates and are not implied by architectural definition.

## 14. Current disposition

- This registry establishes a common schema and initial ownership proposal across W01–W12.
- The component-family inventory is bounded, not exhaustive.
- Detailed per-component population, exhaustive callsite inventory, dependency graph extraction and ADR ratification remain open.
- W01–W12 remain **PARTIAL**.
- No runtime behavior, active agent concurrency, distributed authority, external receipt issuer or global deployment is newly claimed as implemented or verified.
- Architecture-only scope remains in force.


## Current-head authority and dependency registry delta — 2026-12-01

The current-head convergence document adds source-backed composition and authority edges without changing primary ownership: Render → `web.app` → OperationalNORYXRuntime; `/api/chat` direct HYPERSYNTH ingress vs gateway-session `/v1/execute`; caller-provided client_id vs Core Ed25519 agent identity; Core SQLite StateStore vs RuntimeEngine process-local StateJournal; native AgentFabric vs OperationalAgentFabric vs AgentCoordinator vs AgentMesh vs AgentRuntime; ProviderRouter/ResilientProviderExecutor vs agent selection; local egress/memory stores vs federation requirements. These are separate components until a contract and migration decision explicitly unifies them. No composition root, issuer, state owner or ADR is silently promoted. W01–W12 remain PARTIAL.


## 2026-12-01 — Offline, context and provider effect ownership refinement

- OfflineSyncQueue is a local encrypted staging/outbox primitive, not a durable commit authority. W03 owns persistence/acknowledgement; W01/W08 bind principal and device identity; W11 owns replicated rejoin; W09 owns authenticated remote receipts.
- ContextManager is a cognitive context assembler, not a memory authority. W02 owns context lifecycle; W03 owns memory scope/retention; W06 owns source/evidence lineage. execution_id propagation and explicit unavailable/degraded states are required.
- ProviderExecutionGateway/ResilientProviderExecutor are execution adapters, not operation authorities. W02 owns operation identity; W05 owns routing/attempt semantics; W03 owns effect reconciliation/outbox; W09 owns provider receipt authenticity.
- AuditLog and KeyLifecycle are local integrity/metadata primitives, not external audit or key-custody authorities. W09 owns external trust/key boundaries; W11 owns replicated durable custody.

No local adapter is promoted to global owner. Exact source evidence and bounded findings are in the current-head convergence addendum. W01–W12 remain PARTIAL.
