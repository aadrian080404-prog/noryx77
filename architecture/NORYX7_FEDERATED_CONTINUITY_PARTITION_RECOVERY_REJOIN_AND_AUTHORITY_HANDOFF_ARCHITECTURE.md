# NORYX7 — Federated Continuity, Partition Recovery, Rejoin and Authority Handoff Architecture

**Status:** architecture proposal; source-reconciled, not implemented or operationally verified  
**Scope:** W01–W12 cross-plane continuity; documentation-only  
**Snapshot reviewed:** branch head `b581d536375a61f4d44148f9524d0a9947ae6c38`  
**Change boundary:** architecture documents and closure registers only

## 1. Purpose and governing rule

NORYX7 must remain coherent when devices, edge nodes, regions, providers, networks, identity authorities, storage systems or execution workers become unavailable and later return. Continuity is not equivalent to keeping every operation running. It means preserving safety, authority, causal history and recoverability while explicitly reducing capability when proof or dependencies are missing.

This design does not introduce another global orchestrator. It defines a federated continuity protocol shared by existing composition roots and their adapters. Each authority remains scoped to its domain and aggregate; a node may coordinate work without acquiring ownership of identity, policy, money, evidence or another node's state.

**Governing invariant:** loss of connectivity must never silently create authority; reconnection must never silently erase conflict; recovery must never convert an uncertain external effect into a claimed success or failure without evidence.

## 2. Source-bounded implementation observations

The following observations describe the inspected source snapshot, not uninspected infrastructure or external deployment controls.

| Source | Observed capability | Boundary not established by this source |
|---|---|---|
| `core/offline.py` | OfflineSnapshot binds principal, issue time, policy/artifact/state versions, capabilities and integrity digest; OfflineSyncQueue encrypts bounded records, sequences them in process, checks duplicate execution identity and supports acknowledgement/snapshot. OfflineState includes disconnected, executing, sync-pending, reconnecting, syncing, conflict and recovery. | Queue records and sequence are held in process memory; acknowledgement removes the record. No durable inbox/outbox, signed remote acceptance/commit receipt, multi-writer merge or external-effect reconciliation is established here. |
| `core/offline_adapters.py` | Binds offline policy and result verification to existing policy/verification primitives; cipher envelope binds a configured key ID. | A boolean policy/verifier adapter does not by itself prove remote authority freshness, issuer independence, durable commit or semantic truth. |
| `core/offline_anchor.py` | SQLite WAL/FULL monotonic anchor rejects older accepted snapshot epochs and conflicting IDs at the same epoch. | Local database anchor is not a trusted global clock, hardware monotonic root, cross-device authority epoch or distributed revocation service. |
| `core/state_journal.py` | SQLite WAL/FULL append-only commits, unique execution IDs and sequence, canonical digest and contiguous replay checks. | Local sequence/digest integrity does not define cross-region ownership, causal merge, signed authority transfer or atomicity with remote effects. |
| `noryx7_runtime/state.py` | Runtime StateJournal reserves a step before dispatch, rejects duplicate committed steps and can verify signed attestations against an identity registry. | Entries/reservations are in-memory; local ordering is not a distributed aggregate lease or durable replicated commit protocol. |
| `noryx7_runtime/recovery.py` | Recovery validates per-execution journal ordering, duplicate steps, previous-attestation digest, runtime identity and signatures/trusted identity where configured. | Recovery is bounded to the supplied local journal snapshot; it does not reconcile remote replicas, provider outcomes, region ownership or global watermarks. |
| `noryx7_runtime/engine.py` | RuntimeEngine supports replay protection, high-risk approvals, pre-dispatch reservation, verification, attestation and commit callbacks. | A failure after dispatch or between journal append and external committer can leave an uncertain side effect; local reservation is not a distributed lease/fencing token. |
| `core/identity.py` | Ed25519 identities/attestations and a lock-protected in-process IdentityRegistry with registration/revocation. | No durable federated revocation epoch, quorum, offline revocation freshness contract or cross-region trust-root rollover is established. |
| `core/device.py` | DeviceCapabilityGate checks trust, capability, caller-provided time and epoch against local grants. | Caller-supplied time/epoch and local grants do not establish trusted time, rollback resistance or global membership/revocation. |
| `core/device_fabric.py` | In-process device registry with online flag and capability lookup. | Online flag is not reachability proof, health attestation, distributed membership or ownership. |
| `ecosystem/global_scale.py` | In-process region/cell health and capacity selection, local worker-pool accounting and bounded event queue. | Module comments explicitly leave production provider/database/scheduler/network adapters external; no durable reservation, quorum, region fencing or cross-region recovery is established. |
| `ecosystem/global_fabric.py` | In-process memory metadata/digests/replica labels and identity/session/device/capability authorization index. | Replica labels do not prove replicated payload durability; in-process indexes do not prove global authority, durable revocation or consensus. |
| `gateway/auth.py`, `gateway/server.py` | Signed short-lived HMAC session token, expiry validation, bootstrap exchange and session-gated execute path carrying client_id. | Inspected token path does not itself establish enrolled human/device identity, durable revocation, federated authority freshness or a global rejoin protocol. |

