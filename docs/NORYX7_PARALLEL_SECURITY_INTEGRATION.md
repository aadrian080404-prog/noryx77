# NORYX7 — Parallel Security Integration Map

**Snapshot:** 2026-12-28  
**Integration branch:** `integration/postit-inventory-2026-12-02`  
**PR:** #213 (draft; not merged)  
**Purpose:** Record the verified connections, boundaries, and acceptance conditions across the security workstreams. This is an engineering evidence map, not a production-readiness declaration.

## End-to-end invariant

An external effect may be treated as committed only when the system can establish, in order:

1. an authenticated principal and authorized intent;
2. a durable, uniquely identified operation and recovery admission;
3. a recipient-enforced fencing decision at the actual effect boundary;
4. an independently verifiable provider outcome;
5. an atomic, durable record of the verified outcome;
6. a memory/state update only after that commit.

A local preflight check, an executor-side lease check, a provider response without trusted proof, or a successful CI run is not by itself evidence that this whole chain is deployed or operational.

## Workstream matrix

| Workstream | Verified implementation | Remaining integration boundary |
|---|---|---|
| Principal identity / gateway | Ed25519 challenge and single-use proof primitives; durable SQLite registry/challenge support; gateway rejects bootstrap sessions when proof authority is configured; protected runtime refuses startup without durable proof authority. | Hosted `web/app.py:get_gateway()` currently constructs the gateway without a proof authority. Key enrollment, durable authority composition, rotation/revocation operations and deployment configuration still need a real trust-root workflow. |
| Android browser | Manifest requests only INTERNET; cleartext traffic disabled; backups disabled; main-frame navigation is HTTPS-only; authentication fails closed without a signer; redirects are not followed for authenticated requests. | `MainActivity` constructs the client without a signer. A concrete Android Keystore signer and authority-controlled enrollment/rotation protocol are not yet composed. Do not silently downgrade to bootstrap authentication. |
| Provider operation ledger | Durable operation/event chain distinguishes `not_dispatched`, `dispatched`, `not_applied`, `indeterminate`, and reconciled outcomes. Strict receipt mode verifies signed provider evidence and can require independent verifier attestations. | Provider receipts bind operation/request/result/execution/recovery epoch but do not prove financial settlement finality. Ledger and Recovery/lease state are separate stores; no cross-database atomic commit is established. |
| Provider dispatch / Recovery | Authorization and Recovery are rechecked after local dispatch reservation and before calling the handler. Proven local denials close the ledger without claiming a provider effect. | The provider/effect recipient does not yet enforce a fencing token. A check performed only by the caller is vulnerable to a stale executor crossing the recipient boundary. |
| Durable execution leases | SQLite-backed local lease records bind execution, resource, action digest, provider operation, recovery epoch and monotonically increasing fencing token; tests cover competing SQLite instances, stale/expired leases and Recovery changes. | The lease store is a local authority. Its token is not yet validated atomically by the external provider/resource recipient, nor bound transactionally to the provider ledger dispatch. |
| Egress | Policy checks an actual connected socket peer and port against the requested rule and resolver address evidence; negative tests reject spoofed socket subclasses and mismatched evidence. | No OS-wide firewall/interception is installed; callers can bypass this API. Resolver snapshot provenance and physical-radio enforcement remain outside the current control. |
| State / memory journal | Append-only durable journal validates replay and tamper evidence; protected profile requires persistent encrypted state journal and key lifecycle configuration. | Compatibility mode still permits plaintext journal construction. Application-level state, memory and provider ledger are not one atomic commit domain; KMS/HSM-backed key custody is not established. |
| Federation | Fixed-epoch signed vote journal persists evidence and allows quorum recomputation after restart. | It is explicitly not a consensus transport or membership service. Membership reconfiguration, distributed accreditation, epoch transition protocol and independent consensus attestation remain unimplemented. |
| Readiness / release gates | Protected local readiness is separated from external-effects readiness. Each external-effects requirement is independently tested as a blocking gate without falsely disabling local readiness. | A green local readiness report does not authorize federated or financial effects. Production configuration must provide and attest every external-effects requirement. |

