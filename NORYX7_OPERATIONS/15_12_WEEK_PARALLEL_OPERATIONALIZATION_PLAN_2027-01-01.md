# NORYX7 — 12-week parallel operationalization plan (2027-01-01)

## Purpose and delivery boundary

Target: a controlled, demonstrably operational NORYX7 pilot within 12–16 weeks. This is not a claim that the full global Matrix, sovereign federation, production mesh, institutional governance, KMS/HSM, or Financial Integrity Fabric can all be completed in that interval.

For this plan, **operational** means a repeatable, deployable pilot that can:
1. enroll and authenticate a device/principal using explicit trust and revocation;
2. accept a task through the gateway and preserve principal/session binding;
3. plan and dispatch through one canonical HYPERSYNTH/AgentFabric path;
4. authorize every protected action through ActionGate and Recovery fencing;
5. execute a bounded provider action with stable operation identity and indeterminate-outcome reconciliation;
6. independently verify evidence before durable state commit and memory projection;
7. operate locally with network access disabled by default, then reconnect through an explicitly permitted path;
8. recover after process restart and demonstrate audit/evidence continuity;
9. expose a truthful security-posture report and fail closed when a required control is absent.

The pilot must be limited to a declared device cohort, one deployment environment, a small allow-listed capability set, and non-critical test data. No live financial settlement, public-internet mesh claims, or critical-infrastructure control is in scope for the first operational gate.

## Current exact-head baseline

- PR: #213, open and draft.
- Branch: `integration/postit-inventory-2026-12-02`.
- Head at planning time: `e364aabb8ec87ccc5db7452a4e4311649004d5ed`.
- Base: `main` at `7d900bc75843ea968aa5886d251dbfac83a5d93c`.
- `main` and the frozen architecture baseline are not to be modified by this work.
- On the exact head, Tests, Core Verification, Runner Smoke, Source Secrecy and JARVIS Polyglot report success. Foundation Verification is pending; no Foundation pass is claimed.
- PCTF semantic validation exists and has focused tests, but it is not yet a mandatory envelope at every protected runtime/provider boundary.
- DefenseGate exists and has tests, but is not composed as a mandatory canonical runtime control because an authoritative principal-to-component-zone resolver has not yet been established.

All future CI statements must identify the exact tested commit. No result is inherited by a later commit.

## Parallel work lanes

The lanes run concurrently, with shared contracts and explicit integration gates. A lane is not complete because its module exists: its acceptance test must execute on the integration branch and the relevant end-to-end path must be demonstrated.

### Lane A — trusted execution and PCTF (W01, W02, W03, W06)

**Deliverable:** one protected vertical path from authenticated ingress to verified durable commit.

- Bind principal, session, worker, task, capability, policy revision, recovery epoch and provider operation ID into a canonical transition context.
- Define a single PCTF envelope factory from runtime-owned evidence; do not let callers invent receipt claims.
- Verify receipt signatures against current trust roots and resolve each authority revision; structural validation alone is insufficient.
- Make PCTF validation mandatory at the protected execution boundary and at receipt admission.
- Bind provider observation, independent verifier attestation, journal sequence and commit digest to the same transition ID and canonical intent digest.
- Preserve the invariant: memory projection occurs only after durable commit; unknown provider outcome remains indeterminate and blocks replay.
- Add negative tests for identity substitution, stale policy/key, revoked principal, stale Recovery epoch, altered provider receipt, verifier mismatch, duplicate operation ID and crash between effect/receipt/commit.

**Exit gate:** protected action cannot execute or commit without a valid, bound intent; committed receipt requires a trusted signature, accepted independent verification, matching provider evidence and durable journal proof.

### Lane B — defense, recovery and cryptographic continuity (W01, W03, W08, W09)

**Deliverable:** fail-closed deployment profile with restart/revocation evidence.

- Identify and implement the authoritative principal-to-component-zone resolver before composing DefenseGate. It must derive from trusted registry/deployment state, not request-provided zones.
- Compose DefenseGate with ActionGate and Recovery as an additional defense constraint, never as a competing authorization authority.
- Make DefenseController state and security events durable or explicitly reconstructible; test restart and stale-state behavior.
- Add deployment key-provider contract, key IDs/versions, rotation, revocation, recovery and backup/restore procedures. Keep raw key material outside application databases.
- Exercise recovery epoch changes and stale fencing tokens across process boundaries.
- Add signed release provenance, SBOM and reproducible artifact verification to the release gate.

**Exit gate:** revoked/stale identity and stale recovery epoch cannot dispatch or commit; defense zone mismatch fails closed; restart and restore preserve the declared audit and key lifecycle invariants.

### Lane C — node, browser, offline and egress (W08, W09, W11)

**Deliverable:** one local-first device pilot with explicit connectivity control.

- Complete browser → gateway → authenticated principal → runtime → verified result path.
- Establish device enrollment, durable device identity, revocation and capability policy.
- Keep local execution usable with network disabled; test queue persistence, replay protection, duplicate suppression and reconnect reconciliation.
- Implement actual OS-level egress enforcement for the pilot platform; current Python allow-list/lease primitives are not a firewall.
- Start with one supported transport and one deployment topology. Do not claim mesh, LoRa, Bluetooth or Wi-Fi Direct until each transport has authenticated peer identity, replay defense, partition tests and operational monitoring.
- Define content-addressed artifact transfer, integrity manifests and bounded replication only after transport security is proven.