No tests were run for this architecture pass. These findings do not rule out controls supplied by deployment infrastructure or uninspected adapters.

## 3. Continuity vocabulary and state model

Continuity state must be multidimensional. A single ONLINE/OFFLINE flag conflates transport, trust, authority, data freshness and execution certainty.

### 3.1 Node connectivity

- `CONNECTED`: authenticated transport currently available.
- `DEGRADED`: transport exists but required latency, capacity, integrity or dependency guarantees are not met.
- `PARTITIONED`: expected peer/authority path unavailable; absence is not proof of peer failure.
- `REJOINING`: node is exchanging and validating state but cannot yet exercise newly restored shared authority.
- `QUARANTINED`: node or data fails trust, freshness, integrity, ownership or conflict gates.
- `ISOLATED`: administrative/security containment; only explicitly permitted local recovery actions remain.
- `RETIRED`: membership ended; keys and grants must not be reused.

### 3.2 Authority state

- `CURRENT`: grant and issuer epoch verified against the required authority source or an explicitly permitted freshness policy.
- `BOUNDED_OFFLINE`: previously issued signed grant remains valid within its immutable scope, expiry, epoch and offline-use limit.
- `STALE`: freshness window exceeded or issuer/revocation state cannot be established.
- `FENCED`: lower epoch/token is superseded and cannot commit.
- `REVOKED`: grant, key, device or membership explicitly revoked.
- `CONFLICTED`: competing authority claims exist; no write authority is inferred.

### 3.3 Operation/effect state

- `PROPOSED`: intent recorded, not admitted.
- `AUTHORIZED`: scoped grant verified.
- `DISPATCHED`: execution attempt began.
- `EFFECT_OBSERVED`: external effect evidence captured but not yet reconciled/committed.
- `UNKNOWN_OUTCOME`: dispatch may have produced an effect, but authoritative confirmation is absent.
- `LOCAL_COMMITTED_PENDING_RECONCILIATION`: local durable record accepted under bounded offline authority; not globally committed.
- `REMOTE_ACCEPTED`: remote authority accepted the envelope for processing; not equivalent to commit.
- `GLOBALLY_COMMITTED`: owning authority issued a verifiable commit receipt at an accepted aggregate version.
- `REJECTED`, `CONFLICTED`, `QUARANTINED`, `SUPERSEDED`: terminal or review states with explicit reason and lineage.

These axes are independent: a connected node can have stale authority; a partitioned node can still hold a bounded grant; a committed local journal entry can remain pending global reconciliation.

## 4. Authority and ownership invariants

1. **One active writer per authoritative aggregate and epoch.** Read replicas, caches and offline branches are not co-owners.
2. **Monotonic fencing.** Every authority transfer advances a monotonically increasing fencing epoch/token issued by the aggregate's authority. Lower epochs are rejected even if the old writer reconnects.
3. **Scoped delegation.** Grants bind principal, device/agent, aggregate, operation/capability, audience, policy digest/version, authority epoch, expiry, offline budget and permitted effect class.
4. **No self-renewal.** A disconnected node cannot extend expiry, invent a later epoch, clear revocation or promote a local record to global commit.
5. **Explicit issuer.** Identity, policy, aggregate ownership, financial settlement, evidence admission and device membership may have different issuers. A coordinator cannot sign on behalf of another authority.
6. **No implicit takeover.** Timeout or missed heartbeat triggers suspicion/containment, not ownership transfer. Transfer requires the aggregate's configured quorum or explicit recovery authority.
7. **No hidden dual-write.** During migration or failover, the previous owner is fenced before the successor is permitted to commit.
8. **Authority is not availability.** A healthy region or online device is not automatically authorized to own or execute a task.

