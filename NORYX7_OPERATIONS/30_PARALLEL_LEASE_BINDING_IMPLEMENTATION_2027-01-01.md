# NORYX7 — Parallel continuation: lease binding and twelve-segment gates
Date: 2027-01-01
PR: #213
Base: 7d900bc75843ea968aa5886d251dbfac83a5d93c
Starting audited HEAD: 46653a528956ede828403658a27f641539670f86
Implementation commits:
- 3c00d4e80a590c1edc39993e7f78345e7b997521 — lease binding API
- b07332662a89bf3a95b537aa16697a4c785aec2b — lease binding tests

## Implemented in this wave
Added `DurableExecutionLeaseStore.assert_binding(...)` as an explicit gateway-side contract check. It binds a supplied lease to caller-derived execution ID, resource ID, canonical action digest, provider operation ID, recovery epoch and owner ID, then revalidates the persisted live lease through `assert_current`.

Added tests for:
- successful exact binding;
- mismatch of each of the six dispatch fields;
- forged fencing token;
- expired lease;
- preservation of the active persisted lease after rejected binding.

This closes a small but important validation primitive: a future dispatch adapter can no longer treat `assert_current(lease)` alone as sufficient proof that the lease belongs to the exact operation it is about to dispatch.

## Explicit non-claims
- The new method is not yet invoked by ProviderExecutionGateway or ToolExecutor.
- It is a gateway-side preflight and does not provide atomic recipient-side fencing.
- It does not prove a provider effect, settlement, independent receipt, commit or memory publication.
- DefenseGate remains uncomposed in OperationalNORYXRuntime.
- No production endpoint, infrastructure asset, industrial circuit or multi-million-record workload is newly covered by this change.
- CI for the new HEAD must complete before the tests are reported as passing.

## Twelve-segment continuation gates
1. Identity: keep proof-bound principal identity and revocation authoritative at the gateway and worker boundaries; next evidence is enrollment/key rotation/revocation drills.
2. Authorization: bind one-shot grants to the exact canonical action and authenticated principal; deny caller substitution.
3. Defense: inject an authoritative component-zone resolver and compose DefenseGate before any effect; fail closed on missing or changing zones.
4. Recovery: share one durable Recovery authority with lease admission and provider execution; revalidate epoch immediately before dispatch.
5. Leases: use the new exact binding validator from the provider dispatch boundary; derive every expected field from authenticated runtime state.
6. Provider effects: do not enable protected non-idempotent effects until recipient adapters atomically persist/check fencing tokens with the effect.
7. Verification: bind provider receipt and independent verifier assessment to one transition ID and intent digest.
8. Journal/memory: commit authoritative evidence first; publish memory only after durable commit and reconcile crashes idempotently.
9. Egress: prove OS-level firewall/socket enforcement and authenticated DNS/peer evidence on deployment targets.
10. Network: integrate real transport adapters and peer/replay identity; test partitions, reconnect, stale clocks and replay.
11. Federation: establish membership authority, reconfiguration, transport, quorum persistence and independent accreditation.
12. Scale/deployment: measure millions of records separately from endpoint coverage; establish performance SLOs, backup/restore, RTO/RPO, incident runbooks and independent review.

## Next implementation dependency
The immediate next code integration is to pass an explicitly configured durable lease store into the canonical effectful dispatch path, calculate a canonical action digest from the validated action contract, derive the resource and owner from trusted deployment/runtime authorities, call `assert_binding` immediately before provider dispatch, and mark uncertain effects indeterminate. This must be paired with recipient-side atomic fencing before protected non-idempotent execution can be enabled.

## Release rule
A helper API and its tests are not equivalent to a fully integrated security boundary. The release claim remains limited to the exact behavior exercised by tests and independently evidenced in deployment.
