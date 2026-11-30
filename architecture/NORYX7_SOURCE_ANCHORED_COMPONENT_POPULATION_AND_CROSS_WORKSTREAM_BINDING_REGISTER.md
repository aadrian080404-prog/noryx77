# NORYX7 Source-Anchored Component Population and Cross-Workstream Binding Register

**Status:** architecture-only source reconciliation; bounded initial population  
**Reviewed branch:** `architecture/system-wide-closure-mirror-world-2026-11-21`  
**Scope:** W01–W12 component/source mapping, observed boundaries, unresolved bindings and dependency edges  
**Parent registry:** `NORYX7_CANONICAL_COMPONENT_OWNERSHIP_DEPENDENCY_AND_AUTHORITY_REGISTRY.md`  
**No implementation, integration, tests, workflows, dependencies or deployment configuration changed.**

## 1. Purpose and evidence method

The canonical ownership registry defined the fields and responsibility model. This document begins populating it against exact source files fetched from the current branch. Each source anchor is identified by its Git blob SHA, which allows the observation to be tied to the inspected artifact independently of later branch movement.

This is a bounded component population, not an exhaustive repository callsite audit. A source anchor establishes that a file and its described local primitive exist; it does not establish that the primitive is wired into every ingress, deployed globally, externally operated, or independently verified. Composition and runtime status therefore remain separate.

Evidence labels used here:
- **SOURCE_OBSERVED** — source file and bounded local behavior inspected.
- **COMPOSITION_NOT_ESTABLISHED** — no complete deployment/ingress binding is established by this source alone.
- **AUTHORITY_NOT_ESTABLISHED** — no external issuer, global writer/quorum or independent authority is demonstrated.
- **GAP** — required component or binding is absent from the inspected source scope, or needs a separate audit.

## 2. Source-anchored initial component population

