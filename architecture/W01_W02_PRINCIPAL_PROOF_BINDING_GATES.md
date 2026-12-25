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

## Latest verified implementation checkpoint — 2026-12-08

Checkpoint commit: `99cc79c454b5160551d399cbb8ab47f53828cbbb`.

The following are implemented in code and covered by tests in the branch history; they must not be interpreted as completion of their larger workstreams:

- W01: Ed25519 challenge/key registry primitives, one-time challenge consumption, persisted challenge metadata integrity, malformed persisted-row rejection, expiry checked after acquiring key authority, and rollback on `BaseException` in the key-authority transaction.
- W02: canonical worker adapter and envelope data contract, strict identity/type/Unicode checks, and stable provider-operation identity binding. The envelope is still not mandatory end-to-end in the HYPERSYNTH gateway path.
- W03: canonical StateJournal serialization, duplicate-key/non-finite JSON rejection, append-time recovery/integrity validation, encrypted operational memory configuration, and tests for tamper/restart behavior. Cross-store atomic commit and external key custody remain open.
- W04: recovery epoch/state fencing and rollback-safe persistence. SQLite-backed concurrent admission is deliberately rejected until distributed lease/fencing semantics exist; this is a safe limitation, not distributed concurrency.
- W05/W12: provider operation ledger, stable operation IDs, event-history/attempt-count consistency checks, dispatch uncertainty handling, and rollback on interruption. Provider-side receipt reconciliation, settlement, and double-entry finality remain open.
- W06: `completed_uncommitted` and commit blocking when independent verification is absent. The independent-verifier callback remains an integration seam, not a production semantic proof engine wired through the composition root.
- W07: FINCH/EventGraph input and mutation integrity hardening. Independent holdout provenance and validated calibration evidence remain open.
- W08: egress request/lease validation and rollback-safe SQLite updates. OS firewall, DNS/IP pinning, redirect/socket enforcement, and radio control are not implemented by this module.
- W09: local key lifecycle state/audit-chain validation and interruption-safe transactions. External KMS/HSM custody, authority rotation, and recovery remain open.
- W10: qualification snapshots and audit-chain sequence integrity. Signed independent reviewer attestations and federated trust lifecycle remain open.
- W11: fixed-epoch quorum checks, strict vote-journal hydration, and interruption-safe transactions. Membership reconfiguration, transport, replicated consensus, and durable distributed state remain open.

CI on this exact checkpoint: NORYX7 Tests and Core Verification each report 1,337 passed and 30 subtests passed; Foundation Verification (including Android Browser), JARVIS Polyglot, Runner Smoke, and Source Secrecy all completed successfully. These results establish regression status for this commit only.

## Next implementation batch

1. W01/W02: add a gateway-owned proof/session binding layer. Keep it separate from `AgentIdentity`; do not pass a caller-created principal object through the public runtime API. The first patch must be a no-dispatch integration test for unbound or forged principal context.
2. W03/W05/W12: add cross-store failure-injection tests around journal commit, provider operation reconciliation, and memory persistence. Until a single durable commit boundary is demonstrated, no partial result may be represented as committed.
3. W04/W11: keep local recovery fencing and fixed-epoch quorum validation separate from distributed consensus claims; specify and test stale-epoch rejection at every durable boundary.
4. W06/W07/W10: preserve fail-closed commit behavior while defining verifier provenance, holdout provenance, and signed qualification evidence as separate authorities.
5. W08/W09: continue local enforcement and audit hardening, while explicitly tracking OS/network enforcement and external key custody as deployment dependencies.

## Release rule

A green CI run proves the checks in that run passed for that exact commit. It does not prove that the above gates are implemented, that external providers are reconciled, or that production infrastructure has OS-level enforcement, HSM custody, distributed consensus, or financial settlement finality. Report each workstream as implemented, tested, partially integrated, or open based on direct evidence.


## Verification refresh — exact HEAD `51855468a57450185bcbc0653f4d53ef7712ee85` (2026-12-08)

- The two previously unreported workflow results are now complete. All six workflows associated with this exact HEAD completed successfully:
  - NORYX7 Tests: **1,339 passed, 34 subtests passed**.
  - Core Verification: **1,339 passed, 34 subtests passed**.
  - Foundation Verification: success; compile, complete pytest suite, and NORYX Browser verification all completed.
  - JARVIS Polyglot Verification: success.
  - Runner Smoke: success.
  - Source Secrecy: success.
- PR #213 remains open, draft, and unmerged. This checkpoint does not change `main` or the frozen architecture baseline.

### Source re-check — W01/W02 gateway boundary

The source was re-read at this checkpoint. The following boundary is still intentionally incomplete:

