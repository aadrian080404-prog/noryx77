# NORYX7 Canonical Operation Identity, Retry, Timeout and Commit Reconciliation Architecture

**Status:** architecture-only reconciliation proposal  
**Scope:** W01–W12; cross-runtime and cross-ingress operation semantics  
**Authority:** no ADR accepted by this document; all choices requiring ownership approval remain OPEN

## 1. Purpose and central invariant

NORYX7 must represent one requested operation consistently across ingress adapters, runtime instances, agents, providers, verifiers, state writers, memory and audit. A retry is not a new authorization. A timeout is not proof that an external effect did not occur. A dispatch success is not a commit. A local commit is not automatically a global commit.

**Safety invariant:** for a given canonical operation identity and effect scope, the system must not authorize or cause an unintended duplicate effect; it must preserve uncertainty until authoritative evidence resolves it; and it must never promote unverified or uncommitted output into authoritative memory or financial state.

**Liveness invariant:** when a transient failure clears, a valid operation can resume from durable evidence without silently restarting from an earlier unsafe stage.

This document reconciles existing lifecycle, issuer, temporal consistency, ingress parity, federated continuity and failure-containment designs. It does not replace them or claim their target mechanisms are implemented.

## 2. Canonical operation identity model

A single identifier cannot safely represent request, intent, business operation, attempt and provider effect. Define distinct identities:

| Identity | Lifetime | Rule |
|---|---|---|
| `request_id` | One ingress submission | Immutable; preserves client-visible request lineage. |
| `intent_id` | One normalized authorized intent | Binds principal, purpose, scope and requested effects. |
| `operation_id` | One logical business operation | Stable across retries, runtime handoff and recovery. |
| `idempotency_key` | One effect scope at one target | Derived or issued under explicit scope; unique retention policy. |
| `attempt_id` | One execution attempt | New for each dispatch/retry; never reused. |
| `task_id` | One scheduler task | May be split into child tasks with parent lineage. |
| `execution_id` | Runtime execution context | Must map to operation_id and attempt_id; cannot redefine business identity. |
| `effect_id` | One intended external effect | Stable for the effect across retries; distinct effects have distinct IDs. |
| `provider_reference` | Provider's own identifier | Captured from provider evidence; never synthesized as if provider-issued. |
| `aggregate_id/version` | State ownership lineage | Identifies the authoritative state object and expected version. |
| `receipt_id` | One evidence statement | Immutable, typed, issuer-bound and independently verifiable. |

Canonical identity tuple:

`OperationKey = (tenant_or_domain, principal_ref, operation_type, client_operation_ref)`

The operation key is resolved by a trusted authority into an opaque `operation_id`. It must not be a raw hash of low-entropy personal or financial fields. Cross-tenant equality must not reveal that two users submitted the same content.

An `effect_id` is scoped to `operation_id + target_authority + effect_kind + effect_ordinal`. The idempotency key is then bound to that effect scope and provider adapter. A provider with no idempotency support requires query-before-retry or human reconciliation for non-repeatable effects.

## 3. Canonical operation state machine

The lifecycle is an append-only sequence of signed transitions, not a mutable status field with untraceable overwrites.