| ID | Stream | Component / source anchor | Observed responsibility | Boundary and unresolved ownership |
|---|---|---|---|---|
| N7-W01-IDENTITY-LOCAL | W01 | `core/identity.py` — blob `e6e8e5b03135251baca489643f86c7d81a755a08` | Ed25519 agent identity, signed-attestation primitives and local identity/trust registry surface | SOURCE_OBSERVED. External enrollment, human/device/workload identity federation, issuer delegation and globally fresh revocation authority are NOT_ESTABLISHED. W09 owns cryptographic trust-root controls; W01 owns principal semantics. |
| N7-W01-POLICY-LOCAL | W01 | `core/runtime.py` — blob `454f90e6b06ca6f013e325640a16d349b18797ae` | Runtime constructor composes policy, action gate, identity, security and related local services | SOURCE_OBSERVED at constructor level. This does not identify a single global policy publisher or prove all ingress routes use the same policy epoch. |
| N7-W02-CORE-RUNTIME | W02 | `core/runtime.py` — same blob above | Local runtime composition including HYPERSYNTH runtime, task orchestration, memory, offline, audit and recovery dependencies | SOURCE_OBSERVED. Must be reconciled with `core/operational_runtime.py`, JARVIS RuntimeEngine and hosted API composition roots; one cross-surface lifecycle authority is NOT_ESTABLISHED. |
| N7-W02-HOSTED-INGRESS | W02/W08 | `web/app.py` — blob `a03d012d6f9f2fdbfb8a5e64397511e5ac692360` | FastAPI constructs cached OperationalNORYXRuntime and gateway adapter; exposes distinct session/execute and chat ingress paths | SOURCE_OBSERVED. Prior route audit found route-level authentication parity unresolved; reverse-proxy controls are outside this source. |
| N7-W03-STATE-JOURNAL | W03 | `core/state_journal.py` — blob `4ea3419cb05a4edbb228966ea2584894197caa83` | SQLite append-only local commit journal with schema version and replay/tamper checks | SOURCE_OBSERVED. A local journal is not a distributed causal log, global aggregate writer or quorum commit authority. |
| N7-W03-MEMORY-LOCAL | W03 | `core/runtime.py` and `core/memory.py` | Runtime composes MemoryStore; memory implementation is a local store surface | SOURCE_OBSERVED at local component level. Distributed evidence graph, cross-device custody, global retention/deletion propagation and authority-gated promotion remain NOT_ESTABLISHED in this anchor set. |
| N7-W04-AGENT-REGISTRY | W04 | `core/agent_fabric.py` — blob `3704dd7bf66815274cc319c9583c45ae575f3d36` | AgentBinding binds AgentCore, AgentIdentity and skills; local fabric bound `MAX_FABRIC_AGENTS = 1024` | SOURCE_OBSERVED. Registration ceiling is not active worker capacity, concurrency, durable scheduling or a fleet-wide lease. |
| N7-W04-COORDINATION | W04 | `core/coordination.py` — blob `c5743872a5b50765db04e4a42739e9ad238ad983` | AgentCoordinator assigns plan steps and coordinates bounded agent work | SOURCE_OBSERVED. Prior inspection found sequential assignment/execution semantics; no proof of 1,000 simultaneous active agents, distributed fairness or durable fencing. |
| N7-W05-RESOURCE-ROUTER | W05 | `core/resource_router.py` — blob `4f7bf28200edd05f1236d9779437e4aa43bba8ab` | Deterministic DEVICE/EDGE/CLOUD selection from complexity, privacy and latency inputs | SOURCE_OBSERVED. Static tier choice is not live capacity discovery, reservation, placement attestation or cost settlement. |
| N7-W05-MODEL-FABRIC | W05 | `noryx7_runtime/model_fabric.py` | Model candidate/request/result selection boundary (existing source audit anchor) | SOURCE_OBSERVED in prior bounded source review. Exact blob SHA must be refreshed before a new implementation claim; provider selection remains distinct from agent scheduling and node placement. |
| N7-W06-VERIFICATION | W06 | `core/verification.py` — blob `ca80253776bd66a1c0ff4ef32f019c85bf510927` | Fail-closed task contract, risk and output checks | SOURCE_OBSERVED. Structural validity/output presence is not semantic entailment, calibrated confidence or independent corroboration. |
| N7-W06-REASONING | W06/W07 | `core/reasoning.py` — blob `7bf5d905f07b4805e3505e13408a685d81f7842b` | Hypothesis and simulation result primitives | SOURCE_OBSERVED. A local/symbolic simulation result is not empirical observation, proof of real-world effect or a verified vulnerability. |
| N7-W06-FORECAST | W06/W10 | `core/finch.py` — blob `4de84c583ba41faa6ff169dd7ed28f2306ed1d09` | Bounded event-fusion, relevance/anomaly scoring and forecasting primitives | SOURCE_OBSERVED. A score/forecast is not a calibrated probability or verified evidence of an event. |
| N7-W07-SIMULATION | W07 | `core/reasoning.py` and cyber-range source family | Local hypothesis simulation primitives and bounded synthetic target modeling | SOURCE_OBSERVED. Simulation receipt and real-world effect receipt remain separate; empirical target execution and independent observation require separate evidence. |
| N7-W08-OFFLINE | W08/W03 | `core/offline.py` — blob `6d0c5a76134fa679279406da1a514e628240debd` | Offline execution, local queue/commit and reconnection primitives | SOURCE_OBSERVED. Local acknowledgement is not proof of remote durable commit; queue, signed sync receipt, replay reconciliation and revocation freshness need explicit end-to-end binding. |
| N7-W09-AUDIT | W09 | `core/audit.py` — blob `61deb17b4e9afba8b2b5a582de79d8089d3b51b8` | Local append-only audit/checkpoint primitives using authenticated integrity | SOURCE_OBSERVED. External anchoring, independent retention, producer authentication and federated audit custody are NOT_ESTABLISHED by this file. |
| N7-W09-CRYPTO-IDENTITY | W09/W01 | `core/identity.py` — blob `e6e8e5b03135251baca489643f86c7d81a755a08` | Ed25519 signing and identity primitives | SOURCE_OBSERVED. Key custody, HSM/KMS, recovery, external root governance, rotation and distributed revocation require separate authorities and evidence. |
| N7-W10-SPECIALISTS | W10 | `core/universal_intelligence.py` — blob `986dd5976b6451a5a75950535c13f4355f57fb0f` | Domain-neutral evidence-bearing specialist proposals | SOURCE_OBSERVED. Proposal/evidence fields do not establish qualification authority, jurisdictional scope or semantic correctness. |
| N7-W11-GLOBAL-FABRIC | W11/W03 | `ecosystem/global_fabric.py` — blob `d0f10d09cc739616f88f3e24966e3302e4aadb30` | In-process global state/memory and identity/authorization contract primitives with bounded records/replicas | SOURCE_OBSERVED. In-process indexes and replica metadata are not durable federated services or proof of cross-region replication. |
| N7-W11-GLOBAL-SCALE | W11/W05 | `ecosystem/global_scale.py` — blob `7393cda34d4b57e2310d20cafccc0489a1ab813e` | Bounded region/cell, capacity, placement and queue control-plane primitives | SOURCE_OBSERVED. Module documentation explicitly requires production adapters for cloud/database/scheduler/network; actual global infrastructure is NOT_ESTABLISHED here. |
| N7-W12-LEDGER | W12 | No dedicated executable ledger/settlement/governance service path established in the inspected source audit | Architecture defines intended ledger, marketplace, settlement and governance lifecycles | GAP. W12 needs explicit aggregate model, issuer separation, posting/settlement semantics, dispute/reversal, reconciliation and independently evidenced impact records before implementation can be scoped. |

