# NORYX7 — Parallel Security Integration Map

**Snapshot:** 2026-12-28  
**Integration branch:** `integration/postit-inventory-2026-12-02`  
**PR:** #213 (draft; not merged)  
**Purpose:** Record the verified connections, boundaries, and acceptance conditions across the security workstreams. This is an engineering evidence map, not a production-readiness declaration.

## End-to-end invariant

An external effect may be treated as committed only when the system can establish, in order:

1. an authenticated principal and authorized intent;
2. a durable, uniquely identified operation and recovery admission;
3. a recipient-enforced fencing decision at the actual effect boundary;
4. an independently verifiable provider outcome;
5. an atomic, durable record of the verified outcome;
6. a memory/state update only after that commit.

A local preflight check, an executor-side lease check, a provider response without trusted proof, or a successful CI run is not by itself evidence that this whole chain is deployed or operational.

## Workstream matrix

| Workstream | Verified implementation | Remaining integration boundary |
|---|---|---|
| Principal identity / gateway | Ed25519 challenge and single-use proof primitives; durable SQLite registry/challenge support; gateway rejects bootstrap sessions when proof authority is configured; protected runtime refuses startup without durable proof authority. | Hosted `web/app.py:get_gateway()` currently constructs the gateway without a proof authority. Key enrollment, durable authority composition, rotation/revocation operations and deployment configuration still need a real trust-root workflow. |
| Android browser | Manifest requests only INTERNET; cleartext traffic disabled; backups disabled; main-frame navigation is HTTPS-only; authentication fails closed without a signer; redirects are not followed for authenticated requests. | `MainActivity` constructs the client without a signer. A concrete Android Keystore signer and authority-controlled enrollment/rotation protocol are not yet composed. Do not silently downgrade to bootstrap authentication. |
| Provider operation ledger | Durable operation/event chain distinguishes `not_dispatched`, `dispatched`, `not_applied`, `indeterminate`, and reconciled outcomes. Strict receipt mode verifies signed provider evidence and can require independent verifier attestations. | Provider receipts bind operation/request/result/execution/recovery epoch but do not prove financial settlement finality. Ledger and Recovery/lease state are separate stores; no cross-database atomic commit is established. |
| Provider dispatch / Recovery | Authorization and Recovery are rechecked after local dispatch reservation and before calling the handler. Proven local denials close the ledger without claiming a provider effect. | The provider/effect recipient does not yet enforce a fencing token. A check performed only by the caller is vulnerable to a stale executor crossing the recipient boundary. |
| Durable execution leases | SQLite-backed local lease records bind execution, resource, action digest, provider operation, recovery epoch and monotonically increasing fencing token; tests cover competing SQLite instances, stale/expired leases and Recovery changes. | The lease store is a local authority. Its token is not yet validated atomically by the external provider/resource recipient, nor bound transactionally to the provider ledger dispatch. |
| Egress | Policy checks an actual connected socket peer and port against the requested rule and resolver address evidence; negative tests reject spoofed socket subclasses and mismatched evidence. | No OS-wide firewall/interception is installed; callers can bypass this API. Resolver snapshot provenance and physical-radio enforcement remain outside the current control. |
| State / memory journal | Append-only durable journal validates replay and tamper evidence; protected profile requires persistent encrypted state journal and key lifecycle configuration. | Compatibility mode still permits plaintext journal construction. Application-level state, memory and provider ledger are not one atomic commit domain; KMS/HSM-backed key custody is not established. |
| Federation | Fixed-epoch signed vote journal persists evidence and allows quorum recomputation after restart. | It is explicitly not a consensus transport or membership service. Membership reconfiguration, distributed accreditation, epoch transition protocol and independent consensus attestation remain unimplemented. |
| Readiness / release gates | Protected local readiness is separated from external-effects readiness. Each external-effects requirement is independently tested as a blocking gate without falsely disabling local readiness. | A green local readiness report does not authorize federated or financial effects. Production configuration must provide and attest every external-effects requirement. |

## Verified source locations

- Gateway composition and session routes: `web/app.py`, `gateway/server.py`, `gateway/auth.py`, `gateway/principal_proof.py`.
- Android client and navigation: `noryx-browser/app/src/main/AndroidManifest.xml`, `MainActivity.kt`, `NoryxGatewayClient.kt`, `NavigationPolicy.kt`, `NoryxGatewayClientAuthTest.kt`.
- Provider and evidence: `core/provider_resilience.py`, `core/provider_operation_ledger.py`, `core/provider_receipt.py`, `core/verifier_attestation.py`.
- Recovery and leases: `core/recovery_leases.py`, `core/recovery.py`, `tests/test_recovery_leases.py`.
- Egress: `core/egress.py`, `core/test_egress.py`, `tests/test_egress_connected_peer.py`.
- State and release: `core/state_journal.py`, `core/readiness.py`, `tests/test_readiness.py`.
- Federation: `core/federation_vote_journal.py`, `core/federation_quorum.py`.

