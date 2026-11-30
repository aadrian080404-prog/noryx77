# NORYX7 Federated Cognition, Knowledge Provenance, Reality Bridge and Governed Evolution Architecture

**Status:** architecture-only cross-stream synthesis; proposal, not accepted ADR  
**Scope:** W01–W12; primary W03/W06/W07/W09/W10/W11, with W01/W02/W04/W05/W08/W12 dependencies  
**Change boundary:** architecture documents and closure registers only

## 1. Purpose and governing invariant

NORYX7 must maintain coherent knowledge while devices, regions, agents, models, data sources and software architectures evolve independently. It must distinguish what was observed, what was reported, what was inferred, what was simulated, what was independently verified, what an authority committed and what remains uncertain.

**Governing invariant:** no model output, agent consensus, memory replica, simulation result, confidence score or successful execution may become canonical knowledge merely because it exists, is repeated or is stored. Promotion requires provenance, scoped authority, claim-specific evidence, contradiction handling, freshness and an auditable commit.

This architecture composes prior work on distributed knowledge consistency, branching cognition, memory, temporal consistency, systems reconstruction, Mirror World and operation receipts. It does not replace those documents or assert that NEXUS/FRL or a globally coherent cognitive graph is already operational.

## 2. Current source snapshot: bounded observations

The following source files were fetched from the architecture branch for this pass. Blob SHA identifies the inspected content:

| Source | Blob SHA | Bounded observation |
|---|---|---|
| `core/memory.py` | `1fc3ca97ab6239d045964b55c3d13f2fc7e6d9cd` | Bounded local memory primitive; this file alone does not establish a durable federated claim/evidence graph or global promotion authority. |
| `core/reasoning.py` | `7bf5d905f07b4805e3505e13408a685d81f7842b` | Local hypothesis/simulation structures; not proof of branch lineage, empirical observation or independent causal validation. |
| `core/verification.py` | `ca80253776bd66a1c0ff4ef32f019c85bf510927` | Fail-closed structural verification boundary; not universal semantic entailment or truth oracle. |
| `core/metacognition.py` | `9aed7b2522175f6e4a097631566682cdff6a118f` | Structural/metacognitive checks and challenge interface; check ratios are not calibrated correctness probabilities and injected challenge does not prove independence. |
| `core/collaboration.py` | `31e0545a9a6f8f50a09d570d617956cf6cf3572e` | Bounded primary/secondary collaboration and digest checks; distinct IDs/digests do not prove independent provider, corpus, prompt, tool or failure domain. |
| `core/evaluation.py` | `df35992d09ffb2a9a82e0c1c739b4de3f1b7dd4e` | Bounded evaluation data contracts; type/range/evidence-string validation does not authenticate evaluator, case execution or evidence provenance. |
| `core/evaluation_campaign.py` | `44db107096abf02f0cde62ba0393f87eda465753` | Deterministic local test-case generation; module states it does not execute external targets or grant authority. Case generation is not benchmark execution or holdout integrity. |
| `core/multimodal.py` | `8c3fb71a6277806d98c2c294444443ddcc3ff9ee` | Canonical multimodal envelope and payload reference/digest; digest does not prove capture authenticity, consent, custody or transformation lineage. |
| `core/finch.py` | `4de84c583ba41faa6ff169dd7ed28f2306ed1d09` | Bounded event fusion/forecasting primitives; heuristic score or mean severity must not be presented as calibrated probability. |
| `core/universal_intelligence.py` | `986dd5976b6451a5a75950535c13f4355f57fb0f` | Domain-neutral specialist proposal contracts; caller-provided evidence/confidence is not independent proof or qualification. |

These observations are limited to the exact files and blobs above. They do not prove absence of external systems or integrations outside the inspected paths. Earlier audits identify related bounded gaps in source custody, evaluation, simulation, model independence and distributed memory.

## 3. Epistemic object model

Every knowledge-bearing record is typed. A free-form text paragraph is not sufficient as the authoritative representation.