## 5. Partition policy by effect class

Partition behavior is determined by the operation's reversibility, impact, data class and grant—not by a generic offline switch.

| Class | Example category | During partition | Rejoin requirement |
|---|---|---|---|
| P0 — local/read-only | Local browsing of already authorized cached material | Permit if data is within freshness/retention policy; label stale content. | Refresh provenance and invalidations; no global write claim. |
| P1 — reversible/local | Drafts, local analysis, non-authoritative preparation | Permit under local policy and bounded resources; record immutable attempt identity. | Merge as proposal; resolve version conflicts before promotion. |
| P2 — bounded delegated | Pre-approved low-impact action with explicit offline grant | Permit only within exact scope, amount/rate/count/time limits and replay protection. | Verify grant epoch, receipts, idempotency and aggregate owner acceptance. |
| P3 — externally consequential | Payment, purchase, message send, account change, public publication, remote device control | Queue or block unless a separately specified offline authority explicitly covers the exact effect. If dispatched before loss, mark UNKNOWN_OUTCOME until reconciled. | Query authoritative provider/owner by idempotency key; never blindly repeat. |
| P4 — critical/irreversible/high-impact | Safety-critical infrastructure, destructive action, privileged key/identity/policy change, high-value settlement | Fail closed; require live authority or pre-authorized emergency protocol with independent safeguards. | Re-attest, independent review and explicit owner commit; no automatic replay. |

An offline grant cannot expand its own effect class. An operation's risk class is determined by policy and target, not caller-supplied metadata.

## 6. Canonical continuity envelope

Every offline operation, rejoin event and authority transfer uses a versioned, canonical, signed envelope. The eventual wire schema must be shared across Python/Kotlin/Go/Rust and specified byte-for-byte before implementation.

Required fields:

- protocol/schema version and canonicalization profile;
- tenant/security domain and aggregate ID;
- event, operation, execution, attempt, idempotency, causation and correlation IDs;
- issuer, principal, device/agent identity, key ID and audience;
- capability/action scope, risk/effect class and policy digest/version;
- aggregate owner ID, authority epoch and fencing token;
- base aggregate version, resulting version (when committed), local sequence and causal parent set;
- issued-at, expiry, accepted-at, observed-at and trusted-time quality;
- offline grant ID, remaining use/amount budget and maximum offline duration;
- payload/effect/provenance digests and content references;
- signature, certificate/trust-chain reference and revocation checkpoint;
- local state and requested transition; never accept caller-supplied final global status as proof.

Canonical serialization, key rotation, revocation proofs, clock skew and schema evolution remain explicit protocol decisions. Hashes establish byte integrity only; they do not prove issuer legitimacy, truth or external effect.

## 7. Durable offline outbox/inbox and idempotency

The current in-process queue is a useful primitive but is not the final durability boundary. The architecture requires:

- durable append-before-ack outbox with crash-safe sequence allocation;
- durable remote inbox with unique envelope ID and idempotency key;
- encrypted payload storage, authenticated metadata, bounded quotas and retention;
- sender/recipient identity and audience validation;
- replay window, duplicate detection and key/revocation freshness;
- separate receipt types: `TransportReceipt`, `AdmissionReceipt`, `EffectReceipt`, `VerificationReceipt`, `CommitReceipt`, `RejectionReceipt`;
- acknowledgements that state exactly which stage was accepted; transport ACK must not delete the only recoverable copy before durable recipient acceptance is proven;
- retry policy with bounded exponential backoff and jitter, but no retry of uncertain non-idempotent effects;
- dead-letter/quarantine path with human/operator review for poison messages, schema mismatch or signature failure;
- explicit retention, deletion, data-residency and key-destruction semantics.

The sender retains the operation record until it receives a verifiable receipt from the authority that owns the target aggregate. A remote queue acceptance is not a commit.

## 8. Rejoin and reconciliation protocol

A returning node does not immediately resume global writes. It follows this ordered protocol:

1. **Transport establishment:** authenticate the channel and bind peer identity, audience and protocol version.
2. **Quarantine by default:** permit state exchange only; no new shared-aggregate writes.
3. **Node re-attestation:** verify software/artifact identity, key status, device membership, security posture and required trust chain.
4. **Freshness check:** obtain current trust-root, policy, revocation and authority epochs; reject rollback and stale grants.
5. **Inventory exchange:** exchange signed manifests, aggregate IDs, last committed versions, local sequence ranges, causal watermarks and unresolved operations.
6. **Integrity validation:** verify signatures, hashes, schemas, provenance and journal continuity; missing ranges become explicit gaps, not silently skipped.
7. **Ownership/fencing validation:** query each aggregate's authoritative owner and epoch; reject stale writer epochs and split-brain claims.
8. **Effect reconciliation:** resolve every UNKNOWN_OUTCOME against the external provider/target using stable idempotency/effect IDs; if no authoritative query exists, keep unresolved and escalate.
9. **Conflict-preserving merge:** append observations and evidence; apply aggregate-specific merge rules; never generic last-write-wins for authority, money, identity, policy, critical actions or verified claims.
10. **Commit acceptance:** owner validates authorization, base version, causal dependencies, policy freshness and effect receipts, then issues a signed commit/rejection/conflict receipt.
11. **Memory admission:** promote only globally committed, provenance-complete records to canonical shared memory; pending/local records remain explicitly scoped.
12. **Release quarantine:** grant capabilities only after required gates pass; partial release is capability-specific and time-bounded.

Any failed step leaves the node quarantined or in a restricted recovery mode. Rejoin does not require every unrelated domain to be healthy; it does require all dependencies for each newly enabled capability to pass.

## 9. Authority handoff and region failover

A handoff is an explicit protocol, not a routing preference.

**Normal handoff:**
1. Current owner enters DRAINING and stops admitting new writes for the aggregate.
2. It records a final local watermark, outstanding reservations, unresolved attempts and replication acknowledgements.
3. Transfer authority verifies the configured quorum/approval and the candidate's readiness, residency and capacity.
4. The authority issues a signed transfer certificate with old owner, new owner, aggregate, old/new epoch, fencing token, committed watermark, policy version and transfer reason.
5. Old owner is fenced before the new owner becomes writable.
6. New owner verifies the certificate and state through the transfer watermark, then opens writes at the new epoch.
7. Clients refresh leases/grants; stale tokens fail closed.
8. Unresolved old-owner operations remain pending reconciliation and are not silently imported as committed.

**Emergency failover:** if the old owner is unreachable, the successor may take ownership only through the predeclared quorum/recovery authority. If neither quorum nor an explicitly scoped emergency authority is available, the aggregate remains read-only/unavailable rather than permitting two writers.

Region health, latency, DNS change, heartbeat loss or capacity selection alone cannot authorize failover. Data residency and legal/jurisdictional constraints remain binding during placement and recovery.

## 10. Provider and external-effect continuity

Provider failure has at least four distinct outcomes:

- request definitely not dispatched;
- provider explicitly rejected before effect;
- provider reports effect with verifiable receipt;
- request may have been executed but confirmation was lost.

Only the first two are safely retryable without further reconciliation, subject to provider contract. The fourth is `UNKNOWN_OUTCOME`; query by stable idempotency key, transaction/reference ID or provider reconciliation feed. If the provider cannot establish outcome, do not claim success or failure and do not repeat a non-idempotent action automatically.

Provider failover must preserve operation identity and authorization scope. A different provider is not necessarily semantically equivalent, legally permitted, or safe for the same side effect. Route changes require policy approval, data-residency checks, secret re-binding and explicit adapter capability equivalence.

## 11. Continuity modes and capability gates

| Mode | Allowed behavior | Prohibited behavior |
|---|---|---|
| NORMAL | Fully admitted capabilities whose dependencies and authority are current. | None beyond normal policy. |
| DEGRADED | Reduced concurrency, read-only views, local preparation, safe queueing. | Treating stale data or missing verifier as healthy. |
| PARTITIONED | P0/P1 and narrowly granted P2 work. | Global commit claims, grant renewal, unapproved P3/P4 effects. |
| REJOINING | Attestation, inventory, evidence exchange and reconciliation. | Shared writes before ownership and freshness gates. |
| QUARANTINED | Diagnostics, forensic capture, recovery and explicitly authorized remediation. | Ordinary user/agent work or trust-root mutation. |
| LOCKDOWN | Minimal containment and emergency operations under separate authority. | Self-release or broad capability restoration. |
| RECOVERY | Journal validation, state restore, key/credential rotation and controlled replay. | Blind replay of unknown effects or skipping causal gaps. |
| VERIFIED_RESUME | Per-capability release after evidence-backed gate. | Global resume inferred from one healthy component. |

