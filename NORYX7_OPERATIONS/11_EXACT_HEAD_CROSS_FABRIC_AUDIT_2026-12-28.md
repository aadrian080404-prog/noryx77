# NORYX7 — Exact-HEAD Cross-Fabric Audit

- Review date: 2026-12-28
- Repository: `aadrian080404-prog/noryx77`
- Review branch: `integration/postit-inventory-2026-12-02`
- PR: #213 (open, draft, unmerged at review time)
- Reviewed code HEAD: `13214d3c3787f4f532b12a6d74795b533cd68019`
- Protected references: `main` = `7d900bc75843ea968aa5886d251dbfac83a5d93c`; `architecture-freeze-2026-09-06` = `0eb4994d951327625e1fe0590f44b54d90f7dd22`
- Scope: source-level review of gateway composition, protected readiness, recovery fencing, and the W01–W12 closure dependencies.

## 1. Exact-HEAD CI evidence

All eight check jobs associated with reviewed HEAD `13214d3c3787f4f532b12a6d74795b533cd68019` completed successfully:

- NORYX7 Tests — success.
- NORYX7 Core Verification — success.
- Foundation compile/tests/browser verification — success.
- JARVIS Polyglot Python, Rust and Go — success.
- Runner Smoke — success.
- Source Secrecy — success.

The new regression test `test_web_gateway_proof_challenge_fails_closed_when_authority_is_not_composed` is included in this HEAD's passing test workflow. It asserts HTTP 401 with `principal_proof_authority_unavailable` when the web gateway has no proof authority.

This closes the CI gate for this exact code HEAD only. It does not establish protected production deployment, external trust provisioning, or W01–W12 closure. This document-only commit advances the branch and requires a fresh exact-HEAD CI run.

## 2. Gateway composition — W01 / W02 / Android

Source review confirms:

- `gateway/server.py` accepts a `PrincipalProofAuthority` only when it is the exact expected type and durable.
- A protected worker-envelope runtime cannot be constructed without that authority; conversely, an authority cannot be attached to a runtime whose protected profile is not enabled.
- `web/app.py:get_gateway()` currently constructs `NoryxGateway` with only `RuntimeAdapter(runtime=get_runtime())`. It does not compose a durable principal registry, pinned enrollment authority, challenge store, or proof authority.
- Therefore the web application does not currently activate proof-bound principal sessions. The challenge route fails closed when the authority is absent, while the unprotected bootstrap-session path remains available only as the explicitly unprotected profile.
- The latest regression test protects the missing-authority challenge behavior; it does not prove that the protected profile is deployed.
- Android `NoryxGatewayClient` still requires an injected signer; the current `MainActivity` composition does not provide a concrete enrollment-backed signer. Do not describe Android pairing or hardware-backed signing as operational.

**Next safe gate:** provision a pinned enrollment trust anchor and durable registry through an explicit deployment composition root; define authority-signed enrollment/revocation lifecycle and key custody; then compose the protected runtime and gateway together. Do not silently enable a protected profile with placeholder or development trust.

## 3. Readiness and action authority — W01 / W02 / W06 / W09

- `core/readiness.py` separately evaluates protected local execution and external effects.
- Local readiness requires proof-bound principal identity, durable proof authority, protected runtime, worker envelope, authorization authority bound to the identity registry, explicit user-action approval, persistent recovery, protected canonical dispatch, qualification, encrypted durable journal/memory and configured independent verification/attestation.
- External-effect readiness additionally requires durable lease dispatch binding, recipient-enforced provider fencing, provider/recovery atomicity, settlement finality, configured provider executor/ledger, signed receipts and independent verifier attestations.
- `OperationalNORYXRuntime.security_posture()` explicitly reports unresolved cross-boundary controls as false; presence of adjacent primitives does not infer completion.
- Principal authentication remains distinct from explicit user approval of a particular action. A session proof or agent/runtime grant must not be relabeled as user consent.

**Next safe gate:** keep readiness false until the actual composition satisfies the listed contracts. Bind any future user approval to the canonical action digest, principal/key version, execution, challenge/nonce, policy revision, recovery epoch and expiry/revocation state.

## 4. Recovery, workers and external effects — W02 / W04 / W05 / W12

