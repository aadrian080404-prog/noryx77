# NORYX7 — Cross-stream gap deduplication, dependency graph and closure evidence architecture

**Status:** architecture proposal; source-reconciled at the document level, not implementation evidence  
**Scope:** W01–W12, shared contracts, architecture registers and future freeze gate  
**Rule:** this document does not authorize runtime changes, integration, testing, merge or deployment.

## 1. Why this control layer is required

NORYX7 has accumulated source audits and architecture proposals across identity, runtime composition, state, agent scale, semantics, MIRROR WORLD, device/offline continuity, security, operations and governance. The same underlying failure mode can therefore appear under several workstream labels and in several documents.

Counting every repeated gap as a separate unresolved capability inflates the backlog; deleting repeated records would lose provenance and the reason each stream raised the issue. The system needs a canonical issue identity with multiple source observations, affected streams, decisions, artifacts and acceptance evidence.

This architecture adds a reconciliation layer above the existing discovery register. It does not replace source documents, historical gap IDs, ADRs or stream ownership.

## 2. Normative distinctions

- **Observation:** a bounded fact about a specific source snapshot, call site, configuration or external boundary.
- **Gap:** a falsifiable difference between a required invariant and the evidence currently available.
- **Canonical issue:** the normalized identity for one underlying failure mode or unresolved contract.
- **Occurrence:** one document's or workstream's observation of that issue.
- **Dependency:** a prerequisite relation; closing one issue may unblock another but does not prove it.
- **Decision:** an explicit selection among alternatives, with owner, rationale and scope.
- **Artifact:** a contract, schema, ADR, state machine, threat model or operational design that addresses an issue.
- **Acceptance evidence:** a specific future proof obligation with a defined producer, verifier, environment and scope.

A repeated title is not sufficient to deduplicate. Two gaps are duplicates only when they share the same invariant, failure condition, affected authority/data boundary and closure test. Similar wording with different failure modes remains separate.

## 3. Canonical issue identity and occurrence model

Every canonical issue MUST have:
- immutable `issue_id` (stable opaque ID, never recycled);
- concise invariant-oriented title and normative statement;
- class from G01–G12 in the system-wide gap taxonomy;
- owning workstream (exactly one accountable owner);
- affected workstreams (zero or more);
- affected planes, surfaces, nodes, data classes and trust zones;
- failure condition and observable consequence;
- source observations, each bound to repository commit, path, symbol/call site, line or blob where available, and inspection date;
- duplicate/overlap relations with rationale;
- prerequisite and blocking dependencies;
- linked ADRs and architecture artifacts;
- implementation/evidence state kept separate from architecture state;
- acceptance criteria and required independent evidence;
- accountable decision owner, evidence producer and verifier roles;
- deferral reason, expiry/revisit trigger and residual risk when deferred.

An **IssueOccurrence** MUST preserve the original gap identifier, document, stream, source snapshot and original wording. Normalization may attach an occurrence to a canonical issue but MUST NOT erase or rewrite its history.

Canonical IDs should be deterministic only if the repository adopts a collision-safe registry. Until then use stable registry-assigned IDs; do not derive identity solely from a mutable title or a stream prefix.

## 4. Deduplication rules

Classify every proposed relationship as one of:

1. **SAME_ISSUE:** same invariant, same failure mode and same acceptance proof; attach occurrences to one canonical issue.
2. **PARENT_CHILD:** one broad gap decomposes into independently closable sub-gaps; retain parent as roll-up, children as closure units.
3. **SHARED_PREREQUISITE:** distinct gaps rely on the same contract or authority; link dependency, do not merge.
4. **INTERSECTING_SCOPE:** overlapping surfaces or data but different invariants; keep separate and record shared evidence.
5. **CONFLICTING_PROPOSAL:** incompatible architectures for the same boundary; route to ADR, not deduplication.
6. **SUPERSEDED:** prior issue replaced by a better-scoped issue; retain the old record and explicit successor.
7. **NOT_DUPLICATE:** similarity is lexical only; record the reason.

Required tests for SAME_ISSUE:
- invariant equivalence;
- trigger/failure-mode equivalence;
- same authority or data ownership boundary;
- same externally observable consequence;
- same closure test and evidence class.