| Object | Purpose | Minimum identity |
|---|---|---|
| KnowledgeClaim | Atomic proposition with domain, scope and quantification | claim_id, canonical proposition digest |
| ClaimVersion | Immutable revision of wording, scope or validity | claim_id, version_id, parent_version |
| EvidenceObject | Source observation, artifact, measurement, document or testimony | evidence_id, content digest, custody ID |
| EvidenceRelation | Supports, refutes, qualifies, contextualizes or supersedes a claim | relation_id, claim/evidence IDs, relation type |
| ObservationRecord | What a sensor, user, agent or adapter actually observed | observation_id, observer, method, time/causal context |
| InferenceRecord | Reasoning from premises to a conclusion | inference_id, premises, rule/model version |
| HypothesisBranch | Alternative explanation or causal path | branch_id, parent branch, assumptions |
| SimulationRun | Reproducible model-world execution | simulation_id, model/world/config digests |
| RealityBridgeRecord | Correspondence between simulated state and external observation | bridge_id, mapping, discrepancy set |
| VerificationReceipt | Claim-specific result from a qualified verifier | receipt_id, verifier identity, scope, evidence |
| AdmissionReceipt | Authority decision admitting evidence/claim to a knowledge tier | receipt_id, issuer, policy epoch |
| KnowledgeCommitReceipt | Durable state transition of a knowledge aggregate | receipt_id, aggregate/version, commit level |
| CorrectionNotice | Source correction, revocation, expiry or withdrawal | correction_id, target IDs, authority |
| DecisionRecord | Actionable choice with alternatives, assumptions and triggers | decision_id, claim versions, authority, outcome |
| LearningChangeProposal | Proposed change to model, policy, architecture or memory rules | proposal_id, diff/artifact digest, impact scope |

Identifiers must be globally collision-resistant or authority-scoped and stable across retries, replicas and serialization languages. Object version is distinct from content digest, event sequence and wall-clock timestamp.

## 4. Epistemic status is not a scalar confidence field

A claim carries a structured status and separate evidence dimensions.

Proposed lifecycle:
- DRAFT — not reviewed;
- OBSERVED — direct observation recorded with custody;
- REPORTED — testimony or source assertion, not independently observed;
- INFERRED — derived from named premises and method;
- SIMULATED — result exists only inside a declared model;
- CORROBORATED — multiple evidence paths support it under declared independence;
- VERIFIED_SCOPED — passed a claim-specific verifier for a stated scope and time;
- ADMITTED — accepted by the owning knowledge authority for a defined use;
- COMMITTED_LOCAL — durable only at the local authority;
- COMMITTED_FEDERATED — accepted by required federated authorities;
- DISPUTED — material conflicting evidence exists;
- STALE — freshness/validity requirement is no longer met;
- REVOKED — issuer/source/credential or evidence is invalidated;
- SUPERSEDED — newer authorized version replaces it;
- REJECTED — failed admission or verification;
- WITHDRAWN — source owner retracts it, retaining the audit trail.

Status does not erase the underlying evidence or dissent. A claim may be verified for a narrow scope but remain unverified outside it. A source may be authoritative for its own records without being authoritative for external causal interpretation.

Confidence, uncertainty, evidence coverage, freshness, independence and impact are separate dimensions. A single percentage must never collapse them into one "truth score".

## 5. Evidence provenance and custody chain

Every EvidenceObject must bind:
- source/observer identity and issuer authority;
- acquisition method, scope, permissions and consent;
- original content digest and immutable source locator or custody reference;
- capture/valid time, ingestion time and causal parents;
- tool, model, firmware, parser and transformation versions;
- transformations, redactions, normalizations and derived artifacts;
- jurisdiction, sensitivity, retention and deletion obligations;
- integrity/signature and custody transfer receipts;
- known limitations, blind spots and unobserved areas.

For multimodal data, preserve source payload digest separately from extracted text, embeddings, thumbnails, OCR/transcripts, frames and derived feature vectors. Every transformation is a new artifact with parent lineage; it does not overwrite the source. A digest proves byte identity relative to supplied bytes, not who captured them or whether they depict reality.

Evidence collected from external systems must follow authorized access and bounded scope. Reconstruction is not permission to probe, exploit or bypass an external target. Active testing requires separate owner authorization and an isolated approved range.

## 6. Branching cognition and competing hypotheses

HYPERSYNTH-style branching is represented as an explicit evidence-linked graph, not an undocumented list of model thoughts.

Each branch records:
- objective and claim(s) under investigation;
- parent branch and fork reason;
- assumptions, premises and source references;
- predicted observations and falsifiers;
- methods, models, tools and versions used;
- resource/time budget and stop condition;
- supporting, refuting and missing evidence;
- dissent, reviewer comments and merge disposition.

Branch operations:
- FORK creates a new immutable branch lineage.
- EXPLORE adds evidence/inference records without mutating parent.
- CHALLENGE introduces counterexamples or adversarial tests.
- RECONCILE compares claims, assumptions, evidence and failure domains.
- MERGE creates a new synthesis version retaining source branch IDs and unresolved disagreements.
- REJECT preserves the branch and reason; it does not delete history.
- PARK marks a branch unresolved or resource-deferred.
- REOPEN occurs when a correction, new evidence, drift or invalidated premise arrives.

