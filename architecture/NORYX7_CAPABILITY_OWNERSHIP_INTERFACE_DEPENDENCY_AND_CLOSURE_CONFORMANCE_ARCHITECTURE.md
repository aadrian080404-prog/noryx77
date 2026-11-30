# NORYX7 — Capability Ownership, Interface, Dependency and Closure Conformance Architecture

**Status:** architecture proposal; not implementation or operational certification  
**Scope:** W01–W12, all 18 canonical planes, cross-language and cross-surface capability closure  
**Mode:** architecture-only; no runtime, tests, workflows, dependencies, deployment, or frozen baseline changed  
**Snapshot reviewed:** branch head `918b79c9e5aed9a8ec2146d1510a6fceded6a85f`

## 1. Purpose

This document defines how NORYX7 establishes that every intended capability has (a) one accountable logical owner, (b) an explicit contract, (c) declared dependencies and trust boundaries, (d) a realization state, and (e) objective closure evidence. It does not duplicate the detailed lifecycle, authority, federation, evidence, or recovery specifications. It supplies the conformance layer that connects them and prevents a design document, source symbol, registered agent, or passing unit test from being mistaken for an integrated capability.

The architecture must be complete before the integration and comprehensive verification phase begins. Completion means every required capability is mapped and its contracts are mutually consistent; it does not mean every capability is already implemented.

## 2. Normative vocabulary and evidence levels

Each capability record MUST carry one of these non-interchangeable realization states:

- **CONCEPT_ONLY** — stated in product/architecture intent; no source realization located.
- **CONTRACT_DEFINED** — inputs, outputs, authority, errors and invariants specified.
- **SOURCE_PRESENT** — implementation symbols exist at a reviewed snapshot.
- **LOCALLY_COMPOSED** — dependencies are wired within one composition root.
- **CROSS_SURFACE_BOUND** — required ingress/surface paths use the same compatible contract and authority semantics.
- **PERSISTENCE_BOUND** — authoritative state and recovery semantics are durable within the declared failure model.
- **INTEGRATION_VERIFIED** — end-to-end integration evidence exists for the declared scope.
- **OPERATIONALLY_QUALIFIED** — deployment, security, performance, recovery and domain qualification evidence meets approved thresholds.
- **RETIRED / SUPERSEDED** — capability no longer active; replacement and migration are explicit.

A source file proves SOURCE_PRESENT only. A constructor proves a local composition fact only. A test proves only its tested proposition and fixture scope. A CI success is not domain qualification. A model/provider response, agent registration, simulation output or boolean `verified` field is not independent proof.

## 3. Canonical capability record

Every capability is represented by a versioned `CapabilityRecord`:

| Field | Requirement |
|---|---|
| capability_id | Stable, immutable identifier |
| canonical_name / purpose | One unambiguous responsibility |
| owning_workstream | Exactly one accountable W01–W12 owner |
| logical_owner_role | Role accountable for semantics and lifecycle |
| source_owners | Paths/symbols implementing the contract; may be multiple |
| composition_roots | Explicit roots that instantiate/bind the capability |
| contract_ids | Versioned input/output/error/invariant contracts |
| authority_roles | Principal, policy, issuer, executor, verifier, committer |
| state_authority | Single writer or explicit quorum/merge rule |
| dependencies | Typed upstream capability IDs and version ranges |
| consumers | Typed downstream capability IDs and surfaces |
| trust_boundary | Data classification, credential boundary, egress and adversary |
| deployment_scope | device, local, edge, regional, cloud, external |
| language_bindings | Canonical wire schema plus language adapters |
| lifecycle_state | Realization state from §2 |
| evidence_refs | Source snapshot, tests, integration receipts, qualification records |
| failure_contract | timeout, unavailable, stale, duplicate, partial, unknown outcome |
| migration_policy | Compatibility window, downgrade and retirement behavior |
| closure_gate | Measurable acceptance predicate |
| last_reviewed_snapshot | Commit/tree and review date |

A capability MAY have multiple source owners, but never ambiguous logical ownership. Composition root, source owner, policy authority, state authority, operator and independent verifier are separate roles and MUST NOT be conflated.

## 4. Capability boundaries and overlap resolution

Two modules that perform similar work are not automatically duplicates. For every overlap, record one relation:

- `SAME_CAPABILITY_IMPLEMENTATION`: interchangeable implementations of one contract;
- `COMPLEMENTARY_STAGE`: distinct sequential stages;
- `ADAPTER_OF`: surface/language adapter around a canonical contract;
- `LEGACY_COMPATIBILITY`: retained migration path;
- `SPECIALIZED_VARIANT`: domain- or risk-specific implementation;
- `DUPLICATE_AUTHORITY`: conflicting authority ownership; closure blocker;
- `UNOWNED_OVERLAP`: unclear responsibility; closure blocker.

