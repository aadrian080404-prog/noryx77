# PCTF v1 — Semantic Conformance Rules

- Status: protocol implementation contract; not runtime implementation.
- Machine schema: `architecture/schemas/pctf-transition-v1.schema.json`.
- Fixtures: `architecture/schemas/pctf-transition-v1-vectors.json`.
- Scope: all local and federated transition producers, verifiers, journals and receipt consumers.

## 1. Validation layers are distinct

A conforming implementation MUST run all of these layers. Passing one layer MUST NOT imply passing another.

1. **Parsing:** strict UTF-8; reject duplicate object keys, non-finite numbers, invalid Unicode, excessive nesting, oversized strings and oversized documents.
2. **Schema:** validate the exact v1 schema; reject unknown fields and wrong types.
3. **Canonicalization:** serialize using one pinned canonicalization algorithm and version. The current repository's sorted compact JSON helper is not automatically equivalent to a cross-language canonicalization standard. A protocol implementation must publish cross-language golden byte vectors before using digests for signatures or identity.
4. **Cryptographic validation:** verify signer key, key version, signature, domain separation, trust-root revision, expiry and revocation. A syntactically valid signature field is not proof.
5. **Authority validation:** re-resolve principal, policy, capability, qualification, reviewer and Recovery authorities at the decision boundary. A reference or digest is not authority.
6. **Causal validation:** validate legal state transitions, predecessor links, operation identity and expected state predicates.
7. **Effect validation:** reconcile provider or device evidence independently. A transport ACK is not an applied-effect receipt.
8. **Commit validation:** accept a committed receipt only when the exact intent, observation and accepted verifier verdict are bound to the durable journal commit.

## 2. Intent invariants

- `created_at < expires_at`; reject equal or reversed intervals.
- The principal proof MUST be scoped to the intended audience, request, method, target, body digest and key version. It MUST NOT be a generic login assertion.
- `task.execution_id`, `task.step_id`, worker envelope, ActionGate decision and provider operation MUST refer to the same causal operation.
- The action parameter digest MUST be computed from canonical parameters after policy normalization; never from an ambiguous pre-normalized request.
- Capability version, policy revision, Recovery epoch and qualification revision MUST be checked again at dispatch and result admission.
- An intent is immutable after authorization. Any changed parameter, principal, policy or authority revision creates a new intent and idempotency scope.
- A receipt, proof, digest, signature or worker envelope MUST NOT be accepted as a bearer capability.

## 3. Receipt invariants

- Every receipt MUST be signed by a currently trusted receipt issuer. Consumers MUST check the current trust-root and revocation view, not only the signature bytes.
- The receipt's `intent_digest` MUST equal the digest of the exact canonical intent that was admitted.
- `committed` requires `verification.verdict=accepted`, a durable journal identifier, a positive sequence, and a commit digest bound to the same transition.
- `verified` is not `committed`; the state may still be uncommitted.
- `indeterminate` requires `observation.outcome=unknown`; it MUST NOT be replayed as a new non-idempotent operation until independently reconciled.
- `denied`, `expired` and `cancelled` MUST NOT claim a state commit.
- `observation.outcome=applied` MUST be supported by provider/device evidence whose issuer and operation identity are validated. A local timeout or HTTP 2xx alone is insufficient.
- A memory projection failure after state commit MUST be represented as a projection failure, not as rollback of the authoritative state commit.
- A receipt is descriptive evidence. Replaying it MUST NOT cause the original effect to execute again.

## 4. Legal state transitions

The following transitions are permitted; all other transitions MUST be rejected or represented as a new reconciliation/compensation transition.

| Current state | Next state | Required condition |
|---|---|---|
| proposed | authorized | principal, policy, capability and Recovery checks pass |
| proposed | denied | an authority explicitly denies or cannot validate |
| authorized | dispatched | dispatch fence and operation identity are current |
| authorized | expired / cancelled | expiry or authorized cancellation |
| dispatched | observed | independently attributable effect evidence is received |
| dispatched | indeterminate | outcome cannot be established |
| observed | verified | independent verifier accepts exact evidence digest |
| observed | quarantined | evidence is malformed, conflicting or untrusted |
| verified | committed | durable state commit is appended under current Recovery/identity/qualification fences |
| indeterminate | observed | independent reconciliation establishes applied or not-applied outcome |
| indeterminate | conflict | evidence sources disagree |
| committed | compensation_required | a separate authorized compensating transition is needed |

A compensation is a new intent with its own authority and receipt. It MUST NOT erase or rewrite the original committed receipt.

## 5. Idempotency and external effects

- An idempotency key is unique within its principal, capability and provider scope.
- Reusing an idempotency key with a different canonical request digest MUST be rejected as a conflict.
- A provider attempt is recorded before dispatch. A crash after dispatch but before response leaves the effect indeterminate.
- Failover is permitted only when a typed provider response or independent reconciliation proves that the previous attempt was not applied.
- For non-idempotent operations, absence of a response is never evidence of non-application.
- Provider receipts MUST bind provider identity, operation ID, request digest, outcome and provider-side sequence/reference.

## 6. Federation and offline

- Each node verifies receipts under its own current trust roots and policy. Evidence bytes may be reused; authority decisions may not be reused without revalidation.
- Local commit does not imply global finality. Federation receipts retain their origin, authority epoch and causal predecessor digest.
- Replication MUST NOT overwrite conflicting histories by last-write-wins for security, identity or financial state.
- Offline execution is restricted to expiring capability snapshots and local policy. Reconnection initiates reconciliation; it does not retroactively grant authority.
- Store-and-forward acknowledgements prove transport custody only. They do not prove application, verification or commit.
- Stale or revoked authority evidence remains visible as stale/revoked; it is not silently upgraded during synchronization.

## 7. Data minimization and retention

- Transition envelopes contain digests and opaque references, not secrets, raw credentials, payment data or unnecessary user content.
- Referenced evidence has its own classification, residency and retention policy.
- Receipt signatures and digests can still reveal metadata and must be treated according to the transition's classification.
- Redaction or retention expiry MUST preserve the integrity of the audit chain through explicit tombstone/retention evidence; it MUST NOT silently rewrite historical receipts.

## 8. Required cross-language conformance tests

Before enabling the protocol across Python, Rust, Go, Android or browser components, publish fixtures that assert identical canonical bytes and digests for:
- Unicode normalization and invalid Unicode;
- integer boundaries and booleans versus integers;
- duplicate keys and non-finite numbers;
- field ordering and absent versus null values;
- nested maps, arrays and escaped strings;
- domain-separated intent and receipt signatures;
- changed authority revision, key version and Recovery epoch;
- expiry, revocation and stale offline evidence.

No implementation may advertise PCTF v1 interoperability until it passes the same golden vectors and negative cases.