If any test differs materially, do not merge. A security policy omission and an operational inability to prove policy enforcement may be related, but they are not automatically the same issue.

## 5. Cross-stream canonical issue clusters

The following are **candidate clusters**, not claims that all occurrences have already been exhaustively enumerated. The detailed occurrence inventory must be generated from the current register and all linked documents before final deduplication.

| Cluster | Canonical concern | Primary owner | Dependent streams |
|---|---|---|---|
| C01 Principal, identity and authority | Authenticated human/service/agent/device identity, delegation, capability and revocation | W01 | W02,W03,W04,W05,W08,W09,W10,W11,W12 |
| C02 Runtime composition and ingress | One declared/observed composition, canonical coordinator and surface parity | W02 | W01,W03,W04,W05,W08,W09,W11 |
| C03 State ownership and commit | Aggregate ownership, durable journal/outbox, effect/commit receipts and migration | W03 | W01,W02,W04,W06,W08,W09,W11,W12 |
| C04 Agent admission and execution | Qualified identity, leases, capacity reservation, bounded parallel execution and result admission | W04 | W01,W02,W05,W06,W09,W11 |
| C05 Routing and resource authority | Distinct model/provider routing, agent allocation, scheduler, placement, quota and cost ownership | W05 | W02,W03,W04,W08,W10,W11,W12 |
| C06 Evidence, semantics and epistemic state | Provenance, claim/evidence lineage, conflict, independence, calibration and proof checking | W06 | W01,W03,W04,W07,W09,W10,W12 |
| C07 Simulation and reality boundary | Scenario authority, isolation, fidelity/calibration, empirical evidence and controlled Reality Bridge | W07 | W01,W03,W06,W08,W09,W10,W11,W12 |
| C08 Device, surface and offline continuity | Device enrollment, local authority, disconnected-by-default egress, offline limits and rejoin | W08 | W01,W02,W03,W05,W09,W11 |
| C09 Security, key and assurance authority | Key custody, authenticated observation, audit anchors, incident authority, containment and recovery release | W09 | W01,W02,W03,W06,W07,W08,W10,W11,W12 |
| C10 Domain qualification and escalation | Domain-specific validity, qualified specialists, human escalation and evidence thresholds | W10 | W01,W04,W05,W06,W07,W09,W12 |
| C11 Global operations and resilience | Federated placement, measured capacity, telemetry, SLO/RTO/RPO, failure-domain separation | W11 | W01,W02,W03,W04,W05,W07,W08,W09,W10,W12 |
| C12 Economy, ledger and impact governance | Double-entry ledger, custody, settlement, marketplace, governance and impact proof | W12 | W01,W03,W05,W06,W09,W10,W11 |

The primary owner is accountable for the canonical invariant and issue lifecycle; it does not gain unilateral authority over other streams' policies or data.

## 6. Dependency graph and critical path

The graph is a dependency model, not a strict serial plan. Independent architecture work may continue in parallel, but downstream contracts cannot be frozen against unstable upstream authority.

**Foundation chain**
- W01 principal/authority → W02 coordinator and ingress → W03 state ownership and commit semantics.
- W01 + W02 → W04 agent identity, delegation and admission.
- W01 + W02 + W04 → W05 resource and dispatch ownership.
- W01 + W03 → W06 provenance, memory and evidence authority.
- W01 + W03 + W06 → W07 simulation/Reality Bridge evidence and authority.
- W01 + W02 + W05 → W08 surface/device/offline enforcement.
- W01 + W03 → W09 trust roots, audit, incident and recovery authority.
- W06 + W09 → W10 specialist qualification and domain assurance.
- W05 + W08 + W09 → W11 global operations and measurable resilience.
- W01 + W03 + W06 + W09 + W10 + W11 → W12 financial, governance and impact assurance.

Cross-cutting shared prerequisites:
- Canonical identity, principal, issuer and delegation contract.
- Canonical operation/attempt/effect/verification/commit identifiers.
- Canonical evidence/provenance and issuer trust model.
- Canonical event, time, causal-order and authority-epoch model.
- Canonical composition manifest and capability readiness model.
- Canonical failure, unknown-outcome, recovery and release semantics.
- Canonical schema/version/compatibility and privacy/retention policy.