Resolution order: identify externally observable responsibility; choose canonical contract; designate logical owner; classify each implementation; define adapter or migration; define deprecation condition. Do not merge modules merely to reduce file count. Do not create two independent writers for the same authoritative state.

## 5. Dependency graph and closure algorithm

The architecture registry is a directed, typed graph. Edge types are `REQUIRES_CONTRACT`, `CALLS`, `AUTHORIZES`, `ISSUES_RECEIPT`, `VERIFIES`, `COMMITS_STATE`, `REPLICATES`, `OBSERVES`, `ADAPTS_PROTOCOL`, and `QUALIFIES`.

For each required capability:
1. Resolve its canonical owner and contract.
2. Resolve every dependency to a capability ID and compatible contract version.
3. Identify composition roots and every ingress that can reach it.
4. Trace authority and state transitions end to end.
5. Declare behavior for missing, stale, revoked, duplicated and indeterminate dependencies.
6. Attach evidence at the strongest level actually demonstrated.
7. Compute blockers from unresolved required edges; never infer closure from graph reachability alone.

Cycles are allowed only when explicitly modelled as bounded feedback loops with termination, versioning and rollback rules. Initialization and authority-bootstrap cycles are blockers unless a root-of-trust protocol breaks them.

## 6. Canonical cross-language contract

Python, Kotlin, Go and Rust implementations MUST consume the same language-neutral schema definitions. The wire contract defines:
- explicit schema and protocol versions;
- canonical field names, types, nullability and enum values;
- deterministic serialization and canonical digest rules;
- integer/time representation and monotonic sequence semantics;
- Unicode normalization policy;
- maximum lengths, nesting, collection sizes and payload bounds;
- unknown-field and unknown-enum behavior;
- error taxonomy and retryability;
- signature domain separation and key identifiers;
- backward/forward compatibility rules.

Language-specific structs/classes are generated or mechanically checked against the schema. Handwritten adapters may translate types but MUST NOT silently weaken validation, authority, error semantics or canonical bytes. Cross-language conformance vectors cover valid, invalid, boundary, Unicode, duplicate, unknown-version and signature cases. No language is considered integrated merely because its entry point compiles.

## 7. Surface parity and ingress composition

The required surface matrix includes hosted web/API, gateway, JARVIS, browser, Android/device, terminal/CLI, offline queue, edge node, regional cell and cloud control plane.

Each surface maps to a canonical `IngressEnvelope` containing:
- request/intent ID and canonical operation ID;
- authenticated principal and device identity (not caller-provided labels alone);
- origin surface, audience, tenant/namespace and session binding;
- requested action, resource scope and risk tier;
- consent, policy context and expiry;
- idempotency key, trace/correlation ID and schema version.

Every ingress MUST reach the same semantic authorization and operation lifecycle, even if its adapter differs. Surface parity means equivalent security decisions and state semantics, not identical UI or transport.

### Snapshot-bounded source observations

At reviewed snapshot `918b79c9e5aed9a8ec2146d1510a6fceded6a85f`:
- `OperationalNORYXRuntime` constructs local AgentRuntime and OperationalAgentFabric, installs Planner into HYPERSYNTH and sets the fabric as supervisor. This is a local composition root, not a distributed scheduler.
- `OperationalAgentFabric.dispatch` selects one agent, runs it synchronously and admits its result. It is not proof of durable leases, concurrent DAG scheduling, or external-effect verification.
- `Planner` creates bounded PlanSteps with dependencies and action/risk labels. Plan representation is not evidence that the executor runs a concurrent dependency graph.
- `HypothesisEngine` derives one hypothesis per plan step; `InternalSimulator` checks declared-plan feasibility, not empirical world truth.
- `VerificationEngine.verify_output` establishes non-null/non-empty output presence. It does not establish semantic truth, source authenticity or domain correctness.
- `MemoryStore` validates and isolates bounded in-process records; it is not itself a durable federated knowledge authority or a verified-memory promotion protocol.
- `IdentityRegistry` holds local agent public-key trust anchors and revocation primitives; external root custody and distributed revocation freshness remain separate requirements.
- `AgentFabric` caps local registrations at 1024 and enforces local identity/skill/principal gates. Registration capacity is not active concurrency.
- `ecosystem.runtime_dispatch.dispatch` performs principal authorization and topology checks; successful receipt evidence is derived from `repr(type(value))`, not a provider effect receipt or semantic verification.
- `ecosystem.front_runtime` adapts HYPERSYNTH and JARVIS calls through the orchestration dispatch gateway; this does not prove all hosted routes and device surfaces use it.
- `JarvisFacade` constructs a request with literal principal `"user"`; enrolled identity and cross-surface principal parity remain unresolved at this call site.
- `NoryxGateway` verifies a session and passes its client_id to RuntimeAdapter; this alone does not establish durable human/device identity or global revocation.
- `web/app.py` composes a cached OperationalNORYXRuntime and gateway, but direct `/api/chat` and gateway execution are distinct ingress paths requiring parity evidence.
- `CanonicalSystemFabric` checks object identity consistency among selected local execution/security components; it is not a global federation or cross-language contract registry.

