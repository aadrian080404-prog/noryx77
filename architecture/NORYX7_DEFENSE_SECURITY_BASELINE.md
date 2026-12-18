# NORYX7 Defense & Security Baseline

Status: canonical architecture baseline for security-first integration. This document defines required contracts and implementation gates; it is **not** evidence that every control is implemented, enabled, independently operated, or production-ready.

Scope: the NORYX7 runtime, gateway, device/browser clients, memory and state stores, provider effects, offline/mesh transports, federation, model/agent fabric, and operational deployment.

## 1. Strategic decision

The next integration phase is security-first. Existing capabilities are not to be expanded as isolated controls. They are to be composed into one coherent Defense & Security Fabric (DSF) that every NORYX7 execution path must traverse.

The DSF is a set of cooperating authorities and enforcement points, not a new omnipotent service, central database, master key, or single point of failure. It reuses the existing IdentityRegistry/PrincipalProofAuthority, ActionGate, RecoveryController, worker envelopes, ProviderOperationLedger, proof/attestation primitives, StateJournal, key lifecycle interfaces, EgressPolicy, qualification registry and federation evidence. Where those controls are not yet wired or independently enforced, the corresponding capability remains unavailable in a protected profile.

The design target is not an unqualified claim that attacks become impossible. The target is to reduce attack paths, constrain blast radius, prevent unauthorized state transitions, detect integrity failures, preserve evidence, and recover without silently accepting unverified outcomes.

## 2. Security objectives and non-negotiable invariants

1. **No implicit trust:** every principal, agent, device, provider, verifier, node, key and transport is identified and evaluated at the boundary where it is used.
2. **No authority by possession alone:** a valid signature, receipt, token, identity or device credential is not by itself permission to perform an action.
3. **Least authority:** permissions are scoped to principal, capability, target, operation, policy revision, audience, expiry and recovery epoch where applicable.
4. **Fail closed at security boundaries:** missing, malformed, stale, conflicting, revoked or unverifiable evidence denies admission or leaves the operation indeterminate.
5. **No producer self-approval:** the actor producing an output or external effect cannot be its sole independent verifier.
6. **No false commit:** state and memory record only outcomes supported by the required evidence; a transport ACK, model response, provider timeout or caller-supplied digest is not proof of settlement.
7. **No blind replay:** an external effect with an unknown outcome remains indeterminate until evidence-based reconciliation resolves it.
8. **Revocation is effective at use time:** revocation, suspension, key-version changes and recovery epoch changes are rechecked at dispatch, result admission and protected commit boundaries.
9. **Cryptographic agility without silent downgrade:** algorithm/version changes are explicit, authenticated and backward-compatible only through a defined migration policy.
10. **Data minimization:** secrets, private keys, plaintext payloads and unnecessary personal data do not enter logs, audit records, metrics or model context.
11. **Compartmentalization:** compromise of one device, agent, provider, model, key, node or network segment must not automatically grant authority over other segments.
12. **Evidence survives failure:** security-relevant decisions and transitions are durably recorded or explicitly reported as unavailable; no claim of durable audit is made for an in-memory path.
13. **Degraded mode is explicit:** loss of identity, verifier, key, recovery, storage, time or network authority cannot silently switch a protected operation to a weaker mode.
14. **Stop safely:** when the system cannot establish authorization, effect status, proof validity or commit integrity, it stops that operation and preserves the unresolved state.

## 3. Threat model

The DSF must be tested against at least these adversary and failure classes:

