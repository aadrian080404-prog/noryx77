# W01–W02: Authenticated Principal to Canonical Worker Binding

Status: design/acceptance contract. This document does not claim that principal proof is wired into the production gateway or that a WorkerExecutionEnvelope is an authority token.

## Verified current boundary

- `gateway/principal_proof.py` contains Ed25519 key registration, challenge construction/verification, one-time challenge consumption, and an immutable `AuthenticatedPrincipal` result.
- The module explicitly states that it is not wired into gateway/session issuance.
- `gateway/server.py` currently issues a session using bootstrap authorization and a caller-provided `client_id`. The response labels it `untrusted_client_label`.
- `gateway/server.py` execution verifies the session and forwards the session's client label through `RuntimeAdapter`; it does not forward an `AuthenticatedPrincipal`.
- `core/hypersynth_runtime.py` accepts an `authenticated_principal` parameter, but currently validates it as an exact `AgentIdentity`. An `AuthenticatedPrincipal` is a different type and must not be coerced into an agent identity.
- `WorkerExecutionEnvelope` is an immutable data contract for binding evidence. It is not, by itself, a trusted token or execution authority.

## Non-negotiable invariants

1. A `client_id`, bootstrap token, session token, request field, or caller-constructed dataclass is not proof of a principal's cryptographic identity.
2. Principal proof must be verified by the gateway against an authority-controlled, active Ed25519 key record and a challenge bound to the intended audience, HTTP method, target, request-body digest, and expiry.
3. Challenge consumption must be atomic and one-time. Invalid, expired, replayed, revoked-key, mismatched-audience, mismatched-target, and mismatched-body proofs fail closed before runtime dispatch.
4. The verified principal must be created only by the verification boundary. Downstream code must not accept a client-supplied `AuthenticatedPrincipal` as trusted merely because its Python type matches.
5. The authenticated principal and worker `AgentIdentity` are separate identities with separate authorities and registries. No implicit conversion or shared namespace is allowed.
6. Session continuity may refer to a verified principal only when the server-side session record cryptographically or transactionally binds the principal proof result, key version, audience, and expiry. A session's client label remains metadata.
7. Every executable worker envelope must be assembled from authoritative runtime state: verified principal, canonical task/action, trusted worker identity, current qualification snapshot, UIF route, recovery epoch, capability metadata, and stable provider operation identity where effects are non-pure.
8. The envelope must be revalidated at the execution boundary. Its presence does not replace ActionGate, ToolExecutor, recovery fencing, supervisor admission, provider reconciliation, independent verification, or durable State Commit.
9. If any authority, binding, or evidence source is absent or stale, reject before dispatch. Do not fall back to a legacy identity or fabricate a default principal.

## Required implementation sequence

### Gate A — Gateway proof endpoint

- Define a challenge request that resolves an already enrolled principal/key version; never enroll caller-supplied public keys in the login endpoint.
- Bind the challenge to a canonical request descriptor and short bounded expiry.
- Verify Ed25519 proof and consume the challenge atomically.
- Return only a server-created authenticated context; never expose or accept a serialized object as proof.
- Add HTTP integration tests for valid proof, invalid signature, replay, expiry while waiting for the storage lock, revoked key, audience/method/target/body substitution, malformed encodings, and no-dispatch assertions.

### Gate B — Session binding

- Persist or otherwise durably bind the verified principal identity, key ID/version, audience, issue/expiry times, and session identifier.
- Verify the binding on every protected request and reject revoked or superseded keys according to an explicit revocation policy.
- Keep `client_id` as a separate untrusted display/routing label only.
- Test restart behavior, tampered session state, cross-audience use, revocation, and concurrent replay.

### Gate C — Runtime context propagation

- Introduce a server-owned, non-client-constructible runtime context or opaque handle whose authenticity is established at the gateway boundary.
- Pass that context through `RuntimeAdapter` into HYPERSYNTH without converting the principal into `AgentIdentity`.
- Keep agent identity verification independent and require the worker identity registry.
- Test direct-call forgery, context substitution, principal/agent identity confusion, and end-to-end no-dispatch on any mismatch.

### Gate D — Mandatory envelope and commit gate

- Enable mandatory `WorkerExecutionEnvelope` only after all required authorities are configured.
- Construct envelope fields from authoritative task/action, principal context, qualification registry, UIF route, recovery controller, capability registry, and provider ledger.
- Validate canonical digests and current snapshots immediately before dispatch; bind recovery epoch and operation ID to the actual provider execution.
- Permit durable commit and memory persistence only after independent verification and provider reconciliation/finality as required by effect class.
- Add end-to-end tests proving no dispatch, no commit, and no memory write for every missing, stale, forged, or mismatched binding.

## Parallel workstream dependencies

| Workstream | Concurrent focus | Required dependency before operational claim |
|---|---|---|
| W01 Identity | Proof endpoint, key revocation, session binding | Server-owned verified principal propagated end-to-end |
| W02 Execution | Mandatory envelope, canonical adapter, action binding | Envelope built only from trusted runtime authorities |
| W03 Persistence | Journal integrity, encrypted memory, atomic commit | Durable key authority and crash/restart tests |
| W04 Recovery | Epoch fencing and stale-worker rejection | Fence checked at dispatch, provider completion, and commit |
| W05 Provider ledger | Event-chain/attempt reconciliation and stable IDs | Gateway uses ledger for actual dispatch and receipt reconciliation |
| W06 Verification | Independent semantic verifier contract | Independent verifier integrated in composition root; no verifier means no commit |
| W07 FINCH | Input integrity, holdout separation, calibration | Independently sourced holdout evidence and calibration reports |
| W08 Egress | Lease and request policy enforcement | OS/network-layer enforcement for production claims |
| W09 Key lifecycle | Audit-chain integrity, rotation and revocation | External KMS/HSM or explicitly bounded local key custody |
| W10 Qualification | Snapshot and audit-chain integrity | Durable signed attestations and reviewer/authority lifecycle |
| W11 Federation | Vote-journal integrity and fixed-epoch quorum | Authenticated membership, reconfiguration protocol, replicated consensus |
| W12 Financial finality | Operation/settlement evidence | Reconciled provider receipts and durable double-entry finality |

## Release rule

A green CI run proves the checks in that run passed for that exact commit. It does not prove that the above gates are implemented, that external providers are reconciled, or that production infrastructure has OS-level enforcement, HSM custody, distributed consensus, or financial settlement finality. Report each workstream as implemented, tested, partially integrated, or open based on direct evidence.
