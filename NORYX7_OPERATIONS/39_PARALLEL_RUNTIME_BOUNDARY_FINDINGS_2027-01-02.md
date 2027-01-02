# 39 — Parallel Runtime Boundary Findings
Date: 2027-01-02
Repository: `aadrian080404-prog/noryx77`
PR #213 branch: `integration/postit-inventory-2026-12-02`
Exact source HEAD inspected: `6bd6ebb819022b4a51ed4a4d60c6b230e63e8805`
PR base: `7d900bc75843ea968aa5886d251dbfac83a5d93c`
PR state: open, draft, unmerged.

## Exact-head CI snapshot
At the final source audit, the following five workflows were completed successfully: Runner Smoke, JARVIS Polyglot Verification, tests, Core Verification, and Source Secrecy. Foundation Verification remained in progress. This is not a six-of-six green result.

## Shared execution boundary
### Provider executor
`ResilientProviderExecutor` captures a Recovery state/epoch and revalidates normal state around dispatch. It performs authorization checks before ledger preparation, before dispatch reservation, and immediately before the provider boundary. It uses stable operation IDs and durable ledger state where configured. It does not accept or invoke `DurableExecutionLeaseStore`, does not acquire a resource lease, and does not send a fencing token to the effect recipient.

### Durable lease store
`DurableExecutionLeaseStore` persists leases in SQLite, requires a durable Recovery database, serializes local connection use, assigns monotonically increasing per-resource fencing tokens, checks exact execution/resource/action digest/provider operation/recovery epoch/owner binding, and keeps expired or indeterminate leases fenced pending independently verified reconciliation. These are valuable admission primitives. They do not prove the downstream provider atomically checked the fencing token together with the external side effect.

### DefenseGate
`DefenseGate` requires a trusted component-zone resolver, fails closed on resolution or zone mismatch, invokes DefenseController even for same-zone access, denies sensitive-risk work without separate review authority, and rechecks the zone after authorization. `OperationalNORYXRuntime` still reports defense gate configured/enforced as false. No registry-backed resolver or complete canonical effect-path composition is currently attested.

### PCTF
The transition module enforces strict structure and status-local invariants and binds intent/receipt using canonical digest. Its own contract explicitly leaves signature verification and authority resolution to callers. The runtime still needs to create evidence from authenticated execution context and make validation, signature verification, signer resolution, provider proof, verifier attestation, journal commit, and memory publication mandatory at protected effect/commit boundaries.

## Parallel segment findings
- W01 Identity: proof-bound gateway admission exists; key lifecycle, production KMS/HSM evidence, device enrollment attestation, and fleet revocation remain deployment gates.
- W02 Authorization: canonical ActionGate/JARVIS provider dispatch markers and repeated authorization checks exist; all protected effect paths still require bypass testing.
- W03 Recovery: durable state and lease primitives exist; lease is not yet bound to provider dispatch or recipient atomic fencing.
- W04 Provider: stable operation ID, ledger, indeterminate outcomes, reconciliation and strict evidence modes exist; no generic production recipient fencing adapter.
- W05 Defense: fail-closed gate primitive exists; runtime composition/enforcement is false.
- W06 Evidence: PCTF structural/semantic validators exist; mandatory runtime-owned evidence and cryptographic authority checks remain open.
- W07 Memory/journal: durable encrypted state prerequisites exist; atomic memory projection after authoritative commit remains explicitly false.
- W08 Network: policy and local continuity primitives exist; OS-wide enforcement, authenticated network evidence, replay/clock trust and real mesh/radio transports remain unproven.
- W09 Agents: qualification and fabric selection exist; qualification is not authority, and all worker effects must remain behind the canonical gate and same evidence path.
- W10 Federation: fixed-epoch signature/quorum evaluation and durable vote journaling exist; consensus transport and trusted membership reconfiguration are not attested.
- W11 FINCH/finance: calibration/settlement primitives exist; dataset provenance and external financial finality remain unproven.
- W12 Device/deployment: gateway proof path exists; Android device enrollment, production key custody, OS enforcement and multi-node deployment remain separate gates.

## Safe integration sequence
1. Define a trusted execution context emitted by the canonical ActionGate/worker adapter. It must bind principal proof, execution ID, resource identity from an authoritative registry, action digest computed from canonical action bytes, provider operation ID, owner identity, and Recovery epoch.
2. Require the provider executor to receive a lease authority only from trusted runtime composition. Acquire a lease from the same durable Recovery database; reject missing or caller-substituted resource/owner/digest data.
3. Before provider dispatch, validate the exact persisted lease binding and current Recovery epoch. If any check fails, cancel only a provably undispatched ledger reservation; never release an uncertain effect.
4. Extend the provider contract with a recipient-side fencing token and atomic compare-and-apply semantics. If the recipient cannot enforce this contract, keep the protected effect disabled for that provider.
5. Compose DefenseGate using the authoritative registry resolver and explicit sensitive-action review authority. Enforce it on the same canonical path, not through an optional unrelated preflight.
6. Generate and verify PCTF intent/receipt from runtime-owned evidence; validate signatures and authority chains separately from schema semantics.
7. Commit provider receipt, verifier attestation, journal transition and memory projection through a crash-safe transaction/outbox protocol. Memory remains unpublished until authoritative commit.
8. Add concurrency, restart, fault-injection and adversarial bypass tests before declaring the path integrated.

## Other parallel gates
- Network: implement host enforcement and transport adapters independently; test bypass paths, replay, partition, clock skew and reconnect.
- Federation: specify membership authority, epoch transitions, quorum reconfiguration and equivocation handling before transport.
- Agents: test qualification revision pinning, worker identity binding, isolation, quotas and revocation.
- FINCH/finance: bind immutable dataset lineage and holdout controls; require external authoritative settlement evidence.
- Scale: benchmark protected endpoint/workload coverage separately from record counts, with reproducible p50/p95/p99 latency, throughput, availability, recovery and operator metrics.

## Change decision
No runtime source code was changed in this audit. Adding a callback or constructor option without a trusted registry, lease ownership contract, recipient-side atomic fence, and canonical runtime composition would create the appearance of enforcement without closing the race. This report therefore records the exact integration contract and preserves fail-closed behavior.

## Release objective
The 16-week target remains a meaningful operational protection capability in explicitly qualified deployments. It is not a claim that the current repository protects millions of endpoints or physical circuits. Industrial/safety-critical actuation remains excluded until independent interlocks, operator authorization and applicable certification are demonstrated. This report does not modify `main` or the frozen architecture baseline.