A branch cannot merge merely because multiple agents agree. Merge policy depends on claim risk, source independence, falsifiability, evidence coverage and domain authority. High-impact claims require explicit dissent preservation and often an independent evaluator.

## 7. Contradiction and source-correction protocol

Contradiction is a first-class record, not a string comparison or last-write-wins conflict.

Classify at least:
1. logical contradiction under identical scope/time;
2. apparent contradiction caused by different definitions or units;
3. temporal change (both claims true at different valid times);
4. jurisdiction/context mismatch;
5. source disagreement or measurement uncertainty;
6. model/simulation disagreement;
7. provenance/custody failure;
8. stale or revoked source;
9. incompatible schema or transformation;
10. unresolved contradiction.

Resolution sequence:
- preserve both claim versions and evidence;
- normalize terms, units, scope, valid time and authority;
- test whether claims are genuinely mutually exclusive;
- identify source lineage and correlated failure domains;
- request targeted discriminating evidence;
- evaluate counterexamples and alternative hypotheses;
- issue a typed resolution (coexist, narrow scope, temporal split, prefer scoped authority, supersede, reject, remain disputed);
- commit the resolution under the owning authority;
- invalidate/recompute dependent decisions and derived claims as required.

Never resolve a material contradiction by deleting the losing record, averaging incompatible values, choosing the newest wall-clock timestamp or counting repeated model outputs.

## 8. Knowledge graph consistency across devices and regions

Knowledge graph replication and epistemic validity are separate systems.

Each aggregate has one explicit authority model:
- single writer with fenced handoff;
- quorum commit for defined high-impact classes;
- append-only multi-writer event stream with causal reconciliation;
- CRDT only for low-risk fields whose merge algebra and deletion behavior are proven.

The selected model is per aggregate class, not a global assumption.

A replica stores:
- authority and owner;
- aggregate version and causal parents;
- commit level (local, regional, federated);
- signed checkpoint and previous digest;
- schema/ontology version;
- tombstones, corrections and revocations;
- freshness and replication watermark.

Replica agreement proves state convergence under a protocol, not factual truth. A federated commit cannot silently promote a claim beyond its verifier/admission scope. Offline nodes retain local pending changes and reconcile conflicts after rejoin; they do not overwrite newer authority from stale clocks.

## 9. Memory admission, retrieval and forgetting

Memory tiers are policy-controlled materializations of canonical records, not independent sources of truth.

- Working memory: short-lived task context; no canonical promotion.
- Episodic memory: committed event/operation summaries with provenance and retention.
- Semantic memory: admitted claims with evidence graph and validity scope.
- Procedural memory: versioned skills/procedures with qualification and test evidence.
- Shared/federated memory: records whose owner explicitly permits cross-node access and whose authority/commit requirements are met.
- Derived indexes: search/embedding/cache structures, rebuildable from canonical records and never authoritative alone.

Admission requires identity, policy, provenance, scope, evidence sufficiency, contradiction status, freshness, privacy/retention compliance and owner receipt. Retrieval returns the epistemic status and provenance alongside content. If sources have been corrected or revoked, dependent claims and answers must be marked stale pending recomputation.

For deletion requests, separate payload deletion, derived index invalidation, replica deletion, legal hold and minimal audit tombstone. Retain only what law and owner policy permit; a hash or tombstone is not a license to retain sensitive content indefinitely.

## 10. Calibration, evaluation and epistemic reliability

Calibration must be domain-specific and empirically measured. No universal confidence calibration can be assumed across medicine, finance, cyber, engineering, law, environment or social impact.

Each evaluation campaign binds:
- case set and version;
- train/dev/holdout partition and custodian;
- model/provider/runtime/prompt/tool digests;
- evaluator identity and independence domain;
- expected labels/oracle and provenance;
- execution receipt and raw outputs;
- scoring rule, uncertainty interval and error taxonomy;
- subgroup, temporal and distribution-shift analysis;
- reproducibility package and decision threshold.

Report separately:
- accuracy/error and coverage;
- calibration (e.g. reliability bins, Brier/log score where appropriate);
- abstention and escalation quality;
- false acceptance/false rejection;
- source/evaluator independence;
- temporal drift and out-of-distribution behavior;
- cost/latency and reproducibility.

