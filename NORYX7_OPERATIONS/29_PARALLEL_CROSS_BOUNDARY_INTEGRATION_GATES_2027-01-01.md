# NORYX7 — Parallel cross-boundary integration gates
Date: 2027-01-01
Target branch: integration/postit-inventory-2026-12-02
Audited PR: #213
Audited HEAD: 578776071a5eb8809f945c40d3faaed1ef7ab773
PR base: 7d900bc75843ea968aa5886d251dbfac83a5d93c

## Scope and evidence discipline
This is an exact-HEAD source audit and implementation gate map. It does not claim that the controls below are deployed, production-enforced, or independently certified. The audit reads the files at the audited HEAD; each item must be rechecked after subsequent changes. No change to main or the frozen architecture baseline is authorized.

## Parallel workstream status

| Segment | Present evidence at audited HEAD | Missing boundary / release condition |
|---|---|---|
| W01 Identity and principal proof | Gateway challenge/proof sessions, Ed25519 enrollment records, revocation-aware session checks exist. | Production enrollment authority, key custody/rotation/revocation drills, device-bound identity and multi-node validation. |
| W02 Action authorization | Canonical ActionGate, one-shot trusted-principal grants, strict protected worker profile exist. | Prove every protected effect path is routed through the same gate; bind grant context to immutable transition evidence. |
| W03 Defense and segmentation | DefenseController and DefenseGate primitives exist; DefenseGate resolves authoritative component zones, rechecks them, and fails closed. | OperationalNORYXRuntime does not instantiate or enforce DefenseGate. No authoritative zone resolver is supplied by the runtime. Do not invent zone mappings. |
| W04 Recovery state | RecoveryController supports durable state and epoch checks; provider execution rechecks recovery around dispatch. | Durable cross-process admission and effect-recipient atomic fencing are not established by epoch checks alone. |
| W05 Execution leases | DurableExecutionLeaseStore supports monotonic per-resource tokens, epoch-bound acquisition and current-lease checks; it shares RecoveryController's SQLite state database. | ProviderExecutionGateway does not accept or invoke the lease store. No recipient adapter atomically validates the fencing token with the external effect. |
| W06 Provider effects | ProviderExecutionGateway and durable ProviderOperationLedger support stable operation IDs, effect classes, uncertainty and reconciliation. | Lease acquisition/revalidation is not bound to provider dispatch. Generic recipient-side fencing and provider-specific proof contracts remain open. |
| W07 Independent verification | Independent verifier and signed provider/verifier evidence primitives exist; proof bundles bind evidence identities. | Mandatory runtime-owned evidence creation and validation at every protected effect and commit boundary remain incomplete. |
| W08 Journal and memory | Encrypted durable journal and encrypted persistent memory are configurable; protected profile requires key/cipher configuration. | Atomic journal-to-memory publication and commit recovery must be demonstrated under crash injection; external KMS/HSM lifecycle remains unattested. |
| W09 Egress | Durable egress policy and guarded DNS/connection evidence primitives exist. | No OS-wide firewall/socket enforcement or deployment attestation is established by these modules. |
| W10 Network continuity | Offline queue, secure-channel and continuity admission primitives exist. | Actual mesh/LoRa/Wi-Fi Direct/Bluetooth transports, peer identity, replay authority, trusted clock and partition testing are not established. |
| W11 Federation and qualification | Durable skill qualification, signed fixed-epoch votes and vote journal primitives exist. | Membership authority/reconfiguration, consensus transport and independent accreditation remain unconfigured. |
| W12 Scale, operations and deployment | Protected runtime composition and operation-ledger tests exist. | No measured multi-million-record benchmark, declared protected-endpoint inventory, multi-node production rollout, SLO evidence, DR drill or independent deployment assessment is established by this source audit. |

## Mandatory integration sequence (parallel work, ordered release dependencies)

1. **DefenseGate composition:** introduce an explicitly injected authoritative envelope/zone resolver at the canonical tool boundary. Reject missing, malformed, stale or changed zone evidence. Keep sensitive-risk work denied until a separately authenticated review authority is integrated. Do not infer a zone from a caller-supplied label.
2. **Lease-aware provider dispatch:** require a durable lease store sharing the exact RecoveryController database for protected effectful calls. Derive and pin resource ID, canonical action digest, stable provider operation ID, principal/owner ID and recovery epoch from authenticated runtime context—not provider payload. Revalidate the lease and recovery epoch immediately before dispatch.
3. **Recipient fencing:** extend each supported effect recipient/adapter so the fencing token is checked atomically with the effect and persisted at the recipient. A gateway-side check immediately before a network call is not a substitute for recipient-side atomic enforcement. Until a recipient supports this, mark it unsupported for protected non-idempotent execution.
4. **Transition evidence:** runtime-owned intent, dispatch receipt, observation, independent verifier verdict, commit record and signer identity must be bound to one immutable transition ID and canonical intent digest. Caller-supplied evidence must not be able to substitute for runtime-owned evidence.
5. **Commit and memory:** publish memory only after authoritative durable commit; recover interrupted publication idempotently from the journal. Crash-inject each boundary.
6. **Deployment controls:** add OS egress policy, key lifecycle/KMS/HSM, multi-node recovery, monitoring, incident response, backup/restore and rollback evidence.
7. **Scale qualification:** benchmark a declared multi-million-record dataset separately from endpoint/node coverage. Report p50/p95/p99, throughput, resource use, integrity scans, journal growth, restore time, RTO/RPO, replay rejection and failure-injection outcomes.

## Minimum acceptance tests for the next implementation wave
- DefenseGate: no resolver, resolver exception, source-zone mismatch, zone change during evaluation, revoked principal, isolated component, segmentation deny, lockdown and sensitive-risk request all deny before handler/provider invocation.
- Lease/provider: stale epoch, expired lease, wrong action digest, wrong provider operation ID, wrong resource, duplicate execution and stale fencing token all deny before provider dispatch.
- Recipient: two concurrent writers with different fencing tokens cannot both commit; a stale token cannot mutate state even if the gateway previously admitted it.
- Evidence: committed status without accepted independent verdict, mismatched transition ID/digest, replayed receipt and caller-substituted proof all reject.
- Crash: inject failure before dispatch, after dispatch/before receipt, after receipt/before journal commit, and after journal commit/before memory publication; recovery must never blindly replay an indeterminate effect.
- Operations: prove backup restore, key rotation/revocation, node loss, partition/rejoin, rollback and measured capacity on the exact release build.

## Release semantics
A primitive is not an integrated control. A configured control is not necessarily enforced at the effect recipient. Passing unit tests is not deployment evidence. A protected asset is counted only when its identity, policy, telemetry, effect boundary, recovery path and independent verification are all present and tested for that asset class.

The 16-week operational objective remains the governing target. This audit narrows the next work to closing real cross-boundary gaps rather than adding nominal flags or claiming global coverage from module presence.