These observations are limited to the inspected files and commit. They do not assert facts about uninspected proxies, deployment configuration or external services.

## 8. Authority and state invariants

The following roles remain separate:
- intent originator requests;
- identity authority authenticates principal/device;
- policy authority authorizes exact scope and risk;
- planner proposes a plan;
- admission authority checks resources, qualification and placement;
- executor performs the authorized effect;
- provider issues effect receipt;
- independent verifier evaluates evidence;
- state authority commits operation state;
- memory authority promotes verified knowledge;
- governance authority approves policy/model/schema/self-modification changes;
- auditor retains independently inspectable records.

No component may promote its own proposal into authorization, verification, authoritative commit and memory admission. A failure or timeout after dispatch is `OUTCOME_UNKNOWN` until reconciled against provider/target evidence. Retrying an unknown external effect requires idempotency or an explicit compensation/reconciliation protocol.

## 9. Polyglot and deployment topology

The same contract may be implemented across device/local, edge, regional and cloud nodes. Placement is constrained by data residency, consent, device sovereignty, attestation, network presence lease, resource reservation, cost ceiling and failure domain. A node is not trusted because it is registered or reachable.

Connectivity and egress are workload-bound, least-privilege and short-lived. Offline mode retains signed local intent and durable outbox requirements; it cannot represent remote commit until a signed receipt is reconciled. Cloud availability must not become a hidden single point of authority. Device participation remains voluntary and revocable.

## 10. Specialist capabilities and qualification

A specialist record is distinct from an agent skill label. It binds domain, scope, qualification issuer, qualification evidence, version, expiry, allowed actions, risk ceiling, evaluator independence and revocation status. A specialist may advise outside its action authority, but cannot execute regulated/high-impact actions without explicit policy authorization and required human/domain approval.

Qualification gates are per domain and per action class. A generic model benchmark does not qualify medical, financial, legal, infrastructure, climate or safety-critical decisions.

## 11. Continuity and recovery contracts

Every capability declares:
- authoritative state and durable write boundary;
- retry class and idempotency semantics;
- timeout and cancellation semantics;
- external effect uncertainty behavior;
- checkpoint and replay boundary;
- partition behavior and stale lease fencing;
- reconciliation owner and evidence source;
- recovery authority and requalification conditions.

Recovery MUST NOT convert missing evidence into success. Rejoin MUST reconcile versions and causal history before a node regains write authority. Rollback of software/configuration does not automatically reverse external effects; compensation is a separate authorized operation.

## 12. W01–W12 ownership and closure criteria

| Workstream | Canonical responsibility | Minimum closure evidence |
|---|---|---|
| W01 Identity/trust/authorization | principal, device, credentials, policy and delegation | enrolled identity lifecycle; scoped authorization; revocation freshness; cross-surface parity |
| W02 Runtime/orchestration | composition roots and operation state machine | all roots inventoried; canonical operation lifecycle; unknown-outcome reconciliation |
| W03 Memory/state/recovery | durable state, memory tiers and recovery | durable authority, isolation, promotion, deletion, recovery/rejoin proof |
| W04 Agent Fabric | identity, qualification, leases and execution slots | bounded concurrent execution under leases/fencing; failure-domain and fairness evidence |
| W05 Routing/providers/resources | provider contracts, effects, placement and egress | authenticated effect receipts; capacity reservation; safe failover; cost/residency enforcement |
| W06 NEXUS/FRL/evidence/reasoning | hypotheses, evidence lineage, verification and evaluation | semantic/source verification, independent evaluator and calibrated metrics |
| W07 Mirror World/Reality Bridge | simulation, observation and real-world bridge | calibrated domain model, authenticated observations, uncertainty and drift bounds |
| W08 Surfaces/devices/browser/offline | ingress adapters and user/device surfaces | surface parity, device consent, offline outbox and remote commit reconciliation |
| W09 Security/crypto/audit/release | key lifecycle, supply chain, egress, audit and incident | external trust roots, revocation, tamper evidence, release provenance and recovery tests |
| W10 Specialist/domain intelligence | domain models and qualified specialists | issuer-backed qualification, scope, freshness, independent domain acceptance |
| W11 Global distribution/operations | regional cells, federation, SLO and continuity | multi-region partition/rejoin, capacity, residency, failover and operations evidence |
| W12 Economy/governance/impact | ledger, settlement, policy changes and outcomes | double-entry reconciliation, authorization, independent impact evidence and governance audit |