Readiness is a vector, not a single health boolean: transport, identity, revocation freshness, policy, state integrity, owner epoch, provider status, resource capacity, evidence verifier, data residency and recovery readiness are separately reported.

## 12. W01–W12 cross-stream obligations

- **W01 Identity/trust:** device and agent membership, issuer chains, revocation checkpoints, principal binding and delegated offline authority.
- **W02 Runtime/orchestration:** stable operation/attempt identity, bounded retries, unknown-outcome state and capability-specific execution gates.
- **W03 Memory/state/recovery:** durable outbox/inbox, append-only conflict lineage, canonical commit watermark and deterministic recovery.
- **W04 Agent fabric:** leases, worker fencing, agent identity freshness, task ownership and safe reassignment without duplicate effects.
- **W05 Routing/providers/resources:** region/provider failover contracts, resource reservation, residency, idempotency and secret re-binding.
- **W06 NEXUS/FRL/evidence:** causal provenance, conflict preservation, source freshness and independent reconciliation evidence.
- **W07 MIRROR WORLD:** simulation and forecast outputs remain simulated; disconnected simulation cannot authorize real-world action.
- **W08 Surfaces/devices/browser/offline:** local queue, device attestation, network lease and surface-specific rejoin gates.
- **W09 Security/crypto/audit/release:** trust-root rollover, tamper-evident continuity log, key custody, incident quarantine and signed transfer certificates.
- **W10 Specialist intelligence:** domain-qualified review for safety, financial, legal and critical operations; expertise is not authority.
- **W11 Global distribution/operations:** region/cell membership, quorum, fencing, capacity, data locality, disaster recovery and measured service objectives.
- **W12 Economy/governance/impact:** ledger sequence/settlement owner, double-entry reconciliation, governance authority and impact evidence continuity.

## 13. Failure scenarios and required outcomes

1. **Device reconnects with stale revocation checkpoint:** quarantine shared writes; refresh trust state; local data may be forensically retained.
2. **Old region returns after successor failover:** reject old epoch via fencing; preserve its uncommitted branch for reconciliation.
3. **Two regions claim same aggregate:** mark authority conflict; block writes; resolve through configured quorum/transfer certificate, never timestamp or majority of replicas alone.
4. **Provider times out after payment/message dispatch:** mark UNKNOWN_OUTCOME; reconcile provider state; no blind retry.
5. **Outbox storage fills or becomes corrupt:** stop accepting offline work before data loss; preserve forensic state; do not silently drop oldest records.
6. **Clock rolls back:** invalidate time-dependent leases/grants unless trusted monotonic evidence permits bounded validation.
7. **Identity issuer unavailable:** existing grant usable only within declared offline window/scope; no renewal or revocation bypass.
8. **Replica is behind or has a causal gap:** read as stale if policy permits; do not become owner or serve as authoritative commit source.
9. **Schema/key version incompatible:** quarantine envelope and retain bytes; negotiate supported version or explicit migration; never reinterpret unknown fields as authority.
10. **Recovery after crash between dispatch and commit:** inspect durable reservation and external receipt; if outcome cannot be proven, retain UNKNOWN_OUTCOME.
11. **Emergency action during partition:** require separately signed emergency policy, independent approval where specified, strict scope/budget and post-event audit; emergency is not blanket fail-open.
12. **Compromised node attempts rejoin:** isolate key/device, revoke membership through authority, preserve evidence and reject its old grants even if signatures remain cryptographically valid.

## 14. Proposed architectural gaps

These are proposed gaps to reconcile against existing gap IDs before treating them as independent backlog items.