No stream may claim that an upstream prerequisite is satisfied merely because a related document exists. It must cite a DECIDED contract or an explicit DEFERRED boundary accepted by the accountable owners.

## 7. Closure state machine — architecture axis

Use one monotonic state machine for the architecture disposition of each canonical issue:

- **DISCOVERED:** a candidate issue is recorded.
- **SOURCE_CONFIRMED:** bounded observations support the stated gap at named snapshots.
- **NORMALIZED:** duplicates, overlaps, parent/child relations and owner are reconciled.
- **CONTRACT_SPECIFIED:** invariant, schema/state machine, ownership and failure semantics are specified.
- **DECISION_PENDING:** one or more material alternatives remain unresolved.
- **DECIDED:** ADR or equivalent records the selected contract and alternatives.
- **DEFERRED:** explicitly excluded from the current freeze, with accountable owner, rationale, residual risk and revisit trigger.
- **READY_FOR_INTEGRATION:** all required upstream decisions and architecture acceptance criteria are satisfied.
- **INTEGRATED:** implementation is linked to the exact contract version and commit.
- **STRUCTURALLY_VERIFIED:** static/schema/interface and composition checks pass for a defined scope.
- **OPERATIONALLY_VERIFIED:** tests, fault injection, real execution receipts and measured SLOs prove the stated behavior in a named environment.
- **EXTERNALLY_ASSURED:** independent external review or attestation is recorded where required.

State transition rules:
- DISCOVERED → SOURCE_CONFIRMED requires source-bound evidence.
- SOURCE_CONFIRMED → NORMALIZED requires duplicate/overlap disposition and accountable owner.
- NORMALIZED → CONTRACT_SPECIFIED requires a complete invariant and acceptance definition.
- CONTRACT_SPECIFIED → DECIDED requires decision authority and ADR; unresolved material alternatives stay DECISION_PENDING.
- DECIDED → READY_FOR_INTEGRATION requires all upstream dependencies decided or explicitly deferred and accepted.
- INTEGRATED and later states require exact implementation commit, configuration, environment and evidence references.
- STRUCTURALLY_VERIFIED does not imply OPERATIONALLY_VERIFIED.
- OPERATIONALLY_VERIFIED does not imply EXTERNALLY_ASSURED.
- A changed contract, trust root, schema, policy, environment or dependency invalidates only the affected evidence scope and returns the issue to the appropriate earlier state; preserve history.

## 8. Separate implementation/evidence axis

Never encode implementation status inside the architecture state. Track independently:
- **ABSENT:** no implementation identified.
- **PRESENT:** source artifact exists; no adequacy claim.
- **PARTIAL:** some behavior exists but does not satisfy the full invariant.
- **UNASSESSED:** not inspected for this issue/snapshot.
- **VERIFIED:** only the explicitly tested behavior, commit, configuration and environment are proven.

A document can be DECIDED while implementation is ABSENT. A source component can be PRESENT while architecture remains DECISION_PENDING. A passing test may verify one sub-invariant while the canonical issue remains open.

## 9. Evidence quality and closure packet

Each issue closure packet MUST identify:
1. exact invariant and threat/failure model;
2. source snapshot and call sites;
3. contract/schema version and decision reference;
4. implementation commit and build artifact, if integrated;
5. configuration, topology, node class and trust roots;
6. positive, negative, boundary and adversarial cases;
7. independent verifier identity and independence rationale;
8. event, effect, verification and commit receipts where relevant;
9. fault-injection and recovery evidence for failure-sensitive behavior;
10. measured latency, throughput, capacity, SLO/RTO/RPO where relevant;
11. residual limitations, exclusions and expiry/retest triggers.

Evidence must be bound to the exact subject it proves. A hash proves byte identity, not source truth; a signature proves an issuer signed a statement, not that the statement is correct; a simulation proves only its calibrated model and experiment envelope; a green workflow proves only the checks actually run.

## 10. Decision and ownership governance