| State | Meaning | Permitted next states |
|---|---|---|
| RECEIVED | Request accepted at an ingress boundary | NORMALIZED, REJECTED |
| NORMALIZED | Canonical envelope and operation identity established | AUTHORIZED, REJECTED |
| AUTHORIZED | Principal, consent, capability and policy accepted | RESERVED, CANCELLED, EXPIRED |
| RESERVED | Required resources and execution lease reserved | DISPATCHED, RELEASED, EXPIRED |
| DISPATCHED | A specific attempt was sent to an executor/provider | EFFECT_PENDING, FAILED_PRE_EFFECT, CANCEL_REQUESTED |
| EFFECT_PENDING | External effect may be underway or outcome is not yet known | EFFECT_CONFIRMED, EFFECT_REJECTED, UNKNOWN_OUTCOME |
| UNKNOWN_OUTCOME | Timeout/crash/transport failure prevents reliable conclusion | RECONCILING, EFFECT_CONFIRMED, EFFECT_REJECTED, MANUAL_REVIEW |
| RECONCILING | Querying provider or independent observer using stable effect identity | EFFECT_CONFIRMED, EFFECT_REJECTED, UNKNOWN_OUTCOME, MANUAL_REVIEW |
| EFFECT_CONFIRMED | Target authority or independent observer confirms effect | VERIFYING |
| EFFECT_REJECTED | Authoritative evidence confirms no effect / rejection | RETRY_ELIGIBLE, FAILED_FINAL |
| VERIFYING | Claim-specific verifier checks effect and requested postconditions | VERIFIED, VERIFICATION_FAILED, INDETERMINATE |
| VERIFIED | Required independent evidence accepted | COMMIT_PENDING |
| COMMIT_PENDING | Aggregate writer is attempting versioned durable commit | COMMITTED_LOCAL, COMMITTED_GLOBAL, COMMIT_UNKNOWN |
| COMMIT_UNKNOWN | Commit may have succeeded but receipt is unavailable | COMMIT_RECONCILING, COMMITTED_LOCAL, COMMITTED_GLOBAL, MANUAL_REVIEW |
| COMMIT_RECONCILING | Querying aggregate writer by operation and commit token | COMMITTED_LOCAL, COMMITTED_GLOBAL, COMMIT_UNKNOWN, MANUAL_REVIEW |
| COMMITTED_LOCAL | Owning local authority committed with durable receipt | COMMITTED_GLOBAL, MEMORY_ELIGIBLE, REPLICATION_PENDING |
| COMMITTED_GLOBAL | Required global consistency condition met | MEMORY_ELIGIBLE, CLOSED |
| MEMORY_ELIGIBLE | Memory admission criteria met; separate admission receipt required | CLOSED |
| CLOSED | Required terminal evidence and obligations satisfied | No ordinary transition |
| CANCELLED / EXPIRED / FAILED_FINAL | Terminal only if no unresolved external effect or commit remains | No ordinary transition; correction uses a linked new operation |

No transition may skip required evidence. For example, `DISPATCHED → COMMITTED` is invalid. If an effect is not applicable (pure computation), the operation declares that effect class before authorization and uses a typed `NO_EXTERNAL_EFFECT` determination; it cannot invent a post hoc bypass.

## 4. Attempt state is separate from operation state

Each attempt records:
- attempt_id, parent operation_id and retry_of_attempt_id;
- executor/agent identity, lease_id, fencing_epoch and placement;
- start/deadline/finish times with clock provenance;
- exact request and capability digests;
- dispatch receipt and provider correlation reference;
- failure class and whether effect may have begun;
- resource reservation and release receipts.

An operation may have multiple attempts, but only one attempt may hold the active fenced execution lease for a non-parallelizable effect scope. Parallel execution is permitted only where the effect contract declares commutativity or distinct effect scopes.

A late response from an expired attempt cannot overwrite a newer fenced attempt's state. It may contribute evidence to reconciliation if its issuer and operation/effect binding validate.

## 5. Retry and idempotency policy

Retry is a policy decision requiring the current operation state, failure classification, effect contract, authorization freshness and provider capabilities.