## 3. Cross-workstream dependency edges

The following edges describe required contract dependencies, not proof that the integrations currently exist.

| Consumer | Prerequisite | Required contract | Current evidence |
|---|---|---|---|
| W02 runtime | W01 identity/policy | Principal-bound request, policy epoch, scoped capability and revocation freshness | Local identity/policy primitives observed; ingress parity unresolved |
| W03 state | W01 + W02 | Authorized operation lineage, idempotency, writer identity, commit version and recovery epoch | Local journal observed; global authority not established |
| W04 agent fabric | W01 + W02 + W03 | Agent credential, delegated lease, execution identity, state admission and fencing | Local registration/coordination observed; durable fleet lease not established |
| W05 routing | W01 + W02 + W04 + W11 | Capability-bound request, agent allocation, provider policy, capacity/placement reservation | Static resource router observed; live reservation not established |
| W06 evidence | W01 + W03 + W07 + W09 | Provenance, claim lineage, observation/simulation distinction, verifier identity and trust roots | Local structural verification/reasoning observed; semantic independence/calibration unresolved |
| W07 simulation | W01 + W02 + W06 + W09 + W10 | Authorized sandbox scope, scenario provenance, model fidelity, result evidence and reality boundary | Simulation primitives observed; external empirical verification not established |
| W08 surfaces/offline | W01 + W02 + W03 + W05 + W09 + W11 | Device identity, local consent, network lease, offline authority window, sync/commit receipt | Offline primitives observed; cross-surface authority parity unresolved |
| W09 assurance | W01–W08 + W10–W12 | Typed trust roots, key lifecycle, signed records, durable audit and independent release evidence | Local crypto/audit primitives observed; external roots/anchors not established |
| W10 specialists | W01 + W04 + W06 + W07 | Scoped qualification, delegated task, evidence schema, domain validation and simulation constraints | Specialist proposal primitive observed; qualification registry/issuer not established |
| W11 federation | W01 + W03 + W04 + W05 + W08 + W09 | Membership, state authority, lease/fencing, placement, time and revocation propagation | In-process control primitives observed; durable federation and operator control not established |
| W12 economy | W01 + W02 + W03 + W06 + W09 + W11 | Principal/consent, operation lifecycle, ledger commit, evidence, audit and jurisdiction/settlement rules | Dedicated executable service path not established in inspected source audit |

## 4. Composition-root cross-check

The existing execution-plane audit identifies at least three distinct source-level execution compositions:
1. Hosted FastAPI / OperationalNORYXRuntime.
2. JARVIS RuntimeEngine / CanonicalSystemFabric / ToolExecutor composition.
3. Polyglot Go/Rust service stubs with limited health/digest or serialization scope.

The existence of a local fabric or shared package does not prove that these paths share one operation coordinator, principal authority, state journal, provider-effect contract or verifier. Each ingress must be enumerated and bound to the canonical composition manifest before parity can be claimed.

For this registry, component ownership and ingress composition are therefore separate records:
- component ID identifies semantic responsibility;
- composition-root ID identifies a concrete constructor/binder;
- ingress ID identifies the externally reachable route/surface;
- deployment ID identifies the running environment;
- evidence receipt binds the four at a specific build and time.

