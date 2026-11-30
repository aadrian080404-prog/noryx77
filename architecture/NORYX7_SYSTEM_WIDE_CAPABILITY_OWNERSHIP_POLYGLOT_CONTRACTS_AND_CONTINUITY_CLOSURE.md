# NORYX7 — System-Wide Capability Ownership, Polyglot Contracts and Continuity Closure

**Status:** architecture proposal; source-tree reconciled at the exact snapshot below, not implementation or operational evidence  
**Phase:** ARCHITECTURE-ONLY  
**Repository:** `aadrian080404-prog/noryx77`  
**Branch:** `architecture/system-wide-closure-mirror-world-2026-11-21`  
**Inspected HEAD:** `918b79c9e5aed9a8ec2146d1510a6fceded6a85f`  
**PR:** #212, open, draft, unmerged  
**Canonical planes:** 18; unchanged  
**Workstreams:** W01–W12; all remain PARTIAL

## 1. Purpose and non-goals

This document advances the system-wide closure from lifecycle definition to capability ownership and interface closure. It provides one reconciliation frame for:

1. capability inventory and realization status;
2. canonical component ownership and composition roots;
3. cross-module interfaces and handoff contracts;
4. language-neutral Python/Kotlin/Go/Rust boundaries;
5. device, edge, regional and cloud continuity;
6. cognitive-to-specialist capability binding;
7. fault, recovery and indeterminate-effect handling;
8. objective W01–W12 completion criteria;
9. evidence required before integration can begin.

It does not create a second runtime, a new plane taxonomy, a new identity authority, a universal wire implementation or a duplicate ADR namespace. It does not claim that path presence proves execution, that a source-level primitive is composed, or that a document is an accepted decision.

No runtime, test, workflow, dependency, build, deployment or configuration files are changed by this architecture proposal. No integration or test campaign is authorized here.

## 2. Exact inventory snapshot and interpretation

The recursive Git tree for inspected HEAD `918b79c9e5aed9a8ec2146d1510a6fceded6a85f` returned 594 entries, including 513 blobs, with no truncation.

| Artifact class | Tree count | Interpretation |
|---|---:|---|
| Python | 331 | Largest implementation/test surface; multiple overlapping runtime and subsystem paths |
| Kotlin | 13 | Android Browser and JARVIS bridge surfaces; not one unified mobile runtime |
| Go | 1 | Minimal JARVIS gateway entry point |
| Rust | 1 | Minimal JARVIS runtime library entry point |
| Swift | 4 | iOS-related surface files |
| Markdown | 122 | Architecture, product, operational and repository documentation |
| YAML | 9 | Workflow/configuration manifests |
| Other | 32 | Gradle, XML, TOML, JSON, HTML, shell/support artifacts and binary |
| **Total blobs** | **513** | Exact tree snapshot only |

Counts are by file extension, not by executable LOC, build inclusion, runtime reachability or production deployment. The Go and Rust entries are especially small surfaces in this snapshot; their presence must not be described as a completed polyglot platform. Kotlin files are distributed across the Browser and Android bridge; the count does not prove a single Android application boundary.

### 2.1 Observed representative anchors

