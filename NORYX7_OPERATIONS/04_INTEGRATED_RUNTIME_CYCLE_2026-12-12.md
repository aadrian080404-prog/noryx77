# NORYX7 — Integrated runtime cycle (2026-12-12)

## Scope and execution rule

This change set is one coordinated integration cycle on `integration/postit-inventory-2026-12-02`. It closes the browser-to-runtime ingress gap and adds an end-to-end acceptance path without weakening the existing authorization, recovery, verification, or commit boundaries.

The frozen branch `architecture-freeze-2026-09-06` and `main` are not modified. PR #213 remains the review boundary.

## Canonical request path

```text
Web UI
  -> POST /v1/session (bootstrap exchange; short-lived token held in page memory)
  -> Authorization: Bearer <session>
  -> POST /api/chat
  -> NoryxGateway.execute
  -> SessionAuthority.verify
  -> RuntimeAdapter.execute
  -> OperationalNORYXRuntime
  -> HYPERSYNTH
  -> OperationalAgentFabric / supervisor
  -> ActionGate / CanonicalWorkerAdapter / ToolExecutor
  -> provider/model execution
  -> verification and runtime outcome
```

The legacy `/api/chat` direct call to `get_runtime().run_hypersynth()` has been removed. The compatibility endpoint now rejects requests without a bearer session and delegates execution to the same gateway boundary used by `/v1/execute`.

The browser UI now obtains a session explicitly. The bootstrap token is cleared after exchange; the session token remains in page memory only and is not written to local storage.

## Outcome semantics

The runtime distinguishes:

- `completed`: runtime reports a completed result.
- `completed_uncommitted`: a bounded result exists, but the state commit was not authorized/performed and memory was not persisted.

The gateway adapter preserves this distinction. It accepts `completed_uncommitted` only when `state_commit is None` and `memory_persisted is False`; inconsistent claims fail closed. The web UI displays execution and commit state instead of presenting an uncommitted result as durable memory.

This does **not** convert structural output checks into semantic proof, and does not authorize a state commit.

## Integrated acceptance coverage added

- Unauthenticated web chat is rejected before the gateway is invoked.
- Authenticated web chat delegates to the gateway and cannot invoke the runtime directly.
- The browser adapter preserves `completed_uncommitted` and rejects contradictory commit claims.
- An end-to-end test exercises bootstrap session issuance, gateway execution, the operational runtime, HYPERSYNTH and the primary/secondary model collaboration; it asserts that no state commit or memory write is fabricated.

## W01–W12 cross-fabric status carried into this cycle

| Workstream | Connected architectural path | Remaining boundary |
|---|---|---|
| W01 Identity | Gateway session and optional Ed25519 principal-proof path into runtime principal binding | Bootstrap sessions still identify an untrusted client label; proof enrollment/revocation is not universal |
| W02 Execution | HYPERSYNTH through ActionGate, canonical worker adapter and ToolExecutor | Canonical plan execution remains sequential; no distributed worker scheduler |
| W03 State/memory | StateJournal, StateStore and encrypted-memory reconciliation primitives | Separate commit domains; no cross-database ACID transaction |
| W04 Agents | OperationalAgentFabric is the HYPERSYNTH supervisor; qualification can gate dispatch | Qualification is optional by profile; no distributed lease authority |
| W05 Provider effects | Stable operation identity and durable provider-operation ledger primitives | Ledger is not universal across all providers; provider-side status reconciliation remains incomplete |
| W06 Verification | Runtime verification and task/assessment digest binding | No independent semantic proof authority for every output |
| W07 FINCH | Observation, heuristic scoring, calibrator and holdout separation | Trusted independently governed real-world holdout and drift authority remain open |
| W08 Egress | Application policy and expiring leases at platform adapters | No OS firewall, socket/DNS enforcement or physical radio control |
| W09 Key lifecycle | Authenticated encryption and local key lifecycle primitives | External KMS/HSM custody, independent revocation and disaster recovery remain open |
| W10 Qualification | Version-bound specialist qualification and admission checks | Independent signed reviewer authority and federation-wide governance remain open |
| W11 Federation | Fixed-epoch quorum checks and durable vote journal | No distributed consensus or safe membership reconfiguration |
| W12 Financial effects | Provider operation identity, effect-state ledger and reconciliation boundary | No signed provider receipts, settlement finality or complete double-entry accounting |

## Verification gate

The six successful workflows previously observed on HEAD `9e8aec33ab2d786ac13b9c06fd22782bd35c3cc1` are historical evidence for that exact commit only. The new integration commits require a fresh exact-HEAD run. No passing test count is claimed for this cycle until those workflows complete on the resulting HEAD.

## Deployment boundary

This cycle changes the repository branch only. It does not deploy to Render, rotate production secrets, enable principal-proof enrollment, configure external KMS/HSM, or claim production readiness.