| Failure / observation | Safe default | Required evidence before retry |
|---|---|---|
| Validation or authorization denied | Do not retry automatically | Corrected request or new authorization/consent |
| Failure proven before dispatch | Retry may be eligible | Dispatch boundary proves no effect attempt began; fresh lease |
| Executor crash before provider handoff | Retry only if durable dispatch log proves no handoff | Attempt log, lease fencing and no-effect evidence |
| Provider timeout after request handoff | Do not blindly retry | Query by stable effect ID/idempotency key or independent reconciliation |
| Provider returns explicit idempotent duplicate | Reconcile existing effect | Provider receipt binds same key and target |
| Provider returns explicit rejection with no effect | Retry only if policy permits | Authenticated rejection receipt and fresh authorization |
| Verifier unavailable | Preserve EFFECT_CONFIRMED / INDETERMINATE | Do not redispatch external effect merely because verification failed |
| State writer timeout | Do not re-execute effect | Query commit token/operation ID and writer receipt |
| Worker lease expiry | Fence old worker; reconcile in-flight effects | New epoch and stale-writer rejection |
| Schema or policy version changed | Pause or re-authorize | Compatibility proof and applicable policy decision |

Idempotency retention must exceed the maximum retry, offline replay, provider reconciliation and dispute window for the effect class. Expiry of a key must never silently make an unresolved operation safe to repeat. If a provider's deduplication window is shorter than NORYX7's recovery window, the adapter must query or escalate rather than rely on provider idempotency alone.

## 6. Timeout, cancellation and deadline semantics

Every deadline must specify:
- clock source and trust level;
- wall-clock deadline and/or monotonic duration;
- maximum clock skew and offline grace;
- which authority may extend it;
- what happens when the authority cannot be reached.

A timeout is an observation about waiting, not a state transition proving non-execution.

Cancellation is also a request, not proof that an already-dispatched effect was reversed. Model:
- `CANCEL_REQUESTED` — request recorded;
- `CANCEL_ACCEPTED` — executor/provider accepts cancellation;
- `CANCEL_EFFECT_CONFIRMED` — evidence confirms cancellation before effect;
- `COMPENSATION_REQUIRED` — effect occurred and a separate compensating operation may be needed.

Compensation is a new operation with its own principal/capability, policy, effect identity, verification and commit. It must reference the original operation and cannot erase the original effect.

## 7. Commit and state ownership

Each aggregate class has exactly one active writer authority per fencing epoch, or an explicitly defined quorum protocol. The aggregate owner validates:
- expected aggregate version and causal parents;
- operation and effect receipts;
- verifier receipt and required independence class;
- policy and capability freshness;
- idempotent commit token;
- current writer epoch/fencing token;
- schema and policy compatibility.

Commit outcomes are:
- `COMMITTED` with durable StateCommitReceipt;
- `REJECTED_CONFLICT` with current version and conflict reason;
- `UNKNOWN` when writer outcome cannot be established;
- `UNAVAILABLE` when no commit attempt was accepted.

A caller-supplied boolean such as `verified=True` is not a commit proof. A state API accepting verification arguments must bind them to authenticated VerificationReceipt references and validate issuer, scope, digest and freshness.

Local, regional and global commit are distinct. A local commit can be durable but not globally replicated; a global commit requires the declared quorum/consistency condition. UI and downstream systems must display the actual commit level.

## 8. Memory admission and downstream effects

Memory promotion occurs only after the operation's required commit level and verification criteria are satisfied. The MemoryAdmissionReceipt binds:
- operation_id and committed aggregate version;
- claim/evidence digests and provenance;
- verifier and issuer references;
- retention, privacy, deletion and correction policy;
- whether the claim is provisional, local-only or globally authoritative.

Downstream financial, governance, safety-critical or external actions consume only the receipt types their policy requires. A task result, dispatch receipt, agent consensus or simulation report alone is insufficient.

If later evidence invalidates a claim, append a correction/revocation event and mark dependent conclusions stale. Do not silently rewrite history or leave derived claims looking current.

## 9. Partition, offline and rejoin behavior

During partition:
- allow only operations whose pre-issued capability explicitly permits the effect class, amount/scope, data class, time window and offline budget;
- use device-local monotonic counters and signed operation envelopes where trusted time is unavailable;
- keep local commit distinct from remote acceptance and global commit;
- retain durable outbox records until authenticated remote commit acknowledgement;
- never delete an outbox item merely because a message was transmitted;
- reconcile duplicate, delayed, reordered and conflicting operations by stable operation/effect identity;
- reject stale writers after epoch change, even if they later reconnect with a valid old signature.