- unauthenticated remote caller, credential thief, malicious authenticated principal, compromised agent or compromised device;
- malicious or compromised model/provider, poisoned prompt/context, tool-output injection, malformed or adversarial payload;
- replay, duplicate delivery, request substitution, stale challenge, stale key version, rollback and time-boundary abuse;
- malicious DNS answer, rebinding, redirect, proxy, transport peer substitution, compromised network, partition and reconnect races;
- provider timeout after effect, partial settlement, duplicate execution, forged receipt, compromised provider key or dishonest provider;
- verifier collusion, shared failure domain, stale trust root, compromised reviewer, malicious or equivocal federation member;
- local process compromise, filesystem/database tampering, SQLite rollback/corruption, lost key, revoked key, device loss and crash between external effect and local commit;
- resource exhaustion, oversized inputs, concurrency races, denial of service and cascading failure;
- insider misuse, misconfigured deployment, accidental debug/telemetry leakage and silent security downgrade.

The threat model does not assume that cryptography alone solves compromised endpoints, coercion, physical access, malicious administrators, semantic deception, or denial of service. Those require platform, governance, operational and recovery controls.

## 4. Defense planes

Each plane has a clear authority boundary. Components may cooperate but must not silently impersonate another plane.

| Plane | Responsibility | Existing NORYX7 anchors | Required closure |
|---|---|---|---|
| P0 — Trust roots & identity | Enrollment, principal/device/node identity, key binding, revocation | PrincipalProofAuthority, PrincipalKeyRegistry, IdentityRegistry | Governed enrollment, rotation/revocation publication, deployment wiring, device identity |
| P1 — Policy & authorization | Decide who may do what, where, and under which policy | ActionGate, AuthorizationAuthority, capability metadata | One canonical policy revision and action binding across every adapter |
| P2 — Execution isolation | Constrain agent/worker/tool execution and result admission | HYPERSYNTH, OperationalAgentFabric, worker envelopes, qualification registry | Sandbox/OS boundary, universal adapter coverage, durable worker leases and fencing |
| P3 — Evidence & verification | Bind claims to exact task, action, result, provider receipt and verifier | canonical_digest, evidence_digest, provider receipts, verifier attestations, proof bundles | Independent semantic verification, trust-root governance, end-to-end transition proof |
| P4 — State, memory & keys | Protect confidentiality, integrity, durability, rotation and recovery | AuthenticatedCipher, StateJournal, EncryptedMemoryStore, KeyLifecycle | Versioned envelopes, external KMS/HSM, key recovery/backup, atomic transition reconciliation |
| P5 — Effects & financial integrity | Prevent duplicate/unauthorized effects and false settlement | ProviderOperationLedger, ResilientProviderExecutor, provider proof bundle | Mandatory coverage, proof-aware reconciliation, provider-specific status/settlement, double-entry controls |
| P6 — Network & device perimeter | Constrain actual sockets, transports, radios and device surfaces | EgressPolicy, platform adapter, connected-peer authorization seam | Real transport enforcement, DNS/IP/redirect pinning, OS firewall, secure boot/attestation, radio controls |
| P7 — Containment & recovery | Isolate incidents, fence stale work, restore trusted operation | RecoveryController, recovery epochs, audit | Cross-process/node authority, incident orchestration, rollback-resistant recovery evidence |
| P8 — Federation & continuity | Maintain trust across nodes, partitions and reconnects | FederationQuorum, FederationVoteJournal, offline queue | Membership governance, BFT/consensus protocol, replicated state, causal reconciliation |
| P9 — Governance & assurance | Control reviewers, operators, policies, audit and assurance lifecycle | SkillQualificationRegistry, signed reviewer/verifier primitives, posture snapshot | Independent authority governance, key custody, evidence retention, change control and incident exercises |

## 5. Canonical protected-operation lifecycle

All state-changing operations, whether local, provider-backed, offline or federated, must map to the same logical lifecycle:

`PROPOSED → IDENTIFIED → AUTHORIZED → ADMITTED → DISPATCHED → OBSERVED → VERIFIED → COMMITTED`

Exceptional states are explicit: `DENIED`, `EXPIRED`, `REVOKED`, `INDETERMINATE`, `QUARANTINED`, `ABORTED`, `RECOVERY_REQUIRED`.

Required bindings:

- **IDENTIFIED:** principal, device/agent identity, audience, key ID/version and proof freshness.
- **AUTHORIZED:** capability, target, parameters/request digest, policy revision, expiry and authorizing authority.
- **ADMITTED:** worker identity, skill/version qualification, resource limits, recovery epoch and execution envelope.
- **DISPATCHED:** unique operation ID, exact request digest, provider/device target and idempotency contract.
- **OBSERVED:** raw bounded evidence, provider/device identity, result digest, timestamps and explicit unknown outcome where evidence is incomplete.
- **VERIFIED:** independent verifier identity and trust version, exact task/action/result/effect digests, policy revision and recovery epoch.
- **COMMITTED:** durable state sequence/root and transition digest; post-commit memory/index/outbox work is separately reconciled and cannot rewrite the authoritative commit.

A stage cannot be skipped. Reusing evidence bytes never reuses authorization. A retry is a new attempt under the same logical operation identity and is permitted only by an explicit effect policy. Any unknown external outcome remains `INDETERMINATE`.

## 6. Cross-plane rules

### Identity, authorization and revocation
- Challenge proof authenticates control of a pre-enrolled key; it does not perform enrollment or grant capabilities.
- Session challenge and session request bind the exact same serialized body bytes, HTTP method, audience and expiry.
- Revocation is checked at the point of use and must fence in-flight work according to a documented lease policy.
- Agent identity, user/principal identity, device identity, provider identity and verifier identity are distinct namespaces.

### Keys, state and memory
- Ciphertext metadata binds algorithm, envelope version, key ID, key version, purpose/domain and record identity as authenticated data.
- Encryption selects an explicitly active version. Decryption resolves the exact historical version recorded in the envelope; it never substitutes the latest active key.
- Current `KeyLifecycle` states are `ACTIVE`, `RETIRING` and `REVOKED`; distinct terminal `RETIRED`/`DESTROYED` states are not implemented. Revocation denies normal use; any future terminal-destruction state requires separate authority, durable audit and a defined recovery threat model.
- Migration writes and verifies the replacement before retiring/deleting old ciphertext. No key material is persisted beside ciphertext.
- Strict protected mode rejects plaintext compatibility paths and ephemeral key custody.

### Provider and verifier evidence
- Provider receipt signatures prove only that a key signed a bounded statement; they do not prove semantic truth or settlement finality.
- Verifier attestations must bind the exact receipt/effect digest and task/action context. Provider and verifier identities and trust roots must be independently governed.
- A caller-provided digest or human approval is not a substitute for cryptographic proof. Strict mode leaves the operation indeterminate until proof-aware reconciliation is available.
- Provider ledgers must cover every non-idempotent effect adapter. Unsupported providers are unavailable for protected effects, not silently exempt.

### Egress, device and transport
- Policy approval before connection is insufficient. The actual connected peer and DNS snapshot must be checked before application bytes are sent.
- Redirects, proxy hops, address changes, retries and reconnects require fresh authorization or a transport contract that proves they remain inside the authorized boundary.
- Application egress policy is not an OS firewall, secure boot, hardware isolation or physical radio control.
- Each production transport adapter must prove enforcement; fake transport tests validate the interface seam only.

### Recovery, offline and federation
- Recovery transitions stop new admission, drain or invalidate old leases, advance an epoch and reject stale work.
- Local SQLite transactions are not distributed fencing. Multi-node execution requires a shared, fault-tolerant lease/epoch authority or a protocol with equivalent guarantees.
- Offline work is bounded by an authenticated expiring capability snapshot and monotonic anti-rollback evidence. Reconnect uses causal receipts and explicit conflict states.
- A quorum of signatures under fixed membership is not Byzantine fault-tolerant consensus, membership reconfiguration or replicated state.

## 7. Protected profile: admission requirements

A runtime may advertise a protected profile only when all required authorities are present, durable where required, mutually bound and successfully self-tested. The gate must be closed and versioned, not a loose collection of booleans.

