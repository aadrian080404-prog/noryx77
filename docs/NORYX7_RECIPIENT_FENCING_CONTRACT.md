# NORYX7 — Recipient-Side Fencing and Cross-Workstream Commit Contract

**Status:** implementation contract / not yet implemented end-to-end  
**Applies to:** NORYX7 and NORYX77 as one integrated system  
**Branch:** `integration/postit-inventory-2026-12-02`

This document closes a design gap between durable local admission and an external effect recipient. It is not evidence that a provider, bank, remote service, operating-system firewall, or federated node currently enforces this contract.

## 1. Security invariant

A lease is not a permission merely because an executor possesses it. The system may authorize an effect only when the component that owns the affected resource validates the fence at the effect boundary.

The existing `DurableExecutionLease` binds:

- `execution_id`
- `resource_id`
- `action_digest`
- `provider_operation_id`
- `recovery_epoch`
- `fencing_token`
- `owner_id`
- `expires_at`

The recipient must validate all of these fields against a trusted authority or an authenticated, integrity-protected token. It must not trust a caller-provided integer token or a client label as proof of identity.

## 2. Recipient API contract

A conforming effect recipient exposes one atomic operation conceptually equivalent to:

```text
apply_fenced(
  authenticated_executor,
  lease_proof,
  operation_id,
  resource_id,
  action_digest,
  canonical_payload
) -> signed_effect_receipt
```

The operation has the following mandatory semantics:

1. Authenticate the executor and validate the lease proof's issuer, audience, signature/MAC, expiry, and key status.
2. Recompute the canonical action digest from the exact payload and compare it with the lease.
3. Match operation ID, resource ID, execution ID, recovery epoch, owner and fencing token exactly.
4. Compare the fencing token with the recipient's durable, per-resource highest accepted token.
5. Reject a lower token. Reject an equal token when it is bound to a different operation or action digest.
6. For an equal token and the same operation/digest, return the previously committed receipt; do not execute the effect again.
7. For a higher token, persist the accepted fence and the operation's idempotency reservation before or atomically with the effect, using the recipient's own transactional mechanism.
8. Commit the effect result, idempotency record, fence advancement and receipt as one indivisible recipient-side transaction wherever the resource supports it.
9. Return a verifiable receipt bound to the exact operation, resource, action digest, accepted fence, recovery epoch, outcome and recipient identity.

If the resource cannot atomically couple its side effect with the fence/idempotency record, the adapter must expose that limitation and use a provider-native idempotency/fencing primitive or reconciliation protocol. An executor-side `assert_current()` immediately before a network call is not a substitute: a stale executor can pause after the check and resume after a newer lease has been issued.

## 3. Recipient state machine

Per resource, the recipient stores a monotonic highest accepted fence and a durable operation record.

| Incoming request | Required recipient behavior |
|---|---|
| Token lower than highest accepted | Reject as stale; no effect |
| Same token, same operation and digest, already committed | Return original receipt; no duplicate effect |
| Same token, different operation or digest | Reject as fence conflict |
| Higher token, valid proof and new operation | Reserve and process under atomic recipient semantics |
| Expired, revoked, wrong audience, wrong resource, wrong epoch or invalid proof | Reject; no effect |
| Timeout or crash after possible external effect | Mark/return indeterminate; require reconciliation; never infer `not_applied` from missing response |

Fencing-token counters must never roll back on restart, backup restore, replica failover or membership transition. Restoring a stale recipient database without restoring a monotonic external fence is unsafe and must disable effects until reconciliation.

## 4. Proof and receipt binding

The recipient receipt must bind at minimum:

- recipient identity and receipt key version;
- operation ID and execution ID;
- resource ID;
- canonical action digest;
- fencing token and recovery epoch;
- terminal outcome (`committed`, `not_applied`, or an explicit indeterminate state);
- recipient commit/reference identifier and issue time.

A signed receipt proves only the statement made by its signer. It does not by itself prove bank settlement finality, legal ownership, correctness of the resource's internal state, or independent verification. Financial settlement needs a separately trusted finality source and an independent verifier that checks the relevant settlement reference.

## 5. Composition with existing NORYX7 components

### Gateway and principal identity

- `client_id` remains an untrusted client label, never a principal.
- Hosted authenticated sessions require a durable `PrincipalKeyRegistry`, a pinned enrollment-authority public key, and a durable `PrincipalProofAuthority` challenge store.
- Enrollment must be authority-controlled; no default/generated trust anchor, public-key self-enrollment, or bootstrap-to-authenticated silent downgrade is allowed.
- Production profile startup must fail closed if the durable registry, pinned enrollment authority, challenge store, session signer and revocation path are absent.
- Key enrollment, version rotation, revocation and recovery must be explicit, auditable operations. A valid session must be rechecked against current revocation state at protected dispatch.

### Android NORYX Browser