1. `GAP-W01-W08-FEDERATED-MEMBERSHIP-AND-REJOIN-ATTESTATION`
2. `GAP-W01-W09-DURABLE-REVOCATION-CHECKPOINT-AND-OFFLINE-FRESHNESS`
3. `GAP-W02-W03-DURABLE-OUTBOX-INBOX-AND-STAGE-SPECIFIC-ACKNOWLEDGEMENT`
4. `GAP-W02-W03-UNKNOWN-OUTCOME-RECONCILIATION-AND-NONIDEMPOTENT-RETRY-GATE`
5. `GAP-W03-W06-CAUSAL-WATERMARK-AND-CONFLICT-PRESERVING-REJOIN`
6. `GAP-W03-W09-CRASH-RECOVERY-ACROSS-DISPATCH-AND-COMMIT-BOUNDARIES`
7. `GAP-W01-W03-W11-AGGREGATE-LEASE-EPOCH-AND-FENCING-AUTHORITY`
8. `GAP-W05-W11-REGION-FAILOVER-QUORUM-AND-RESIDENCY-GATES`
9. `GAP-W04-W11-DISTRIBUTED-WORKER-REASSIGNMENT-WITH-EFFECT-IDEMPOTENCY`
10. `GAP-W05-PROVIDER-FAILOVER-SEMANTIC-EQUIVALENCE-AND-RECONCILIATION`
11. `GAP-W08-W09-DEVICE-CLOCK-ROLLBACK-AND-TRUSTED-TIME-BOUNDARY`
12. `GAP-W09-W11-CONTINUITY-LOG-AND-TRUST-ROOT-ROLLOVER`
13. `GAP-W06-W10-HIGH-IMPACT-CONFLICT-ADJUDICATION-AND-RELEASE`
14. `GAP-W11-CONTINUITY-SLO-RTO-RPO-AND-DISASTER-RECOVERY-PROOF`
15. `GAP-W12-LEDGER-SETTLEMENT-AND-GOVERNANCE-CONTINUITY-AUTHORITY`

## 15. Open architecture decisions

- Which authority issues aggregate leases, transfer certificates and fencing tokens for each aggregate class?
- Which domains require quorum, which permit explicit single-owner emergency recovery, and what is the failure model?
- What are the trusted-time sources, maximum skew, offline grace, clock rollback detection and expiry semantics?
- Which outbox/inbox implementation and storage durability class satisfy each node tier?
- What are canonical wire encoding, signature suite, key rotation, revocation proof and cross-language compatibility requirements?
- Which operations may execute offline, with what per-operation limits, and who approves the risk taxonomy?
- What is the conflict resolver per aggregate type, including financial ledger, identity, memory, evidence and governance?
- Which external providers expose authoritative idempotency lookup and reconciliation feeds?
- What are retention, data deletion, residency, encryption and recovery-key requirements across jurisdictions?
- What measurable RTO/RPO and service objectives apply to each capability and data class?
- Which human/dual-control approvals are required for emergency transfer, critical actions and high-impact conflict adjudication?

No numeric RTO/RPO, quorum size, lease duration or offline grace is assumed here; those values require domain risk analysis and measured infrastructure evidence.

## 16. Acceptance criteria for later integration and verification

Architecture closure requires:
- every aggregate class mapped to one owner, transfer authority, epoch/fencing rule and conflict policy;
- every offline-capable operation mapped to effect class, grant scope, offline budget and rejoin rule;
- canonical envelope and receipt schemas specified with cross-language canonical bytes and signature tests;
- durable outbox/inbox semantics with crash-safe acknowledgement and replay tests;
- UNKNOWN_OUTCOME lifecycle proven across provider timeout, process crash and retry;
- stale writer rejection proven after region failover and old-node reconnection;
- rejoin tests cover revoked keys, stale clocks, causal gaps, corrupt journals, schema mismatch, duplicate envelopes and split-brain;
- local commit, remote acceptance and global commit represented as distinct evidence-bearing states;
- memory promotion only follows owning-authority commit and evidence admission;
- readiness and recovery reports expose per-capability trust, authority, state and dependency status;
- RTO/RPO and recovery objectives measured under representative faults rather than declared from design;
- W01–W12 closure evidence separately classifies structural, integration, security and operational proof.

## 17. Closure boundary

This document is a cross-plane architecture proposal based on the named source snapshot. It does not implement a distributed consensus system, durable global queue, KMS/HSM, external provider reconciliation, device attestation service, production failover or disaster recovery. No runtime source, tests, dependencies, workflows, deployment configuration or frozen baseline are changed by this pass.

**W01–W12 remain PARTIAL.** Architecture work continues until each stream's scope and cross-stream contracts are reconciled. Integration follows architecture review; comprehensive verification follows integration. No production-readiness or CI-success claim is made.
