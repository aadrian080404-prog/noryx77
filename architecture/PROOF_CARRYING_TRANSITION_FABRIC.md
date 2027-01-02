# NORYX7 — Proof-Carrying Transition Fabric (PCTF)

- Status: architecture proposal for integration; not an implementation or production-readiness claim.
- Scope: W01–W12, HYPERSYNTH, Operational Agent Fabric, offline runtime, device/mesh transports, external providers, memory and financial settlement.
- Compatibility: additive contract. Existing ActionGate, ToolExecutor, Recovery, ProviderOperationLedger, StateJournal and WorkerExecutionEnvelope remain authoritative until an implementation is separately reviewed and tested.

## 1. Design objective

NORYX7 must not treat a successful function return, a signed message, a worker envelope, a provider timeout, or a replicated record as sufficient proof that a state transition is safe.

Introduce one canonical object: a **Transition Intent** before effects and a **Transition Receipt** after effects. The receipt is a proof bundle describing what was requested, which authorities allowed it, what actually happened, which independent checks accepted it, and whether the resulting state was durably committed.

This is not a new central authority or a global transaction coordinator. It is a common evidence protocol implemented locally by each node and reconciled across nodes. Nodes may verify receipts without trusting the node that produced them, subject to locally configured trust roots and policy.

## 2. Core insight: separate effect from acceptance

An external effect and acceptance of its result are different events.

- A request may be dispatched while its result remains unknown.
- A provider may have applied an effect even if the caller timed out.
- A node may receive a valid encrypted event without being authorized to apply it.
- A replica may be byte-identical but stale, revoked, or outside the current authority epoch.
- A model may produce a plausible answer without independent evidence that it is true.

Therefore use a monotonic lifecycle:

`PROPOSED → AUTHORIZED → DISPATCHED → OBSERVED → VERIFIED → COMMITTED`

Exceptional terminal/intermediate states are explicit:

`DENIED, EXPIRED, CANCELLED, INDETERMINATE, CONFLICT, QUARANTINED, COMPENSATION_REQUIRED`.

No timeout may be silently converted into success or failure. No transport acknowledgement may be interpreted as application-level commit.

## 3. Canonical transition intent

A Transition Intent is immutable and canonically serialized. It binds:

- protocol version and domain separator;
- globally unique transition_id and idempotency key;
- principal identity and authentication proof reference;
- requesting device/client label as non-authoritative metadata;
- task, execution, step and worker identities;
- action/capability identifier, version, effect class and canonical parameter digest;
- policy identifier, policy version and decision reference;
- authority/registry revisions used for admission;
- Recovery epoch and fencing token;
- data classification, residency constraints and retention class;
- expected pre-state version and permitted post-state predicate;
- transport-independent expiry, priority and replay window;
- provider operation identifier when an external effect is possible.

The intent contains commitments/digests rather than secrets or unnecessary personal data. Sensitive payloads travel through separately authorized encrypted channels. A digest is not a substitute for confidentiality or authorization.

## 4. Transition receipt and evidence bundle

The resulting receipt references the intent digest and records:

1. admission decision and the authority that issued it;
2. exact worker dispatch identity and envelope digest;
3. effect observation, including provider receipt or an explicit unknown outcome;
4. independent verification result, verifier identity/version and evidence digest;
5. Recovery epoch/fencing validation at dispatch and result admission;
6. state-journal sequence and commit digest, or the exact reason no commit occurred;
7. memory/outbox consequences and reconciliation status;
8. signature, key version, trust-root identifier and timestamp/monotonic sequence evidence.

The receipt is not a bearer capability. Possession of a receipt never grants permission to repeat the operation. Verification of a receipt does not override current revocation, policy, or data-residency requirements.

Use domain-separated signatures and canonical serialization. Bind every digest to the protocol version and semantic role; do not reuse an unlabelled hash across different object types.

## 5. One protocol, multiple substrates

### 5.1 Online execution

Gateway authenticates principal → ActionGate authorizes intent → canonical worker dispatches → provider ledger records effect state → independent verifier evaluates evidence → StateJournal commits → receipt is sealed.

### 5.2 Offline and mesh execution

A node receives a bounded, signed capability snapshot with expiry, policy revision, authority epoch and permitted effect classes. It can execute only locally admissible operations. The receipt is stored in an encrypted durable outbox and forwarded over mesh, LoRa, Bluetooth, Wi-Fi Direct or Internet when available.

LoRa carries compact commitments, routing metadata and control messages; large payloads use a suitable higher-bandwidth path. Forwarding acknowledgement is distinct from recipient acceptance and commit.

### 5.3 Replication and reconciliation

Replicas exchange receipt commitments and missing evidence, not blind state overwrites. Each node verifies signatures, policy epoch, causal predecessor, uniqueness and revocation state before accepting a transition. Conflicting histories are retained as explicit branches and quarantined for deterministic reconciliation; never resolve financial or security conflicts by last-write-wins.

### 5.4 Financial operations