| Surface | Exact source anchor | Observed responsibility | Not established |
|---|---|---|---|
| Python operational runtime | `noryx7_runtime/engine.py` | RuntimeEngine with scheduler, adapter, identity, authorization proof, replay guard, journal and attestation dependencies | One global composition root; all ingress parity; distributed effect reconciliation |
| Python legacy/core runtime | `core/runtime.py` | NORYXRuntime composition of policy, ActionGate, verification, memory, state, audit and agent routing | Canonical ownership relative to operational/HYPERSYNTH/JARVIS runtimes |
| Python gateway adapter | `gateway/runtime_adapter.py` | Translates browser request to OperationalNORYXRuntime and checks result status/verification | Client ID is an authenticated enrolled principal; all gateway/session paths bind device identity |
| Python ecosystem dispatch | `ecosystem/dispatch_contract.py` | Typed front-to-front dispatch receipt with intent/execution/principal IDs and evidence digest | Signature, external durable custody, full operation/effect/commit graph |
| Kotlin Browser gateway client | `noryx-browser/.../NoryxGatewayClient.kt` | HTTPS-required release transport, bootstrap session, client ID and execution request | Server-side principal enrollment, device attestation, token revocation and shared wire parity |
| Kotlin navigation policy | `noryx-browser/.../NavigationPolicy.kt` | Main-frame HTTPS URL admission | Complete browser sandbox or all WebView threat classes |
| Kotlin JARVIS bridge | `android/.../AudioWakeBridge.kt` | Device-side audio wake interface | Permission lifecycle, audio pipeline implementation or cross-device authority |
| Go gateway | `services/jarvis-gateway-go/main.go` | `/health` and `/digest` HTTP handlers; SHA-256 body digest | Authentication, authorization, body bounds, signed receipt, durable execution or full gateway behavior |
| Rust runtime | `services/jarvis-runtime-rs/src/lib.rs` | ExecutionEnvelope, JSON serialization digest and deny-by-default authorization helper | Canonical cross-language serialization, principal verification, durable state, runtime execution or full receipt validation |

The above is a bounded direct inspection of representative anchors at the stated commit. It is not a full call-site audit. The source findings must remain scoped to those files and this snapshot.

### 2.2 Immediate architectural consequences

- There are multiple Python runtime/composition surfaces. Their names and imports do not establish which is canonical for every deployment.
- The gateway's client identifier is not, by itself, an authenticated principal or device credential.
- A digest endpoint produces a content digest, not a signed attestation, authorization receipt or proof of effect.
- A JSON serialization digest in Rust is not automatically equivalent to Python canonical JSON. Cross-language byte identity needs one normative canonicalization profile and conformance vectors.
- The Kotlin client, Go gateway and Rust library do not yet demonstrate one interoperable end-to-end operation protocol.
- The source tree contains one Go and one Rust source file in this snapshot. Treat them as bounded prototypes/surfaces, not mature service planes.

## 3. Capability realization model

Every capability is registered as a capability record, not inferred from a module name. Required fields:

- `capability_id`: stable namespaced identifier;
- `canonical_name` and bounded purpose;
- `primary_owner`: exactly one W01–W12 owner;
- `contributing_streams`: zero or more consumers/contributors;
- `canonical_component` and declared compatibility adapters;
- `source_anchors`: path, symbol, inspected commit and evidence scope;
- `composition_roots`: concrete process/device/region roots, or `NOT_ESTABLISHED`;
- `interfaces`: schema ID, version, transport and compatibility profile;
- `authority`: principal, issuer, policy and state authority requirements;
- `data_classes`: classification, purpose, residency, retention and deletion;
- `side_effects`: none, reversible, externally visible, financial, safety-critical;
- `failure_contract`: denied, unavailable, degraded, unknown outcome, quarantined or recovery required;
- `resource_bounds`: time, bytes, memory, tokens, fan-out, retries, cost and concurrency;
- `evidence_status`: one of the states below;
- `open_gaps`, `adr_refs`, `acceptance_profile` and accountable decision owner.

Use two independent axes:

**Architecture axis:** UNKNOWN → DISCOVERED → MAPPED → CONTRACTED → DECIDED → (FROZEN or DEFERRED).

**Realization/evidence axis:** ABSENT → SOURCE_PRESENT → COMPOSED → INTEGRATION_VERIFIED → OPERATIONALLY_VERIFIED.

These axes must never be collapsed. A capability may be CONTRACTED but ABSENT; SOURCE_PRESENT but MAPPED only in part; COMPOSED in one process but unavailable in another region. A test passing in one environment cannot promote all deployment scopes.

## 4. Canonical capability families and ownership

The following ownership is normative as a design proposal. It does not grant authority beyond the existing owner/issuer rules.