## Current verification boundary

- Commit `df9f4fb5dae7c2a994a6c1078901aff287115770`: all 6 GitHub Actions workflows completed successfully.
- Commit `d735e844fabc6a49ac0616e2482951861c5da53d`: aligns the bootstrap-disable regression test with a protected runtime, so the test exercises the gateway's actual constructor invariant. At the latest check, Runner Smoke, Source Secrecy, JARVIS Polyglot, Core Verification and the complete NORYX7 test workflow had passed; Foundation Verification was still running its Android Browser verification step. Recheck the exact head before treating this as a 6/6 result.
- PR #213 remains draft and unmerged. No deployment or runtime acceptance test is implied by these CI results.

## Next integration sequence

1. Compose a durable, authority-enrolled principal proof registry into the hosted gateway; make the production profile fail closed if the enrollment trust root or durable challenge store is absent.
2. Implement Android Keystore signing only together with the enrollment, key-version, rotation, revocation and recovery protocol; test on the declared Android API/device matrix.
3. Define a recipient-side fencing contract and implement it at the actual effect recipient. Bind its accepted token to operation ID, resource, action digest and recovery epoch; test stale-token rejection at the recipient, not only in the executor.
4. Define the transaction/reconciliation boundary between Recovery lease, provider operation ledger, provider receipt and financial settlement. Until then, keep external effects disabled.
5. Establish OS-level egress enforcement and resolver provenance; keep API-level policy described as a narrower control.
6. Add membership/epoch reconfiguration protocol and independent accreditation evidence before claiming federation readiness.
7. Make encrypted state, key lifecycle and post-commit memory updates part of one explicit crash-recovery acceptance suite.

**Release rule:** keep external effects, federated execution and financial settlement unavailable until the recipient-side fence, atomic recovery/ledger semantics, trusted finality evidence and independent verification have been demonstrated end-to-end.

## Recipient-boundary implementation checkpoint (2026-12-28)

A stateful SQLite test recipient now exists at `core/recipient_fencing.py`, with adversarial coverage in `tests/test_recipient_fencing.py`. It verifies an opaque lease proof through a required verifier callback, binds the returned durable lease to the operation/resource/action digest/expiry, and atomically commits the test resource value, monotonic recipient fence, and idempotency receipt in one SQLite transaction.

Covered cases include stale executor rejection after a newer fence, same-operation replay returning the original receipt without a second resource mutation, same-fence operation/payload conflict, wrong resource/digest, expired proof, and restart persistence.

This is deliberately a **reference test recipient**, not a production provider adapter. Its receipt digest is an integrity identifier, not a cryptographic signature; the verifier callback must be composed with a real authenticated lease-proof authority; and SQLite atomicity applies only to this test resource. It does not prove atomicity for a remote provider or external financial settlement. The readiness gate `provider_fencing_enforced_at_effect_recipient` must remain false until each real effect recipient enforces and proves the equivalent contract.

The new implementation and tests are on the PR integration branch and require exact-HEAD CI before being treated as verified.

### Cross-instance recipient race and Android proof-composition checkpoint (2026-12-28)

- Added a two-connection/two-instance race test for one resource and one fencing
  token with conflicting operation identities. Both calls synchronize before
  entering SQLite; the expected invariant is exactly one committed mutation and
  one fencing_token_conflict, with a single resource commit sequence. This
  exercises SQLite BEGIN IMMEDIATE serialization across independent recipient
  instances, not merely a shared Python lock.
- This remains a local SQLite reference-resource test. It does not establish
  provider-side enforcement, remote atomicity, crash-injection coverage,
  signed receipt authenticity, or settlement finality.
- Android client proof protocol code is present, and release authentication
  fails closed when no PrincipalProofSigner is supplied. The current
  MainActivity.createGatewayClient() constructs the client without a signer;
  therefore the shipped UI path cannot complete proof-bound authentication.
  No signer is fabricated here: a usable implementation requires an
  authority-enrolled Android Keystore key, key enrollment/revocation lifecycle,
  and a gateway authority configured with the matching trust registry.
- Keep Android proof-bound gateway readiness false until the signer is wired
  through the activity, enrollment is implemented, and end-to-end tests prove
  challenge signing, key rotation/revocation, session binding, and rejection
  after revocation. A protocol unit test with a mock signer is not enrollment
  evidence.