**Exit gate:** offline task and restart tests pass; unauthorized network egress is blocked at the OS/socket boundary; reconnect cannot replay a side effect or silently overwrite conflicting state.

### Lane D — provider, agent coordination, FINCH and financial integrity (W04, W05, W07, W10, W12)

**Deliverable:** bounded specialist execution and auditable provider reconciliation.

- Keep canonical HYPERSYNTH allocation and execution on one operational fabric; measure actual concurrency rather than infer it from capacity settings.
- Bind specialist qualification to skill version, reviewer authority and exact evidence revision; suspension/revocation must invalidate admission and result acceptance.
- Finish durable provider ledger integration across every pilot provider entrypoint; require caller-stable operation IDs.
- Add provider status query and independently verified reconciliation for indeterminate outcomes. Never retry because a timeout “looks like failure”.
- Add FINCH evaluation on versioned, provenance-tracked datasets with holdout baselines, drift checks and uncertainty reporting. No probability/calibration claim without measured evidence.
- Keep W12 in shadow/test mode for the pilot: operation IDs, balanced double-entry test ledger, reversals and independent reconciliation. No real-money settlement until legal, provider and audit controls are separately approved.

**Exit gate:** bounded parallel tasks preserve dependency order and ActionGate checks; provider retries require typed no-effect proof or independent reconciliation; test ledger balances and replays/reversals are deterministic.

## 12–16 week execution sequence

| Window | Concurrent work | Required evidence / gate |
|---|---|---|
| Weeks 1–2 | Freeze pilot scope; exact-head CI refresh; PCTF schema/validator parity; map every runtime/provider entrypoint; choose authoritative zone source; select pilot device and deployment topology | Signed-off threat model, entrypoint inventory, test matrix, no unresolved ownership of principal/zone/authority fields |
| Weeks 3–4 | PCTF intent factory and trust verification; DefenseGate resolver prototype; provider ledger coverage map; device enrollment and local queue; external key-provider interface | Unit/contract tests for each new boundary; fail-closed negative tests; first end-to-end local request |
| Weeks 5–6 | Mandatory PCTF at protected boundary; ActionGate + DefenseGate + Recovery composition; durable defense events; provider reconciliation API; OS egress prototype | No protected action bypass; restart/revocation/fencing tests; egress bypass tests on pilot OS |
| Weeks 7–8 | Full vertical path: gateway → HYPERSYNTH → qualified agent → ActionGate → provider → independent verification → journal → memory; browser/offline reconnect | Reproducible E2E suite, exact-head CI, indeterminate-effect recovery test, offline replay/conflict test |
| Weeks 9–10 | Multi-process and failure injection; bounded concurrency benchmarks; key rotation/restore; FINCH holdout evaluation; W12 shadow ledger | Crash/restart and partition evidence; benchmark report; balanced ledger/reconciliation report; no unsupported scale claims |
| Weeks 11–12 | Deploy pilot environment; controlled device cohort; operational dashboards/runbooks; incident drills; security review | Deployment rehearsal, rollback, restore, revocation, incident response and acceptance sign-off |
| Weeks 13–16 (contingency) | Close blockers discovered in pilot; expand device cohort only after gates; independent penetration and operational review | Repeatable pilot operation with no critical open findings; documented residual-risk acceptance |

## Cross-lane integration checkpoints

1. **Identity contract:** W01 owns principal, key, session and authority identity; no downstream lane may substitute these from user payload.
2. **Transition contract:** W02/W06 own the canonical PCTF lifecycle; W03 supplies journal and commit evidence; W05 supplies provider evidence.
3. **Authorization contract:** ActionGate remains the canonical action authorization authority; DefenseGate adds segmentation/defense constraints; Recovery owns epoch/fencing.
4. **Evidence contract:** provider, verifier and journal identities are distinct where independence is claimed; digests bind exact artifacts and revisions.
5. **Device contract:** W08 owns enrollment, local execution and OS egress enforcement; W11 owns peer/membership and reconciliation contracts.
6. **Capability contract:** W04/W10 own skill version and qualification; qualification never grants principal authorization.
7. **Financial contract:** W12 consumes provider reconciliation evidence; it does not infer settlement finality from application state.

## Release blockers

The pilot cannot be called operational while any of these remain unresolved:
- PCTF is optional or bypassable on a protected side-effect path.
- Receipt signatures or authority revisions are not verified against active trust roots.
- Provider timeout can lead to blind replay.
- Recovery fencing is process-local where cross-process execution is enabled.
- Persistent state or memory is encrypted with unmanaged/static deployment keys.
- DefenseGate zone claims are request-controlled or the gate is not on the canonical protected path.
- Egress is described as enforced without OS/socket-level evidence.
- Browser/device principal binding is not proven end-to-end.
- Independent verification is only a structural output-presence check.
- CI results are cited from a different SHA than the release candidate.

## Reporting discipline

Every weekly update must list, for each W01–W12 lane:
- code changed (paths and commit);
- tests added and exact command/workflow;
- exact tested SHA and result;
- integration path exercised;
- remaining blockers;
- whether the item is implemented, wired, tested, independently verified, or pilot-ready.

No percentage-complete score should conceal blockers. The first operational release is a bounded pilot, not a declaration that the full NORYX7 Matrix is complete.
