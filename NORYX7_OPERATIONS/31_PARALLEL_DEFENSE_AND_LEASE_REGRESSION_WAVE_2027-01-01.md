# NORYX7 — Parallel defense and lease regression wave
Date: 2027-01-01
PR: #213
Branch: integration/postit-inventory-2026-12-02
Exact HEAD verified after this wave: 1e19aa71a40229e5cfa31d8560aba1986c19219a
PR base: 7d900bc75843ea968aa5886d251dbfac83a5d93c

## New code/test work in this wave

### W03 — DefenseGate contract regression suite
Added `tests/test_defense_gate_contract.py`. The suite covers:
- constructor rejection when no authoritative component-zone resolver is configured;
- caller-supplied zone mismatch denied before controller authorization;
- resolver exception fails closed;
- zone re-resolution after authorization detects a changed zone;
- sensitive-risk requests denied without separate review authority;
- cross-zone segmentation deny and allow;
- same-zone requests still traverse DefenseController authorization, including revocation;
- malformed envelope fields, risk labels and context values denied.

This is test coverage of the DefenseGate primitive, not evidence that DefenseGate is composed into OperationalNORYXRuntime.

### W05 — Durable lease-to-dispatch binding primitive
The previous wave added `DurableExecutionLeaseStore.assert_binding`, which binds execution ID, resource ID, action digest, provider operation ID, Recovery epoch and owner ID, then checks the persisted current lease. Its tests cover each field mismatch, forged fencing token and expiry.

This helper is not yet invoked by ToolExecutor or ProviderExecutionGateway. It is not recipient-side atomic fencing.

## Twelve-segment status at this exact source HEAD

| Segment | Current state | Next acceptance evidence |
|---|---|---|
| W01 Identity | Ed25519 proof-bound gateway sessions and revocation-aware checks exist. | Enrollment authority, key lifecycle drills, device identity and multi-node verification. |
| W02 Authorization | Canonical ActionGate and one-shot identity-bound grants exist. | Complete effect-path coverage and immutable transition binding. |
| W03 Defense | DefenseController/DefenseGate primitives; new fail-closed regression suite. | Inject trusted zone authority and enforce DefenseGate in canonical runtime dispatch. |
| W04 Recovery | Durable state/epoch and lease checks exist. | Cross-process admission and crash-safe end-to-end recovery proof. |
| W05 Lease | Durable monotonic lease store plus exact six-field binding helper and tests. | Call helper from effectful dispatch; acquire/settle lifecycle tied to provider evidence. |
| W06 Provider | Durable operation ledger, stable IDs, uncertainty and reconciliation exist. | Bind lease to provider dispatch and add recipient-side atomic fence adapter. |
| W07 Verification | Signed provider receipts, verifier attestations and proof-bundle primitives exist. | Runtime-owned mandatory transition evidence at every protected effect/commit. |
| W08 Journal/memory | Encrypted journal and persistent-memory components exist. | Atomic commit/publication and crash-recovery tests; external key custody evidence. |
| W09 Egress | Durable egress policy and guarded connection evidence exist. | OS firewall/socket enforcement and deployment attestation. |
| W10 Network | Offline and continuity primitives exist. | Real transports, peer identity, replay authority, partition/rejoin tests. |
| W11 Federation | Qualification, signed votes and durable vote journal exist. | Membership authority, consensus transport/reconfiguration and accreditation. |
| W12 Scale/operations | Architecture and operational requirements are documented. | Measured multi-million-record workload, separately enumerated protected assets, SLO/DR/IR evidence. |

## CI and release status
At the final exact-HEAD check, GitHub returned no workflow-run records for HEAD `1e19aa71a40229e5cfa31d8560aba1986c19219a`. Therefore the new DefenseGate tests have not been reported as CI-passing. The PR remains open and draft; the base is unchanged. No main-branch or frozen-baseline change is part of this wave.

## Required next integration wave
1. Add an explicit trusted deployment authority that resolves principal/component zones and resource ownership; do not infer either from action payloads.
2. Compose DefenseGate at the canonical ToolExecutor boundary, before any provider or local handler side effect; retain a fail-closed default.
3. Inject a durable lease store only when it shares the exact RecoveryController authority/database; derive resource, owner, epoch, action digest and operation ID from authenticated runtime and canonical action context.
4. Invoke `assert_binding` immediately before provider dispatch and revalidate recovery state.
5. Define recipient adapter contract that atomically checks and persists the fencing token together with the external effect. Until that is implemented for a provider, protected non-idempotent execution remains disabled for that provider.
6. Tie lease settlement to independently verified provider receipt/attestation; uncertain outcome remains indeterminate and blocks reacquisition.
7. Continue W07–W12 in parallel: runtime-owned transition evidence, journal/memory crash recovery, OS egress enforcement, actual transport adapters, federation membership authority, scale and deployment drills.

## Scope discipline
Passing a primitive's tests is not deployment proof. The 16-week target remains real operational protection, but endpoint coverage, multi-million-record capacity and physical/industrial protection must be measured and accepted independently for each declared asset class. Safety-critical actuation remains outside autonomous control absent certified interlocks and independent operator authorization.
