# NORYX7 — Cross-Contract State, Identity, Receipt and Authority Interoperability Audit

**Status:** architecture-only interoperability audit; proposal, not accepted ADR  
**Snapshot:** PR #212 branch as fetched on 2026-12-02; PR head observed as `09cd831bfabe9d74b91acdeee8c7f0c441d57042`  
**Scope:** W01–W12; operation identity, state vocabulary, authority, effect evidence, commit, memory admission, offline sync and polyglot interoperability  
**Disposition:** no source, test, workflow, dependency, deployment or frozen-baseline change; all W01–W12 remain PARTIAL.

## 1. Why this audit exists

Several architecture documents independently specify compatible safety principles, but use overlapping state names, receipt types and authority descriptions. This audit checks their interoperability rather than adding another lifecycle or protocol taxonomy.

The governing safety properties are consistent across the reviewed documents:

- a retry is a new attempt under the same logical operation and effect scope, not a new authorization;
- timeout, exception, crash or missing response after possible dispatch preserves uncertainty;
- dispatch acknowledgement, handler return, provider acceptance, external effect, verification, local commit, global commit and memory admission are distinct facts;
- only the authority owning an external effect can issue its authoritative effect receipt;
- only the owning aggregate writer can issue its commit receipt;
- memory promotion follows the required verification and commit level;
- an identifier, digest, signature or local boolean does not independently establish truth, authority or successful effect.

The audit does **not** infer that the target contracts are implemented.

## 2. Reviewed architecture artifacts and exact branch blob identities

| Artifact | Blob SHA | Primary concern |
|---|---|---|
| `NORYX7_CANONICAL_OPERATION_IDENTITY_RETRY_TIMEOUT_AND_COMMIT_RECONCILIATION_ARCHITECTURE.md` | `bbe29d33856eca2f75e766f373f4b97a8f1fe25c` | Operation/effect/attempt identities; UNKNOWN_OUTCOME; commit reconciliation |
| `NORYX7_SINGLE_CYCLE_W01_W12_END_TO_END_ARCHITECTURE_RECONCILIATION.md` | `1bb1b060c5f6bf8f0f202702ebc7e6ef53b3810d` | End-to-end workstream handoffs and observed local mechanisms |
| `NORYX7_SOURCE_LEVEL_AUTHORITY_STATE_AND_EFFECT_CONFLICT_RECONCILIATION.md` | `a938555840fa5717d4c927bacf407ae8178f7809` | Multiple local authorities, journals, ingress and effect owners |
| `NORYX7_CROSS_PLANE_LIFECYCLE_EFFECT_COMMIT_AND_RECOVERY_SEMANTICS.md` | `e5852db5f837242f8fe8c12e59b22a715058d319` | Reservation/dispatch/effect/verification/commit boundaries |
| `NORYX7_CANONICAL_CROSS_PLANE_OPERATION_PROTOCOL_AND_CONTRACT_UNIFICATION_ARCHITECTURE.md` | `53fec96a033547b5a95671a5df4ac93bc09e7fe1` | Language-neutral record family, signatures, schemas and wire semantics |
| `NORYX7_W01_W12_ACCOUNTABILITY_AND_ACCEPTANCE_EVIDENCE_MATRIX.md` | `4247b9fee77f4252ffdea62461a8cf8b41378f19` | Workstream owner, producer, verifier and gate responsibilities |

These are branch blob identities for the listed documents. Source-level claims embedded in the documents may refer to older source snapshots; this audit does not silently upgrade those claims to current-source findings.

## 3. Proposed canonical state vocabulary and explicit aliases

The following mapping is a **compatibility proposal**, not an accepted state-machine amendment. A single canonical wire enum and versioned transition table must be approved before implementations map aliases.