If global authority is unreachable, high-impact irreversible effects fail closed unless a formally approved offline authority and bounded risk budget exist.

## 10. Causal ordering and temporal fields

Every transition carries:
- recorded_at (local observation time);
- effective_at (domain time the event applies);
- issuer_time_statement (if available);
- monotonic sequence within issuer/aggregate;
- causal_parent_receipt_ids;
- HLC/vector context where selected by the temporal ADR;
- trust epoch and schema version.

Wall-clock timestamps alone do not establish causal order. A late event may be valid evidence for an earlier operation, but cannot roll back a newer fenced state. Event-time, valid-time, transaction-time and evidence-freshness remain distinct.

## 11. Cross-language canonical encoding

Python, Kotlin, Go and Rust implementations must agree on canonical bytes for operation envelopes and receipts. Required rules:
- explicit schema ID/version and field presence semantics;
- canonical integer, decimal, timestamp and byte encodings;
- Unicode normalization profile;
- deterministic map ordering and duplicate-key rejection;
- explicit null versus absent semantics;
- signature domain separation and algorithm/key identifiers;
- no signing of language-specific object representations, `repr()`, default JSON serialization or locale-formatted values.

Every language adapter must pass shared positive and negative test vectors before it can issue or consume authoritative receipts. The exact encoding profile remains an OPEN decision coordinated with the polyglot wire protocol.

## 12. Failure and reconciliation ownership

| Uncertainty | Reconciliation owner | Prohibited shortcut |
|---|---|---|
| Session/client → principal mapping | W01 identity authority | Treat client ID as principal |
| Dispatch handoff uncertain | W02 runtime coordinator | Start another worker without fencing |
| Provider effect uncertain | W05 provider adapter / effect authority | Blind retry after timeout |
| Claim verification uncertain | W06 independent verifier | Convert missing proof into success |
| Simulation vs real-world effect | W07 Reality Bridge authority | Treat simulation success as real effect |
| Device/offline sync uncertain | W08 device and sync authority | Delete outbox on send/ACK without commit proof |
| Key/revocation uncertain | W09 trust authority | Accept stale cached privilege |
| Specialist qualification uncertain | W10 domain authority | Use unqualified output as authoritative |
| Region/partition ownership uncertain | W11 aggregate/federation authority | Permit dual writers |
| Ledger/settlement uncertain | W12 ledger/settlement authority | Repeat posting or payout without reconciliation |

Each owner must publish its escalation route, maximum unresolved duration, human/dual-control threshold and terminal disposition. Those values are domain-specific and are not invented here.

## 13. Source-grounded implementation boundary

The related lifecycle audit records exact source anchors and blob SHAs for:
- `noryx7_runtime/contracts.py`, `lifecycle.py`, `engine.py`, `state.py`, `attestation.py`;
- `core/actions.py`, `contracts.py`, `coordination.py`, `state.py`, `state_journal.py`;
- `ecosystem/dispatch_contract.py`, `runtime_dispatch.py`;
- `ecosystem/global_scale.py`.

The inspected snapshot already contains local lifecycle transitions, reservation, attestation, journal and committer primitives. These do not by themselves establish one global operation identity, cross-runtime idempotency, provider effect reconciliation, durable distributed outbox, fenced global aggregate ownership or cross-language canonical signing. Reuse and gap classification must be source-reverified at integration time.

## 14. Cross-stream closure obligations

