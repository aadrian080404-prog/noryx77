# NORYX7 — Parallel runtime posture and cross-boundary audit
Date: 2027-01-01
Branch: integration/postit-inventory-2026-12-02
PR: #213

## Changes in this wave

### W03 — DefenseGate
Added a dedicated fail-closed regression suite covering resolver absence/failure, source-zone mismatch, post-authorization zone change, sensitive-risk denial, segmentation and principal revocation. This tests the primitive only; the canonical runtime still reports DefenseGate as not configured and not enforced.

### W05/W06 — Lease and provider boundary
Re-audited the exact canonical ToolExecutor and ProviderExecutionGateway path. ToolExecutor derives a stable provider operation ID from authenticated execution/action context, requires a durable provider ledger for effectful capabilities and dispatches through the canonical gateway. ProviderExecutionGateway rechecks provider effect class and routes effectful calls through the durable operation ledger/resilient executor.

However, ToolExecutor has no durable execution-lease store input and does not acquire or assert a lease before provider dispatch. ProviderExecutionGateway has no lease-store dependency. The prior six-field assert_binding helper is therefore not yet part of the actual effect path. Recipient-side atomic fencing is also absent. These are explicit blockers, not completed features.

### W08/W09 — Runtime posture disclosure
Added `test_operational_runtime_discloses_unenforced_cross_boundary_controls` to assert that the runtime continues to report false for controls whose presence as primitives does not establish integration: DefenseGate configured/enforced, lease dispatch binding, recipient fencing, state/memory atomic commit, provider/recovery atomic commit, OS egress enforcement and external KMS attestation.

This is a regression against overstated security posture, not an implementation of those controls.

## Twelve-segment continuation

| Segment | Current verified state | Next integration or proof |
|---|---|---|
| W01 Identity | Proof-bound gateway session and revocation-aware principal checks. | Device enrollment authority, key lifecycle and multi-node identity tests. |
| W02 Authorization | Canonical ActionGate, one-shot grants and stable execution/action identity. | Bind all protected effects and commits to runtime-owned transition evidence. |
| W03 Defense | DefenseGate primitive plus dedicated regression suite. | Trusted deployment zone resolver and mandatory canonical dispatch composition. |
| W04 Recovery | Durable Recovery state/epoch; shared database model in lease store. | End-to-end process crash and cross-process transition/effect tests. |
| W05 Lease | Durable lease store, monotonic token, six-field binding helper and tests. | Acquire/assert/settle from canonical ToolExecutor; tie lifecycle to provider receipt. |
| W06 Provider | Durable operation ledger, stable IDs, indeterminate outcomes and reconciliation. | Lease binding and atomic recipient-side fence adapter. |
| W07 Verification | Provider receipts, verifier attestations and proof-bundle primitives. | Runtime-owned mandatory semantic/cryptographic evidence at every effect boundary. |
| W08 Journal/memory | Encrypted persistent components; posture flags explicitly disclose missing atomic commit. | Transactional state + memory publication and crash-window proofs; external KMS. |
| W09 Egress | Durable policy and guarded connection evidence. | OS-level firewall/socket enforcement with deployment attestation. |
| W10 Network | Offline/continuity primitives. | Actual mesh/LoRa/Wi-Fi Direct/Bluetooth transport, peer identity and partition/rejoin drills. |
| W11 Federation | Signed quorum votes and durable vote journal. | Membership authority, consensus transport and safe reconfiguration. |
| W12 Scale/operations | Architecture and operational target documented. | Reproducible capacity/latency/availability/DR tests and asset-specific coverage evidence. |

## CI and release gate
The exact source HEAD before this audit wave had completed success for Runner Smoke, Source Secrecy, JARVIS Polyglot Verification, tests and Core Verification; Foundation Verification was still in progress. This does not certify the commits added afterward. Recheck CI on the final HEAD and do not infer test success from earlier workflow runs.

PR #213 remains draft and unmerged. The main branch and frozen architecture baseline are not targets of this work.

## Immediate integration order
1. Establish trusted resource/component/zone ownership resolution in deployment configuration.
2. Compose DefenseGate with ToolExecutor at the canonical boundary, using authenticated principal and authoritative component/resource metadata.
3. Add a lease-store dependency to the canonical runtime only when it is proven to share the exact durable Recovery database and controller authority.
4. Derive lease fields from canonical action and authenticated execution context; acquire before effect and call assert_binding immediately before dispatch.
5. Define and implement provider-recipient atomic fencing: token check and effect must commit in one recipient-side transaction. Until then, do not claim fencing enforcement.
6. Settle leases only against independently verified receipt/attestation; keep unknown outcomes fenced.
7. Keep W07/W08/W09/W10/W11/W12 progressing in parallel with separate measurable acceptance gates.

## 16-week operational target
The target remains operational protection, not a demo. Capacity claims must separate records, endpoints, workloads, API calls, network segments and physical/industrial assets. A multi-million-record benchmark is not proof of multi-million protected endpoints. Industrial actuation remains gated by certified safety interlocks and independent operator authorization.