A financial transition requires a double-entry journal intent, stable operation ID, counterparty/settlement evidence and reconciliation state. A provider response is evidence, not finality by itself. Unknown settlement remains INDETERMINATE until authoritative reconciliation. Models and planning agents may propose transactions but cannot possess settlement authority.

## 6. Cross-cutting invariants

- **Authority is not identity:** client labels, agent IDs and node IDs never become principal credentials.
- **Proof is not permission:** a valid signature does not bypass policy or revocation.
- **Observation is not verification:** output existence and provider acknowledgements are not semantic proof.
- **Verification is not commit:** verified output is not durable state until the commit receipt exists.
- **Commit is not global finality:** local durable commit and federated settlement are distinct states.
- **Replication is not trust:** each receiving node independently checks evidence and policy.
- **Offline is not unrestricted:** disconnected nodes operate only within expiring, pre-authorized capability envelopes.
- **No silent downgrade:** missing authority, verifier, key service, durable journal or required enforcement fails closed for protected operations.
- **No global lock:** local transitions remain available where safe; cross-domain operations require explicit multi-party evidence and reconciliation.
- **Privacy by minimization:** receipts carry commitments and references, not full user payloads by default.

## 7. Workstream convergence map

| Workstream | PCTF responsibility | Required implementation proof |
|---|---|---|
| W01 Identity | Principal and device proof references; key/revocation revision | Enrollment, replay, rotation and revocation tests |
| W02 Worker | Intent binding to canonical worker envelope | Every dispatch and result admission checks the same immutable intent |
| W03 State/memory | Commit receipt and memory-after-commit ordering | Crash/restart tests across journal, memory and outbox |
| W04 Recovery | Epoch and fencing evidence in every transition | Stale worker and partition tests reject commits |
| W05 Provider | Effect receipt and idempotency/reconciliation | Timeout-after-effect, duplicate dispatch and unknown outcome tests |
| W06 Verification | Independent verifier evidence and provenance | Correlated/missing verifier cannot authorize protected commit |
| W07 FINCH | Observation provenance and calibrated evidence | Holdout isolation, drift and false-positive evaluation |
| W08 Egress/device | Capability intent enforced at OS/network boundary | DNS, redirect, socket, radio and process escape tests |
| W09 Keys | Signature trust roots and lifecycle revisions | KMS/HSM, revocation, restore and compromise-recovery tests |
| W10 Qualification | Signed reviewer/qualification evidence | Reviewer trust, expiry and authority revocation tests |
| W11 Federation | Receipt exchange and conflict-preserving reconciliation | Partition, membership change, equivocation and Byzantine fault tests |
| W12 Finance | Settlement receipt and double-entry commit | Reconciliation, duplicate, reversal and audit invariants |

## 8. New optimization: evidence reuse without authority reuse

The same immutable evidence bundle can be checked by multiple independent consumers: a local runtime, a remote replica, an auditor, a recovery service and a financial reconciler. This avoids repeating expensive acquisition and serialization while preserving independent decisions.

Important distinction: consumers may reuse evidence bytes and cryptographic verification results only when trust-root version, policy epoch, expiry and revocation freshness remain valid. They must make their own authorization decision. A cached "allow" decision is never globally reusable.

## 9. New optimization: causal transition graph instead of a single global sequence

A global monotonically increasing sequence would become a bottleneck and create a central coordination dependency. Use per-authority/per-object monotonic counters plus explicit causal predecessor digests. Cross-object operations declare their dependency set and require a bounded join receipt.

This enables disconnected nodes to continue independent safe work while making concurrent conflicting changes visible. It does not claim consensus where no consensus protocol has run. Financial settlement and critical shared-resource transitions must wait for the required authoritative quorum or external finality evidence.

## 10. Verification and rollout gates

Implement incrementally behind a feature flag and retain existing paths until equivalence is demonstrated.

1. Define canonical schemas and golden serialization vectors.
2. Add strict parser, size limits, duplicate-field rejection and domain-separated digest tests.
3. Add model/property tests for legal and illegal state transitions.
4. Add adversarial tests for replay, equivocation, stale epoch, key revocation, partial commit and clock rollback.
5. Add fault injection around provider dispatch, timeout, journal commit, memory persistence and outbox acknowledgement.
6. Add partition/reconnect tests for mesh and offline reconciliation.
7. Add independent financial ledger invariants and settlement reconciliation.
8. Shadow-verify receipts before making them mandatory.
9. Enable by risk tier; high-impact effects remain disabled until all required gates pass.
10. Publish machine-readable conformance results tied to exact source and artifact digests.

No claim of production readiness follows from this document. The protocol is accepted only when implemented, integrated into the live deployment and verified with reproducible tests.

## 11. Explicit non-goals

PCTF does not promise invulnerability, zero data traces, perfect consensus, or automatic truth. It does not replace cryptographic key custody, OS enforcement, independent verification, legal governance, incident response or human authorization for high-impact actions. It provides a shared evidence contract through which those controls can be composed and independently checked.
