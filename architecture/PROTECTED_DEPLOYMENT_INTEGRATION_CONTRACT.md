# NORYX7 Protected Deployment Integration Contract

Status: implementation contract and source-audit result; not a claim that the hosted deployment is protected or production-ready.

Audited branch head: `63b1a2a47a3d74a02c96fb90fac0bb773e8decfe`.
Scope: `web/app.py`, `core/operational_runtime.py`, `core/runtime.py`, `gateway/server.py`, `gateway/principal_proof.py`, `gateway/runtime_adapter.py`, `core/skill_qualification.py`, `core/state_journal.py`, `core/secure_memory.py`, `core/offline.py`, `core/offline_anchor.py`, `core/provider_operation_ledger.py`, and the protected gateway integration test.

## 1. Verified deployment topology

The current web factory creates an OpenRouter adapter and ModelFabric, then constructs `OperationalNORYXRuntime(model_fabric=..., state_journal_path=...)`. It does not pass a qualification registry, does not set `require_worker_envelope=True`, and does not provide an encrypted journal or memory cipher/key provider. The gateway is constructed without `PrincipalProofAuthority`.

Consequences:
- The hosted gateway currently issues bootstrap sessions whose identity kind is `untrusted_client_label`; this is not cryptographic user-principal authentication.
- The operational runtime's worker-envelope protected profile is available in code but is not enabled by this factory.
- The runtime uses in-memory MemoryStore unless an encrypted persistent store is explicitly configured.
- The state journal path alone does not imply encryption; encryption requires a cipher and key ID, and the strict journal option must be enabled.
- Offline execution is not configured by the web factory.
- The offline encrypted outbox is currently an in-memory dictionary. Its ciphertext property is useful, but it is not restart-durable.
- The verifier's generic output check proves presence/non-emptiness, not semantic correctness or independent truth.

These are deployment wiring facts, not evidence that the underlying modules are absent.

## 2. Existing primitives and their actual guarantees

| Segment | Existing primitive | Guarantee currently represented | Boundary still missing |
|---|---|---|---|
| W01 identity | `PrincipalKeyRegistry` + `PrincipalProofAuthority` | Ed25519 challenge proof, one-time challenge consumption, durable SQLite trust anchors/challenge state when configured | Controlled enrollment/review, deployment wiring, operational key custody and federated revocation |
| W01/W04/W10 qualification | `SkillQualificationRegistry` | Version-bound skill eligibility, optional SQLite persistence, suspension/revocation re-check | Independent reviewer attestation, governance of approver authority, deployment wiring |
| W02 execution | HYPERSYNTH supervisor + operational fabric | Canonical supervisor path, bounded plan constraints and verified result admission | Distributed scheduler, durable worker leases, cross-node fencing and resource-aware scheduling |
| W03 state | `StateJournal` + `StateStore` | Durable journal, hash-chain validation, optional authenticated encryption | Atomic transaction across state, provider, memory and external effects |
| W04 recovery | `RecoveryController` | Local recovery state/epoch fencing at integrated boundaries | Distributed lease authority and crash-safe cross-node ownership |
| W05/W12 effects | `ProviderOperationLedger` | Durable operation identity, request digest, attempt history, indeterminate fencing and explicit reconciliation | Universal provider adapter coverage, provider-signed receipts, settlement finality and double-entry accounting |
| W06 verification | `VerificationEngine` + optional independent verifier hook | Structural contracts and optional independent-verifier injection | Semantic/domain-specific proof authority in the deployed profile |
| W07 FINCH | score/calibration modules | Heuristic scores; calibration path requires a separate holdout comparison | Governed data provenance, independent holdout ownership, drift authority and deployment integration |
| W08 egress | `EgressPolicy` / leases | Application-level, time-bounded egress decisions where adapter enforces them | OS/socket firewall, DNS/IP binding, redirect validation and physical-radio controls |
| W09 keys | cipher interfaces and key lifecycle hooks | Encryption can be required by journal/memory constructors | External KMS/HSM integration, key rotation/revocation, backup and disaster recovery |
| W10 review | qualification approval callback | Distinct actor check can be injected | Cryptographically signed reviewer identity and independently governed policy |
| W11 federation | durable vote journal | Signed-vote evidence and quorum recomputation for a fixed membership epoch | Full consensus, membership reconfiguration, durable replication and Byzantine fault model |
| W12 finance | provider operation ledger | Operation-level idempotency/reconciliation primitives | Double-entry ledger, settlement evidence, reconciliation authority and financial controls |