| Canonical semantic state | Existing names found in reviewed artifacts | Required meaning |
|---|---|---|
| `DISPATCH_RESERVED` | `RESERVED`; reservation before dispatch | Capability/resource/effect scope reserved; no assertion that dispatch began |
| `DISPATCHED` | `DISPATCHED`; dispatch entered | A specific attempt crossed the dispatch boundary; not proof of target effect |
| `EFFECT_PENDING` | `EFFECT_PENDING` | Target may be processing; authoritative outcome not yet available |
| `EFFECT_UNKNOWN` | `UNKNOWN_OUTCOME`; `EFFECT_UNKNOWN`; `RECONCILIATION_REQUIRED` | Effect may have occurred; preserve uncertainty and prohibit unsafe retry |
| `EFFECT_RECONCILING` | `RECONCILING` | Query target or independent observer using stable effect identity |
| `EFFECT_CONFIRMED` | `EFFECT_CONFIRMED`; observed effect | Target effect authority or acceptable independent observer confirms effect |
| `EFFECT_REJECTED` | `EFFECT_REJECTED`; proven no-effect/rejection | Authoritative evidence proves no effect or target rejection; only then evaluate retry eligibility |
| `VERIFICATION_PENDING` | `VERIFYING` | Claim-specific verifier checks effect and postconditions |
| `VERIFIED` | `VERIFIED` | Required verification receipt accepted within its declared scope |
| `COMMIT_PENDING` | `COMMIT_PENDING` | Aggregate owner is attempting a versioned durable commit |
| `COMMIT_UNKNOWN` | `COMMIT_UNKNOWN`; commit outcome indeterminate | Commit may have succeeded; reconcile by operation and commit token |
| `COMMIT_RECONCILING` | `COMMIT_RECONCILING` | Query authoritative aggregate writer |
| `COMMITTED_LOCAL` | `COMMITTED_LOCAL`; durable local commit | Owning local authority has durable commit evidence |
| `COMMITTED_GLOBAL` | `COMMITTED_GLOBAL`; global commit | Declared federation consistency/quorum condition is met |
| `MEMORY_ELIGIBLE` | `MEMORY_ELIGIBLE`; admission-ready | Eligibility only; does not itself write memory |
| `MEMORY_ADMITTED` | Admission receipt accepted | Canonical memory/knowledge owner accepted a versioned admission record |
| `CLOSED` | `CLOSED` | All required terminal obligations and receipts are satisfied |

### 3.1 Normative transition constraints proposed

1. No alias may be interpreted as a terminal failure if the external effect or commit remains uncertain.
2. `DISPATCHED → COMMITTED` is invalid without the applicable effect and verification receipts, except for a pre-authorized pure-computation class with a typed `NO_EXTERNAL_EFFECT` determination.
3. `EFFECT_UNKNOWN` must not transition directly to a new non-idempotent dispatch. It must reconcile, obtain authoritative no-effect evidence, or enter manual review.
4. `COMMIT_UNKNOWN` must reconcile against the owning aggregate, not infer failure from a missing response.
5. `COMMITTED_LOCAL` must not be rendered as `COMMITTED_GLOBAL`.
6. `MEMORY_ELIGIBLE` is not `MEMORY_ADMITTED`; memory admission requires its own owner-issued receipt and scope.
7. Terminal cancellation/failure is prohibited while an unresolved effect or commit remains.

## 4. Canonical identity interoperability

The reviewed operation-identity and cross-plane protocol documents agree on separate identities. The following distinction should be normative across all streams:

| Identifier | One-to-one semantic meaning | Must not be substituted by |
|---|---|---|
| `request_id` | One ingress submission | session ID, trace ID |
| `intent_id` | One normalized requested intent | raw prompt hash |
| `operation_id` | One durable logical operation across retries/recovery | execution ID, attempt ID |
| `effect_id` | One intended target-side effect | local action ID, handler ID |
| `idempotency_key` | Deduplication key scoped to one target/effect and canonical request digest | correlation ID |
| `execution_id` | One runtime orchestration context | business operation ID |
| `attempt_id` | One dispatch attempt | operation ID |
| `authorization_id` | One scoped authorization decision/grant | identity label or session token |
| `verification_id` | One verifier run and decision | provider's `verified` boolean |
| `commit_id` | One authoritative aggregate commit | local journal append or dispatch receipt |
| `receipt_id` | One immutable typed evidence statement | free-form provenance string |

**Open design choice:** the operation identity document proposes an `OperationKey` resolved by a trusted authority into an opaque `operation_id`; the wire-protocol document requires stable operation identity and strict separation from correlation IDs. The issuer, uniqueness domain, client-supplied reference handling, collision response, privacy-preserving lookup and recovery after authority loss still require one accepted ADR. Do not derive public identifiers directly from low-entropy personal/financial data.

## 5. Receipt issuer and authority matrix