| Capability family | Primary owner | Canonical responsibility | Consumers / dependencies |
|---|---|---|---|
| Principal, identity, consent, delegation, policy and revocation | W01 | Resolve who/what acts, scope, issuer and current authority | All streams; especially W02/W04/W08/W09 |
| Operation lifecycle and composition | W02 | Operation identity, ingress normalization, lifecycle coordinator and transition orchestration | W01/W03/W04/W05/W06/W08 |
| Aggregate state, journal, memory and recovery | W03 | State ownership, durable transitions, commit, correction, retention and restore | W01/W02/W06/W09/W11 |
| Agent identity, qualification, lease and result admission | W04 | Agent lifecycle, skill evidence, delegation attenuation, assignment, cancellation and admission | W01/W02/W05/W06/W09/W10/W11 |
| Tool/provider/model/resource routing | W05 | Provider selection, capacity admission, reservations, egress request and usage measurement | W01/W02/W04/W08/W09/W11/W12 |
| NEXUS/FRL/evidence and epistemic state | W06 | Claim/evidence lineage, uncertainty, source custody, semantic/proof evaluation and admission | W01/W03/W04/W07/W09/W10/W12 |
| MIRROR WORLD and Reality Bridge | W07 | Scenario/model manifests, simulation isolation, calibration and non-actuating bridge | W01/W03/W06/W08/W09/W10/W11 |
| Surface, device, offline and network presence | W08 | Capture, consent UX, device-local controls, network lease and offline continuity | W01/W02/W03/W05/W09/W11 |
| Security, cryptographic trust, audit and release assurance | W09 | Trust roots, key lifecycle, authenticated receipts, egress enforcement, incident and release controls | All streams; independent assurance boundary |
| Specialist and domain assurance | W10 | Domain manifest, qualification, scope, method, uncertainty and escalation | W01/W04/W06/W07/W09/W12 |
| Federation, placement, operations and recovery | W11 | Node/region/cell membership, capacity, locality, failure domains, SLO/DR and rejoin | W01/W02/W03/W04/W05/W08/W09 |
| Economy, governance, settlement and impact | W12 | Budget authority, ledger, compensation, beneficiary rules, dispute and impact evidence | W01/W03/W05/W06/W09/W10/W11 |

### 4.1 Duplicate and orphan resolution rule

A component with overlapping behavior is not deleted or silently promoted. Register:
1. its current responsibility and callers;
2. the canonical owner;
3. whether it is the canonical implementation, compatibility adapter, deprecated path or unresolved candidate;
4. migration and dual-run requirements;
5. state/authority ownership during transition;
6. rollback and removal criteria.

An orphan is a component, interface, data class, job or surface without a lifecycle owner. A duplicate is only established when responsibility, state authority and acceptance semantics overlap—not merely because names look similar.

## 5. Canonical inter-module handoff

Every cross-plane handoff MUST use a versioned typed envelope. Language-specific classes may differ, but the semantic fields and validation rules are shared.

### 5.1 Common envelope

Required semantic fields:

- `schema_id`, `schema_version`, `canonicalization_profile`;
- `message_id`, `operation_id`, `attempt_id`, `causation_id`, `correlation_id`;
- `issuer_principal_id`, `subject_principal_id`, `audience`;
- `issued_at`, `expires_at`, `policy_epoch`, `trust_epoch`;
- `payload_type`, `payload_digest`, `data_classification`;
- `authority_ref`, `provenance_refs`, `trace_ref`;
- `signature` or explicit `unsigned_local_only` profile;
- `delivery_semantics`, `idempotency_key` and `retry_class`.

A correlation ID is not an operation ID. A client ID is not a principal ID. An agent ID is not an issuer identity. A payload digest is not a signature, consent proof or truth claim.

### 5.2 Lifecycle-specific records