## 5. Highest-priority unresolved bindings

| Priority | Missing binding | Affected streams | Why it blocks closure |
|---|---|---|---|
| B01 | Canonical principal and policy authority across hosted, JARVIS, browser and device ingress | W01, W02, W08, W09 | A route-specific bypass or literal fallback principal defeats system-wide authorization parity |
| B02 | One operation lifecycle and explicit state ownership across OperationalNORYXRuntime and JARVIS RuntimeEngine | W02, W03 | Separate state owners without atomic reconciliation create ambiguous commit status |
| B03 | Durable agent lease, fencing, capacity and actual concurrency evidence | W04, W05, W11 | A registration ceiling cannot substantiate elastic active-worker capacity |
| B04 | Provider external-effect receipt and unknown-outcome reconciliation | W02, W05, W09, W12 | Local return/transport acknowledgement cannot prove external effect |
| B05 | Semantic verifier independence, claim coverage and calibration | W06, W07, W10 | Structural checks and self-reported evidence cannot support high-assurance claims |
| B06 | Distributed memory/state authority, replication and recovery handoff | W03, W09, W11 | Local persistence does not establish global consistency or recovery ownership |
| B07 | Device presence lease and default-disconnected egress enforcement across all network paths | W01, W05, W08, W09, W11 | A policy document alone does not demonstrate device and network enforcement |
| B08 | External trust roots, key custody, revocation freshness and audit anchoring | W01, W09, W11 | Local signatures and hash chains do not establish federation-wide trust |
| B09 | Qualification issuer and specialist scope enforcement | W04, W06, W10 | Skill labels do not establish verified domain competence |
| B10 | Executable ledger, settlement and governance authority | W01, W03, W09, W11, W12 | W12 remains an architecture domain without an evidenced end-to-end service lifecycle |

## 6. Closure rules for this population

1. Every row must be expanded to the canonical registry schema; missing owners and authorities remain explicit unresolved values.
2. Every source claim must retain exact blob SHA and be rechecked whenever the branch source changes.
3. Source ownership must be assigned from repository governance, not guessed from the file path.
4. Every composition-root and ingress claim must cite the exact constructor, route and bound object identities.
5. Every dependency edge must name contract version, criticality, timeout, failure mode and owner.
6. Every issuer must be bound to record type, scope, key ID, delegation, epoch, validity and revocation check.
7. Every state authority must name aggregate, writer/quorum, fencing/version rule, recovery authority and conflict semantics.
8. No component may advance from SOURCE_OBSERVED to COMPOSED without end-to-end composition evidence.
9. No component may advance to INTEGRATION_VERIFIED or OPERATIONALLY_VERIFIED without the corresponding independent evidence.
10. Missing W12 implementation is recorded as a gap, not filled by architecture language or inferred from unrelated state stores.

## 7. Disposition

- This document populates an initial source-grounded component map across W01–W12.
- The source anchors above were fetched from the current branch and are tied to exact blob SHAs.
- The map is bounded; it is not a complete repository-wide callsite or dependency inventory.
- Composition roots, global authorities, external issuers, distributed services and operational deployment claims remain unverified unless separately evidenced.
- W01–W12 remain **PARTIAL**.
- Architecture-only scope remains in force.


## 2026-12-01 — Source-anchored population delta

The current-head convergence pass adds exact-HEAD anchors for Render/web ingress, gateway session authority, Core and RuntimeEngine journals, agent selection/execution paths, provider failover, encrypted memory backing, cyber-range, egress, JARVIS facade and Kotlin/Go/Rust adapters. The resulting evidence separates:
- composition from mere construction;
- local identity from end-user/device enrollment;
- journal durability from distributed transaction/recovery;
- agent count from concurrent DAG execution;
- provider retry from safe idempotent effect recovery;
- encrypted payload from durable memory custody;
- synthetic simulation from calibrated real-world model validation.

The detailed current-head map is in [Current-HEAD Runtime, Cognition and Cross-Plane Source Reconciliation](NORYX7_CONVERGENCE_PASS_CURRENT_HEAD_RUNTIME_COGNITION_AND_CROSS_PLANE_SOURCE_RECONCILIATION.md). This remains bounded, not exhaustive. W01–W12 remain PARTIAL.