## Verified source locations

- Gateway composition and session routes: `web/app.py`, `gateway/server.py`, `gateway/auth.py`, `gateway/principal_proof.py`.
- Android client and navigation: `noryx-browser/app/src/main/AndroidManifest.xml`, `MainActivity.kt`, `NoryxGatewayClient.kt`, `NavigationPolicy.kt`, `NoryxGatewayClientAuthTest.kt`.
- Provider and evidence: `core/provider_resilience.py`, `core/provider_operation_ledger.py`, `core/provider_receipt.py`, `core/verifier_attestation.py`.
- Recovery and leases: `core/recovery_leases.py`, `core/recovery.py`, `tests/test_recovery_leases.py`.
- Egress: `core/egress.py`, `core/test_egress.py`, `tests/test_egress_connected_peer.py`.
- State and release: `core/state_journal.py`, `core/readiness.py`, `tests/test_readiness.py`.
- Federation: `core/federation_vote_journal.py`, `core/federation_quorum.py`.

## Current verification boundary

- Commit `df9f4fb5dae7c2a994a6c1078901aff287115770`: all 6 GitHub Actions workflows completed successfully.
- Commit `d735e844fabc6a49ac0616e2482951861c5da53d`: aligns the bootstrap-disable regression test with a protected runtime, so the test exercises the gateway's actual constructor invariant. At the latest check, Runner Smoke, Source Secrecy, JARVIS Polyglot, Core Verification and the complete NORYX7 test workflow had passed; Foundation Verification was still running its Android Browser verification step. Recheck the exact head before treating this as a 6/6 result.
- PR #213 remains draft and unmerged. No deployment or runtime acceptance test is implied by these CI results.

## Next integration sequence

1. Compose a durable, authority-enrolled principal proof registry into the hosted gateway; make the production profile fail closed if the enrollment trust root or durable challenge store is absent.
2. Implement Android Keystore signing only together with the enrollment, key-version, rotation, revocation and recovery protocol; test on the declared Android API/device matrix.
3. Define a recipient-side fencing contract and implement it at the actual effect recipient. Bind its accepted token to operation ID, resource, action digest and recovery epoch; test stale-token rejection at the recipient, not only in the executor.
4. Define the transaction/reconciliation boundary between Recovery lease, provider operation ledger, provider receipt and financial settlement. Until then, keep external effects disabled.
5. Establish OS-level egress enforcement and resolver provenance; keep API-level policy described as a narrower control.
6. Add membership/epoch reconfiguration protocol and independent accreditation evidence before claiming federation readiness.
7. Make encrypted state, key lifecycle and post-commit memory updates part of one explicit crash-recovery acceptance suite.

**Release rule:** keep external effects, federated execution and financial settlement unavailable until the recipient-side fence, atomic recovery/ledger semantics, trusted finality evidence and independent verification have been demonstrated end-to-end.

## Recipient-boundary implementation checkpoint (2026-12-28)

A stateful SQLite test recipient now exists at `core/recipient_fencing.py`, with adversarial coverage in `tests/test_recipient_fencing.py`. It verifies an opaque lease proof through a required verifier callback, binds the returned durable lease to the operation/resource/action digest/expiry, and atomically commits the test resource value, monotonic recipient fence, and idempotency receipt in one SQLite transaction.

Covered cases include stale executor rejection after a newer fence, same-operation replay returning the original receipt without a second resource mutation, same-fence operation/payload conflict, wrong resource/digest, expired proof, and restart persistence.

This is deliberately a **reference test recipient**, not a production provider adapter. Its receipt digest is an integrity identifier, not a cryptographic signature; the verifier callback must be composed with a real authenticated lease-proof authority; and SQLite atomicity applies only to this test resource. It does not prove atomicity for a remote provider or external financial settlement. The readiness gate `provider_fencing_enforced_at_effect_recipient` must remain false until each real effect recipient enforces and proves the equivalent contract.