- One accountable owner per canonical issue; multiple contributors and affected streams allowed.
- Decision authority is separate from evidence production and independent verification for high-risk contracts.
- Security, identity, financial, critical-infrastructure and irreversible-action decisions require explicit human or legally accountable authority where applicable.
- No agent, document generator or automated score may self-approve its own authority, independence or release.
- Disputes become ADR alternatives with impact and migration cost; no silent consensus by document count.
- Deferred issues remain visible in the freeze manifest with residual risk and a named revisit trigger.
- Historical IDs remain searchable and map to canonical issue IDs; never bulk-delete duplicate occurrences.

## 11. Required register changes

The five governing registers must carry the same reconciliation reference and synchronized state:
- Closure Index: link this architecture and surface canonical clusters and current critical-path state.
- Workstream Matrix: add accountable issue ownership, upstream dependencies and closure prerequisites for W01–W12.
- Source Traceability Ledger: preserve source snapshot/path/call-site evidence and connect observations to canonical issue IDs.
- System-Wide Gap Register: retain original gap IDs and add canonical issue ID, relationship type and normalization status.
- Architecture Decisions Backlog: link each B0/B1 decision to affected canonical issues, owners, dependencies and decision status.

No register may invent a count of unique issues until every in-scope occurrence has been enumerated and classified. Report raw occurrence count, normalized canonical issue count, unresolved normalization count and superseded count separately.

## 12. Initial dependency priority

The initial ordering for decision work is:
1. W01 identity, principal, issuer and authority.
2. W02 composition, ingress, coordinator and runtime ownership.
3. W03 state/aggregate authority, effect/commit, durable continuity.
4. W04 agent identity, delegation, leases and admission.
5. W05 dispatch/resource reservation and provider boundary.
6. W06 evidence/provenance/semantic and independent verification.
7. W09 trust roots, audit, incident and recovery authority — design in parallel with W01–W03, freeze against them.
8. W08 device/offline/surface enforcement and W11 global operations — parallel once interfaces are stable.
9. W07 simulation/Reality Bridge and W10 domain assurance — depend on evidence and trust contracts.
10. W12 finance, governance and impact — depends on identity, ledger/state, evidence and domain authority.

This is a critical-path ordering, not a prohibition on parallel discovery. All streams continue source reconciliation concurrently; only decisions with unstable shared prerequisites are held from freeze.

## 13. Acceptance criteria for this architecture layer

This reconciliation layer is ready for use only when:
- every current gap occurrence in the governing register and linked architecture documents has a preserved source reference;
- every occurrence is classified as SAME_ISSUE, PARENT_CHILD, SHARED_PREREQUISITE, INTERSECTING_SCOPE, CONFLICTING_PROPOSAL, SUPERSEDED or NOT_DUPLICATE;
- every canonical issue has exactly one accountable owner and a falsifiable closure test;
- the dependency graph is acyclic or every intentional cycle has an explicit bootstrap/coordination protocol;
- all B0 decisions and their issue dependencies are linked;
- the five registers agree on canonical IDs and statuses;
- raw and normalized counts are computed from the complete inventory, not estimates;
- no W01–W12 stream is declared closed by documentation presence alone.

## 14. Current limits and next discovery actions

This document defines the method and candidate clusters. It does **not** claim that the full historical gap corpus has been exhaustively enumerated, deduplicated or counted. The next architecture-only pass must parse every gap ID from all in-scope documents, preserve occurrence provenance, compare semantic acceptance tests, build the normalized issue table and validate the dependency graph. Only then can unique counts and critical-path completion percentages be reported.

The current W01–W12 stream statuses remain **PARTIAL**. Integration, comprehensive tests, fault injection and operational assurance remain later phases after architecture decisions and explicit freeze approval.


## 2026-12-01 — Bounded occurrence inventory checkpoint

The [Gap Occurrence Inventory and Preliminary Duplicate-Cluster Audit](NORYX7_GAP_OCCURRENCE_INVENTORY_AND_PRELIMINARY_DUPLICATE_CLUSTER_AUDIT.md) records a bounded scan of all 90 architecture paths changed in PR #212 at HEAD `094a995a66a6e7a6a6c1edc18c459df140344f74`. The canonical gap register contains 234 distinct `GAP-...` tokens; this is not a normalized issue count. The decision backlog references B01–B106, with B105/B106 explicitly only consolidation candidates for ADR-B70 and ADR-B72/B78. Eight candidate overlap clusters have been identified but not deduplicated. This does not satisfy the full-corpus occurrence-table acceptance criterion: every occurrence still needs source section/line, blob SHA, invariant, trigger, authority/data boundary, consequence, owner and closure proof. No unique canonical issue count or closure percentage is asserted.