Holdout labels and oracle remain inaccessible to the system being evaluated until the evaluation is sealed. A generated test case is not an executed test; a typed evidence string is not an authenticated result. FINCH heuristic severity or metacognitive pass ratios must not be labeled calibrated probabilities.

## 11. MIRROR WORLD and Reality Bridge

Mirror World maintains a model of a declared system/environment for analysis and safe simulation. Every world model has:
- modeled boundary and excluded elements;
- source observations and provenance;
- structural/behavioral assumptions;
- parameter and version lineage;
- uncertainty and unobserved coverage;
- simulator/runtime digest and deterministic seed where applicable;
- predicted outputs and falsifiers;
- validation data not used to tune the model;
- authorized synchronization policy and freshness window.

Reality Bridge compares predictions to independently acquired observations. It records:
- mapping from model entities/states to real-world entities/states;
- sensor/source authority and capture chain;
- timestamp and causal uncertainty;
- predicted versus observed delta;
- residuals, confidence intervals and known blind spots;
- whether discrepancy is sensor, mapping, model, environment or unknown;
- recalibration/reopen decision and approval.

A simulation result remains SIMULATED. A local `verified=True` flag, successful symbolic action or internally consistent model does not establish real-world verification. A Reality Bridge record is evidence of a comparison, not permission to actuate. Any real-world action has a separate W01/W02/W05/W08 authority and operation lifecycle.

## 12. Authorized systems understanding and reconstruction

System understanding is built from authorized, bounded observations:
- declared inventory and configuration;
- source/build artifacts and dependency manifests;
- protocol traces or logs supplied under authority;
- documented interfaces and behavior;
- controlled test observations in an owned lab/range;
- versioned system models and competing reconstructions.

A reconstruction claim must state coverage and blind spots. Static structure, runtime behavior, dependency graph, security properties and operational equivalence are distinct claim classes. A source-level call graph does not prove deployed traffic paths; a synthetic range does not prove real target behavior; a successful replay does not prove all environmental states.

High-impact reconstruction requires independent holdout behavior tests, counterexamples and reviewer sign-off. Scope expansion requires renewed authorization.

## 13. Governed evolution of NORYX7 itself

Architecture, policies, models, schemas, skills, prompts, tools and memory rules evolve through a controlled change lifecycle:

1. **Propose:** LearningChangeProposal states problem, evidence, owner, scope and expected benefit.
2. **Capture baseline:** exact source/build/config/schema/policy digests and current behavior.
3. **Analyze impact:** affected workstreams, authority, state schemas, security boundaries, privacy, cost, migration and rollback.
4. **Generate alternatives:** at least one conservative alternative and one no-change option for material changes.
5. **Simulate:** run only in declared synthetic/staging environment; mark results SIMULATED.
6. **Challenge:** independent reviewer, threat model, counterexample and regression impact.
7. **Authorize:** named owner accepts the change under policy and change-control authority.
8. **Stage:** signed artifact, compatibility window, canary scope, resource and rollback limits.
9. **Observe:** compare actual metrics and behavior to predeclared acceptance thresholds.
10. **Commit:** update authoritative version only after required evidence and owner approval.
11. **Rollback/revoke:** restore prior signed artifact/state or revoke affected grants; preserve audit trail.
12. **Requalify:** dependent specialists, models, claims, tools and Mirror World mappings are revalidated.

No agent, model, specialist, memory subsystem or self-modifying process may unilaterally change its own authority, production policy, trust root, safety boundary, verification oracle or financial control. Learning may propose; authority owners dispose. Emergency change is separately scoped, time-limited, independently reviewed and automatically reopened for post-incident review.

## 14. Decision impact and downstream invalidation

A DecisionRecord binds:
- authorized principal and policy version;
- claim/evidence/branch versions used;
- alternatives considered and dissent;
- risk/impact class and affected parties;
- assumptions, expiry and reopen triggers;
- decision owner and approval receipt;
- execution operation IDs and outcome/commit receipts;
- measured real-world impact where applicable.

When an input claim is corrected, revoked or stale:
1. traverse the dependency graph;
2. identify decisions, plans, model updates and downstream claims;
3. compute affected scope and severity;
4. mark dependents stale/disputed;
5. suspend high-impact automated reuse where required;
6. request re-verification or owner review;
7. issue correction/rollback operations with receipts;
8. preserve lineage and notify authorized consumers.

This is not retroactive erasure. It is controlled invalidation and recomputation.

## 15. Workstream ownership