| Record | Issuer | Consumer / authority | Required binding |
|---|---|---|---|
| IntentReceipt | Ingress adapter | W02 | Source, principal candidate, raw-input custody and consent |
| UnderstandingReceipt | W02/W06 cognitive subsystem | W02 | Claims, uncertainty, ambiguity and evidence refs |
| TaskGraphReceipt | W02 | W04/W05 | Complete DAG, dependencies, constraints and parent authority |
| DeliberationReceipt | W06/HYPERSYNTH | W02 | Alternatives, dissent, assumptions, falsifiers and lineage |
| PlanReceipt | W02/W05 | W01 policy authority | Exact plan digest, resources, expected effects and stop rules |
| AuthorizationReceipt | W01 or delegated policy issuer | W02/W04/W05 | Principal, exact action, target, scope, expiry, policy epoch and plan digest |
| AdmissionReceipt | W04/W05/W11 | W02 | Qualified worker, capacity reservation, lease and fencing epoch |
| DispatchReceipt | W02/W04 | W05/provider or worker | Operation/attempt IDs, exact task digest, lease and egress policy |
| EffectReceipt / UnknownOutcomeRecord | Authoritative provider/observer or reconciliation service | W03/W06 | Target, idempotency reference, effect identity, observation and custody |
| VerificationReceipt | W06/W09/W10 independent verifier according to risk | W03/W02 | Claim-specific criteria, evidence, independence and limitations |
| StateCommitReceipt | W03 aggregate authority | W02/W06/W09 | Expected aggregate version, verified state transition and fencing epoch |
| MemoryAdmissionReceipt | W03 with W06 eligibility | Memory fabric | Commit reference, scope, consent, retention and correction lineage |
| ClosureReceipt | W02 with required authorities | Audit/governance | Complete receipt graph and no unresolved blocking state |

No record may claim the work of the next stage. A dispatch receipt proves dispatch acceptance only. An effect receipt proves only the scoped effect it authenticates. Verification does not commit state. Commit does not automatically authorize memory promotion. Memory admission does not authorize system self-modification.

## 6. Python/Kotlin/Go/Rust interoperability profile

### 6.1 Language neutrality

The normative contract is a schema and state machine, not a Python dataclass, Kotlin data class, Go struct or Rust struct. Each language provides an adapter and conformance suite.

The initial transport-neutral representation is canonical UTF-8 JSON with:
- explicit schema ID and version;
- deterministic field ordering and canonical number/string rules;
- no NaN or Infinity;
- normalized Unicode under the declared profile;
- explicit null/omission semantics;
- bounded payload size and nesting;
- strict unknown-field policy per version;
- integer timestamps in one declared unit;
- digest computed over canonical bytes, never arbitrary serializer output.

A future binary encoding may be introduced only as a versioned negotiated profile with the same semantic test vectors.

### 6.2 Language responsibilities

| Language | Intended bounded role in this snapshot | Contract obligations |
|---|---|---|
| Python | Cognitive orchestration, runtime, memory, evidence, policy and service adapters | Validate canonical schemas at ingress/egress; preserve operation lineage; never leak Python-only types |
| Kotlin | Browser/device UX, local capture, navigation, permission and device bridge | Enforce local consent and transport rules; treat client/device labels as untrusted until enrolled; never own global policy |
| Go | Bounded gateway/transport service surface | Strict request limits, authenticated identity, explicit error mapping, context cancellation, timeouts and structured receipts |
| Rust | Typed low-level runtime/protocol/verification primitives | Explicit parse/validation errors, canonical serialization conformance, bounded resource use and no panic on untrusted input |

### 6.3 Mandatory conformance vectors

Every language adapter must pass the same shared fixtures:
1. identical semantic envelope → identical canonical bytes and digest;
2. reordered input fields → same canonical digest where profile permits;
3. Unicode normalization and escaping edge cases;
4. integer/decimal boundaries and negative-zero policy;
5. missing, null, unknown and duplicate fields;
6. invalid/expired signature and wrong audience;
7. stale policy/trust epoch and revoked principal;
8. same operation with distinct attempt IDs;
9. duplicate delivery and idempotency replay;
10. oversized/deeply nested/malformed payload;
11. timeout and cancellation with unknown remote outcome;
12. schema compatibility and explicit unsupported-version rejection.

The current Rust JSON serialization and Go digest handler are not evidence that these vectors already pass. They are source anchors for future adapter work only.

## 7. Device, edge, regional and cloud topology

NORYX7 uses federated placement, not a hidden central mother-node. A node may participate voluntarily and revocably; its presence, data and compute are bounded by local policy and its current lease.