## 3. Protected deployment must be a composite profile

A protected deployment is not a boolean label. It is an atomic configuration gate over independently provisioned authorities. The service must not report a protected profile unless every required component is present and validated.

Required components:

1. **Principal proof authority**
   - Durable `PrincipalKeyRegistry` and durable one-time challenge state.
   - Explicit audience bound to the deployed service.
   - Pre-enrolled public keys only; enrollment is a separate authority-controlled workflow.
   - Challenge endpoint and authenticated-session endpoint enabled together.
   - No fallback from proof failure to bootstrap/client-label authentication.

2. **Worker execution envelope**
   - `require_worker_envelope=True`.
   - Durable `SkillQualificationRegistry` with an injected approver-authority verifier.
   - Exact skill/version eligibility checked at dispatch and result admission.
   - Revocation/suspension during execution rejects the result.

3. **State and memory durability**
   - Durable state journal with encryption required, not merely a path.
   - Durable encrypted memory store with an externally managed key provider.
   - Key IDs and key versions bound to records; keys must not be stored beside ciphertext.
   - Startup fails closed if encryption or key retrieval is unavailable.
   - Post-commit memory reconciliation must remain distinct from the authoritative state commit.

4. **Effect boundary**
   - Provider ledger required for every non-idempotent external effect.
   - Stable operation ID supplied by the caller and preserved across recovery.
   - Timeout/unknown outcome becomes `INDETERMINATE`, never implicit retry.
   - Only independently evidenced `NOT_APPLIED` permits retry/failover.
   - Provider receipts are verified against provider trust material before settlement.

5. **Independent verification**
   - Verifier is a separate configured authority, not the same model/agent that produced the output.
   - Verdict binds task digest, action/effect digest, worker envelope digest, evidence digest, policy revision and Recovery epoch.
   - A structural `output_present` verdict cannot be upgraded to semantic verification.
   - Missing, stale, malformed or conflicting evidence blocks commit.

6. **Offline profile**
   - Snapshot authenticated, capability-scoped, principal-bound and expiring.
   - Durable monotonic anchor is required for rollback-sensitive operations.
   - Encrypted outbox must be restart-durable before offline execution is advertised as crash-resilient.
   - Queue acknowledgement is not remote acceptance or application commit.
   - Reconnect uses causal receipts and explicit conflict states; never blind last-write-wins for finance/security.

7. **Egress and federation**
   - Application egress lease remains a policy control, not an OS firewall.
   - Host/network enforcement must independently constrain DNS, IP, redirects, sockets and transport.
   - Federation receipts bind membership epoch and proposal digest; quorum evidence is not a substitute for consensus or membership governance.

## 4. Startup admission algorithm

The deployment factory should be refactored into a profile builder with explicit dependency injection. The following order is normative:

1. Parse a closed, versioned profile name; reject unknown values.
2. Resolve key provider and trust roots from external secret/KMS interfaces; never generate production trust roots silently at startup.
3. Open durable principal registry and challenge store; verify both are durable and share the intended authority boundary.
4. Open durable qualification registry and validate reviewer-authority configuration.
5. Construct runtime with worker envelopes required, encrypted state journal required, and encrypted persistent memory required.
6. Inject independent semantic verifier and provider ledger/adapter registry.
7. Construct gateway with durable PrincipalProofAuthority.
8. Verify that bootstrap session issuance is disabled whenever principal proof is enabled.
9. Run a read-only self-test over key availability, journal integrity, memory ciphertext path, provider ledger integrity, qualification revision and verifier identity.
10. Publish health as `protected_ready` only after every check passes. Otherwise fail startup or publish a clearly degraded non-protected state; never silently downgrade.