- SQLite-backed `RecoveryController.run_concurrent_if_normal()` deliberately rejects process-local concurrent admission with `durable_concurrent_admission_unavailable`.
- Its bounded `run_if_normal()` transaction fences recovery transitions for the bounded operation it owns; it does not create a durable distributed worker lease.
- The durable lease primitive is not yet atomically enforced at worker dispatch and at the external effect recipient. A preflight assertion alone cannot prevent a stale worker from acting.
- ProviderOperationLedger and Recovery use separate stores; no cross-database atomic commit is established.
- Indeterminate provider outcomes must remain fenced until independently reconciled. A local receipt digest or caller callback is not provider settlement finality.

**Next safe gate:** define a lease/fencing contract that is accepted by the effect recipient, survives process restart, and has safe expiry/reclamation semantics that never replay an indeterminate effect. Only then consider enabling durable concurrent admission.

## 5. W01–W12 concurrent closure matrix

| Segment | Current evidence | Remaining closure gate |
|---|---|---|
| W01 Identity | Ed25519 proof primitives, durable challenges, key lifecycle/revocation checks; gateway composition absent | Pinned enrollment authority, production registry composition, deployment-wide principal propagation |
| W02 Execution | Canonical worker adapter, envelope and ActionGate checks | Mandatory protected-profile adoption at every privileged entrypoint; recipient fencing |
| W03 State/memory | Append-only journal and optional encrypted persistent memory | Crash-safe cross-store commit/publication protocol; external key lifecycle |
| W04 Recovery | Durable state/epoch and bounded transactional transition fence | Cross-process leases, fencing, expiry/reclamation and stale-worker invalidation |
| W05 Provider effects | Stable operation identity, durable ledger and indeterminate-state handling | Universal adapter coverage, provider-signed status/receipts and reconciliation |
| W06 Verification | Structural checks, digest binding and verifier-attestation interfaces | Independent governed semantic verifier required on every protected commit |
| W07 FINCH | Calibration/holdout mechanisms | Independently sourced representative data, provenance, drift and external validation |
| W08 Egress | Application policy, lease and connected-peer checks | Authenticated resolver/transport composition, redirect/rebind handling, OS enforcement |
| W09 Keys | Local encrypted stores and lifecycle interfaces | Real KMS/HSM custody, hardware-backed enrollment, rotation/recovery/revocation distribution |
| W10 Qualification | Version-bound qualification and dispatch/result gates | Independent signed reviewer authority and durable governance |
| W11 Federation | Fixed-epoch membership-bound vote evidence and journal | Membership reconfiguration, partition-safe consensus and replicated state |
| W12 Financial integrity | Operation ledger and receipt/proof interfaces | Settlement finality, accounting reconciliation and independent financial evidence |

## 6. Safe parallel execution order

Continue all lanes concurrently, but do not bypass their shared dependencies:

1. **Authority lane (W01/W09/W10/Android):** trust-anchor provisioning, principal enrollment/revocation, signer integration and reviewer governance.
2. **Execution lane (W02/W04):** canonical entrypoint inventory, durable lease/fencing design, stale-worker rejection and action-approval binding.
3. **State/effects lane (W03/W05/W12):** crash matrix across provider ledger, journal and memory; reconciliation and repair protocol.
4. **Verification/cognition lane (W06/W07):** independent verifier trust root, evidence provenance, holdout governance and drift handling.
5. **Device/network lane (W08/Matrix/offline):** live-channel evidence, resolver provenance, redirect/reconnect tests and OS boundary plan.
6. **Federation/deployment lane (W11/secure boot):** membership lifecycle, consensus protocol, platform attestation and target-device qualification.

No segment is marked production-closed by this audit. Preserve fail-closed behavior where the authority, platform control or cross-store protocol is absent.

## 7. Repository integrity

At the reviewed code HEAD, PR #213 was open, draft and unmerged. `main` and `architecture-freeze-2026-09-06` are protected read-only targets. This audit does not authorize merge, deployment, or enabling protected production settings.


## 8. Exact-head refresh — PR HEAD `17bd57d1fd8a3bdd41f1f7f802f674c876549eb2` (2026-12-28)

### Repository and CI snapshot