The new implementation and tests are on the PR integration branch and require exact-HEAD CI before being treated as verified.

### Cross-instance recipient race and Android proof-composition checkpoint (2026-12-28)

- Added a two-connection/two-instance race test for one resource and one fencing
  token with conflicting operation identities. Both calls synchronize before
  entering SQLite; the expected invariant is exactly one committed mutation and
  one fencing_token_conflict, with a single resource commit sequence. This
  exercises SQLite BEGIN IMMEDIATE serialization across independent recipient
  instances, not merely a shared Python lock.
- This remains a local SQLite reference-resource test. It does not establish
  provider-side enforcement, remote atomicity, crash-injection coverage,
  signed receipt authenticity, or settlement finality.
- Android client proof protocol code is present, and release authentication
  fails closed when no PrincipalProofSigner is supplied. The current
  MainActivity.createGatewayClient() constructs the client without a signer;
  therefore the shipped UI path cannot complete proof-bound authentication.
  No signer is fabricated here: a usable implementation requires an
  authority-enrolled Android Keystore key, key enrollment/revocation lifecycle,
  and a gateway authority configured with the matching trust registry.
- Keep Android proof-bound gateway readiness false until the signer is wired
  through the activity, enrollment is implemented, and end-to-end tests prove
  challenge signing, key rotation/revocation, session binding, and rejection
  after revocation. A protocol unit test with a mock signer is not enrollment
  evidence.


## Network Sovereignty & Continuity Layer (NSCL) — integration checkpoint (2026-12-28)

NSCL is a cross-cutting admission and continuity layer, not a standalone network
product and not a replacement for the existing offline, federation, Recovery,
egress, or identity components.

### Implemented policy boundary

- `core/network_continuity.py` introduces a typed action/evidence decision
  policy for local read, local compute, local commit, federated coordination,
  membership/key-policy changes, and external effects.
- A disconnected node may continue verified local reads and computation.
  Offline local commits are queued for reconciliation only when local state
  and the offline snapshot are verified and no reconciliation is in progress.
- Partition status never grants federation, membership changes, key/policy
  changes, or external-effect authority.
- Federated actions require connected transport availability, verified peer
  identity, a membership epoch, quorum evidence, and completed reconciliation.
- External effects additionally require recipient fencing, a verified effect
  receipt, and independently attested settlement finality.
- `tests/test_network_continuity.py` covers partition behavior, missing or
  malformed evidence, reconciliation blocking, peer/epoch/quorum gates, and
  each external-effect gate independently.

### Evidence and composition boundary

The evidence object is a policy input, not a cryptographic proof. Its producer
must bind it to the active node/runtime and authenticate every asserted field.
The current module does not discover peers, establish sessions, choose routes,
implement store-and-forward transport, attest link integrity, or install an OS
firewall. It must not be wired to caller-supplied booleans from an untrusted
network/API surface.

### Existing components to compose — do not duplicate

| NSCL responsibility | Existing NORYX7 component | Remaining proof |
|---|---|---|
| Offline local autonomy | `core/offline.py`, `core/durable_offline_queue.py` | Bind admission evidence to the protected runtime, snapshot and recovery epoch end-to-end |
| Delayed transfer / reconciliation | Durable encrypted outbox and `OfflineRuntime.reconcile_with_state()` | Authenticated peer/channel binding, replay and conflict policy across actual transports |
| Autonomous node coordination | `core/agent_mesh.py` | Current mesh is an in-process role selector, not a network router or distributed scheduler |
| Federated decisions | `core/federation_quorum.py`, `core/federation_vote_journal.py` | Membership lifecycle, key revocation, epoch transition and independent node attestation |
| Communication egress | `core/egress.py` | Resolver provenance, interface/radio binding and OS-wide enforcement |
| Recovery fencing | Recovery lease + recipient fencing | Actual remote recipient enforcement and cross-system crash consistency |
| Identity | Gateway principal proof + Android signer | Authority enrollment, device key lifecycle and end-to-end session binding |