| Scope | Owns locally | May consume | Must not claim |
|---|---|---|---|
| Device | Local identity keys, user consent, local cache/state, capture and device policy | Regional/cloud capabilities under scoped lease | Global commit, global identity authority or remote effect without receipt |
| Edge node | Local queue, bounded compute, local policy cache, connectivity and device relay | Regional placement and approved services | Fresh revocation beyond its policy freshness window |
| Regional cell | Regional scheduler, capacity, residency boundary, replica coordination and recovery | Federated control and approved cloud services | Global consensus from local quorum alone |
| Cloud service | Shared stateless/authorized services, large compute, durable service endpoints | Regional/device requests under explicit authority | Ownership of user devices, local consent or all regional data |
| Federation | Membership, cross-region policy and aggregate acceptance rules | Signed receipts and scoped replicated state | One global transaction when partitions or quorum requirements are unmet |

### 7.1 Connectivity on demand

Network presence is a lease-backed capability, not a permanent assumption:
- device may disable external connectivity by default;
- a request obtains a scoped, expiring network lease;
- lease binds purpose, destination/service, data class, byte/time budget and operation;
- revocation or expiry blocks new egress;
- in-flight effects remain subject to reconciliation;
- emergency and safety exceptions are explicit, narrowly scoped and audited.

Turning connectivity off does not prove that all radios, local networks, background transports or hardware interfaces are disabled. The platform-specific enforcement profile must enumerate the actual controllable interfaces and residual attack surface.

### 7.2 Federation and commit

Local commit, regional acceptance and federated commit are distinct states. A node partitioned from required authorities may retain a local pending record but cannot fabricate a global commit. Rejoin performs authenticated reconciliation, conflict handling and revocation refresh before new privileged actions.

## 8. Failure, continuity and recovery contract

The following outcomes are distinct and must survive every language and transport adapter:

- `DENIED`: policy/authority rejected the request;
- `INVALID`: schema or invariant failed;
- `UNAVAILABLE`: dependency cannot be reached;
- `DEGRADED`: bounded service remains but some guarantees are absent;
- `PARTIAL`: some declared subtasks/effects completed;
- `UNKNOWN_OUTCOME`: external effect may have occurred; reconcile before retry;
- `QUARANTINED`: output/worker/evidence cannot be trusted or admitted;
- `PENDING_COMMIT`: verification succeeded but aggregate commit is unresolved;
- `COMMITTED_LOCAL`: local authority committed; federation remains pending;
- `COMMITTED_FEDERATED`: required federation acceptance is evidenced;
- `CLOSED`: all required receipts and reconciliation are terminal.

Rules:
1. Timeout is not proof of no effect.
2. Cancellation is not rollback.
3. Compensation is a new authorized operation.
4. Retry preserves operation ID and creates a new attempt ID.
5. Non-idempotent provider calls require idempotency or target reconciliation.
6. A stale lease/fencing epoch blocks dispatch and commit.
7. Failed verification preserves output as unverified; it does not erase the evidence.
8. Commit failure does not promote memory.
9. Recovery revalidates trust roots, revocation freshness, schema compatibility and data integrity.
10. A node returning from partition does not resume privileged work until re-enrollment/reconciliation gates pass.

### 8.1 Recovery sequence

`DETECT → ISOLATE → PRESERVE → CLASSIFY → RECONCILE → RESTORE → REQUALIFY → RESUME`

- DETECT: identify failure domain and last trusted epoch.
- ISOLATE: stop new privileged work and restrict egress.
- PRESERVE: retain journals, receipts and volatile evidence where safe.
- CLASSIFY: distinguish no-effect, known-effect, partial-effect and unknown-effect.
- RECONCILE: query authoritative provider/aggregate and resolve duplicates/conflicts.
- RESTORE: restore from authenticated checkpoints with tombstones and schema migration.
- REQUALIFY: refresh identity, policy, keys, leases, worker and model qualification.
- RESUME: gradual admission with explicit limits and monitoring.

Recovery owner is W03 for state/memory semantics, W09 for trust restoration, W11 for infrastructure/federation, W01 for principal/policy revalidation and W02 for operation resumption. No single recovery controller silently overrides those authorities.

## 9. Cognitive-to-specialist capability binding