Minimum requirements:
1. durable principal proof authority, pre-enrolled trust roots and no bootstrap/client-label downgrade;
2. worker envelope required, exact skill-version qualification, signed reviewer authority and revocation re-check;
3. durable encrypted StateJournal and encrypted persistent memory, strict no-plaintext policy, external key authority and tested key recovery;
4. provider ledger mandatory for non-idempotent effects, stable operation IDs, provider receipt verification and proof-aware reconciliation;
5. independent semantic verifier with separately governed identity/trust roots and transition-bound attestations;
6. Recovery epoch fencing across every execution and commit path;
7. actual transport-level egress enforcement for each enabled network interface;
8. durable security audit with integrity/retention and an incident-response path;
9. offline/federation features disabled unless their anti-rollback, membership and reconciliation requirements are satisfied;
10. explicit capability manifest that disables unsupported operations rather than weakening the profile.

Missing dependency, failed self-test, stale trust root, invalid clock assumptions, key unavailability or partial startup must fail startup or produce an explicitly non-protected profile. Never silently downgrade.

## 8. Security posture and evidence

Security posture is a descriptive, point-in-time report, not a generic `secure=true`, attestation or certification.

Every field must state:
- exact runtime-observable meaning;
- whether it reports configuration, active enforcement, independent evidence or external attestation;
- default/absent behavior;
- evidence source and freshness;
- what it explicitly does not prove.

Do not infer a capability from a module import or interface presence. Do not mark KMS/HSM, OS egress, secure boot, distributed consensus, semantic verification, hardware-backed keys or production deployment as established without evidence from the corresponding external authority.

Every protected transition should emit a bounded evidence record containing transition ID, prior/current state, principal and authority identifiers, policy revision, operation and evidence digests, key/verifier versions, recovery epoch, decision reason and durable sequence. Secrets and raw sensitive payloads are excluded. Audit failure blocks protected commit unless an explicitly designed emergency policy applies.

## 9. Implementation sequence — parallel work, shared gates

The workstreams run concurrently but converge on the same lifecycle and acceptance suite.

- **S1 Identity & deployment:** complete proof-bound Android pairing; governed public-key enrollment; protected gateway profile; no static APK bootstrap secret.
- **S2 Authorization & execution:** canonical action/policy binding; worker envelopes; universal adapter inventory; sandbox and OS enforcement boundary.
- **S3 Key & data protection:** versioned authenticated envelope; historical decrypt policy; rotation/revocation/recovery; external KMS/HSM contract; strict encrypted persistence.
- **S4 Evidence & effects:** integrate provider proof bundle into ledger reconciliation; mandatory non-idempotent effect coverage; independent semantic verification; settlement state machine.
- **S5 Recovery & audit:** shared admission/epoch contract; crash-window tests; tamper-evident durable audit; incident quarantine and safe recovery.
- **S6 Network & device:** actual socket peer enforcement; DNS/redirect/proxy controls; per-device identity, secure boot/attestation and radio policy.
- **S7 Offline & federation:** rollback-resistant snapshots, durable encrypted outbox, causal reconciliation, membership governance and consensus fault tests.
- **S8 Assurance & governance:** signed reviewer authority, independent trust-root governance, threat-led red-team tests, policy revisions and deployment evidence.

Parallel work is accepted only when its output does not create a second authority or bypass another plane. Shared schemas, operation IDs, digest domains, policy revisions and recovery epochs must be reused.

## 10. Mandatory adversarial acceptance suite