### Required network adversarial acceptance matrix

1. **Partition:** isolate one node; prove local read/compute continue only within a verified offline capability snapshot; prove all federation and external effects fail closed.
2. **Node loss:** remove one or more peers; prove quorum is recomputed from the active signed membership epoch, not cached peer counts.
3. **Malicious peer:** send forged identity, stale epoch, replayed envelope, equivocated proposal, and conflicting sequence; none may update authoritative state.
4. **Delayed/reordered delivery:** deliver valid messages late, duplicated, reordered, and after restart; enforce message identity, monotonic sequence/epoch, expiry policy, and idempotent reconciliation.
5. **Split brain:** create two partitions that each attempt membership or policy changes; neither side may self-promote authority from local availability alone.
6. **Reconnect:** require authenticated peer challenge and channel binding; reconcile against authoritative state journal; reject unknown commits, stale snapshots, duplicate identities and conflicting payloads.
7. **Link substitution:** change interface, route, DNS answer, peer endpoint or radio path between authorization and connect; enforce actual connected peer and OS/network boundary.
8. **Recovery interaction:** interrupt each point between local state commit, outbox promotion, remote acknowledgement and recipient commit; prove exactly-once effect semantics only where recipient idempotency/fencing actually guarantees it.

### RFC 9675 reference boundary

IETF RFC 9675 (November 2024) is an Informational logical architecture for
Delay-Tolerant Networking Management. It supports the relevance of asynchronous
transport and autonomous local operation in challenged networks. It explicitly
does not specify a functional implementation, select a transport, or cover
naming, addressing, routing and communications security. It is therefore a
design reference for the autonomy/management aspect of NSCL, not evidence that
NORYX7 routing, identity, security, or federation has been implemented.

**Release rule:** local continuity may be enabled only for independently
verified local capabilities. Federated changes and external effects remain
disabled until the corresponding proof-producing adapters and adversarial
network tests pass end-to-end.


### NSCL admission hardening checkpoint (2026-12-28)

- `evaluate_network_admission` now requires an explicit evidence-verifier
  callback. Missing verifier, verifier exception, or any result other than
  literal `True` fails closed before evaluating action permissions.
- The evidence model rejects contradictory reconciliation flags. Local
  computation is blocked while reconciliation is required, including when a
  network link is available; connectivity alone cannot bypass a stale-state
  barrier.
- Tests use a deliberately narrow verifier test double. This is not a
  production trust root or cryptographic attestation. Production composition
  must bind evidence to the active node/runtime, principal, snapshot/state
  version, Recovery epoch, membership epoch and validity window, and verify
  the authenticators issued by the owning Offline, Identity, Federation,
  Recovery and Recipient subsystems.
- No production caller is wired to the NSCL policy yet. Therefore these
  commits harden and test the policy boundary; they do not claim that existing
  Gateway, offline execution, federation or provider paths are already gated
  by it. Readiness must remain false until that composition is implemented
  and exercised end-to-end.


### Durable offline outbox concurrency checkpoint (2026-12-28)

- Added cross-instance SQLite tests using two independently opened
  `DurableOfflineSyncQueue` instances synchronized at the enqueue boundary.
- Distinct execution identities must receive unique monotonic sequence numbers
  and remain visible after reopening the database.
- Conflicting payloads under the same execution identity must yield one
  accepted prepared record and one identity-conflict rejection; the stored
  payload must be one of the contenders and cannot be silently overwritten.
- These tests exercise local shared-database serialization. They do not prove
  remote store-and-forward delivery, authenticated transport, distributed
  deduplication across different databases, or exactly-once remote effects.


### Cross-subsystem hardening checkpoint (2026-12-28, follow-up)