| Stream | Architecture obligation |
|---|---|
| W01 | Bind operation identity to authenticated principal, consent, delegation and policy epoch |
| W02 | Own canonical operation lifecycle, attempt coordinator, deadline and fencing interfaces |
| W03 | Own durable operation journal, aggregate version, commit/reconciliation and recovery lineage |
| W04 | Bind every agent attempt to lease, capacity reservation, fencing and attempt receipt |
| W05 | Define per-provider effect identity, idempotency, query-before-retry and compensation |
| W06 | Bind verification receipts to operation/effect digests and claim-specific independence |
| W07 | Keep simulation, recommendation, authorized actuation and observed real-world effect separate |
| W08 | Define offline operation budget, outbox/inbox, local/global commit and safe rejoin |
| W09 | Define signing, key/revocation freshness, receipt issuer registry and durable audit anchors |
| W10 | Bind specialist qualification and domain evidence freshness to operation scope |
| W11 | Define regional ownership, quorum/failover, temporal authority and stale-node fencing |
| W12 | Define ledger posting, settlement idempotency, dispute and compensation as separate operation types |

## 15. ADRs requiring explicit decisions

| ADR | Decision | Owners | State |
|---|---|---|---|
| ADR-OP-001 | Canonical OperationKey, operation_id and effect_id derivation/scope | W01, W02, W05, W12 | OPEN |
| ADR-OP-002 | Operation versus attempt identity and retry lineage | W02, W03, W04 | OPEN |
| ADR-OP-003 | Provider idempotency retention, query-before-retry and manual reconciliation | W05, W12 | OPEN |
| ADR-OP-004 | Timeout, cancellation and compensation semantics by effect class | W02, W05, W07, W12 | OPEN |
| ADR-OP-005 | Aggregate writer, commit token, local/regional/global commit levels and fencing | W03, W09, W11, W12 | OPEN |
| ADR-OP-006 | Durable outbox/inbox and acknowledgement meaning | W03, W08, W11 | OPEN |
| ADR-OP-007 | Temporal/causal metadata and trusted deadline profile | W01, W03, W09, W11 | OPEN |
| ADR-OP-008 | Cross-language canonical encoding and signature profile | W02, W08, W09 | OPEN |
| ADR-OP-009 | Memory promotion and downstream receipt requirements | W03, W06, W10, W12 | OPEN |

## 16. Required future verification vectors

After architecture approval and integration, adversarial tests must cover:
1. Crash immediately before dispatch, after dispatch, after provider effect and before receipt persistence.
2. Timeout where provider completed the effect but response was lost.
3. Duplicate request arriving through two different ingress paths and two runtime instances.
4. Retry after idempotency retention expiry.
5. Late success response from an expired/fenced worker.
6. Two regions attempting to commit the same aggregate version.
7. Commit succeeded but client received timeout; query/reconcile without repeating effect.
8. Cancellation racing with provider completion and compensation.
9. Revocation or policy epoch change between authorization and dispatch.
10. Offline replay with duplicate, reordered and stale envelopes.
11. Memory admission attempted before required commit receipt.
12. Cross-language byte/signature mismatch, duplicate keys and Unicode normalization.
13. Provider failover where adapters share credentials or control plane (correlated failure).
14. Evidence correction invalidating dependent claims and ledger eligibility.
15. Partial quorum, split brain and stale-node rejoin.

Tests must assert both allowed and denied outcomes and retain evidence tied to exact source, build, policy and schema digests. These are future acceptance criteria; no tests are run or claimed in this architecture-only pass.

## 17. Non-claims and disposition

This architecture does not implement a distributed transaction coordinator, provider reconciliation service, global consensus, durable outbox, KMS/HSM, cross-language codec or ledger. It does not establish numeric timeout, RTO/RPO, idempotency retention or offline budget without domain measurements and owner decisions.

It reconciles rather than duplicates the prior lifecycle, temporal, issuer, failure-containment, federated continuity and ingress parity documents. No existing gap count is revised and no historical gap is declared deduplicated.

**W01–W12 remain PARTIAL.** Architecture-only boundaries remain in force; integration and full verification follow architecture closure and explicit approval.