| Record / receipt | Authoritative issuer | What it proves | What it cannot prove |
|---|---|---|---|
| IntentRecord | Authenticated ingress boundary with principal assertion | Submitted intent and source lineage | Authorization or execution |
| AuthorizationReceipt | Policy/capability issuer | Exact scoped action was authorized under policy epoch | Dispatch or effect |
| DispatchAttempt | Dispatch coordinator/adapter | Attempt crossed a declared transport boundary | Target effect |
| EffectReceipt | System that owns the external effect | Target-side effect state and provider reference | Semantic correctness of requested outcome |
| VerificationReceipt | Independent verifier with declared profile and scope | Claim/postcondition passed under stated evidence and assumptions | Commit or broader truth outside scope |
| StateCommitReceipt | Authoritative aggregate writer | Specific state version committed durably | External effect unless explicitly linked to its receipt |
| SyncReceipt | Remote sync/aggregate authority | Exact offline envelope accepted or committed at declared level | Global finality unless its consistency contract says so |
| MemoryAdmissionReceipt | Canonical memory/knowledge owner | Evidence/result admitted under retention, scope and provenance policy | Truth beyond admitted evidence |
| ReconciliationRecord | Authorized reconciler | Uncertain/contradictory records and resolution evidence | Authority to fabricate target/provider evidence |

No local runtime, dispatch handler, agent, or caller may impersonate the external effect owner. No component may convert a boolean or text field into an authoritative receipt without validating issuer, key, audience, scope, epoch, digest and freshness.

## 6. Cross-stream ownership joins that must be explicit

| Handoff | Primary owner | Required consumer behavior | Failure disposition |
|---|---|---|---|
| Principal/device/workload → action admission | W01 → W02/W08 | Validate issuer, audience, scope, device binding, delegation, epoch and revocation freshness | DENY or INDETERMINATE |
| Operation/attempt → state reservation | W02 → W03 | Preserve stable operation ID; append attempt-specific reservation with fencing | Reject stale/duplicate reservation |
| Agent delegation → provider dispatch | W04 → W05 | Agent identity and provider identity remain separate; bind exact task and effect scope | Reject unqualified/stale worker or unapproved provider |
| Provider dispatch → external effect | W05 → effect owner | Use stable idempotency key and target status query; classify transport uncertainty | EFFECT_UNKNOWN; no blind retry |
| Effect → verification | Effect owner → W06/W10 | Preserve signed receipt, source lineage, claim, domain scope and verifier independence | INDETERMINATE or reject |
| Verification → state commit | W06/W10 → W03 | Commit references exact accepted verification and effect receipts | Reject boolean-only verification |
| Commit → memory | W03 → memory owner/W06 | Admit only after required commit level; preserve provenance, tenant, consent, retention and tombstone | No promotion; typed degraded state |
| Offline local state → remote sync | W08/W03 → W11 | Distinguish queued, transmitted, received, accepted, committed and reconciled | Preserve outbox; UNKNOWN remote outcome |
| Regional commit → global commit | W03/W11 | Require explicit consistency/quorum and fencing epoch | Remain local/unknown; never claim global |
| Ledger/settlement → impact claim | W12 with W06/W09/W10 | Separate transaction settlement from verified net outcome | Pending reconciliation / unverified impact |

## 7. Contract mismatches and unresolved decisions