- The recipient-side SQLite reference now uses the shared `enable_wal`
  initializer rather than issuing `PRAGMA journal_mode=WAL` directly.
  This applies the existing bounded BUSY/LOCKED retry policy when independent
  recipient instances open a newly-created shared database concurrently.
  The conflicting same-fence race remains a real two-connection test; no
  serialization shortcut or weakened assertion was introduced.
- `tests/test_sqlite_utils.py` already verifies WAL persistence and invalid
  timeout handling. The recipient concurrency test additionally exercises
  simultaneous initialization and the atomic fence/effect transaction.
- Android identity boundary remains intentionally closed: the browser gateway
  client accepts an injected `PrincipalProofSigner`, but the current
  `MainActivity.createGatewayClient()` does not provide one. The client
  therefore refuses authentication before network dispatch. Do not add a
  generated, hard-coded, or self-enrolled key as a workaround. A real path
  requires authority-controlled enrollment, Android Keystore-backed signing,
  key versioning/revocation, and matching gateway trust-registry composition.
- `AgentMesh` remains a local role-selection primitive. It must not be used
  as evidence of peer discovery, network routing, distributed scheduling,
  liveness leases, or Byzantine coordination.
- Federation quorum and vote journal remain fixed-epoch validation and durable
  vote evidence. Membership transition, independent trust-root governance,
  authenticated transport, and crash-safe distributed consensus remain
  separate release blockers.


### Release-readiness binding for NSCL

- External-effect readiness now has an explicit
  `network_continuity_admission_enforced` requirement. The operational
  runtime reports it as false until the production NSCL evidence adapters and
  enforcement path are actually composed.
- This is intentionally an external-effects gate, not a blanket local-read
  or local-compute blocker. The protected single-device profile remains a
  separate readiness scope; no external effect can be declared ready merely
  because provider fencing and receipt flags are present while the network
  admission policy is still disconnected.
- The readiness test matrix independently toggles this requirement, just as
  it does the provider and settlement requirements.


- External-effect readiness also requires authenticated resolver provenance
  (`egress_resolver_provenance_authenticated`) and attested OS-wide egress
  enforcement (`os_egress_enforcement_attested`). The current runtime reports
  both false. The in-process `EgressPolicy` peer check is not equivalent to an
  OS firewall or authenticated resolver-to-socket binding.


### Authenticated NSCL evidence envelope

- The evidence model now carries an evidence ID, principal ID, runtime ID,
  Recovery epoch, local state version, issuance/expiry bounds and an opaque
  authenticator in addition to the node and membership claims.
- `canonical_bytes()` emits deterministic, versioned claims encoding. The
  evidence verifier must authenticate those exact bytes and validate expiry
  against a trusted clock, current principal/runtime identity, Recovery epoch,
  local state version and membership epoch.
- Tests reject principal/runtime substitution, stale Recovery epoch, state
  substitution, forged authenticator and expired evidence. The test verifier
  is intentionally a test double; no production signer, trust registry,
  trusted clock or runtime adapter is claimed by this commit.
- Existing production callers are still not composed with NSCL. The release
  gate remains false until the owning subsystems supply and verify the
  authenticator end-to-end.


### NSCL verifier composition boundary

- `AuthenticatedNetworkEvidenceVerifier` now provides a reusable fail-closed
  verifier that compares signed claims with a freshly-read
  `NetworkEvidenceContext` and a trusted clock.
- The active context includes node, principal, runtime, Recovery epoch,
  local-state version and membership epoch. Any mismatch denies admission.
- Evidence is rejected before issuance, at expiry, or when its validity window
  exceeds the configured maximum. The authenticator callback receives the
  exact canonical claims bytes and must return the literal boolean `True`.
- The context provider must read authoritative live subsystem state; it must
  not accept a context supplied by the request or by the evidence itself.
  The authenticator verifier must use an externally governed trust root and
  must implement key status/revocation. The clock must be trusted by the
  deployment.
- Tests use an isolated HMAC test key only. This class is a composition
  primitive, not a production signer, authority registry, key lifecycle,
  runtime integration, transport, or proof that the current Gateway/Android
  paths are already enforcing NSCL.