| Stream | Knowledge/evolution responsibility |
|---|---|
| W01 | Claim/decision actor identity, consent, authority, delegation and issuer trust |
| W02 | Branch execution lifecycle, operation identity, orchestration and change workflow |
| W03 | Canonical knowledge aggregates, memory tiers, custody, replication, retention and deletion |
| W04 | Agent lineage, branch worker identity, capability and qualification |
| W05 | Source/provider interfaces, acquisition budgets, effect receipts and external data access |
| W06 | Evidence ontology, claim verification, evaluator independence, calibration and falsification |
| W07 | World model, simulation lineage, Reality Bridge and synthetic/real boundary |
| W08 | Device capture consent, offline custody, user data sovereignty and local memory |
| W09 | Cryptographic provenance, signatures, key lifecycle, audit, artifact integrity and rollback |
| W10 | Domain ontology, specialist qualification, scope and domain calibration |
| W11 | Federated knowledge replication, causal reconciliation, regional authority and recovery |
| W12 | Decision impact, financial/market claims, governance, consent and impact measurement |

## 16. Open architecture decisions

| ADR | Decision | Owners | Status |
|---|---|---|---|
| ADR-KG-001 | Canonical claim/evidence schema, identifiers and ontology versioning | W03, W06, W10 | OPEN |
| ADR-KG-002 | Epistemic status model and permitted downstream uses | W01, W03, W06 | OPEN |
| ADR-KG-003 | Evidence custody, multimodal transformation and consent envelope | W05, W08, W09 | OPEN |
| ADR-KG-004 | Branch lineage, merge/reject/reopen and dissent preservation | W02, W04, W06 | OPEN |
| ADR-KG-005 | Contradiction classification, resolution authority and invalidation propagation | W03, W06, W11 | OPEN |
| ADR-KG-006 | Aggregate consistency, replication, CRDT eligibility and commit levels | W03, W09, W11 | OPEN |
| ADR-KG-007 | Memory admission/retrieval/deletion and derived-index lifecycle | W03, W08, W09 | OPEN |
| ADR-KG-008 | Calibration, holdout custody, evaluator independence and scoring | W06, W09, W10 | OPEN |
| ADR-KG-009 | Mirror World model validity and Reality Bridge evidence contract | W06, W07, W09, W10 | OPEN |
| ADR-KG-010 | Self-evolution change authority, staging, rollback and requalification | W01, W02, W06, W09, W11 | OPEN |
| ADR-KG-011 | Decision dependency graph, impact trace and correction propagation | W03, W06, W11, W12 | OPEN |

## 17. Future acceptance and adversarial scenarios

1. A duplicated model response cannot become independent corroboration.
2. Two agent IDs sharing provider, corpus, prompt and toolchain are detected as one correlated evidence domain.
3. Conflicting claims with different units, jurisdictions or valid times are not incorrectly collapsed.
4. Source correction invalidates dependent claims and decisions within a measured propagation bound.
5. A stale offline replica cannot overwrite a newer fenced aggregate.
6. A multimodal digest cannot be mistaken for capture authenticity or consent.
7. A simulation-only finding cannot enter a verified-real-world tier.
8. A Reality Bridge discrepancy reopens the model and preserves residuals and unknown causes.
9. A holdout evaluator cannot leak labels to the evaluated model or agent.
10. Calibration degrades under distribution shift and triggers abstention/requalification.
11. A self-proposed architecture change cannot authorize or deploy itself.
12. Rollback preserves audit and invalidates dependent qualifications where required.
13. Deletion propagates to payloads, replicas, embeddings, caches and derived artifacts under policy.
14. Decision impact can be traced to exact claim/evidence versions and operation receipts.
15. A federated consensus on a claim is not treated as proof of empirical truth.

These are future test specifications. No tests, calibration campaign, external observation or production qualification were run by this architecture-only pass.

## 18. Closure boundary

This document does not implement a global epistemic database, evidence graph, semantic theorem prover, independent oracle, calibrated domain model, Reality Bridge sensor network, autonomous self-modifier or federated memory consensus. It does not claim that every NORYX7 knowledge item is presently provenance-bound or that all external observations are available.

It does not revise historic unique-gap totals or claim exhaustive source/callsite inventory. Earlier source audits use older source-tree snapshots; the ten source anchors in section 2 are the current bounded anchors for this pass.

**W01–W12 remain PARTIAL.** Architecture-only boundaries remain in force. Owners must review and accept the ADRs; architecture closure precedes integration, and integration precedes full adversarial verification.