- PR #213 remains open, draft and unmerged; head branch: `integration/postit-inventory-2026-12-02`.
- NORYX7 Tests: success.
- NORYX7 Core Verification: success.
- Foundation Verification: pending; the Actions API currently returns no jobs for this run, so no Foundation pass is claimed.
- JARVIS Polyglot Verification: success.
- Runner Smoke: success.
- Source Secrecy: success.
- Exact-head workflow state: 5/6 successful, 1 pending. This is not a fully green six-workflow gate.
- `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`.
- `architecture-freeze-2026-09-06` remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`.

### Android proof test — scope boundary

Commit `17bd57d1fd8a3bdd41f1f7f802f674c876549eb2` adds an Android client test for a successful challenge/signature/session sequence. The test injects a test `PrincipalProofSigner` and verifies that the client signs the returned statement and submits the challenge ID and signature headers. This proves the client protocol contract under a test signer. It does **not** implement or prove a production Android Keystore signer, enrollment, key custody, revocation or MainActivity signer composition. The source-level Android integration gate therefore remains open.

### Cross-fabric recheck

- **W02/W04:** `RecoveryController.run_concurrent_if_normal()` still rejects SQLite-backed controllers with `durable_concurrent_admission_unavailable`. The process-local active-operation counter must not be presented as cross-process admission. Durable lease dispatch and recipient-side fencing remain unbound.
- **W05/W12:** provider operation identity and local ledger/reconciliation primitives do not prove provider-side idempotency, signed finality or settlement. Unknown outcomes remain indeterminate.
- **W03:** StateJournal and encrypted memory remain separate commit domains; no cross-database atomic commit is claimed.
- **W01:** hosted gateway proof authority composition remains absent; the Android test does not close it.
- **W06/W07/W08/W09/W10/W11:** independent verifier governance, trusted FINCH data, OS-level egress enforcement, external KMS/HSM, independent qualification authority and membership-reconfigurable consensus remain open as recorded above.

This refresh is an evidence update only. Do not infer deployment readiness or close any W01–W12 gate from the successful component test workflows. A documentation commit advances the branch and requires a fresh exact-HEAD CI run.


## 9. Exact-head refresh — PR HEAD `e6467f6618fa16e86933ae5508fa917bffc39f92` (2026-12-28)

### Exact-head verification
All six workflow runs associated with this exact PR HEAD completed with conclusion `success`:
- NORYX7 Tests.
- NORYX7 Core Verification.
- Foundation Verification, including Python compilation, complete pytest suite and NORYX Browser verification.
- JARVIS Polyglot Verification.
- Runner Smoke.
- Source Secrecy.

This closes the six-workflow CI gate for `e6467f6618fa16e86933ae5508fa917bffc39f92` only. It does not upgrade the scope of any test into proof of production deployment, external authority provisioning, distributed execution or provider settlement.

### Rechecked implementation boundaries
Source inspection at this branch tip confirms:
- **W05/W12:** `ResilientProviderExecutor` captures a Recovery epoch, checks it before dispatch and checks it again after the provider call. If the epoch changes during the call, the outcome is made indeterminate and failover is prevented. These checks do not atomically fence the effect recipient: a Recovery transition can race the final local preflight and the external provider's actual effect. Recipient-enforced fencing remains absent.
- **W05:** provider idempotency is opt-in. The adapter includes the stable operation ID only for providers declaring idempotency-key support; that declaration does not prove that a remote provider durably honors or deduplicates the key.
- **W05/W12:** signed provider receipts bind operation/request/result/execution/recovery epoch and outcome under a pinned key, but the receipt contract itself explicitly does not establish financial settlement finality.
- **W04:** SQLite-backed `run_concurrent_if_normal()` rejects durable-controller use because active admission accounting is process-local. Do not enable distributed parallel workers on this primitive.
- **W01/W02:** the hosted web composition still creates the gateway without a durable principal-proof authority. The challenge endpoint therefore fails closed when authority is absent; the bootstrap session path remains a separate unprotected profile. No protected hosted principal session is claimed.
- **W03:** StateJournal retains a plaintext compatibility mode when no cipher/key ID is supplied. Its protected encryption option must be configured explicitly; the journal and provider ledger are not one atomic commit domain.
- **W06/W07/W08/W09/W10/W11:** independent semantic verification, trusted external FINCH data, OS-level egress enforcement, external KMS/HSM custody, independent qualification governance and membership-reconfigurable distributed consensus remain open.

### Current integration disposition
- CI: six of six successful on the exact HEAD above.
- PR #213: open, draft, unmerged.
- `main`: `7d900bc75843ea968aa5886d251dbfac83a5d93c` (unchanged).
- `architecture-freeze-2026-09-06`: `0eb4994d951327625e1fe0590f44b54d90f7dd22` (unchanged).
- This refresh is an evidence update, not a production-closure claim. It advances the branch and therefore requires a new exact-HEAD CI run.