- Release readiness remains false until these dependencies are supplied by
  the owning runtime and the admission decision is enforced at each relevant
  action boundary.


### Runtime-sourced NSCL admission controller

- `NetworkContinuityController` now accepts an internal evidence provider and
  an evidence verifier. Its public admission method accepts only a
  `NetworkAction`; callers cannot pass a fabricated evidence object or a set
  of booleans to the controller.
- Provider exceptions, malformed evidence and failed authentication deny
  admission. The controller does not manufacture evidence or infer a healthy
  state when a subsystem is unavailable.
- The evidence provider still has to be composed from the live runtime,
  Recovery, local-state/offline snapshot and federation authorities. No
  production provider is currently registered in OperationalNORYXRuntime,
  Gateway or Android, so this is a tested composition boundary rather than
  an assertion that the production dispatch path is already protected.


- `NetworkEvidenceContext` now validates its own identity and epoch fields
  strictly, including rejecting booleans masquerading as integer epochs.
  This prevents Python's `True == 1` equality behavior from weakening an
  authoritative-context comparison.


### NSCL anti-replay boundary

- `AuthenticatedNetworkEvidenceVerifier` now requires a replay-guard
  dependency. A valid signature and an unexpired validity window are not
  sufficient if the same evidence identifier has already been consumed.
- The guard receives `(evidence_id, expires_at)` only after claim binding and
  signature verification. It must atomically reserve the identifier until
  expiry in durable shared storage and fail closed on storage uncertainty.
- The test suite uses a process-local set solely to exercise one-time
  consumption. This is not a production replay store and does not provide
  cross-process or cross-node protection.
- Production composition remains blocked until a durable, authoritative
  replay guard, trust-root-backed verifier, trusted clock and runtime context
  provider are supplied and tested under concurrency/restart.


### Durable NSCL replay guard reference

- Added `SQLiteNetworkEvidenceReplayGuard`: it atomically consumes a
  signed evidence identifier through its expiry, uses `BEGIN IMMEDIATE`,
  WAL and `synchronous=FULL`, and fails closed on clock/database errors.
- Tests cover duplicate consumption, restart persistence, expiry, malformed
  claims, closed storage and concurrent attempts through two instances
  sharing one database file.
- Scope is deliberately limited: this is a durable single-authority SQLite
  reference for workers sharing one database. It is not a multi-node
  consensus-backed replay service. Federated use requires a shared,
  strongly-consistent replay authority or equivalent per-node evidence
  scoping with a separately verified replay protocol.
- Production still requires authenticated clock provenance, encrypted
  storage/key lifecycle as appropriate, operational backup/recovery, and
  wiring this guard into the actual runtime-created verifier.


### External-effect readiness decomposition

The external-effect readiness gate now separately requires positive evidence
for the NSCL authenticator, authoritative context provider, durable replay
guard and trusted clock, in addition to enforced admission itself. The
operational runtime reports all four as false until real adapters are
composed. This prevents a future implementation from treating a single
`network_continuity_admission_enforced` boolean as sufficient proof that the
underlying identity, freshness and anti-replay dependencies are trustworthy.


### Authenticated egress resolver provenance

- Added `EgressResolverEvidence`, a canonical, host-bound snapshot containing
  the resolver's address set and a bounded validity interval. Its
  authenticator covers the hostname, all addresses and both timestamps.
- `EgressPolicy.authorize_connected_peer_with_evidence` requires a verifier,
  a trusted clock, a matching canonical request hostname and the actual
  connected socket peer. It rejects expired evidence, signature failures,
  hostname substitution, duplicate/noncanonical addresses and clock errors.
- Tests exercise a real loopback TCP connection, hostname substitution,
  expiry, invalid signatures, clock failure and malformed snapshots.