No stream is closed by this table. It defines what evidence must eventually exist.

## 13. Capability closure gates

A capability is closure-ready only when all applicable gates pass:
1. Ownership: one logical owner; no unowned overlap.
2. Contract: typed and versioned interfaces, error and failure semantics.
3. Dependency: all required edges resolved and compatible.
4. Authority: every privileged transition has an identified issuer and verifier.
5. State: single-writer/quorum and recovery semantics defined.
6. Surface: all required ingress paths mapped and semantically equivalent.
7. Polyglot: schema conformance vectors pass in every supported language.
8. Security: threat model, least privilege, key lifecycle and audit evidence.
9. Operations: SLO, observability, incident and rollback plan.
10. Qualification: domain-specific acceptance where risk requires it.
11. Evidence: claims tied to reproducible artifacts and exact snapshots.
12. Governance: changes reviewed, approved, staged and reversible.

A gate may be N/A only with a written rationale and owner approval. Unknown is not pass.

## 14. Architecture completion packet

Before integration begins, produce a versioned packet containing:
- complete capability registry and typed dependency graph;
- canonical schema catalogue and language mapping;
- composition-root and ingress matrix;
- authority/issuer/consumer matrix;
- state ownership and lifecycle matrix;
- source traceability with exact commit/blob identifiers;
- overlap and migration register;
- threat, failure and recovery matrix;
- W01–W12 closure evidence plans;
- unresolved ADRs with decision owner and blocking dependency;
- explicit list of out-of-scope capabilities.

The packet is complete only when every required capability and dependency is classified; it may still contain implementation work. The architecture review then decides whether to authorize the separate integration phase.

## 15. ADR proposals — all OPEN

- **ADR-CAP-001:** canonical CapabilityRecord and lifecycle vocabulary.
- **ADR-CAP-002:** one logical owner per capability and overlap resolution.
- **ADR-CAP-003:** typed dependency graph and cycle policy.
- **ADR-CAP-004:** canonical polyglot schema and conformance vectors.
- **ADR-CAP-005:** ingress parity and principal binding.
- **ADR-CAP-006:** authority separation and receipt chain.
- **ADR-CAP-007:** capability closure gates and evidence levels.
- **ADR-CAP-008:** specialist qualification and revocation.
- **ADR-CAP-009:** capability retirement, migration and compatibility.
- **ADR-CAP-010:** architecture-completion packet and integration authorization.

These are proposals, not accepted/frozen decisions.

## 16. Future adversarial acceptance campaign

The eventual campaign must include:
- duplicate logical owners attempting conflicting commits;
- a dependency with incompatible schema version;
- unknown enum/field and Unicode canonicalization mismatch across Python/Kotlin/Go/Rust;
- revoked principal or agent operating on a stale partition;
- JARVIS, gateway, web and device ingress receiving equivalent requests but divergent policy decisions;
- timeout after external effect with retry and duplicate prevention;
- forged provider success receipt or evidence replay;
- specialist qualification expired between planning and execution;
- mirror simulation marked successful while reality observation contradicts it;
- memory promotion from disputed, stale or uncommitted evidence;
- node rejoin with divergent state and stale fencing token;
- rollback where external compensation is not authorized;
- economic ledger duplicate posting and impact overclaim;
- missing audit anchor or unavailable independent verifier.

Metrics include owner coverage, contract coverage, unresolved dependency count, ingress parity rate, schema conformance rate, authorization divergence, duplicate-effect rate, unknown-outcome reconciliation latency, evidence provenance coverage, verifier independence coverage, recovery RTO/RPO, specialist qualification freshness, ledger reconciliation variance and independently verified impact coverage. Thresholds must be set by risk domain before testing; none are claimed here.

## 17. Explicit non-claims

This document does not implement a capability registry, dependency solver, schema generator, global orchestrator, durable scheduler, KMS/HSM, independent oracle, specialist certification authority, distributed ledger, Reality Bridge, or production polyglot runtime. It does not run tests, validate deployment, establish concurrent agent capacity, or close W01–W12. It is an architecture-only conformance specification based on bounded source inspection.

## 18. Immediate next sequence

1. Build the exhaustive capability inventory from the canonical 18-plane registry and source tree.
2. Populate every capability record and typed dependency edge with exact source evidence.
3. Resolve unowned/duplicate authority and composition-root conflicts.
4. Complete cross-language schema catalogue and surface parity matrix.
5. Reconcile all open ADRs and dependency cycles.
6. Conduct architecture review and freeze only after explicit approval.
7. Only then authorize integration, followed by full verification and operational qualification.