## 2026-12-01 — occurrence-ledger coverage correction

The preceding 2026-12-01 checkpoint is a historical snapshot at HEAD `094a995a66a6e7a6a6c1edc18c459df140344f74`; its statement about 90 architecture paths and its coverage scope must not be read as the current PR inventory. At the later PR #212 head `96362cf703bd26dfeeaab75812881ceaf471623f`, the PR contains 93 changed paths, all under `architecture/`. The maintained [Cross-Document GAP Occurrence Ledger](NORYX7_CROSS_DOCUMENT_GAP_OCCURRENCE_LEDGER.md) now records 43 cumulative scan slots (not 43 proven unique documents), including two additional eight-path audit batches. In those two batches, 13 paths had zero literal GAP tokens and three paths reproduced 34 occurrences already recorded at the same source lines; no new identifiers were added. The canonical register still contains 234 distinct identifier strings. These are lexical counts only: the full unique-document manifest, complete corpus extraction and semantic normalization remain open; SAME_ISSUE determinations remain zero. No W01–W12 status is promoted.


## 2026-12-02 — cross-workstream dependency order and closure proof gates (proposal)

This section consolidates the recurring dependency pattern visible across the latest ingress, agent-fabric, operation-lifecycle, evidence, device/network, incident and federation source audits. It is a **proposed dependency graph for architecture review**, not an accepted ADR, implementation claim, or declaration that any workstream is complete.

### Dependency graph

```mermaid
flowchart TD
  W01["W01 Identity, principal, authority and issuer trust"]
  W02["W02 Ingress, composition root and operation admission"]
  W03["W03 Authoritative operation state, effects, commit and memory"]
  W04["W04 Agent identity, delegation and DAG scheduling"]
  W05["W05 Provider, model, resource and capacity placement"]
  W06["W06 Evidence lineage and independent verification"]
  W07["W07 MIRROR WORLD, simulation and reality boundary"]
  W08["W08 Device, offline and on-demand network presence"]
  W09["W09 Security, audit, incident and recovery"]
  W10["W10 Specialist qualification and domain assurance"]
  W11["W11 Federation, leases, partition and continuity"]
  W12["W12 Financial ledger, governance and impact"]
  W01 --> W02
  W01 --> W04
  W01 --> W08
  W02 --> W03
  W02 --> W04
  W02 --> W05
  W03 --> W04
  W03 --> W05
  W03 --> W06
  W03 --> W08
  W03 --> W09
  W06 --> W07
  W10 --> W06
  W10 --> W07
  W08 --> W11
  W09 --> W11
  W03 --> W11
  W05 --> W11
  W06 --> W12
  W09 --> W12
  W10 --> W12
  W11 --> W12
```

### Why these edges exist

| Dependency | Required contract before dependent work can be accepted |
|---|---|
| W01 → W02 | An ingress must resolve an authenticated principal, audience, scope, device/session binding and revocation epoch before admitting an operation |
| W01 → W04 | Delegation must attenuate authority and bind the worker, task, capability, expiry and issuer |
| W01 → W08 | Device/network grants must be bound to enrolled device identity, owner consent and revocable leases |
| W02 → W03 | Every ingress must create the same canonical operation identity and enter one authoritative lifecycle |
| W02/W03 → W04/W05 | Scheduling and provider dispatch must preserve operation ID, attempt ID, idempotency key, budget, cancellation and effect certainty |
| W03 → W06 | A verifier must receive immutable operation/effect evidence and provenance, not merely a result string or provider boolean |
| W10 → W06/W07 | Domain claims and simulations require a qualified, scoped reviewer and calibrated domain-validity envelope |
| W03 → W08/W09 | Offline and network changes must be journalled, fenced and recoverable; uncertain effects cannot be erased by exception handling |
| W03/W05/W08/W09 → W11 | Federation requires durable operation state, resource leases, device membership, revocation and partition/rejoin fencing |
| W06/W09/W10/W11 → W12 | Financial and public-impact claims require verified source/effect evidence, incident/reversal controls, domain assurance and continuity of the authoritative ledger |