At minimum, test:
- replayed, expired, wrong-audience, body-substituted and revoked principal proofs;
- same identity ID with replaced key; concurrent revoke vs authorize/dispatch/result admission;
- privilege escalation through malformed types, Unicode, oversized payloads, hostile subclasses and canonicalization collisions;
- key rotation while encrypt/decrypt operations race; old ciphertext decrypts only under its exact permitted historical key version; revoked key never silently falls back;
- crash at every boundary before/after provider dispatch, receipt creation, verification, state commit and memory update;
- provider receipt substitution, forged receipt, stale receipt, verifier collusion, task/effect digest mismatch and wrong recovery epoch;
- duplicate requests, idempotency-key collision, provider timeout after effect and retry under partition;
- DNS rebinding, IPv4/IPv6 normalization, redirect to unapproved peer, proxy change and socket-peer mismatch before any payload bytes;
- stale worker lease, stale recovery epoch, concurrent incident transition and process restart;
- SQLite rollback/corruption, audit chain truncation, missing key, disk full and partial write;
- offline snapshot rollback, replay, expiry, conflicting branches and reconnect race;
- federation equivocation, stale membership, partition, concurrent reconfiguration and minority-side commit attempts;
- resource exhaustion, cascading retries, fail-closed behavior and safe degradation.

A test passes only if it asserts both the denied/accepted decision and the absence of forbidden side effects/state mutation.

## 11. Current source-grounded status and open gaps

Implemented primitives exist, but the following are not yet established as a complete defense system:

- Android backend proof challenge exists; the Android client still needs secure per-installation key generation, authorized enrollment and signed challenge/session flow.
- Operational protected runtime checks for qualification, encrypted durable state, persistent encrypted memory and an independent-verifier callback; gateway principal-proof authority and deployment factory wiring are still separate integration work.
- `KeyLifecycle.use_decryption_key()` and `use_active_key()` scope key material to callbacks under lifecycle guards; legacy raw-resolver methods now deny export. Exact-version `revoke_version()`, guarded historical key use, version-2 authenticated envelopes and an explicit `KeyLifecycleKeyProvider` are implemented on the PR branch. The lifecycle adapter refuses raw key export through both versioned and legacy getters; key bytes are exposed only inside scoped encrypt/decrypt callbacks. `EncryptedRecordStore` persists `key_version`; `StateJournal` also carries it in its authenticated envelope metadata. Legacy version-1 envelopes remain readable only while their lifecycle key version is unambiguous. KMS/HSM custody, attestation, backup/recovery and migration of ambiguous legacy ciphertext remain separate gaps.
- Provider proof bundles now support independently attested `applied` and `not_applied` outcomes, and a late verified receipt can resolve an `indeterminate` attempt. Provider-specific settlement finality and external financial reconciliation remain separate gaps.
- Recovery has local durable and bounded concurrency primitives; distributed fencing and universal adapter coverage are not established.
- Egress adapter has a connected-peer authorization seam; every real platform transport has not been proven to enforce it.
- Federation has signed fixed-membership quorum evidence and durable vote journaling; it is not BFT consensus or membership governance.
- FINCH calibration mechanics exist; independently governed real-world datasets and operational drift authority are not established.
- Audit, KMS/HSM, secure boot, hardware-backed key attestation, OS firewall/radio enforcement, durable offline queue and production deployment attestation remain open.

The hosted/web deployment must not be described as protected merely because these primitives exist in the repository.

## 12. Definition of completion for this phase

The security foundation is considered integrated only when:
1. every enabled execution path traverses the same identity → authorization → admission → effect → evidence → commit contract;
2. protected profile startup verifies the actual durable authorities and fails closed if any are absent;
3. all non-idempotent external effects are ledgered and cannot be blindly replayed;
4. independent proof is cryptographically bound to the exact transition and is checked before commit;
5. keys, memory and state have tested rotation, revocation, backup and recovery semantics;
6. every enabled transport enforces peer policy at the actual socket/device boundary;
7. incident recovery fences stale work and preserves evidence across process/node failure;
8. adversarial tests cover crash windows, concurrency, compromise, partition, rollback and cross-plane bypass;
9. deployment posture is evidence-backed and does not overstate controls.

Only after these gates should higher-level features be enabled on top of the protected substrate. Feature work may continue in parallel when it strengthens or exercises these contracts, but it must not outrun the security baseline.