HYPERSYNTH is the cognitive substrate and coordinator of reasoning, not the owner of every specialist's domain truth or authority.

The handoff is:
1. HYPERSYNTH emits a typed task/claim request with objective, constraints, uncertainty and required evidence.
2. W10 resolves a specialist manifest: domain, subdomain, qualification, scope, jurisdiction, standards, units, expiry, conflict disclosures and allowed methods.
3. W04 verifies the worker/agent identity and binds the qualified skill to a bounded lease.
4. W06 defines admissible evidence and independent verification criteria.
5. W07 supplies simulation only when the model is admitted for the stated domain and fidelity.
6. W01 authorizes any consequential action separately.
7. W03 commits the verified result and applies memory admission policy.
8. W12 governs budgets, settlement and impact claims where relevant.

A specialist label, routing keyword, model name or agent persona is not proof of qualification. A specialist may advise or verify within scope but cannot self-authorize the action it recommends. High-impact domains require named human escalation and an independent reviewer.

## 10. Governance and economic integrity

Every consequential operation carries linked records for:
- budget estimate, reservation and actual usage;
- payer/beneficiary/purpose identity and eligibility;
- financial authority and dual-control requirement;
- provider charges and usage receipt;
- ledger posting and reconciliation;
- compensation/settlement status;
- impact baseline, counterfactual, measurement method and attribution limits;
- dispute, appeal, correction and retention lifecycle.

Usage metering, accounting, payment authorization, settlement and public impact reporting are separate capabilities with separate issuers. A successful task is not proof of economic value or net social/environmental impact. Agents cannot approve their own payments or certify impact from their own generated output.

## 11. W01–W12 objective completion gates

All streams remain PARTIAL until the relevant evidence is present. These gates are minimum conditions, not claims that current work has met them.

| Stream | Minimum architecture closure | Required evidence before integration | Current disposition |
|---|---|---|---|
| W01 | Principal/issuer/delegation/policy/revocation model and authority graph | Complete principal classes, issuer matrix, revocation freshness, device binding, threat and offline cases | PARTIAL |
| W02 | One operation lifecycle and deployment composition model; compatibility adapters mapped | Every ingress/entrypoint/call site mapped to coordinator, exact operation IDs, no hidden alternate authority | PARTIAL |
| W03 | Aggregate ownership, journal/outbox, commit, memory, correction and recovery contracts | Every store/journal/checkpoint/replica mapped; transaction and crash/partition matrix | PARTIAL |
| W04 | Agent identity/skill/lease/delegation/dispatch/admission/cancellation model | All invocation paths and worker incarnations mapped; concurrency, DAG coverage, stale result and fairness semantics | PARTIAL |
| W05 | Provider/model routing separated from agent allocation, scheduling, placement and egress | Provider adapters, quotas, reservation, retry/idempotency and cost/usage receipt map | PARTIAL |
| W06 | NEXUS/FRL schema, evidence custody, epistemic states and verifier trust | Claim/source/evidence graph; canonicalization; independence; proof checker; calibration and contradiction cases | PARTIAL |
| W07 | MIRROR WORLD scenario/model/fidelity and non-actuating Reality Bridge | Domain model manifests, calibration/holdout/OOD evidence and simulation-vs-observation boundary | PARTIAL |
| W08 | Ingress parity, device enrollment, consent, network lease and offline/rejoin | Browser/JARVIS/mobile/API matrix, platform-specific egress controls and offline revocation cases | PARTIAL |
| W09 | Trust roots, key custody/rotation/recovery, signed receipts, audit and release chain | Issuer/key inventory, threat model, egress enforcement, audit custody, supply-chain and incident evidence | PARTIAL |
| W10 | Specialist manifests, qualifications, standards, validity and escalation | Per-domain qualification/evidence matrix, reviewer independence, scope and calibration requirements | PARTIAL |
| W11 | Federation, placement, capacity, SLO/DR and node lifecycle | Node/region/cell authority, leases, failure domains, RTO/RPO, rejoin and capacity evidence | PARTIAL |
| W12 | Governance, budgets, ledger, settlement, compensation and impact | Issuer segregation, double-entry/reconciliation, beneficiary controls, independent impact and appeal model | PARTIAL |