### Closure proof gates

1. **Identity gate:** cryptographic principal/device binding, scoped authority, issuer trust, replay protection and durable revocation evidence.
2. **Admission gate:** canonical operation ID and policy decision tied to the exact ingress, request digest, capability and authorization epoch.
3. **Effect gate:** durable PREPARED/DISPATCHED/UNKNOWN_OUTCOME/VERIFIED/COMMIT_PENDING/COMMITTED lifecycle; stable idempotency key; authenticated effect receipt or independently established non-dispatch.
4. **Scheduling gate:** complete DAG coverage, dependency/cancellation semantics, per-worker leases and bounded capacity/fairness; no silent truncation of planned work.
5. **Evidence gate:** verifier independence, source and transformation lineage, issuer/role authority, calibrated uncertainty and reproducible verification.
6. **Reality gate:** MIRROR WORLD model manifest, assumptions/units, calibration, OOD envelope, drift/expiry and non-actuating Reality Bridge.
7. **Network/device gate:** default-deny egress, enforceable per-device/per-process mediation, explicit network-presence lease, revocation and bypass inventory.
8. **Recovery/federation gate:** durable journal and outbox/inbox, quorum/epoch fencing, conflict-preserving rejoin, trusted checkpoints and measured RTO/RPO.
9. **Domain/finance gate:** qualification and jurisdiction scope, double-entry/reconciliation, unknown-settlement handling, reversals, counterfactual impact and independent assurance.

### Constraints

- These edges are prerequisites, not a serial implementation schedule: independent design and source review can proceed concurrently.
- A downstream document cannot promote a dependency to operational status merely by referencing its contract.
- Shared prerequisites do not imply that two GAP identifiers are the same issue. Semantic dedup still requires invariant, trigger/failure mode, authority/data boundary, observable consequence and closure-proof equivalence.
- All W01–W12 remain PARTIAL. The proposed graph is pending source-owner review and ADR disposition.


## W01–W12 accountability and acceptance evidence

New cross-stream matrix: [NORYX7_W01_W12_ACCOUNTABILITY_AND_ACCEPTANCE_EVIDENCE_MATRIX.md](NORYX7_W01_W12_ACCOUNTABILITY_AND_ACCEPTANCE_EVIDENCE_MATRIX.md). It binds each stream's primary design owner to upstream contracts, acceptance evidence, producer, independent verifier and non-success condition, and defines twelve bounded acceptance gates. This is a proposal only; W01–W12 remain PARTIAL. No implementation or verification status is promoted.


## Accountability and proof-gate binding — 2026-12-02

See [NORYX7_W01_W12_ACCOUNTABILITY_AND_ACCEPTANCE_EVIDENCE_MATRIX.md](NORYX7_W01_W12_ACCOUNTABILITY_AND_ACCEPTANCE_EVIDENCE_MATRIX.md) for the source-aligned single-owner map, typed operation identity contract, nine closure proof gates and bootstrap resolution for trust-root/principal/federation dependencies. This matrix operationalizes the candidate clusters C01–C12 as accountable workstream responsibilities without merging their GAP occurrences. The dependency graph remains a proposal pending owner review and ADR disposition; all streams remain PARTIAL.

## Cross-contract interoperability audit — 2026-12-02

See [NORYX7_CROSS_CONTRACT_STATE_IDENTITY_RECEIPT_AND_AUTHORITY_INTEROPERABILITY_AUDIT.md](NORYX7_CROSS_CONTRACT_STATE_IDENTITY_RECEIPT_AND_AUTHORITY_INTEROPERABILITY_AUDIT.md) for the state-vocabulary alias proposal, operation/effect/attempt identity separation, receipt issuer matrix and twelve unresolved contract joins. This is a design review artifact only; no ADR is accepted and W01–W12 remain PARTIAL. The latest PR #212 compare reports 95 changed paths; the prior 93-filename ledger reconciliation is not same-head complete coverage.