| ID | Mismatch / unresolved edge | Required disposition | Affected streams |
|---|---|---|---|
| XCI-01 | Lifecycle documents use `EFFECT_UNKNOWN`, `UNKNOWN_OUTCOME` and `RECONCILIATION_REQUIRED` for overlapping uncertainty semantics | Approve one wire enum plus versioned legacy-alias mapping | W02, W03, W05, W08, W11 |
| XCI-02 | State vocabularies differ between lifecycle and operation-state documents (`DISPATCH_RESERVED` vs `RESERVED`, `VERIFYING` vs `VERIFICATION_PENDING`) | Publish normative transition table and forbidden transitions | W02, W03, W09 |
| XCI-03 | Operation-key issuer and client operation reference semantics are not yet fixed | ADR must define issuer, namespace, uniqueness, privacy and recovery | W01, W02, W03, W12 |
| XCI-04 | Core StateStore boolean/stage inputs and local dispatch receipts are weaker than typed signed verifier/effect/commit receipts | Require receipt references and issuer/scope validation at commit boundary | W03, W06, W09 |
| XCI-05 | Core SQLite state journal and runtime in-memory reservation/attestation journal are distinct authorities | Name separate aggregates, correlation contract and recovery owner; do not imply atomicity | W02, W03, W09, W11 |
| XCI-06 | Offline SyncReceipt/remote commit semantics and existing ID-based acknowledgement differ | Ack only exact envelope/operation after authenticated remote receipt; preserve uncertain records | W03, W08, W11 |
| XCI-07 | Provider retry ownership is spread across router, gateway and resilience executor descriptions | One retry coordinator must own composed retry budget, effect certainty and idempotency | W02, W05, W09 |
| XCI-08 | Canonical wire encoding/signature profile remains OPEN | Select deterministic versioned encoding and cross-language golden vectors by ADR | W01, W02, W06, W09 |
| XCI-09 | Local/regional/global commit and replica health have separate semantics but no accepted universal global-finality rule | Define per-aggregate consistency level, quorum, fencing and evidence | W03, W11, W12 |
| XCI-10 | Memory eligibility/admission, durable memory storage and federated replica labels are separate concepts | Define canonical memory writer, admission receipt, durable payload custody and restore proof | W03, W06, W09, W11 |
| XCI-11 | Authority bootstrap, issuer trust, device enrollment and federation membership have circular dependencies if not explicitly bootstrapped | Approve root ceremony, enrollment proof, trust epoch and break-glass recovery | W01, W09, W11 |
| XCI-12 | Workstream owners are design-accountable roles, not necessarily deployed receipt issuers/operators | Assign real issuer/custodian/operator identities before operational acceptance | W01, W03, W05, W06, W09, W11, W12 |

These are interoperability issues or open decisions, not automatically twelve independent defects or ADRs. Link them to existing canonical gaps/ADRs only after semantic comparison. Do not mint duplicate decision authority.

## 8. PR path-count reconciliation warning

At the initial audit checkpoint, GitHub compare reported **94 changed paths** at head `09cd831bfabe9d74b91acdeee8c7f0c441d57042`. After adding this audit and cross-linking the index/workstream register, the latest compare reports **95 changed paths** at head `efdee798dbfced76c34b8785bab3136658284c15`. Earlier cross-document ledger text states a reconciliation of **93 PR filenames** (64 previously mentioned and 29 additionally scanned). These are distinct snapshots and coverage claims; the 93-path reconciliation is not complete coverage of the latest 95-path manifest. This audit does not claim all 95 changed files were freshly fetched and content-scanned at the latest head.

## 9. Parallel next work across W01–W12

- **W01:** settle issuer hierarchy, operation-ID authority, device/workload binding and revocation freshness.
- **W02:** publish one canonical state transition table and map every ingress/composition root to it.
- **W03:** separate reservation, effect, state commit and memory admission aggregates; define durable recovery and unknown commit reconciliation.
- **W04:** bind each agent task/attempt/delegation lease to operation lineage; preserve DAG coverage and partial outcomes.
- **W05:** consolidate retry ownership and provider effect receipts; prohibit unsafe failover.
- **W06:** define verifier receipt profile, source lineage, semantic scope and independence.
- **W07:** bind simulation evidence to world/model version and prohibit its promotion to real-world effect evidence.
- **W08:** bind offline envelopes and network leases to enrolled devices; preserve outbox until remote commit proof.
- **W09:** define key custody, receipt validation, durable audit and issuer/revocation trust epochs.
- **W10:** bind specialist conclusions to qualification, jurisdiction, calibration and review receipts.
- **W11:** define fencing, partition/rejoin, replica health and local/regional/global commit proof.
- **W12:** bind settlement and impact records to authoritative ledger and independent outcome evidence.

All twelve activities can continue concurrently. Their acceptance gates remain dependency-bound; this does not impose serial implementation.

## 10. Acceptance criteria for this audit

This audit is accepted only when:
1. one versioned state vocabulary and transition matrix is approved;
2. every record type has a normative issuer, audience, scope, expiry and validation rule;
3. operation/effect/attempt identities are consistent across all language adapters;
4. every commit references the exact accepted verification/effect receipts required for its aggregate;
5. offline acknowledgement and memory admission require their own owner-issued receipts;
6. unknown effect and unknown commit have tested reconciliation paths;
7. all 94 PR paths are reconciled against the exact current-head manifest, or the coverage limitation is explicitly retained;
8. independent reviewers approve the contract mapping and all relevant ADRs are dispositioned.

**Current result:** NOT ACCEPTED / DESIGN REVIEW REQUIRED. W01–W12 remain PARTIAL. No implementation, tests, CI result, deployment, certification, merge or architecture freeze is claimed.