A stream is not DECIDED until its contracts and alternatives have named accountable decision owners. A stream is not FROZEN until shared prerequisites are DECIDED or explicitly DEFERRED with accepted residual risk. Integration readiness is a separate gate after architecture review.

## 12. Architecture dependency order and parallel execution

Discovery and source reconciliation remain concurrent. Decision acceptance respects dependencies:

- Foundation cluster: W01 ↔ W02 ↔ W03, with W09 trust and W08 device identity as cross-cutting constraints.
- Execution cluster: W04 and W05 depend on principal, operation and state contracts.
- Epistemic cluster: W06 depends on identity/provenance and state lineage; W07 depends on W01/W03/W06.
- Surface/global cluster: W08 and W11 depend on identity, operation, resource and recovery contracts.
- Assurance/domain cluster: W09 applies across all; W10 depends on evidence and trust; W12 depends on identity, state, evidence, assurance and domain rules.

Parallel work must use one canonical schema registry, one decision backlog, one source traceability ledger and one gap graph. If two streams discover the same issue, preserve both observations and deduplicate only when invariant, failure mode, authority boundary and acceptance proof are equivalent.

## 13. Architecture freeze and integration-readiness gates

Before freeze:
- all 18 plane contracts map to canonical owners and actual source anchors;
- every capability has a realization status and composition root status;
- all entrypoints and call sites are mapped or explicitly declared out of scope;
- no unresolved duplicate runtime/state/identity authority remains;
- Python/Kotlin/Go/Rust schema vectors and error semantics are specified;
- external effects, unknown outcomes and recovery transitions are covered;
- all data classes have purpose, residency, retention, deletion and replica rules;
- every W01–W12 blocking issue has an owner and disposition;
- all B0/B1 decisions are DECIDED; B2/B3 are DECIDED or explicitly DEFERRED;
- PR and branch contain architecture-only changes; frozen baseline remains untouched.

Before integration:
- architecture freeze is explicitly approved;
- implementation owners and migration order are named;
- compatibility adapters and rollback strategy are specified;
- test environments, fixtures and evidence producers are defined;
- integration work is separately authorized.

Before operational verification:
- integration exists at the exact candidate commit;
- independent conformance, adversarial, recovery, security and load evidence exists;
- deployment scope and configuration are recorded;
- no status is inferred from documentation or file presence.

## 14. Open decision mapping — no duplicate ADR family

This document adds no new ADR namespace. It maps unresolved topics to existing decision families:

- runtime composition and operation identity → ADR-002/003 and ADR-OP family;
- component ownership/composition roots → ADR-OWN family and canonical ownership registry;
- ingress and polyglot schema parity → ADR-ING family and handoff schema catalog;
- federation, leases, placement and rejoin → ADR-FED family;
- NEXUS, knowledge provenance, memory and Reality Bridge → ADR-KG family;
- identity, revocation, cryptographic trust and issuer custody → ADR-B01/B08 and existing W01/W09 decisions;
- capability overlap, orphaning and acceptance evidence → existing cross-stream gap graph and system-wide gap register.

All referenced decisions remain subject to their existing status and owners. This synthesis does not accept, supersede or silently close them.

## 15. Explicit limitations of this pass

- The recursive tree inventory is exact for HEAD `918b79c9e5aed9a8ec2146d1510a6fceded6a85f`; semantic inspection is bounded to representative anchors and previously recorded source reconciliations.
- A full exhaustive symbol/call-site graph, runtime composition proof, all-provider effect audit and all-language conformance suite have not been completed.
- The Go and Rust files are minimal source surfaces; no claim is made that they are production services.
- No tests, builds, CI runs, deployment, benchmark or live operational checks were executed by this architecture pass.
- No W01–W12 stream is closed or frozen.
- PR #212 remains a draft and unmerged; the 2026-09-06 frozen baseline is outside this change.

**Disposition: ARCHITECTURE PROPOSAL / SOURCE-TREE SNAPSHOT RECONCILED / W01–W12 PARTIAL / INTEGRATION NOT AUTHORIZED.**