1. `PrincipalProofAuthority` verifies Ed25519 signatures against an authority-enrolled key, binds the challenge to audience, method, target, body digest and optional client label, and consumes the challenge once. The module itself documents that it is not yet a production login path.
2. `NoryxGateway.create_session()` still issues the HMAC session from bootstrap authentication and a client-supplied label. The signed claim is explicitly `identity_kind=untrusted_client_label`; it contains no authenticated principal.
3. `RuntimeAdapter.execute()` passes `session_client_id` into HYPERSYNTH. This binds the label to the request but does not authenticate a principal.
4. `HypersynthRuntime.run()` accepts `authenticated_principal` only when it is an exact trusted `AgentIdentity`. An `AuthenticatedPrincipal` from Ed25519 verification is a distinct type and must not be coerced or substituted for the worker identity.
5. `WorkerExecutionEnvelope` is constructed and validated in HYPERSYNTH's opt-in strict per-step path. The adapter requires the complete authority set before dispatch and revalidates principal trust, worker identity, recovery epoch, capability metadata, UIF route and qualification after execution. It is not mandatory in the ordinary gateway path because the Ed25519 principal proof is not yet bound to the server-owned session/runtime context.

6. The strict envelope now binds both the root task identity and the child step identity. `parent_task` is supplied by HYPERSYNTH itself, and the adapter rejects a missing, substituted or mismatched parent task before ActionGate/ToolExecutor dispatch. The child task must still match `step_id`, and both tasks must share the envelope's execution identity.

Therefore W01/W02 are **partially implemented, not end-to-end integrated**. The next safe code batch must add a server-owned proof/session binding and a non-client-constructible runtime context, with HTTP-level no-dispatch tests for absent, forged, replayed, expired, revoked and mismatched proof contexts. Only after that context is propagated may the strict envelope become mandatory in the gateway execution path. Do not silently elevate `client_id`, accept caller-created principal objects, or merge principal and agent identities.

### Concurrent segment status refresh

- W03: append and point-read validate the full StateJournal chain; the selected read and validation share a SQLite snapshot. Cross-store state/provider/memory atomicity remains open.
- W04: invalid recovery epochs are rejected. SQLite-backed concurrent admission remains denied until durable cross-process leases and fencing exist.
- W05/W12: provider event history and dispatched-attempt counts are cross-checked. Provider-specific signed receipts, external reconciliation and settlement remain open.
- W06: commit is held when independent verification is absent; the callback seam is not yet a production semantic verifier.
- W07: local graph/input integrity is hardened; independently sourced holdout provenance remains open.
- W08: application-level egress and lease checks are hardened; OS/network-layer enforcement remains open.
- W09: key lifecycle audit history is validated; external KMS/HSM custody, rotation and recovery remain open.
- W10: qualification audit sequence is validated; signed independent reviewer attestations and federated trust lifecycle remain open.
- W11: fixed-epoch quorum and vote-journal integrity are hardened; membership reconfiguration and distributed consensus remain open.

CI success is evidence for this exact source revision only; it is not a production-readiness or distributed-systems guarantee.


### W02 root-task / step-task binding hardening

- Strict envelope validation now receives the server-owned root `TaskSpec` separately from the child step `TaskSpec`.
- The root task must be the exact canonical `TaskSpec`, well formed, and match the envelope's `task_id` and `execution_id`.
- The child task continues to match `step_id`, and the action remains bound to the child task and stable provider operation identity.
- HYPERSYNTH supplies the parent task from its own routed execution context; the worker adapter fails closed when the binding is absent or mismatched, before invoking the gate or worker.
- This does not authenticate the gateway caller. The Ed25519 proof-to-session propagation gap remains open, and strict envelope mode remains opt-in until that trust chain is complete.


## Current source correction — 2026-12-26

This section supersedes earlier historical checkpoints in this document that described principal proof as not yet connected to gateway session issuance.

- `gateway/server.py` now exposes the proof challenge/session path. The challenge is bound to the gateway audience, POST method, session endpoint, client label and exact request-body digest. `PrincipalProofAuthority` verifies and consumes the Ed25519 challenge once.
- The protected gateway requires a durable proof authority and a runtime with the strict worker-envelope profile. Legacy untrusted-client sessions are not accepted in that profile.
- On protected execution, the gateway verifies the signed session, holds the active-principal/revocation lease through runtime dispatch, and derives the user-principal claims from the verified session. The client label remains metadata.
- A caller-created `AuthenticatedUserPrincipal` dataclass was still a weakness at the in-process runtime boundary: type and field validation alone could not prove that the gateway had created it. The current implementation adds a claim-bound, process-local seal after gateway verification. `RuntimeAdapter`, `HypersynthRuntime`, the HYPERSYNTH kernel and complete worker-envelope admission reject unsealed or claim-modified principal objects before dispatch.
- The seal also binds the exact claim tuple; copying a verified object and changing its fields does not retain verified status. It is an in-process provenance capability, **not** a cryptographic defense against arbitrary code execution inside the trusted Python process.
- The user principal remains distinct from worker `AgentIdentity`. Authentication still does not equal action consent: effectful actions require the explicit approval resolver and one-shot authorization grant. A typed, independently verifiable user-signed action-approval authority remains an open gate.

Implementation commits in this batch: `4fdb1d6`, `dddae38`, `8b8cd47`, `c030d18`, `7204834`, `2fc99a5`, `a640cc8`, `7e7e137`, `df5532e`. The branch history contains the complete commit IDs.

Current status: gateway proof/session propagation is integrated under the protected profile and has focused no-dispatch regression coverage. It is not a claim that enrollment governance, external key custody, universal protected-profile deployment, or the signed user-approval authority is complete. Re-run all relevant CI on the exact latest HEAD before accepting the change.