- The verifier must still use a deployment-governed resolver trust root and
  authenticated DNS provenance. This API is not yet wired into every
  connector, does not intercept raw sockets, and does not install an OS
  firewall. Therefore `egress_resolver_provenance_authenticated` and
  `os_egress_enforcement_attested` remain false in runtime posture.


### NSCL admission composed with offline execution and commit

- `OfflineRuntime` can now accept an exact `NetworkContinuityController` instance
  from the canonical `NORYXRuntime.configure_offline` composition root.
- When configured, local execution requests authenticated `LOCAL_COMPUTE`
  admission before invoking the local executor. A deny or unavailable evidence
  source stops execution before side effects.
- After output verification and immediately before the state commit, the
  runtime obtains a fresh `LOCAL_COMMIT` admission. Connected commits
  require `ALLOW_LOCAL`; disconnected commits may only use
  `QUEUE_FOR_RECONCILIATION`. This prevents an earlier compute
  authorization from being reused as commit authorization.
- Added runtime tests for successful authenticated offline admission,
  rejection before execution when local snapshot/state evidence is absent,
  and rejection at the commit boundary when the second evidence snapshot
  no longer verifies local state.
- The controller remains an explicit composition dependency. The current
  `OperationalNORYXRuntime` does not yet register a production
  evidence provider, production trust root or federated replay authority.
  Existing local compatibility execution is not silently relabeled as
  NSCL-protected. External effects remain blocked by independent readiness
  requirements.
- The new integration is committed on the PR branch but must be validated by
  the full CI suite; a successful unit-test workflow does not establish
  transport, OS egress enforcement, cross-node replay consistency or
  production readiness.


### Federation membership epoch pinning under restart

- Added an adversarial restart test for `FederationVoteJournal`:
  after a membership digest has been durably pinned for an epoch, a
  different membership set presented after reopening the journal is rejected
  with `federation_membership_changed_within_epoch`.
- The test also verifies that the previously committed vote remains the only
  durable vote after the rejected substitution.
- This strengthens the fixed-epoch invariant and detects a same-epoch
  membership substitution across process restart. It does not implement a
  legitimate epoch-transition protocol, old/new quorum handoff, node
  enrollment/revocation, network consensus or split-brain resolution.

## Offline admission epoch-drift and agent-mesh routing checkpoint (2026-12-29)

- Added an adversarial offline-runtime test that changes the authoritative Recovery
  epoch during local computation. The commit-boundary NSCL admission receives
  evidence still bound to the previous epoch and must deny the state commit.
  The expected result is a rejected operation, no state commit, and no queued
  sync record. This tests the re-admission boundary; it does not provide a
  production Recovery evidence producer or a hardware-backed trust root.
- Added focused AgentMesh tests for deterministic per-role round-robin selection,
  role isolation (no fallback to a different role), duplicate identity rejection,
  malformed task rejection, and independent role cursors.
- AgentMesh remains an in-process bounded role router. These tests do not establish
  distributed scheduling, node authentication, remote transport, health leases,
  execution isolation, or authorization to perform the routed task. A selected
  agent must still pass the independent ActionGate/identity/Recovery controls.
- Exact-head CI is required before either test addition is considered validated.

## Concurrent federation and agent-routing verification (2026-12-29)

- Added a two-journal race test for first membership initialization in the same
  federation epoch. Competing membership digests submitted through independent
  SQLite connections must have exactly one winner; the losing membership is
  rejected, and the winning epoch pin also applies to a different proposal.
- Added a concurrent AgentMesh routing test. Ninety simultaneous role-bound
  selections across three agents must preserve the router's serialized
  round-robin fairness (thirty selections per agent).
- These tests cover local SQLite concurrency and in-process thread safety only.
  They do not prove distributed consensus, Byzantine fault tolerance, remote
  identity, node liveness, task execution isolation, or cross-device fairness.
- The AgentMesh remains a selector; authorization and execution must continue
  through the protected runtime, ActionGate, identity proof, and Recovery path.
- Exact-head CI is required before these tests are considered validated.