- The browser must remain fail closed without an enrolled proof signer.
- The concrete signer must use an OS-backed key implementation whose algorithm and key properties are verified on the declared Android API/device matrix.
- Enrollment, key-version binding, rotation, revocation, device loss and recovery are part of the signer feature; a signing interface alone is not operational authentication.
- Keep the existing HTTPS-only navigation, no cleartext traffic, no backup, no JavaScript bridge and no telemetry constraints. Do not introduce cloud pairing as an implicit dependency.

### Provider ledger and Recovery

- The provider ledger and durable lease store currently persist separate records; their separate commits are not a cross-database atomic commit.
- A dispatch reservation is not proof of dispatch, and a local lease is not proof that the recipient enforced it.
- Unknown provider outcomes remain indeterminate until trusted reconciliation.
- Do not retry or fail over after an unknown outcome.
- The eventual integration must bind one stable operation ID and action digest across gateway intent, lease, provider ledger, recipient receipt, independent attestation and post-commit memory update.
- If the recipient cannot prove non-application, the operation remains fenced. Expiry alone never releases it.

### Egress and network substrate

- API-level peer validation is a narrow control, not OS-wide enforcement.
- The production profile needs independently verified OS firewall/network-extension enforcement, resolver provenance, interface/route policy and explicit control of Wi-Fi, cellular, Bluetooth, mesh and LoRa transports.
- The control plane must distinguish a policy decision from proof that the packet path was actually constrained.
- Network lease revocation must be enforced at the operating-system boundary; a process-local flag cannot guarantee that another process or native component cannot open a socket.

### Federation

- The existing fixed-epoch quorum evaluator and vote journal do not constitute a consensus transport or membership service.
- A future membership transition must bind previous and next membership digests, epoch, quorum rule, activation condition and a monotonic transition record.
- Nodes must reject votes and leases from stale epochs. No node may unilaterally rewrite the trust roster.
- Accreditation, key rotation, node revocation, recovery from partition and equivocation evidence require independently verifiable records.
- Quorum approval is authorization evidence only; it is not proof that a remote resource applied an effect.

### State, memory and readiness

- The verified outcome must be durably committed before memory is updated.
- A crash between recipient commit and local receipt persistence must be recoverable by querying/reconciling the same stable operation ID.
- Readiness must remain split between protected local execution and external effects. External effects stay disabled until recipient fencing, recovery/ledger semantics, trusted finality, independent verification and egress enforcement are all demonstrated.
- A green test suite or local readiness report does not imply remote deployment, device enrollment, hardware-backed key custody or real-world settlement finality.

## 6. Required adversarial acceptance suite

The implementation is not accepted until tests exercise the actual recipient boundary, not just the executor:

1. Old executor pauses after obtaining token N; token N+1 is accepted; old executor resumes. Recipient rejects N and performs no effect.
2. Same token and operation is replayed after a lost response. Recipient returns the original receipt and does not repeat the effect.
3. Same token is replayed with a different operation ID or payload digest. Recipient rejects it.
4. Higher token with wrong resource, owner, epoch, audience, key version or signature is rejected.
5. Revocation races with dispatch. The recipient has a defined serialization point; no effect crosses after revocation wins.
6. Crash at every boundary: before reservation, after reservation, during effect, after effect but before receipt, after receipt but before local ledger commit.
7. Restore from an older database snapshot. The recipient detects fence rollback or remains effect-disabled pending reconciliation.
8. Two independent executors race on one resource. At most one operation is committed for the accepted fence.
9. Provider returns timeout after applying an effect. The operation becomes indeterminate and cannot fail over.
10. Recovery epoch changes during dispatch. The recipient rejects stale epoch where possible; otherwise the operation is reconciled, never guessed.
11. Tampered receipt, wrong signer, wrong operation digest or mismatched settlement reference is rejected by an independent verifier.
12. Network path bypasses the application Egress API. OS-level policy still blocks the prohibited destination/interface.

Each test must assert both the decision and the absence/presence of the real test-resource side effect. A mocked boolean return without a stateful recipient is insufficient.

## 7. Implementation order and release gates

1. Specify the provider/resource recipient interface and threat model for each effect class.
2. Implement recipient-side monotonic fencing and idempotency on a stateful test resource with atomic persistence.
3. Integrate the durable lease proof and provider operation ID; prove crash/replay behavior.
4. Integrate signed receipts and independent verification; distinguish effect application from settlement finality.
5. Compose hosted gateway trust root and durable challenge/revocation lifecycle.
6. Implement Android signer/enrollment on a verified device/API matrix.
7. Establish OS-level egress enforcement and multi-interface tests.
8. Implement federated membership transitions and epoch revocation.
9. Add crash-recovery tests for the full chain and keep external effects disabled until every gate passes.

**Release rule:** no external financial, privileged or federated side effect is enabled merely because the executor has a valid local lease or the repository CI is green.