The current repository does not yet expose all required provider/key/verifier dependencies through `web/app.py`. Do not simulate them with environment strings, ephemeral keys, a no-op verifier, or an in-memory registry.

## 5. PCTF binding

Every accepted operation should be represented by the Proof-Carrying Transition Fabric contract:

`PROPOSED → AUTHORIZED → DISPATCHED → OBSERVED → VERIFIED → COMMITTED`

- Authorization binds principal proof, capability, policy revision and Recovery epoch.
- Dispatch binds worker envelope, skill version and stable operation ID.
- Observation records provider/device evidence or an explicit unknown outcome.
- Verification binds independent verifier identity and exact evidence digests.
- Commit binds journal sequence/digest and any post-commit memory/outbox consequence.
- A timeout remains `INDETERMINATE`; a transport ACK is not a commit.
- Receipt reuse may reuse evidence bytes, never authority or permission.

No transition may skip a stage or infer success from the absence of an error.

## 6. Parallel implementation workstreams

These workstreams can progress concurrently but merge only through shared contracts and acceptance tests:

- **A — Deployment composition (W01/W04/W09):** explicit protected-profile builder, durable principal authority, durable qualification registry, lifecycle/close handling.
- **B — Commit/evidence path (W03/W05/W06/W12):** one transition envelope across provider ledger, independent verifier, state journal and post-commit memory reconciliation.
- **C — Offline/mesh (W04/W08/W11):** durable encrypted outbox, monotonic snapshot anchor, causal receipt exchange, partition/reconnect conflict tests.
- **D — FINCH and governance (W07/W10):** independently governed holdout, signed reviewer authority, drift and rollback gates.
- **E — Device and egress substrate (W08/W09):** platform enforcement adapters, key lifecycle, secure boot/attestation and revocation tests.
- **F — Scale and federation (W02/W11):** bounded distributed leases, membership epochs, replication protocol and fault-injection simulation.

A workstream may publish a component as implemented only after code, tests, integration path and exact commit evidence exist. A design document or unit test alone does not establish operational wiring.

## 7. Mandatory acceptance gates

- **Profile gate:** incomplete protected configuration fails startup; no bootstrap downgrade.
- **Identity gate:** unknown, revoked, stale-version, replayed or audience-mismatched proof is rejected.
- **Qualification gate:** unqualified, suspended, revoked or wrong-version worker cannot dispatch or admit results.
- **Effect gate:** timeout and crash after provider dispatch remain indeterminate; no duplicate external effect on retry.
- **Verification gate:** producer cannot self-approve; verifier binds all digests and rejects stale evidence.
- **Commit gate:** no state/memory commit before valid independent evidence; memory failure after state commit is separately reconciled.
- **Offline gate:** restart preserves encrypted pending work; rollback, replay, stale epoch and conflicting causal branches are detected.
- **Egress gate:** lease expiry/revocation blocks the actual platform side effect, not only the planner decision.
- **Finance gate:** debits equal credits, operation IDs are unique, settlement requires verified provider evidence.
- **Federation gate:** partition, equivocation, stale membership and concurrent reconfiguration cannot silently overwrite committed state.

## 8. Current status and safe next step

This document records a source-grounded integration contract. It does not change runtime behavior. The immediate implementation priority is **A + B together**: make the deployment factory inject real durable identity/qualification/key/verifier authorities, then bind provider observation, independent verification and state/memory commit to the same transition receipt. C–F can proceed in parallel behind those contracts.

Until those integrations and tests exist, the hosted deployment must not be described as an authenticated, encrypted, independently verified, crash-resilient, federated or production-protected NORYX7 profile.
