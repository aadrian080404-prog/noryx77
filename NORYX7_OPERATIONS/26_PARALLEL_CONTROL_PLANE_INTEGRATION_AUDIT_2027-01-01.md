# 26 — Parallel control-plane integration audit
Date: 2027-01-01

## Scope and immutable boundaries
- Pull request: #213, branch `integration/postit-inventory-2026-12-02`.
- Audited head: `78274c206bbbbb87193cfffcc2e649b907c75393`.
- Base: `7d900bc75843ea968aa5886d251dbfac83a5d93c`.
- PR remains open, draft, unmerged.
- No changes to `main` or the frozen baseline `architecture-freeze-2026-09-06`.

## Exact-head CI snapshot
At the audited head, GitHub Actions reported:
- Source Secrecy: completed / success
- Runner Smoke: completed / success
- Core Verification: completed / success
- JARVIS Polyglot Verification: completed / success
- tests: completed / success
- Foundation Verification: pending

This is 5 completed successes plus 1 pending workflow, not a fully green CI result.

## Parallel workstream ledger (W01–W12)

| Workstream | Verified foundation | Remaining integration gate |
|---|---|---|
| W01 Identity and principal binding | Proof-bound principal/session path exists; active key/principal revalidation is present. | Android enrollment and hosted key lifecycle evidence; do not treat client labels as identity. |
| W02 Intent and policy | ActionGate and authorization authority are present in the protected execution path. | Runtime-owned, non-substitutable intent/receipt creation and mandatory PCTF checks at every protected effect/commit boundary. |
| W03 Worker and agent dispatch | Canonical worker adapter and protected operational fabric composition are represented in posture. | Ensure every production dispatch path is bound to the same authority and qualification snapshot. |
| W04 Defense and segmentation | DefenseGate validates authoritative zone, rechecks it after authorization, and fails closed on malformed decisions/resolver failures. | DefenseGate is not composed into OperationalNORYXRuntime's canonical ActionGate/Recovery path; posture explicitly reports configured=false/enforced=false. |
| W05 Recovery and execution leases | Durable SQLite leases share Recovery state DB, enforce epoch, unique execution/resource admission and monotonic fencing tokens. | ProviderExecutionGateway does not accept/use DurableExecutionLeaseStore; lease admission is not bound to provider dispatch. |
| W06 Provider effects and recipient fencing | Durable provider operation ledger, stable operation IDs, indeterminate outcomes and reconciliation/replay controls exist. | Generic effect recipient does not atomically validate fencing token with effect; reference SQLite recipient is not a universal production adapter. |
| W07 Evidence and independent verification | Provider receipts, verifier attestations and proof-bundle primitives exist. | Bind runtime-owned evidence to authenticated principal, ActionGate decision, Recovery epoch/fence, exact receipt, verifier result and durable commit. |
| W08 Journal and memory | Encrypted persistent journal/memory options and commit-related controls exist. | Atomic state-journal + memory publication after authoritative commit is not attested; posture reports state_memory_atomic_commit=false. |
| W09 Qualification | Durable skill qualification registry and revision snapshot are present; stale-revision regression test was added in the preceding wave. | Bind the captured qualification revision to the actual dispatch and revalidate at the final effect boundary. |
| W10 Network and offline continuity | Egress policy, guarded DNS/socket evidence and offline admission primitives exist. | No OS-wide firewall/socket enforcement or production mesh/LoRa/Wi-Fi Direct transport proof; evidence authenticator, replay guard and trusted clock remain unattested. |
| W11 Federation and finance | Signed fixed-epoch votes, durable vote journal and settlement evidence primitives exist. | Consensus transport, membership reconfiguration authority, accreditation and financial settlement finality are not attested. |
| W12 Deployment and operations | Runtime posture exposes explicit unresolved-control flags; deployment and smoke workflows exist. | KMS/HSM, OS egress, multi-node operation, production key lifecycle and hosted evidence remain external release gates. |

## Newly consolidated control-boundary findings

### DefenseGate
At this head, `core/security_integration.py` requires a callable authoritative component-zone resolver, rejects noncanonical zone values, invokes the canonical DefenseController even for same-zone traffic, rejects sensitive risk without separate review authority, and re-resolves the zone after authorization. Regression coverage in `core/test_security_integration.py` includes zone mismatch, resolver failure, zone mutation during authorization, malformed decisions and hostile context mappings.

This is a sound fail-closed primitive, not runtime-wide enforcement. `core/operational_runtime.py::security_posture` explicitly reports `defense_gate_configured=false` and `defense_gate_enforced=false`. The next integration must obtain zone mappings from a trusted identity/deployment authority; it must not infer them from caller-supplied labels.

### Lease-to-effect boundary
`core/recovery_leases.py` supplies durable admission and fencing metadata, while `core/provider_execution.py::ProviderExecutionGateway` accepts a RecoveryController but does not bind a DurableExecutionLeaseStore to provider dispatch. The provider gateway's durable operation ledger protects stable operation IDs and indeterminate outcomes, but it is a separate control.

The safe next increment is not to mark a lease as effect protection. It must:
1. derive a canonical execution/resource/action digest from authenticated runtime context;
2. acquire the lease against the current Recovery epoch;
3. revalidate lease and Recovery epoch immediately before dispatch;
4. pass the fencing token and operation identity to an adapter whose recipient atomically checks the token in the same transaction as the effect;
5. persist independently verifiable receipt/reconciliation evidence;
6. leave ambiguous outcomes fenced until independently reconciled.

A pre-dispatch lease assertion alone does not close the race between assertion and external effect. Until recipient-side atomic fencing exists, `provider_fencing_enforced_at_effect_recipient=false` remains correct.

## Release posture
- Do not claim global Matrix, mesh/LoRa, institutional federation, or production financial settlement is operational based on these repository primitives.
- A bounded pilot remains gated on the W04–W08 cross-boundary controls, real deployment trust roots, and end-to-end evidence.
- Keep the 12–16 week target scoped to a controlled pilot with explicit external dependencies, not global rollout.
- Do not merge PR #213 until exact-head CI is complete and the security release gates are evidenced.

## Immediate next implementation sequence
1. W04: define and inject a trusted component-zone authority into runtime composition; wire DefenseGate as a mandatory constraint before protected effects.
2. W05: introduce a typed execution-lease context in the canonical provider dispatch contract; reject missing/stale/mismatched lease context.
3. W06: specify and test a recipient adapter contract that performs effect + fencing-token check atomically; keep nonconforming adapters disabled for effectful operations.
4. W07/W08: bind provider receipt, independent verifier attestation and durable commit to one runtime-owned transition identity; publish memory only after commit.
5. W09: carry exact qualification revision into the same dispatch evidence.
6. W10–W12: continue transport, external trust-root, federation and deployment evidence work in parallel, without representing stubs as operational infrastructure.
