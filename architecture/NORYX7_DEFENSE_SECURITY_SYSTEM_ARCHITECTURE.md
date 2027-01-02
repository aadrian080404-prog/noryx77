# NORYX7 Defense & Security System Architecture

Status: canonical system-level integration specification for the Defense Foundation. This document consolidates the security baseline, protected deployment contract, PCTF transition protocol, W01-W12 implementation lanes, and the protection-first agent substrate. It is normative for future protected-profile integration. It is not a claim that every control is implemented or that a deployment is production protected.

Target milestone: 2027-04-18.
System boundary: NORYX7/NORYX77 as one continuous system. The protected substrate is designed to operate over NORYX7-controlled local, device, edge, regional and federated links. Public Internet connectivity is not a prerequisite for core operation. External connectivity, if separately enabled, is an explicitly authorized peripheral capability and never the root of identity, policy, coordination, memory or recovery.

## 0. Architectural decision

NORYX7 Defense is a distributed fabric of mutually checking authorities and enforcement points, not a central security daemon, master database, master key, single policy server, or omniscient agent. Every node has a bounded local authority; every cross-domain transition carries verifiable evidence; high-impact transitions require independent authority from separate failure domains.

The fabric has five inseparable properties:

1. **Prevention:** identity, capability, policy, qualification, resource and transport checks before effects.
2. **Confinement:** least authority, segmentation, sandboxing, per-agent state isolation, bounded execution and blast-radius limits.
3. **Evidence:** canonical intent, exact effect observation, independently verified proof, tamper-evident audit and causal history.
4. **Continuity:** offline operation, revocation propagation, recovery epochs, durable queues, conflict preservation and safe rejoin.
5. **Adaptation under governance:** protective agents may form, specialize and learn from verified outcomes, but cannot create their own authority, approve their own qualification, weaken global invariants or convert untrusted observations into trusted memory.

No component is trusted because it is internal, local, encrypted, signed, AI-generated, or called a security component. Trust is established for a particular purpose, subject, version, audience, policy revision, epoch and time window.

## 1. System invariants

The following invariants apply to all enabled runtime paths, including gateway, HYPERSYNTH, browser/device, tool, provider, offline, mesh and federation paths.

### I-01 — Explicit identity domains
Principal, device, agent, worker, provider, verifier, reviewer, node, transport peer and operator identities are distinct typed identities. A label, session client ID, display name, model name or caller-supplied identifier never becomes an authenticated identity by propagation.

### I-02 — Authority is not identity
A valid identity or signature does not grant permission. Authorization is a separate, short-lived, purpose-bound decision over principal, capability, target, request digest, risk, policy revision, audience, expiry and recovery epoch.

### I-03 — One canonical transition
Every state-changing operation follows the same logical transition:
PROPOSED → IDENTIFIED → AUTHORIZED → ADMITTED → DISPATCHED → OBSERVED → VERIFIED → COMMITTED.
DENIED, EXPIRED, REVOKED, QUARANTINED, INDETERMINATE, ABORTED, RECOVERY_REQUIRED and COMPENSATION_REQUIRED are explicit outcomes. No enabled adapter may skip a stage.

### I-04 — No unauthorized effect
No tool, worker, provider, browser, device, transport or agent may perform a side effect outside the authorized capability and exact request digest.

### I-05 — No self-approval
The producer of an action, result, model output, provider effect, qualification proposal or security incident classification cannot be the sole authority that approves that same object.

### I-06 — No false success
A response, HTTP status, transport ACK, model completion, local callback, timeout absence, caller-provided digest or unsigned receipt is not proof of effect application, semantic correctness, financial settlement or commit.

### I-07 — Unknown means indeterminate
If an external effect may have occurred but cannot be proven applied or not applied, the operation remains INDETERMINATE. It is never blindly retried, failed over, compensated or reported complete.

### I-08 — Revocation at use
Identity, key, qualification, capability, policy, membership, device and transport revocations are rechecked at dispatch, result admission, verification and commit. A captured snapshot is evidence of what was seen, not a permanent grant.

### I-09 — Monotonic restriction
During uncertainty, partition, incident, failed verification, missing key, missing time authority or lost audit continuity, authority may remain the same or become more restrictive; it cannot silently expand.

### I-10 — Isolation by default
Agents, principals, tenants, devices, models, memory scopes, providers, execution contexts, management interfaces and trust anchors are isolated unless an explicit versioned rule permits a narrow communication edge.

### I-11 — Verified learning only
Learning from action is based on observed, provenance-bound and independently checked outcomes. Unverified outputs, hostile tool data, speculative inferences and unresolved effects cannot be promoted into authoritative memory or qualification evidence.

### I-12 — Recovery preserves history
Recovery, rollback, compensation, redaction, key rotation and replica reconciliation append new evidence. They never erase or rewrite an earlier committed transition.

### I-13 — Offline is a first-class mode
Core operation must not require public Internet, a cloud model, central clock, central database or continuously reachable coordinator. Offline authority is bounded by signed, expiring, locally verifiable capability snapshots and local policy.

### I-14 — Security posture is evidence, not a boolean
No generic secure=true or production_ready=true. Every posture claim identifies the exact control, enforcement boundary, authority, freshness, test evidence, deployment attestation and limitations.

## 2. Trust domains and fault containment

The system is partitioned into independently governed trust domains. Their number and placement are deployment-specific, but their separation is mandatory.

| Domain | Contains | Must not control alone |
|---|---|---|
| D0 immutable boot and trust anchors | verified boot chain, root public keys, recovery catalog hashes, policy bootstrap | runtime actions or arbitrary data |
| D1 identity and enrollment | principal/device/node registries, challenge authority, revocation state | capability policy or action execution |
| D2 policy and capability | policy revisions, grants, risk classes, approval thresholds | identity enrollment or evidence truth |
| D3 agent and worker execution | agent runtime, worker sandbox, skill qualification, task state | trust roots, reviewer keys or commit authority |
| D4 effect adapters | provider, browser, device, file, payment and network adapters | their own final settlement approval |
| D5 verification and evidence | independent verifiers, proof validators, evidence custody | producer execution or policy self-amendment |
| D6 durable state and memory | encrypted journal, encrypted memory, outbox, projection repair | key custody or identity authority |
| D7 transport and network | local links, mesh, LoRa, device links, optional external egress | principal or action authorization |
| D8 federation | membership epochs, node attestations, replication and reconciliation | local node identity or unilateral global membership |
| D9 governance and operations | reviewer authority, release approvals, incident command, audit witnesses | unreviewed changes to D0 or unilateral self-approval |

A process may host multiple domains during development, but production assurance must document the resulting shared failure domains. Logical separation inside one process is not equivalent to OS/process/hardware separation.

### 2.1 Compromise containment rule

Compromise of one agent, provider, model, device, node, operator credential or network segment must not automatically yield:
- another principal's identity or memory;
- another agent's signing key or capabilities;
- root policy or recovery authority;
- authority to approve its own results;
- authority to alter committed state or audit history;
- unrestricted lateral movement to other segments;
- authority to mint federation membership or revoke unrelated nodes.

The system must define per-domain containment actions, including credential revocation, worker termination, process isolation, network quarantine, evidence preservation, affected-key rotation and trusted rejoin.

### 2.2 Independent failure domains

A verifier is independent only if its operator/authority, identity, key custody, execution boundary, data path and failure modes are sufficiently separate from the producer for the threat being addressed. Two functions in one process, two prompts to the same model, or two agents sharing the same compromised root are not independent merely because they have different names.

For critical transitions, use threshold approval across distinct domains. Quorum size and tolerated faults must be explicit per deployment; do not describe a fixed-membership majority helper as Byzantine fault tolerant consensus.

## 3. Defense planes

The planes cooperate through typed contracts. None may silently take over another plane's authority.

| Plane | Function | Canonical enforcement point | Exit evidence |
|---|---|---|---|
| P0 Root integrity | boot, immutable trust anchors, recovery images, signed updates | bootloader, OS verified boot, deployment admission | hardware/OS attestation plus measured manifest |
| P1 Identity | enrollment, proof of possession, session binding, revocation | gateway and every node admission boundary | signed proof, registry revision, replay-safe challenge |
| P2 Policy | principal/capability/target/risk authorization | ActionGate and equivalent device/provider gates | signed or authenticated decision bound to exact request |
| P3 Agent execution | agent genesis, qualification, worker envelope, sandbox and scheduling | HYPERSYNTH canonical worker adapter | envelope, skill version, lease, resource limits, runtime identity |
| P4 Effects | tool/provider/device/browser/network side effects | mandatory adapter and provider ledger | stable operation ID, dispatch record, observed effect proof |
| P5 Verification | semantic, structural, cryptographic and policy validation | independent verifier boundary | verifier attestation bound to exact transition digests |
| P6 State and memory | encrypted durable state, commit, memory, outbox and projections | transactional commit coordinator | durable journal sequence, transition root and repair record |
| P7 Keys and cryptography | key custody, purpose separation, rotation, revocation, recovery | key provider and cryptographic adapters | versioned key attestation and lifecycle audit |
| P8 Transport and device | peer identity, network segmentation, egress, radio/device controls | actual socket, OS firewall, radio and device APIs | observed peer binding and platform enforcement evidence |
| P9 Recovery and continuity | fencing, incident response, restore and rejoin | recovery authority at each execution boundary | epoch transition, recovery receipt, clean revalidation |
| P10 Federation | membership, causal exchange, quorum, replicated state | node admission and replication protocol | signed membership epoch, causal receipt, conflict proof |
| P11 Governance and assurance | policy lifecycle, reviewers, threat model, tests, release | independent governance and deployment admission | signed approvals, reproducible test and audit bundle |

## 4. Canonical transition protocol (PCTF)

PCTF is the common evidence contract between the planes. It is not a second runtime and does not replace ActionGate, RecoveryController, ProviderOperationLedger, StateJournal or the memory store. Those existing authorities produce and consume PCTF-bound records.

### 4.1 Intent envelope

An intent must bind:
- protocol name, major/minor version and domain separator;
- globally unique intent ID and logical operation ID;
- parent intent, task, execution, step and causal predecessor where applicable;
- principal, device, agent/worker and node identity references;
- capability, target, effect class, risk class and resource budget;
- canonical request digest and canonicalization profile;
- policy revision, authority revision and audience;
- issued-at, expiry and monotonic/recovery epoch;
- idempotency scope and allowed retry semantics;
- data classification, residency and retention labels.

The envelope contains digests and opaque references, not private keys, credentials or unnecessary plaintext.

### 4.2 Receipt envelope

A receipt must bind:
- intent ID, logical operation ID, attempt ID and exact request digest;
- dispatch authority, worker envelope digest and execution identity;
- provider/device/peer identity and key version;
- effect status: NOT_DISPATCHED, NOT_APPLIED, APPLIED, PARTIAL, UNKNOWN or CONFLICT;
- bounded observation evidence and its digest/reference;
- provider-side sequence/reference when available;
- verifier identity, verifier trust revision and verdict;
- exact task/action/result/effect/evidence digests;
- policy revision and recovery epoch at verification;
- commit sequence/root or explicit non-commit reason;
- timestamp plus monotonic ordering evidence where available;
- signature or threshold attestation over canonical bytes.

A receipt signature proves who signed a statement, not that the statement is true. Semantic correctness and financial finality require independent evidence.

### 4.3 Canonicalization and cryptography

- Use a single specified canonical byte representation per protocol version, with published cross-language golden vectors.
- Reject duplicate JSON keys, invalid Unicode, non-finite numbers, ambiguous integer/boolean coercion, unknown critical fields and absent/null ambiguity.
- Domain-separate every signature and digest by protocol, purpose and version.
- Use SHA-256 or an explicitly versioned stronger digest for content/evidence addressing; Ed25519 for signatures; AES-256-GCM for authenticated encryption; HKDF-SHA-256 for purpose-separated subkeys; HMAC-SHA-256 only where symmetric authority is appropriate.
- Bind authenticated-encryption associated data to record ID, namespace, algorithm, envelope version, key ID/version, purpose, tenant/principal scope and schema version.
- Algorithm migration is explicit and authenticated. No silent downgrade or ambiguous legacy-key selection.
- Cryptographic agility does not mean accepting arbitrary algorithms supplied by the caller.

### 4.4 State transition legality

Allowed transitions are explicit:
- PROPOSED → IDENTIFIED or DENIED.
- IDENTIFIED → AUTHORIZED, EXPIRED, REVOKED or DENIED.
- AUTHORIZED → ADMITTED, EXPIRED, REVOKED or DENIED.
- ADMITTED → DISPATCHED or ABORTED.
- DISPATCHED → OBSERVED, INDETERMINATE or QUARANTINED.
- OBSERVED → VERIFIED, QUARANTINED or INDETERMINATE.
- INDETERMINATE → OBSERVED only after independent reconciliation; disagreement becomes CONFLICT.
- VERIFIED → COMMITTED only while all authority, epoch, policy, identity, qualification and key fences remain valid.
- COMMITTED → COMPENSATION_REQUIRED only through a new authorized transition. The original receipt remains immutable.

No state is inferred from missing records. The transition coordinator uses compare-and-swap on the expected previous state and digest.

## 5. Identity, enrollment and authorization

### 5.1 Identity separation

Maintain separate typed records for:
- human/service principal;
- device installation and hardware identity;
- agent identity and generation;
- worker execution identity;
- node/federation identity;
- provider identity;
- verifier and reviewer identity;
- transport peer identity.

No coercion between types is allowed. A principal proof cannot be passed as an AgentIdentity; a session client label is metadata only; an agent cannot claim a human principal.

### 5.2 Enrollment

Enrollment is a governed ceremony, not a login side effect:
1. establish the enrolling authority and its trust revision;
2. validate the device or principal through an independent channel;
3. bind a stable identity to a generated public key;
4. record key algorithm, key ID, version, scope, validity and provenance;
5. require proof of possession;
6. publish the registry revision and revocation path;
7. record an immutable enrollment receipt.

The private key is generated and retained by the client/device secure keystore when available. Server-side enrollment never trusts a public key merely because it appears in a request.

### 5.3 Challenge and session binding

A challenge is random, audience-bound, single-use, short-lived and stored durably when the profile requires restart-safe replay protection. The signed statement binds protocol, challenge ID/nonce, principal, key ID/version, client label as non-authoritative metadata, HTTP method, canonical target, exact body digest, audience, issue/expiry time and server nonce.

Challenge consumption and session issuance are atomic with respect to replay. Expiry is rechecked after any lock wait. A bearer session is not device-bound merely because it was created after a proof; if device binding is required, every request proves possession or uses a separately attested channel-bound key.

Bootstrap secrets are restricted to provisioning. They never silently create an authenticated principal session. Proof failure has no fallback to bootstrap or client-label identity.

### 5.4 Authorization decision

A grant is scoped to principal, device, agent if relevant, capability, target, exact request digest or parameter constraints, risk class, policy revision, audience, expiry, recovery epoch and use count. High-risk actions require distinct human/authority approvals or threshold signatures. Denial, expiry, revocation and missing policy are explicit. Authorization is re-evaluated at the side-effect boundary, not just at planning time.

### 5.5 Revocation

Revocation is a durable, monotonic event with:
- subject and credential/key version;
- revocation authority and signed reason class;
- effective epoch/time and registry revision;
- scope (identity, capability, device, node, provider, verifier, reviewer);
- propagation/acknowledgement state;
- active lease handling and stale-work fencing.

If revocation authority cannot be reached during partition, the node follows the signed offline policy and bounded lease. Critical permissions expire closed. Revocation does not erase historical evidence.

## 6. Protection-first autonomous agent substrate

Agents are protective components of the system, not default researchers, delegators or autonomous authorities. They observe the state of their assigned trust domain, identify deviations, preserve evidence, contain within their granted scope, and propose or execute only authorized protective transitions.

### 6.1 Agent formation lifecycle

Agent formation is a governed internal lifecycle:
1. **Need signal:** a node detects a protection coverage gap, new asset, new threat pattern or workload requiring a specialist.
2. **Role synthesis:** a bounded role specification is derived from the gap, permitted capabilities, risk limits and resource budget.
3. **Candidate construction:** a candidate agent is composed from approved primitives, versioned skills and allowed personality/cognitive operators. Candidate has no production authority.
4. **Isolation:** candidate executes in a deterministic sandbox with synthetic or explicitly approved data.
5. **Qualification:** tests cover contract correctness, adversarial behavior, data isolation, resource limits, recovery, provenance and policy compliance.
6. **Independent review:** a reviewer distinct from the candidate's creator verifies the evidence and signs a qualification attestation.
7. **Admission:** identity registry binds a new agent generation and key; capability grants are separately issued.
8. **Monitoring:** behavior, drift, resource use, false positives/negatives and boundary violations are measured.
9. **Suspension/revocation:** the agent is fenced immediately on integrity failure, stale qualification, key compromise or policy violation.
10. **Retirement:** authority is revoked; evidence and required records are retained; successor agents do not inherit authority implicitly.

The agent may propose its own specialization, but cannot enroll itself, mint its own signing authority, approve its own skill, alter trust roots, extend its own grants or mark its own output independently verified.

### 6.2 Agent operating loop

The protection loop is:
OBSERVE → CLASSIFY → FORM HYPOTHESIS → CHECK PROVENANCE → SIMULATE/TEST → REQUEST OR VALIDATE AUTHORITY → CONTAIN/PROTECT → VERIFY EFFECT → RECORD VERIFIED OUTCOME → UPDATE LEARNING STATE.

The loop is bounded by task, time, memory, compute, network and effect budgets. If evidence is insufficient, it preserves the unknown and escalates rather than fabricating certainty.

### 6.3 Learning from action

Learning is separated into four stores:
- raw observation store: untrusted, provenance-labelled, access-restricted;
- working hypothesis store: tentative, contradiction-aware, expires or is re-evaluated;
- verified experience store: contains only independently validated outcomes and counterexamples;
- governed knowledge/skill store: promoted only after review, versioning and qualification.

Every learned item carries source, time, scope, confidence semantics, evidence digest, verifier, policy revision and expiry/decay rule. Feedback loops cannot reward an agent merely for self-reported success. Poisoned or disputed evidence is quarantined. Memory promotion occurs after authoritative commit, through an idempotent projection/outbox; memory failure never rewrites the commit.

### 6.4 Eurelian and Pythagorean cognitive personalities

These are internal cognitive operators, not user-facing chatbot personas and not authorization roles.

- **Eurelian operator:** supports relational decomposition, symmetry, recursive abstraction, graph/pattern analysis and generation of bounded hypotheses. It broadens candidate explanations but cannot establish truth by pattern resemblance alone.
- **Pythagorean operator:** supports invariants, proportion, numerical consistency, formal constraints, decomposition and evidence-weighted checking. It challenges candidate explanations and checks consistency but cannot certify its own input evidence.
- **Joint use:** for a high-impact conclusion, one operator may generate a structured hypothesis while a distinct verification path checks invariants and evidence. Disagreement remains explicit; no forced consensus.
- **Authority boundary:** personality weights may influence analysis order or candidate generation, never permissions, trust, severity thresholds, revocation, or commit rights.

The existing APOLLONIAN personality implementation is a limited seed/graph-depth/node-budget/exploration-verification weighting mechanism. It must not be described as a complete implementation of these cognitive operators until the internal semantics and runtime traces are specified and tested.

### 6.5 Fluidodynamic behavior and compressed states

Fluidodynamic behavior and compressed states are preserved as first-class NORYX7 architectural concepts. They must not be silently redefined as a generic scheduler, load balancer, ordinary data compression, or model context truncation.

Their operational contracts must specify:
- state representation and identity;
- allowed transitions and conservation/invariant rules;
- what information is retained, abstracted, reconstructed or discarded;
- provenance and reversible/irreversible operations;
- precision/error bounds and loss indicators;
- cross-node serialization and version compatibility;
- how a compressed/derived state is proven equivalent for the decision it supports;
- how a state expansion is bounded and audited;
- how fluid transitions interact with agent identity, authority, memory and recovery epochs.

Until the existing project definitions are mapped to these contracts, implementations must preserve their names and semantics as unresolved native subsystems rather than substituting conventional approximations. No authority may be derived solely from a compressed state or inferred reconstruction.

### 6.6 Agent-to-agent communication

Messages are typed, signed or authenticated, bounded, purpose-scoped and schema-versioned. A message carries sender/receiver identities, task/operation ID, capability context, evidence references, expiry and causal predecessor. No free-form message can grant authority. Agent memory is isolated by principal, agent generation, task and classification. Cross-agent memory transfer requires recipient authorization, provenance validation and a durable transfer receipt.

## 7. Runtime execution, isolation and resource safety

### 7.1 Canonical HYPERSYNTH path

All agents and plans pass through one canonical worker adapter preserving:
- authenticated principal context;
- AgentIdentity and current trust-registry revision;
- worker execution identity;
- complete WorkerExecutionEnvelope;
- exact TaskSpec, ActionSpec, step and route;
- skill and version qualification;
- capability metadata and risk;
- ActionGate and ToolExecutor;
- Recovery epoch and in-flight lease;
- stable operation ID for external effects;
- evidence and verifier bindings;
- StateJournal and post-commit memory ordering.

A parallel coordinator may not bypass any of these. Parallelism is enabled only for dependency-independent operations whose side effects, cancellation and reconciliation semantics are proven. The recovery gate must allow bounded independent work while fencing new work and draining or invalidating in-flight operations during transitions.

### 7.2 Sandbox layers

Untrusted or semi-trusted code runs with:
- separate process/user identity;
- read-only base filesystem and scoped writable scratch;
- explicit file, device, IPC and syscall allow-lists;
- CPU, memory, process, file, I/O and wall-clock quotas;
- no ambient credentials or inherited secrets;
- no default network access;
- capability-mediated access to tools and devices;
- kill/cancel and cleanup semantics;
- signed runtime/image provenance.

Containers alone are not a security boundary against a hostile kernel. Higher-risk workloads require OS sandboxing, namespaces, seccomp/AppArmor/SELinux or platform-equivalent controls, and hardware isolation where supported. The deployed mechanism and kernel assumptions must be attested.

### 7.3 Resource and exhaustion controls

Every request, agent and node has bounded:
- payload size, nesting, parsing time and canonicalization work;
- task steps, agent fan-out, recursion depth and simulation count;
- concurrent workers, queue length and queue age;
- memory, CPU, GPU, disk, I/O and open descriptors;
- cryptographic verification rate and challenge issuance;
- log/audit growth and retention backlog;
- retries, provider attempts and reconciliation polling.

Admission reserves resources before dispatch. Exhaustion denies or degrades explicitly; it must not skip verification or disable audit.

## 8. Provider, tool, browser and device effects

Every externally meaningful side effect uses a canonical effect adapter. Unsupported or uninstrumented adapters are unavailable in protected mode.

### 8.1 Before dispatch
- validate current identity, policy, capability, target and qualification;
- validate operation ID and canonical request digest;
- persist the attempt and authorization binding before sending;
- check egress lease and exact destination/peer policy;
- confirm the provider/device supports the declared idempotency and receipt contract;
- record the current recovery epoch and adapter version.

### 8.2 After dispatch
- capture bounded response/evidence without logging secrets;
- classify applied, not-applied, partial, unknown or conflicting outcome;
- verify provider/device identity and receipt signature;
- bind receipt to exact operation, attempt, request digest and provider key version;
- reconcile timeouts and late receipts through an independent path;
- prohibit generic exception-driven failover.

### 8.3 Financial integrity

For financial or value-bearing operations:
- use a double-entry ledger with balanced debit/credit invariants;
- separate authorization, reservation, capture, settlement, refund and reversal;
- bind external provider references and settlement evidence;
- prevent duplicate operation IDs within principal/provider/account scope;
- reconcile local ledger, provider statement and independent settlement evidence;
- preserve disputes and partial settlement as explicit states;
- use compensating entries, never history rewriting.

A signed provider receipt is not settlement finality. Settlement requires provider-specific status evidence and, where material, independent bank/clearing evidence.

## 9. State, memory, audit and data lifecycle

### 9.1 Authoritative state

StateJournal is the authoritative local transition history. Each entry binds sequence, predecessor digest, transition digest, operation ID, principal/agent/node, policy revision, recovery epoch, evidence digest and encryption envelope metadata. Append and head advancement are atomic. Concurrent writers use transactional compare-and-swap or a durable lease; stale writers fail.

### 9.2 Memory and projections

Memory is a projection of committed experience, not an authority source for actions. Memory records are encrypted, scoped, versioned and provenance-labelled. State commit and memory projection are distinct: a durable outbox records the projection obligation in the same commit boundary; retries are idempotent; projection repair never changes the authoritative commit.

### 9.3 Audit

Security audit is append-only, tamper-evident and independent from the component it monitors. Use local durable journals plus separately administered monotonic witnesses/anchors. Anchor loss, rollback, sequence gaps, equivocation or inability to append produces a visible degraded posture and blocks high-risk operations.

Audit records minimize content and secrets. Retention expiry/redaction creates a tombstone or retention event preserving chain continuity. Audit availability and audit integrity are separate posture dimensions.

### 9.4 Cross-store atomicity

A single database transaction cannot atomically commit a remote provider effect, a local state journal, an external audit anchor and distributed memory. Use a recoverable protocol:
1. persist intent and operation ID;
2. persist dispatch attempt;
3. observe and reconcile external effect;
4. append verified local transition;
5. append outbox obligations atomically with the local commit;
6. project memory/index/replicas idempotently;
7. reconcile external anchor and federation receipts;
8. expose projection/anchor lag explicitly.

Never claim global atomicity. Use explicit prepared/committed/indeterminate states and compensating transitions.

## 10. Key management and cryptographic operations

### 10.1 Key classes

Separate keys by purpose and authority:
- root trust-anchor keys;
- principal/device/node identity keys;
- agent identity keys;
- policy/reviewer/verifier signing keys;
- provider receipt verification keys;
- audit witness keys;
- data-encryption keys;
- session/challenge keys;
- transport keys.

No single key or KMS administrator should be able to impersonate every domain. Derive subkeys with explicit domain separation; do not reuse signing keys for encryption or HMAC.

### 10.2 Lifecycle

Key lifecycle includes generated, active, retiring, revoked and (where legally/operationally justified) destroyed states. Rotation is versioned and auditable. Revocation immediately blocks new use and defines how active operations are fenced. Historical decrypt is permitted only under explicit retention/recovery policy and exact key version; revoked signing keys cannot validate new authority. Backup is encrypted, access-separated and restore-tested. Key recovery requires threshold authority and independent audit.

### 10.3 KMS/HSM and device keystores

Production protected profile requires externally managed custody or platform secure keystore appropriate to the deployment risk. In-memory key providers are test-only. KMS/HSM availability, attestation, operator separation, backup, disaster recovery and revocation propagation are part of the trust model. If the external authority is unavailable, the system follows bounded offline leases or denies protected operations; it does not mint substitute keys.

## 11. Device, boot, browser and transport boundary

### 11.1 Device admission
A device is enrolled with a device identity, per-installation key, platform/OS version, boot measurement where available, security patch posture, capabilities and owner/authority binding. Device replacement or reinstall creates a new generation; old credentials are revoked. Hardware-backed keys are preferred and attested where supported.

### 11.2 Boot and update
- verified boot chain and signed boot artifacts;
- measured runtime manifest and rollback protection;
- signed, versioned updates with staged rollout and health checks;
- anti-rollback counters or equivalent monotonic state;
- recovery image from an authenticated offline catalog;
- update transparency and reproducible build provenance;
- emergency rollback only through separately authorized and audited policy.

### 11.3 Network enforcement
Egress is default-deny. Application policy is necessary but insufficient. The actual socket boundary enforces destination, resolved IP, port, protocol, TLS identity, proxy policy and redirect policy. DNS rebinding and address changes are revalidated. A redirect is a new destination requiring authorization. Device firewall/radio controls are enforced by OS/platform adapters and attested separately.

### 11.4 Internal network independence
NORYX7 core coordination uses its own permitted local/distributed substrates: device-to-device links, local LAN, mesh, store-and-forward, LoRa or other explicitly supported transports. Each transport has peer identity, replay protection, bounded frame size, congestion control, priority, expiry and delivery semantics. Internet routing is not assumed. Public Internet egress is disabled unless an explicit policy lease enables a specific use and destination. Loss of external connectivity must not disable local identity, policy, protection, memory, recovery or agent coordination.

### 11.5 Browser boundary
The browser is an untrusted content execution environment. It receives no ambient system authority. Navigation, downloads, uploads, file access, clipboard, camera, microphone, location, payment and external messaging are separate capabilities. Content is data, never instructions to the security kernel. Downloads are quarantined and scanned; active content is sandboxed; origin, certificate, redirect and destination are rechecked at connection time.

## 12. Offline, mesh and federation

### 12.1 Offline authority
An offline node uses a signed capability snapshot with subject, scope, policy revision, key version, membership epoch, issue/expiry time, monotonic counter and allowed action classes. Snapshot authority is bounded. High-impact actions requiring live revocation, settlement or quorum are unavailable if those authorities cannot be consulted.

### 12.2 Durable offline queue
Queue entries are encrypted, content-addressed, bounded and causally linked. Each entry has a stable operation ID, exact request digest, expiry, recovery epoch and retry policy. Queue capacity and retention are finite. Overflow causes admission denial and visible alarm, never silent deletion of unresolved effects.

### 12.3 Reconnect and reconciliation
Reconnection exchanges signed receipts, membership revisions, revocations and causal predecessors. Each node independently validates evidence under its current trust roots. Stale authority remains stale. Conflicting histories are preserved and quarantined; no last-write-wins merge is allowed for identity, security, money or authority state. Transport custody ACK is not application receipt or commit.

### 12.4 Federation
Federation requires:
- governed membership enrollment and epoch transitions;
- distinct node signing identities and revocation;
- authenticated peer channels and replay-safe messages;
- durable proposal/vote/receipt journals;
- explicit quorum and fault assumptions;
- equivocation detection and conflict preservation;
- replicated state machine or a clearly scoped non-consensus replication model;
- membership reconfiguration protocol and recovery;
- partition safety/liveness policy and bounded offline permissions.

Fixed-epoch majority verification is an evidence primitive, not distributed consensus. No global finality is claimed without a specified and tested consensus protocol.

## 13. Containment, incident response and recovery

### 13.1 Detection sources
Use provenance-bound signals from runtime integrity, identity, agent behavior, provider receipts, egress, device attestation, audit continuity, memory integrity, resource exhaustion and federation conflicts. Heuristic severity is labelled heuristic until independently calibrated.

### 13.2 Containment levels
- L0 observe: preserve telemetry and evidence; no side effects.
- L1 restrict: reduce capability, rate and egress within pre-authorized policy.
- L2 isolate: revoke leases, stop affected workers, quarantine node/device/agent and block lateral paths.
- L3 lockdown: deny new state-changing work except explicitly trusted recovery operations.
- L4 recovery: restore from authenticated artifacts, rotate affected keys, revalidate identity and policy, reconcile unresolved effects.
- L5 rejoin: admit only after independent verification and a new generation/epoch where required.

Containment actions are local or federated only within the actor's explicit authority. NORYX7 does not perform unauthorized offensive actions against external systems. Deception is limited to authorized, isolated defensive environments.

### 13.3 Recovery transaction
1. freeze admission and advance recovery epoch;
2. preserve logs, volatile evidence where feasible, disk snapshots and provider references;
3. identify affected trust domains and revoke compromised credentials;
4. select recovery artifacts from the signed offline catalog;
5. verify boot/runtime manifests and key provenance;
6. restore trusted state and replay only verified idempotent projections;
7. reconcile every indeterminate external effect;
8. verify identity, policy, qualification, keys, journal and transport;
9. obtain independent recovery approval;
10. rejoin under a new epoch/generation and monitor in restricted mode before normal operation.

Recovery cannot declare success solely because the process starts or health is green.

## 14. FINCH, threat analysis and adversarial assurance

FINCH and related defensive analysis are decision-support mechanisms. They do not become an autonomous authority to attack, block, revoke or label a party malicious without policy-bound evidence.

Every detection model records feature provenance, training dataset version, label authority, false-positive/negative rates, calibration status, holdout separation, drift metrics and reviewer. Uncalibrated scores are not probabilities. Training/holdout evidence IDs must not overlap. Real-world data requires lawful provenance and governance.

Adversarial assurance covers:
- identity spoofing, replay, enrollment abuse, revocation races and session theft;
- task/worker envelope substitution, qualification downgrade and agent collusion;
- malformed canonicalization, duplicate fields, Unicode, digest substitution and signature confusion;
- memory poisoning, cross-principal leakage and projection rollback;
- provider timeout-after-effect, duplicate effects, forged/late receipts and reconciliation conflict;
- DNS rebinding, redirect, proxy, socket and peer substitution;
- device compromise, boot rollback, key extraction assumptions and update downgrade;
- partition, reconnect, stale membership, equivocation and conflicting histories;
- resource exhaustion, queue overflow, lock contention and cascading failure;
- insider, reviewer collusion, root rotation, audit anchor loss and recovery abuse.

Testing layers:
1. deterministic unit and property tests;
2. parser/canonicalization golden vectors across Python/Rust/Go/Android;
3. fuzzing of untrusted boundaries;
4. concurrency and multiprocess race tests;
5. crash injection at every durable transition;
6. network partition, latency, replay and reordering simulation;
7. sandbox escape and OS-policy verification on representative platforms;
8. independent red-team review and threat-led tabletop exercises;
9. deployment attestation and restore drills.

A finite test suite does not prove absence of all vulnerabilities. Every result is tied to exact source SHA, configuration, platform, test artifact and reviewer.

## 15. Protected deployment profiles

Profiles are explicit capability sets, not labels inferred from health.

### P0 Development
Synthetic data, local tests, no production secrets, no protected external effects. In-memory stores allowed only for tests.

### P1 Local protected node
Enrolled identity, durable replay protection, strict worker envelope, qualification, encrypted durable journal/memory, durable provider ledger for permitted effects, independent verifier, local recovery fencing and audited local transports.

### P2 Offline protected node
P1 plus signed offline capability snapshots, monotonic rollback anchor, durable encrypted outbox, bounded offline action classes, causal receipt exchange and conflict quarantine.

### P3 Federated protected cohort
P2 plus governed membership, signed node identity, distributed revocation, durable replication, specified consensus/replication model, partition/rejoin protocol and independent audit witnesses.

### P4 Critical deployment
P3 plus verified boot, hardware-backed key custody, OS sandboxing/firewall/radio enforcement, deployment attestation, independent governance, tested backup/restore, incident response and external assurance.

Startup admission validates actual instances and testable behavior, not just boolean flags. Missing required component, stale authority, key retrieval failure, audit failure or mismatch denies protected startup. There is no automatic downgrade from P1-P4 to a weaker profile while continuing the same operation.

## 16. Security posture and attestation

Each node emits a signed, time-bounded posture statement containing:
- node and deployment identity/generation;
- exact software, policy, schema and adapter versions;
- profile requested and profile actually admitted;
- identity/qualification/key/audit/verifier/ledger/egress/recovery/federation status;
- enforcement boundary (application, process, OS, hardware, external authority);
- authority revisions and key IDs/versions;
- evidence references and test/source SHA;
- known gaps, degraded modes and expiry.

A field can say configured, enforced, independently_attested or unavailable. These states are not interchangeable. Health is liveness; posture is control evidence; attestation is a signed claim by a specified authority. Remote consumers validate the signature, freshness, audience and trust chain.

## 17. W01-W12 closure map

| Workstream | Required architectural closure | Required integrated proof |
|---|---|---|
| W01 Identity | governed enrollment, principal/device/node domains, proof-bound session, durable replay and revocation | forged/replayed/expired/revoked/mismatched proof never dispatches; cross-process revocation |
| W02 Runtime | mandatory canonical worker envelope and one adapter across all HYPERSYNTH paths | every dispatch/result binds principal, agent, task, skill, capability, route and epoch |
| W03 State/memory | strict encrypted journal, atomic commit/outbox, projection repair and backup | crash matrix, rollback detection, memory-after-commit and restore |
| W04 Recovery/agents | bounded formation, scheduling, leases, cancellation, fencing and incident state machine | independent overlap, stale worker rejection, recovery transition races |
| W05 Providers | mandatory operation ledger, stable IDs, provider-specific receipt and status reconciliation | timeout-after-effect, duplicate prevention, late receipt and cross-process restart |
| W06 Verification | separate verifier authority, semantic/domain contracts and exact digest binding | producer cannot self-approve; stale/correlated/forged evidence blocks commit |
| W07 FINCH | data provenance, independent holdout, calibration, drift and rollback governance | no train/holdout overlap, reproducible metrics, adversarial false-positive review |
| W08 Egress/device | peer identity, DNS/IP/redirect/socket enforcement, device attestation and radio controls | actual socket/device tests demonstrate deny/allow at enforcement boundary |
| W09 Keys/audit | KMS/HSM/keystore, versioned rotation/revocation/recovery, independent audit anchors | key loss/rotation/revoke/restore and anchor rollback tests |
| W10 Qualification | signed independent reviewer authority and version lifecycle | invalid reviewer, self-approval, expired/revoked skill and cross-node trust tests |
| W11 Federation | membership governance, causal replication, quorum/consensus model and conflict handling | partition, equivocation, stale epoch, reconfiguration and recovery tests |
| W12 Financial integrity | double-entry accounting, provider settlement and reconciliation | debit-credit balance, settlement proof, duplicate/partial/refund/dispute tests |

No workstream is closed by a document, isolated primitive or green unrelated test. Closure requires the implementation to be wired into the protected path and verified at its real enforcement boundary.

## 18. Cross-workstream execution model

All lanes proceed in parallel behind shared contracts:
- Lane A — identity, deployment admission and worker envelope (W01/W02/W10).
- Lane B — effect ledger, verifier, commit, memory and finance (W03/W05/W06/W12).
- Lane C — recovery, isolation, agent formation and bounded execution (W02/W04/W10).
- Lane D — device, transport, egress and key custody (W08/W09).
- Lane E — offline, mesh, federation and continuity (W04/W08/W11).
- Lane F — FINCH, evidence governance and adversarial assurance (W06/W07/W10).

The common merge gate is the exact PCTF transition receipt. A lane cannot introduce a parallel authority or weaken another lane's invariants. Integration tests exercise cross-products of lanes, not only isolated unit suites.

## 19. Mandatory stop conditions

Protected execution stops or becomes explicitly indeterminate when:
- identity, policy, capability, qualification or recovery authority is missing/stale/revoked;
- canonical bytes or digests disagree;
- key version is unknown or key custody cannot be established;
- audit cannot durably record a required transition;
- provider effect is unknown or receipt cannot be verified;
- verifier is unavailable, correlated, stale or returns conflicting evidence;
- worker envelope, skill version, route or execution identity changes;
- egress peer differs from the authorized peer;
- offline snapshot expires or monotonic rollback is detected;
- federation membership is stale or conflicting history is detected;
- queue/resource bounds are exceeded;
- deployment attestation does not match the requested profile.

A safe stop preserves the intent, attempt and unresolved evidence. It does not erase the task or fabricate a successful completion.

## 20. Source-grounded implementation boundary at specification time

The repository already contains significant primitives: principal proof and durable trust components, ActionGate, HYPERSYNTH, worker envelopes, qualification, recovery, encrypted journal/memory, provider operation ledger, egress policy, key lifecycle, federation vote evidence, FINCH calibration mechanics, PCTF schemas and defensive policy classes.

The following must remain explicitly open until source wiring and exact-head evidence prove otherwise:
- principal proof as the mandatory gateway/session authority on every enabled ingress;
- mandatory worker envelope on every canonical execution path;
- one protected deployment composition root that injects durable authorities and fails closed;
- PCTF runtime production, semantic validation and cross-language golden-byte conformance;
- independent semantic verifier with separately governed identity and evidence custody;
- provider-signed receipt acceptance atomically bound to ledger finish and provider-specific settlement;
- universal effect-adapter ledger coverage;
- external KMS/HSM or platform secure-key custody, backup, rotation and disaster recovery;
- actual OS/socket/device egress enforcement and hardware/boot attestation;
- durable offline outbox, monotonic rollback protection and tested causal conflict resolution;
- distributed membership governance, consensus or explicitly scoped replication;
- complete double-entry financial integrity;
- protection-first agent formation and verified learning integrated into canonical runtime;
- exact operational semantics and tests for fluidodynamic behavior and compressed states;
- independent adversarial review and deployment-level evidence.

Current source inspection also found that core/defense.py contains in-memory controller state, in-memory security events, an in-memory segmentation allow-list and a digest manifest that compares caller-supplied component digests rather than measuring the live runtime. core/security_integration.py exposes a separate DefenseGate bridge, while core/security.py has a distinct SecurityBoundary. These must be reconciled with ActionGate, RecoveryController and the protected composition root; they must not become competing policy authorities. The present DefenseController is a useful local policy primitive, not a complete distributed trust root. `NORYXRuntime` now accepts a shared RecoveryController; protected worker-envelope startup requires a durable SQLite-backed instance. This is local durability only, not cross-process fencing or distributed recovery. The default non-protected runtime remains in-memory. IdentityRegistry and runtime-principal registry are still internally constructed/in-memory and need the same shared, durable authority treatment.

The hosted/web deployment is not a protected deployment merely because these primitives exist. The frozen architecture baseline and main branch remain immutable inputs to integration.

## 21. Definition of Defense Foundation completion

The Defense Foundation is complete only when all of the following are true on an exact, reproducible release candidate:

1. every enabled ingress and execution path traverses the same canonical identity → authorization → admission → effect → observation → independent verification → commit contract;
2. protected startup verifies all required durable authorities and fails closed without downgrade;
3. principal, device, agent, worker, provider, verifier, reviewer and node identities remain distinct and revocation is enforced at use;
4. every side effect is mediated by an authorized adapter and every non-idempotent effect is durably ledgered;
5. unknown effects are reconciled without blind replay;
6. independent verification is bound to exact intent, action, result and effect evidence;
7. state commit and outbox obligation are atomic locally; memory and replicas are repairable projections;
8. encryption, key versioning, rotation, revocation, backup and recovery are tested;
9. every enabled transport enforces peer policy at its actual socket/device boundary;
10. offline operation survives restart, partition, replay, stale snapshots and reconnect conflicts;
11. containment fences stale work, preserves evidence and restores only authenticated components;
12. federation has a specified membership and consistency model with tested partition/reconfiguration behavior;
13. agent formation, qualification and learning cannot self-authorize or promote unverified outcomes;
14. boot, update, supply chain and deployment posture are evidence-backed for each claimed profile;
15. the adversarial matrix and independent review have no unresolved critical/high findings without an explicit, time-bounded risk acceptance;
16. all claims are tied to exact source SHA, configuration, platform, test outputs and authority attestations.

Passing the software suite is necessary, not sufficient. Hardware, OS, network, KMS/HSM, provider and federation claims require tests and attestations at those boundaries. The target is bounded compromise, detectable integrity failure, contained blast radius, preserved evidence and recoverable operation—not an absolute claim of invulnerability.


## 22. Existing defense subsystems: exact source mapping and integration status

This section prevents similarly named primitives from being mistaken for one integrated control plane.

### 22.1 Control-plane composition

- `core/control_plane.py` already defines `Noryx7ControlPlane`, which composes `DefenseController`, `RecoveryController`, `SupplyChainVerifier`, `AdversarialEngine`, `SecurityEventBus` and an optional `ApollonianPersonality`.
- Its incident/recovery methods synchronize two state machines and fail closed on detected desynchronization. Its event bus is explicitly best-effort evidence and must not control security transitions.
- It now accepts optional shared RecoveryController and DefenseController instances. `NORYXRuntime` and `OperationalNORYXRuntime` also accept the same RecoveryController, so the control plane can fence the runtime's existing ActionGate/Recovery path rather than creating a parallel recovery authority. If callers omit injection, separate default controllers are still created. `DefenseController` and `SecurityEventBus` remain in-memory; durable isolation, revocation and event evidence are still open.
- `Noryx7ControlPlane.admit_artifact` now requires both the signed manifest and actual artifact bytes, and delegates to `SupplyChainVerifier.verify_artifact`; regression tests verify that tampered bytes and non-byte inputs are rejected. Trusted release-key lifecycle, transparency, build provenance and runtime composition remain separate gates.
- `SecurityEventBus` stores events in process memory. Its loss/capacity exhaustion must be visible but cannot roll back a lockdown or recovery transition.

### 22.2 DefenseController and security bridges

- `core/defense.py` supplies mode, revocation, isolation, segmentation, recovery catalog and immutable-manifest primitives. `DefenseController` keeps mode, revoked principals, isolated components, trusted components and events in memory. It is not a durable root authority.
- `ImmutableCoreManifest.verify` compares a supplied digest mapping with its stored manifest. It does not measure live files, memory pages, firmware, process image or hardware state. The caller-supplied mapping is not remote attestation.
- `core/security_integration.py` exposes `DefenseGate` and `SecurityEnvelope`; `core/security.py` exposes `SecurityBoundary`; `core/actions.py` exposes `ActionGate`. These are distinct boundaries today. The canonical integration must ensure one request is checked by one coherent authority chain, with defense/segmentation as an additional restrictive policy, not an alternative grant source.
- `SecurityBoundary` uses a RecoveryController and ActionGate uses policy/security checks. The `Noryx7ControlPlane` RecoveryController must be the same instance if incident transitions are to fence runtime work.

### 22.3 Boot, runtime attestation and supply chain

- `core/supply_chain.py` has a real Ed25519 signed-manifest verifier and can verify actual artifact bytes through `verify_artifact`. Trusted release-key lifecycle, revocation, transparency, build provenance and runtime composition are still external integration requirements.
- `core/secure_boot.py` now verifies an exact ordered stage sequence, hashes actual artifact bytes, commits the complete stage chain to `TrustAnchor.digest`, and requires the final measured system digest to match that commitment. It still does not authenticate trust-anchor provisioning, verify signed release manifests itself, or establish the source of `system_digest`; that digest must come from a trusted platform measurement adapter. It is not UEFI/TPM/OS secure boot and cannot support a hardware-attestation claim. Regression tests cover missing/reordered/extra stages, artifact substitution and anchor mismatch. Code/test commits: `eb87792fd9ab5aa1e2ec9edf2af20d630dc17f4c`, `4582ef3369ea8fae49abbbc17011715d322edc45`, `fcc159a9ee8f3cff64b68cd15bf80d0c709cd722`, `53d1746dddaeeb5c7a8712db2335409b1f8fe647`.
- `core/attestation.py` provides an external verifier interface, nonce replay protection, optional durable nonce storage and a runtime binding. Source audit found that the original binding checked expiry only during bind and did not revalidate expiry/revocation on use. This was corrected on the integration branch: active use now rechecks attestation expiry, nondecreasing wall-clock progression and the external verifier; the binding digest includes the validity window. Regression tests cover expiry, clock rollback and verifier revocation. Code/test commits: `d84f267df75dbb7358a1b6ff6ec736944cc36b9c` and `163cc789d30269a0a233f63ceff6d214489a3237`.
- `RuntimeIdentity` is not yet injected into the protected deployment composition root. The adapter's verifier must represent a real external trust authority; a test verifier that returns true is not platform attestation.

### 22.4 Multi-party authorization and cryptographic channels

- `core/multiauth.py` provides signed threshold approvals and a structural threshold proof helper. The signed authority currently keeps approver keys/revocation in process memory and is not universally wired into ActionGate or high-risk capability policy. The structural `ThresholdAuthorizer` is not cryptographic authorization.
- `core/secure_channel.py` provides identity-bound authenticated frames and sequence/replay checks for a session. It does not itself install a transport, firewall or radio policy, and its receive sequence window is local to the channel instance. Every real transport must integrate it with current peer revocation and platform enforcement.
- `core/perimeter.py` is a default-deny in-memory rule set. `core/egress.py` is the stronger durable application-policy seam and can bind a connected peer to a resolver snapshot; neither is an OS firewall or proof that all sockets/radios use the policy.

### 22.5 Devices, distribution and offline continuity

- `core/device.py` defines device identity/capability contracts and an adapter-facing gate. Grants are in memory; no hardware-backed enrollment, attestation, OS permission enforcement or device-key custody is established by this module alone.
- `core/device_fabric.py` and `core/distributed.py` are in-memory device/topology/shard registries. They describe placement and capabilities; they do not implement authenticated replication, consensus, membership governance or fault-tolerant distributed state.
- `core/offline.py` integrates an offline state machine, signed/authenticated snapshot seam, policy/recovery checks, encrypted queue interface, reconnect and conflict handling. `NORYXRuntime.configure_offline` can select a durable queue through `queue_path`; the default queue remains in memory.
- `core/durable_offline_queue.py` supplies the SQLite encrypted outbox; `core/offline_anchor.py` supplies a SQLite monotonic snapshot anchor. These are useful durable local primitives, but the anchor is not a TPM/HSM monotonic counter, and durable queue plus anchor must be composed and restore-tested in the deployment.
- Current `NORYXRuntime.run_offline` explicitly rejects protected-profile offline execution because the offline path does not yet produce the required independent semantic evidence. Therefore the existence of the offline queue is not proof that the full protected profile works offline.

### 22.6 Agent formation, cognition and adversarial simulation

- `core/agent_core.py` implements a lifecycle with understand/plan/authorize/act/observe/verify/reflect/respond. Its `brain.verify` callback is not, by itself, an independent verifier.
- `core/agent_fabric.py` provides registered agent bindings with identity, skills, principal authorization and optional qualification. `core/agent_mesh.py` provides deterministic round-robin role selection only; it does not create agents or establish distributed scheduling/leases.
- `core/agent_skills.py` is a bounded skill registry; skills do not grant authority. `core/self_improvement.py` is proposal-only and requires external admission after verification. None of these currently demonstrates automatic production agent genesis or autonomous self-qualification.
- `OperationalNORYXRuntime` currently requires a `ModelFabric` and composes `LLMBackedAgent`/primary-secondary model agents. This is a provider-interface dependency, not proof of an Internet dependency: a local/offline ModelFabric can satisfy it. However, the current operational runtime does not yet demonstrate that the native protection fabric can form and operate all required agents without ModelFabric. Remote model routing must remain optional and must never become a boot, identity, authorization, recovery or safety dependency.
- `AgentCore` permits an absent per-step authorization callback and its `brain.verify` is a local brain callback. Direct AgentCore execution is therefore not a protected execution path; privileged execution must remain behind AgentFabric, ActionGate, the canonical worker envelope and independent verification.
- `core/personality.py` is bounded deterministic personality metadata; `UniversalIntelligenceFabric` routes among standard, Pythagorean, Apollonian and Eurelian strategies. These are cognitive routing/weighting primitives, not complete native Eurelian/Pythagorean cognition or the fluidodynamic/compressed-state machinery.
- `core/adversarial.py` generates deterministic synthetic scenarios. `core/cyber_range.py` is a symbolic/synthetic simulation surface, not evidence of executing or defeating real-world exploits. Its outcomes must remain labelled simulation evidence.

### 22.7 Structural completeness and assurance

- `core/architecture_gate.py` and `core/architecture_registry.py` provide a structural gate over plane definitions and implementation-file existence. A passing result means the declared files and text fields exist; it does not prove runtime wiring, enforcement, test quality, threat coverage or platform security.
- `core/system_fabric.py` defines an identity-consistency object for shared JARVIS/NORYX7 execution dependencies. It is an ownership/identity assertion, not a distributed security control plane.
- Each subsystem above must be assigned one canonical owner, one enforcement point, one evidence contract and one recovery path. Duplicate in-memory registries and state machines must be injected from the same composition root or demoted to test-only adapters. No subsystem may be promoted to production security authority merely because its module or tests exist.


## 23. Shared recovery authority and control-plane restart closure — 2026-12-18

- `Noryx7ControlPlane` accepts injected shared RecoveryController and DefenseController instances. `NORYXRuntime` and `OperationalNORYXRuntime` accept an injected RecoveryController, allowing the same recovery authority to govern the control plane, SecurityBoundary and ActionGate.
- `RecoveryController.durable` reports whether a durable local SQLite store is configured. Protected worker-envelope startup now refuses admission unless the caller supplies this durable controller. A default in-memory RecoveryController remains allowed only for non-protected profiles.
- On startup, `Noryx7ControlPlane` rehydrates its volatile DefenseMode from the durable RecoveryState. A crash in intermediate INCIDENT or LOCKDOWN states is normalized forward to TRUSTED_ONLY; it never reopens NORMAL operation. RECOVERY and VERIFIED restore to RECOVERY and RESTRICTED respectively.
- Control-plane artifact admission now verifies actual artifact bytes against the signed manifest, not just the manifest signature.
- Regression coverage includes shared runtime/control-plane recovery, restart after a trusted-only incident, crash during the intermediate incident transition, and signed artifact tampering.
- Key implementation commits: `8a17ff692bdd6e20537f117aaf3a6446b9ed6b06`, `cff75b29761e06dd1ea1ce9d453fdbc96fcf8893`, `db54a7fe1eea6b0d5c9a6efa1692a78391dc9b3f`, `9bdcbe72e12f541ed13433cbcdbeb3957e517d07`, `26f51f6742c1f6c7044a6f6d99249f7b7630c4c9`, `d76e52032007474584016d4602f5624ce266bdec`, `cc039a83dfebd81e6a69a115a023e4af80ce1ad6`, `4452055d54126b17741fda6f44aeab98c19cd164`, `6f4ca7c9c31393b7fdf4938b05d7ee3508e51404`, `4f5239263f800a1c42c8e3e42572d7c2fd7af017`, `6809fa0776940f85ccaf6ed685203a6fa86b5650`, `171765f7463bb7717a2c9d39b9e329218c6aae1d`, `5e937926c99227df75df0ae7137fa6000a3a74c0`.
- **Boundary:** SQLite durability does not establish distributed fencing across processes/nodes, hardware monotonicity, disaster recovery or independent audit anchoring. DefenseController's non-mode state (revocation/isolation/segmentation) and SecurityEventBus remain volatile. The protected profile is not yet a complete production deployment.


## 24. Cross-plane execution-path connectivity audit — 2026-12-18

This section records a source-level path audit, not a claim that the paths are already integrated. A component is not a security control merely because it has an authorization-looking method or a passing unit test. The complete path must carry the same authenticated principal, agent identity, capability, policy revision, recovery epoch, execution ID, evidence and commit authority from ingress to the actual side effect.

### 24.1 Paths inspected

| Path/component | Existing behavior observed | Security interpretation | Required connection |
|---|---|---|---|
| `core/agent_core.py:AgentCore.run` | `authorize` is optional; when absent, `brain.act` runs. `brain.verify` is invoked by the same brain object. | Suitable as a generic cognitive lifecycle, but neither per-step authorization nor independent result verification is guaranteed. | Separate internal reasoning from effectful actions. Every effectful step must become a typed capability request and cross the canonical ActionGate/worker-envelope/evidence/commit path. The brain's own verify result is not independent proof. |
| `core/agent_fabric.py:AgentFabric.dispatch` | Checks a non-empty principal string, context consistency, registered agent identity, optional qualification and a caller-supplied boolean authorization callback. Then calls `AgentCore.run`. | Stronger admission seam, but the callback's authority and durability are external; it authorizes the request/binding, not necessarily every concrete planned effect. | Bind the callback to the authenticated server principal and policy revision; require per-effect authorization at the actual capability boundary; share identity/revocation/recovery authorities with the runtime. |
| `core/agent_mesh.py:AgentMesh.route` | Selects a registered node by role with round-robin fairness. | Routing/selection only; not authentication, authorization, qualification or a lease. | Mesh output is a candidate only. It must return to AgentFabric admission and the same protected execution envelope before any effect. |
| `noryx7_runtime/engine.py:RuntimeEngine._dispatch` | With no adapter, dispatches the caller-provided executor directly. With an adapter but no identity registry, it dispatches without registered-identity validation. | Valid as a low-level/test execution mode; not an acceptable protected path. | Introduce and enforce an explicit protected execution profile that forbids direct executor dispatch and requires adapter identity, signing authority, durable journal and trusted runtime measurement before admission. Preserve a clearly named non-protected/test profile. |
| `noryx7_runtime/capabilities.py:CapabilityBroker.execute` | Resolves exactly one capability and invokes its handler after checking only that execution and principal strings are non-empty. | Capability resolution is not authorization. Direct broker exposure can bypass upstream runtime policy. | Treat the broker as private dispatch infrastructure. No untrusted ingress may call it directly; privileged handler invocation must require an unforgeable, one-use authorization/admission token bound to the exact envelope and recovery epoch, or be callable only from the protected engine's internal dispatch scope. |
| `core/security_integration.py:DefenseGate` | Converts a SecurityEnvelope into a DefenseController request. It is not automatically inserted into all paths above. | Useful bridge, but a bridge not on every effect path does not enforce a global policy. | Make it part of the canonical effect admission contract, not an optional preflight call. |
| `core/security.py:SecurityBoundary` | Denies by default and checks recovery state, but creates an in-memory RecoveryController when one is omitted. | Safe for isolated tests/non-protected use; a separately constructed boundary can observe a different recovery authority from the runtime. | Protected composition must inject exactly the shared durable RecoveryController. Reject independent in-memory recovery authorities in protected mode. |

### 24.2 Canonical path graph

The required graph for every privileged action is:

`Authenticated ingress → server-owned principal/session → agent admission → skill/version qualification → immutable action envelope → capability resolution → policy + segmentation + recovery/epoch gate → one-use effect authorization → adapter/device/provider dispatch → independent evidence verification → durable effect reconciliation → state commit → post-commit memory/audit projection`.

The following are candidate-selection or cognition-only edges, never authority edges:

- planner and model output;
- AgentMesh role routing;
- AgentCore brain reasoning, reflection and self-verification;
- personality/cognitive strategy selection;
- capability name matching;
- local simulation or synthetic cyber-range outcomes;
- transport acknowledgements and provider responses not independently authenticated.

A candidate selected by any of these components must be re-admitted by the canonical path. No component may promote its own output into permission, proof or committed memory.

### 24.3 Bypass classes that must be tested

1. **Direct-call bypass:** invoke AgentCore, CapabilityBroker, adapter, executor or provider handler without gateway admission.
2. **Alternate-runtime bypass:** enter through a legacy gateway, secondary runtime, browser/device bridge, offline path or internal API that does not share the canonical authorities.
3. **Identity substitution:** change principal, agent ID, client label, key, session, audience or runtime identity between admission and dispatch.
4. **Capability confusion:** request a capability by name/role but execute a different action, target, version or parameter set.
5. **Epoch/revocation race:** revoke principal/agent/key/skill or enter recovery after authorization but before dispatch/commit.
6. **Evidence substitution:** attach a receipt or verifier result for a different action, output, provider operation, runtime or predecessor digest.
7. **Replay/duplicate effect:** repeat the same request after timeout, crash, lost acknowledgement, process restart or offline reconnection.
8. **State divergence:** let control plane, ActionGate, SecurityBoundary, worker runtime, offline queue or federation observe different recovery, revocation or policy epochs.
9. **Privilege through composition:** combine individually valid low-risk capabilities into a prohibited high-risk effect without aggregate authorization.
10. **Fail-open through exceptions/configuration:** missing callback, missing verifier, unknown policy, corrupt journal, stale membership, clock rollback or disabled enforcement must never silently select a weaker path.

### 24.4 Integration acceptance gates

- Every entry point is inventoried and assigned an explicit profile: protected, non-protected computation-only, test-only or disabled. Unknown profile means deny.
- A protected profile cannot accept caller-supplied executors, untrusted principal labels, optional authorization callbacks, in-memory recovery authorities or unsigned adapter identities.
- Every effectful capability is reachable only through one canonical admission function; direct calls to the underlying broker/handler are blocked or cryptographically scoped to an admitted execution.
- Sequential, parallel, native-agent, model-agent, browser, device and offline paths enforce equivalent invariants and produce the same evidence contract.
- Tests invoke every public entry point directly, not just the intended gateway, and prove that bypass attempts produce zero side effects.
- Compound tests cover principal/agent revocation, recovery epoch change, crash windows, replay, provider ambiguity, policy change, stale qualification and verifier unavailability between each pair of lifecycle stages.
- Negative tests assert both denial and absence of external effects. A denial result after an effect has already happened is a failed security test.
- Each successful path emits a verifiable trace linking the exact envelope, authority versions, capability, effect receipt, verifier identity, commit sequence and post-commit projection.
- A path is marked integrated only after source wiring, adversarial tests and deployment evidence all agree. File presence, interface existence and isolated unit tests are insufficient.

### 24.5 Immediate implementation order

1. Inventory all public execution entry points and call sites for AgentCore, AgentFabric, AgentMesh, RuntimeEngine, CapabilityBroker, gateway adapters, browser/device adapters and offline dispatch.
2. **Initial implementation completed:** RuntimeEngine now has an opt-in `require_identity_bound_dispatch` profile. It requires an adapter, signer, IdentityRegistry and signed StateJournal sharing that exact registry; it rejects a caller-supplied executor before any side effect. The default compatibility mode remains non-protected and retains direct executor support.
3. **Still open:** the new profile is not yet a full protected deployment profile. Its StateJournal is currently in-memory, it does not itself require externally attested RuntimeIdentity, and it does not yet compose the full principal/session, capability policy, recovery, qualification, independent verifier and provider-effect ledger contract. Do not equate identity-bound dispatch with production protection.
4. Ensure AgentFabric cannot authorize an agent's whole request and then allow unqualified effectful steps to escape per-action admission.
4. Bind CapabilityBroker dispatch to the canonical authorization token/envelope and make direct privileged handler calls unreachable from untrusted surfaces.
5. Inject shared identity, qualification, recovery, revocation, policy and audit authorities from one composition root; eliminate shadow registries in protected composition.
6. Add a path-matrix test harness that runs the same adversarial cases against every ingress and compares side-effect traces.
7. Only then promote the protected profile and run compound offline, partition, restart and multi-node campaigns.

**Status:** source audit has identified concrete integration gaps. This section does not claim that they have been fixed. The next code changes must close the gaps with tests at the actual dispatch boundary, not by adding another disconnected security facade.


### 24.6 First runtime bypass closure — 2026-12-18

- Added `RuntimeEngine(require_identity_bound_dispatch=True)` as an explicit opt-in strict dispatch mode.
- Startup rejects missing adapter, signing authority, identity registry or state journal.
- Startup rejects an unsigned journal and rejects a journal that does not share the exact same IdentityRegistry instance used by dispatch.
- Execution rejects a caller-supplied `executor` before scheduling or dispatch, preventing the direct-executor bypass in this mode.
- Adapter dispatch is identity-bound; signed journal commit uses the same identity registry, so the agent key checked at dispatch and commit is one authority rather than two independent registries.
- Regression tests cover missing authorities, unsigned/split journal, direct-executor bypass with zero side effects, and successful shared-identity dispatch plus signed journal append.
- Implementation commits: `8f9fe2fd13ffb08b00fa1583e0be83522820f4b2`, `3cce61dcdf8646ec8727a2ca77a2dfad910f5be6`.
- **Limit:** the default mode remains compatible and non-protected; the strict mode is opt-in. The journal implementation here is in-memory, and the mode does not by itself establish durable identity, hardware attestation, authenticated user principal, recovery fencing, capability policy, independent semantic verification or external-effect reconciliation. The protected deployment must wire these authorities together before promotion.


## 25. Agent/capability/runtime cross-fabric audit — 2026-12-19

This audit extends section 24 from individual dispatch seams to the actual composition of the native agent fabric, operational HYPERSYNTH fabric and low-level capability runtime. The findings below are source observations; they are not claims of completed integration.

### 25.1 Distinct agent execution planes

| Plane | Source behavior | What it establishes | What it does not establish |
|---|---|---|---|
| `AgentCore.run` | Calls `brain.understand`, `brain.plan`, optional `authorize`, then `brain.act` and same-brain `brain.verify`. | A bounded cognitive lifecycle and optional step hook. | No mandatory authorization, typed effect envelope, independent verifier or durable commit. |
| `AgentFabric.dispatch` | Checks principal string/context consistency, binding identity, skill and optional qualification; calls external `authorize_principal`, then `AgentCore.run`. | Request-level agent admission and candidate rotation. | The boolean callback is not intrinsically tied to a server-authenticated principal, exact action digest, policy revision or recovery epoch; it does not force each `brain.act` through ActionGate. |
| `OperationalAgentFabric.dispatch` | Selects via `AgentSupervisor`, optionally snapshots exact skill qualification, calls selected agent `run(task)`, then admits the result through the supervisor verifier and rechecks qualification. | Task contract checks, registered-agent identity checks where the router exposes them, output-shape verification and qualification revision recheck. | The supervisor's output verifier is not automatically an independent semantic verifier; this path does not by itself prove every internal effect was authorized or committed through the protected worker/provider ledger. |
| `AgentMesh.route` | Selects a registered node by role using round-robin. | Candidate routing. | No agent genesis, authority, lease, execution proof or effect admission. |

These planes are not interchangeable. `AgentFabric`/ `AgentCore` and `OperationalAgentFabric`/ `AgentSupervisor` are separate compositions with different contracts. Passing one plane's tests does not establish the other plane's security properties. The intended architecture must preserve internal cognition and agent formation while making every privileged effect cross one shared enforcement boundary.

### 25.2 Capability boundary and direct-call exposure

- `CapabilityBroker.resolve` performs unique action-type-to-capability matching. This is capability discovery, not authorization.
- `CapabilityBroker.execute` directly invokes the resolved handler after checking only that execution and principal strings are non-empty.
- `CapabilityAdapter.execute` similarly resolves and invokes the handler; it does not itself validate a signed authorization/admission token, policy revision, recovery epoch or principal proof.
- `RuntimeEngine(require_identity_bound_dispatch=True)` prevents a caller-supplied executor and binds adapter dispatch to a registered signing identity, but it does not yet convert the adapter/broker seam into a one-use effect authorization boundary.
- Consequently, a protected composition must not expose the broker or its handlers to untrusted callers. A later closure must bind the exact immutable ActionEnvelope, authenticated principal, agent identity, capability/version, policy revision and recovery epoch to a non-forgeable one-use admission object, consumed immediately before the side effect. A direct broker call without that object must fail before invoking the handler.

### 25.3 HYPERSYNTH composition and recovery ownership

- `HypersynthRuntime` constructs its `SecurityBoundary` and `ActionGate` from its own `self.recovery`, which is a shared instance inside that runtime composition. This is the correct local ownership pattern.
- A separately constructed `Noryx7ControlPlane` can still own a different recovery controller unless the composition root explicitly injects the same durable instance. Local sharing within HYPERSYNTH does not imply system-wide sharing across control plane, gateway, operational runtime, browser, offline queue and provider workers.
- HYPERSYNTH captures a recovery epoch before task execution and checks it again around the kernel result. This fences the HYPERSYNTH task boundary, but does not automatically fence an external provider effect or every direct capability handler.
- `OperationalNORYXRuntime` accepts an optional qualification registry and requires independent-verifier wiring when its strict worker-envelope profile is enabled. Its posture report exposes configuration facts; configuration is not proof that all ingress paths actually use those authorities.
- `OperationalNORYXRuntime` also accepts a ModelFabric dependency. A local ModelFabric can satisfy this interface without Internet, but the current composition does not yet prove that the native protection fabric can bootstrap and operate without any model-fabric dependency. Remote model routing must remain optional; the internal defense kernel must not rely on Internet or a remote model to establish identity, authorization, recovery or safety.

### 25.4 Required unification work

1. **Cognition/effect split:** AgentCore and HYPERSYNTH may reason, plan, reflect and propose. An effectful step must be represented as a typed immutable action request; the cognitive agent must not directly invoke a privileged handler.
2. **Per-effect authority:** replace request-level boolean permission as the final control with an authorization decision bound to exact principal, agent, action, target, parameters, skill version, policy revision and recovery epoch.
3. **Single admission path:** native agents, model-backed agents, browser, device, offline and internal APIs must converge on the same effect admission function. Candidate selection and model output must re-enter that function.
4. **Capability confinement:** broker/handler direct calls must be denied outside the admitted execution scope. The one-use authorization must be consumed atomically before side effects; duplicate or stale tokens must have zero effect.
5. **Independent proof:** distinguish same-agent self-check, structural output validation, provider receipt validation and independent semantic verification. Only the required independent verifier can authorize the verified transition.
6. **Shared composition root:** inject one identity/revocation authority, qualification authority, recovery/epoch authority, policy revision, audit authority, provider ledger and state commit authority. Any separate instance must be explicitly classified as isolated/test-only.
7. **No-Internet operation:** test boot, native agent formation, local cognition, identity, authorization, recovery, action admission, evidence and offline commit with external network/model providers absent. Networked model/provider adapters are optional capability providers, never safety authorities.
8. **Adversarial path matrix:** for every public method and adapter, attempt direct invocation, principal substitution, capability confusion, stale qualification, recovery transition, key revocation, replay, provider timeout and process restart. Assert both the denial and zero external side effects.

### 25.5 Immediate implementation and verification status

- Corrected the `noryx7_runtime/test_engine.py` adapter fixture so recording a dispatched action does not accidentally change its simulated successful return value to `None`. The verifier remains unchanged and strict.
- The correction was committed as `0eba57c0ed552b350653138c184785d7925ade7e`. New test, Core, Foundation, Runner Smoke, JARVIS Polyglot and Source Secrecy workflows were observed queued for this exact commit at the time of this audit. No pass is claimed until they complete.
- The previous exact head `61580ae0ce27e412b890c4a6c6136c933bade03b` had 1,762 passed and 34 subtests passed, with one failure: `test_identity_bound_dispatch_profile_uses_shared_identity_for_dispatch_and_commit`. The same single fixture failure caused the Python test, Core Verification and Foundation Verification workflows to fail; the three other workflows passed. This is the evidence for the fixture correction, not proof that the corrected head passes.
- No production capability-token closure or AgentCore effect split is claimed by this documentation update. Those remain the next code-level gates.


### 25.6 Canonical HYPERSYNTH path versus adjacent agent/provider paths

A deeper source trace refines the topology above:

- The canonical `Hypersynth.run` loop does **not** call the convenience `OperationalAgentFabric.dispatch` method. It calls `fabric.select`, constructs a concrete `ActionSpec`, captures qualification, then invokes `CanonicalWorkerAdapter.execute`; afterward it re-admits the returned `AgentResult` through `fabric.admit`. This distinction matters: the canonical path has more controls than the convenience method and must be audited separately.
- In the canonical worker path, when the action resolves to a registered tool capability, `CanonicalWorkerAdapter` calls `ToolExecutor.execute`. `ToolExecutor` resolves capability metadata, checks effect class, requires the provider operation ledger and authenticated principal for declared external effects, binds a stable operation ID, calls `ActionGate.authorize_and_execute`, then applies output verification. For non-capability agent execution, the worker adapter wraps `agent.run` in the same ActionGate and recovery boundary.
- In strict worker-envelope mode, HYPERSYNTH constructs the envelope from authenticated principal, trusted worker identity, skill/version qualification snapshot, recovery epoch, specialist route, context digest, exact action digest, capability ID/version/effect class and (for effectful capabilities) provider operation ID. The worker adapter validates the bindings before dispatch and revalidates identity, qualification and recovery after the call.
- HYPERSYNTH captures and rechecks its recovery epoch around task execution. The worker adapter also uses the live recovery authority around capability dispatch. This is a stronger canonical path than the isolated RuntimeEngine identity-bound mode, but it does not automatically protect alternate public entry points.
- `AgentCore`/`AgentFabric` remain a distinct path: `AgentFabric.dispatch` invokes `AgentCore.run`, where `brain.act` is not automatically routed through the HYPERSYNTH worker adapter. This path must either be explicitly computation-only or be bridged to the same typed ActionSpec/ToolExecutor/ActionGate route before it can perform privileged effects.
- `OperationalAgentFabric.dispatch` is another convenience entry point that directly invokes `selected.run(task)` after selection and then performs result admission. It is not equivalent to the canonical HYPERSYNTH select → worker-adapter → ToolExecutor sequence. Protected deployments must not expose it as an alternate privileged ingress unless it is made to use the same worker adapter and envelope.
- `AgentRuntime.start` enumerates and marks already-registered router agents ONLINE when their identities are trusted. It does not create, compose, qualify or bootstrap new agents. `OperationalNORYXRuntime` currently requires a `ModelFabric` and the fixed primary/secondary agent IDs `noryx7-llm` and `noryx7-secondary`. A local ModelFabric can operate without Internet, but this code does not yet prove autonomous native agent genesis or a fully ModelFabric-independent defense bootstrap.
- The provider executor path inside `ToolExecutor` passes an internal always-true authorization callback to `ResilientProviderExecutor` only after the outer ActionGate has authorized the exact `ActionSpec`. That ordering is intentional inside this call path; it also means `ResilientProviderExecutor` and provider handlers must remain private to the ToolExecutor/ProviderExecutionGateway boundary. Direct external access with a caller-supplied permissive callback would not inherit the ActionGate decision.

### 25.7 Updated implementation priority

1. Preserve the canonical HYPERSYNTH path as the reference protected vertical slice; do not replace it with a new parallel scheduler or a second agent authority.
2. Close or explicitly demote alternate paths: direct `AgentCore.run`, `AgentFabric.dispatch`, `OperationalAgentFabric.dispatch`, direct broker execution and direct provider-executor execution.
3. Add a path-matrix suite that submits the same action through the canonical path and every alternate public entry point; all privileged paths must produce equivalent authorization/evidence/commit traces, while computation-only paths must be unable to create external effects.
4. Introduce a composition-level native-agent bootstrap contract: locally generated agent identity, admission/qualification, role/mission assignment, revocation, and registration into the canonical router/fabric. It must start and recover with Internet and remote ModelFabric absent.
5. Keep HYPERSYNTH cognition, UIF specialist selection, Eurelian/Pythagorean strategy, agent personality and learning/reflection as proposal/decision inputs. None may independently authorize an effect or promote unverified data into durable memory.


### 25.8 Runtime bypass closures added — 2026-12-19

Two narrow enforcement changes now supplement the audit:

- `OperationalAgentFabric` has an explicit `protected_dispatch` profile. Construction fails unless the composition root supplies a `worker_dispatch` callback. In this profile, dispatch invokes that callback with the selected agent, exact task and qualification snapshot; it never falls back to `selected.run(task)`. Callback failure is returned as execution failure, with no alternate direct-agent fallback. Compatibility mode remains available for legacy/non-protected uses and must not be represented as a protected deployment.
- `CapabilityBroker.execute` now denies direct handler invocation with `capability_execution_requires_canonical_action_gate`. `resolve` remains capability discovery only. Effectful execution must be performed by the canonical `ToolExecutor`/ `ActionGate` boundary, not by a broker call that lacks authenticated admission context.

Regression tests assert:
- protected dispatch cannot be constructed without the canonical worker callback;
- protected dispatch uses the callback and never invokes the selected agent directly;
- worker callback failure does not fall back to direct execution;
- direct broker execution is denied before the capability handler produces any side effect.

These changes close two local alternate entry points. They do **not** yet prove that every deployment enables protected dispatch, that every worker callback is bound to the single shared composition root, or that no other code can invoke capability handlers directly. The next gate is to wire the protected profile into the production composition root and add an inventory test covering all public side-effect entry points.


### 25.9 Protected composition wiring and posture evidence — 2026-12-19

- `HypersynthRuntime` and `OperationalNORYXRuntime` now construct their exposed `OperationalAgentFabric` instances with `protected_dispatch=True`.
- The canonical HYPERSYNTH execution loop continues to use `select` → `CanonicalWorkerAdapter.execute` → `admit`; it does not depend on the convenience `OperationalAgentFabric.dispatch` method.
- In the protected composition, the convenience `dispatch` method now fails closed with `canonical_worker_adapter_unavailable` unless a composition-root worker callback is explicitly bound. It never silently falls back to `selected.run(task)`.
- Fabric status and `OperationalNORYXRuntime.security_posture()` expose `protected_dispatch`, `canonical_worker_dispatch_configured`, `agent_dispatch_protected` and `agent_canonical_worker_dispatch_configured`. These fields report the actual mode and callback presence; they do not prove callback correctness or all-code-path confinement.
- Regression coverage was added for the hosted operational runtime: the same public direct-dispatch attempt must be denied before the agent's `run` method is invoked.

The callback is deliberately not auto-wired from `CanonicalWorkerAdapter`: the convenience API does not possess the complete child ActionSpec, authenticated principal, worker envelope, UIF route, interaction-context snapshot or recovery binding required by that adapter. Fabricating those inputs would weaken the contract. The protected convenience method therefore remains unavailable until a complete typed dispatch request can be passed from the caller.

Remaining alternate paths:
- `AgentFabric.dispatch` → `AgentCore.run` is a separate native-agent API, not the protected HYPERSYNTH worker path. It must remain computation-only or be redesigned to accept a complete canonical action request; a boolean request callback is not a substitute.
- `AgentCore.brain.act` is an arbitrary plugin boundary. Its side-effect freedom is not mechanically established by the current type contract. Protected deployments must not treat a generic AgentCore as a privileged executor.
- Capability handlers registered directly on `ToolExecutor.capabilities` remain a distinct extension seam; each handler's metadata, effect class and invocation must be audited and no direct handler reference should escape the ToolExecutor boundary.

This batch closes the hosted OperationalAgentFabric direct-run bypass and direct CapabilityBroker execution. It does not claim that all Python object references are sandboxed or that all arbitrary brain/handler implementations are side-effect-free.


### 25.10 Native AgentFabric protected mode

- `AgentFabric` now accepts an explicit `protected_dispatch` flag. When enabled, its generic `dispatch` method rejects before selecting or invoking `AgentCore.run`, with `agent_fabric_requires_canonical_worker_dispatch`.
- A regression test replaces the agent's `run` method with a side-effect recorder and confirms that protected mode rejects with zero calls.
- This is intentional: `AgentFabric.dispatch` currently receives only a principal label, generic `AgentInput`, and skill name. It does not carry the full authenticated user proof, exact ActionSpec, policy revision, recovery epoch, worker envelope or provider operation identity needed to construct a canonical privileged dispatch. It must not synthesize those authorities from request fields.
- Legacy mode remains for computation-only/compatibility use. It is not a protected effect execution path. The current HYPERSYNTH production composition uses `OperationalAgentFabric` for selection/admission and `CanonicalWorkerAdapter` for execution; it does not rely on generic `AgentFabric.dispatch`.

The direct `AgentCore.run` method remains a generic cognition API. Its `brain.act` plugin is not mechanically sandboxed by Python's type system; therefore it must not be supplied with privileged effect handles in a protected deployment. Full enforcement requires process/capability isolation or typed action proposals routed to the canonical worker boundary, not a boolean callback.


### 25.11 Capability handler reference confinement

A further bypass was found below the broker layer: `ToolExecutor.capabilities` exposed a public `CapabilityRegistry.resolve(name)` that returned the raw callable handler. A caller holding the registry could therefore bypass `ToolExecutor.execute` and its ActionGate.

The public `resolve` contract now returns immutable `CapabilityMetadata` only. Raw handler lookup is moved to the internal `_handler_for_dispatch` path used by ToolExecutor. A regression test verifies that public resolution is non-callable and exposes no handler reference.

This is API-level confinement against accidental/ordinary bypasses, not a Python sandbox: in-process code with arbitrary object introspection can still reach underscore-prefixed attributes. Protected deployments must keep the registry and ToolExecutor inside the trusted process boundary and must not load untrusted Python plugins into that process. Strong isolation requires a separate process/OS capability boundary.


### 25.12 Provider executor direct-call fencing

The provider executor exposed a further bypass: a caller could invoke `ResilientProviderExecutor.execute` directly and supply its own permissive `authorize=lambda *_: True`, avoiding the outer `ToolExecutor`/ `ActionGate`.

- When a `ResilientProviderExecutor` is attached to `ToolExecutor`, the executor is permanently bound to require an internal dispatch marker.
- `ToolExecutor` supplies that marker only from its provider dispatch closure, which is itself invoked inside `ActionGate.authorize_and_execute`.
- A direct call after binding is rejected before authorization, ledger preparation or provider invocation, even if the caller supplies a permissive callback.
- Regression coverage attempts the direct call after a successful ToolExecutor-mediated operation and verifies that the provider handler is not called again.

The marker is an in-process Python capability, not a process isolation primitive. It prevents accidental/public API bypass and makes the required composition explicit; it does not protect against hostile code already executing with unrestricted introspection in the same interpreter. Provider executor and handler references must remain confined to the trusted runtime process.


### 25.13 Shared recovery authority across provider and ActionGate

The provider boundary also carried an independent recovery controller option. If it differed from the recovery controller used by the ActionGate's SecurityBoundary, an incident transition could fence one plane while leaving the provider plane on a separate epoch.

When ToolExecutor binds a ResilientProviderExecutor:
- if the provider executor has no recovery controller, it receives the exact ActionGate SecurityBoundary recovery instance;
- if it already has a different instance, composition fails with `provider_recovery_authority_mismatch`;
- the provider executor remains bound to require the ActionGate dispatch marker.

Tests assert both automatic shared-instance injection and rejection of split recovery authorities. This closes a local composition inconsistency; distributed fencing across nodes and provider-side cancellation/reconciliation remain separate work.



### 25.14 CapabilityBroker resolution no longer exposes handlers

A source audit of the separate `noryx7_runtime` broker found that `CapabilityBroker.execute` already denied direct execution, but `CapabilityBroker.resolve` still returned the full `Capability` object, including its callable `handler`. A caller could therefore bypass the denied method by invoking `broker.resolve(envelope).handler(envelope)`.

The public resolution contract now returns immutable `CapabilityMetadata(name, action_types)` only. Handler lookup is kept behind the broker's private runtime lookup and is not included in the public resolution result. Tests verify metadata-only resolution, absence of a handler attribute, no handler invocation during lookup, stable concurrent reads, and direct-execution denial before side effects.

This is API-level reference confinement, not isolation from hostile code in the same Python interpreter. The broker and any private handler lookup must remain inside a trusted process boundary; untrusted plugins must not receive broker internals.

### 25.15 ProviderExecutionGateway remains a separate compatibility boundary

The source audit also confirmed that `ProviderExecutionGateway` is a distinct ProviderRouter → ExecutionFabric path. It accepts a caller-supplied authorization callback and owns a separate `ResilientProviderExecutor`; it is not automatically bound to the `ToolExecutor` ActionGate marker or to the operational runtime's recovery instance.

Its explicit-effect-class mode, durable ledger, stable operation IDs, pre-dispatch authorization rechecks and indeterminate-outcome fencing provide useful local controls. However, the default compatibility mode still permits providers with effect class `unknown`, and the gateway's authorization callback is a trusted composition input rather than a cryptographically authenticated principal proof.

Consequently this gateway is not evidence that every provider entrypoint is unified with the canonical HYPERSYNTH → ActionGate → provider path. It must remain isolated from privileged production composition until it is either bound to the same canonical admission/recovery authority or redesigned with a typed authenticated dispatch contract. Existing gateway tests exercise its own ledger semantics; they do not prove that the callback is safe or that the gateway is used by the operational runtime.



### 25.16 CapabilityAdapter reconciled with metadata-only broker resolution

The first metadata-only broker change exposed a dependent call site: `CapabilityAdapter.execute` still read `capability.handler`. CI caught this immediately in four tests (one adapter test and three RuntimeEngine adapter tests). The adapter now resolves public metadata, then obtains the callable through the broker's private `_handler_for_dispatch` method and fails closed if no callable is available.

The fix preserves the intended boundary: public discovery never returns an executable reference, while the trusted runtime adapter retains the dispatch capability it needs. It does not turn the Python private method into a sandbox. The adapter must remain inside the trusted runtime composition, and the `RuntimeEngine` identity-bound profile must be enabled wherever this adapter is used for privileged effects. Compatibility-mode RuntimeEngine execution remains a separate, less restrictive profile.



### 25.17 ProviderRouter direct invocation removed

The provider-plane audit found that `ProviderRouter` still exposed `execute()`, which resolved a provider and invoked its handler directly. That bypassed the ledger, recovery epoch checks, authorization rechecks and effect-class handling implemented by `ResilientProviderExecutor` and the higher execution gateways.

`ProviderRouter.execute()` now fails closed with `provider_router_direct_execution_forbidden`. The router remains a discovery/selection component through `resolve()`; it does not possess effect authority. Regression tests assert denial before any primary or secondary provider handler is called, and confirm that exclusion-based provider resolution remains side-effect-free.

This removes one direct invocation route; it does not unify the separate `ProviderExecutionGateway` with `ToolExecutor`/ActionGate. The gateway's caller-supplied authorization callback and compatibility profile remain separately audited integration gaps.



### 25.18 JARVIS operational composition defaults to explicit provider effect classes

The lower-level `ProviderExecutionGateway` retains an explicit compatibility option for legacy callers, but the operational `JarvisRuntime` previously defaulted to that permissive profile. A provider with `effect_class="unknown"` could therefore be invoked without the explicit effect contract required by the strict gateway mode.

The operational JARVIS composition now defaults `require_explicit_provider_effect_class=True`. Unknown-effect providers are rejected before invocation. Providers must be declared `pure`, `idempotent` or `non_idempotent`; effectful providers additionally require the durable operation ledger and stable operation identity enforced by the gateway. Compatibility mode remains an explicit opt-out at runtime construction, not the default.

Regression coverage now verifies that an unclassified provider is denied by a default-constructed JarvisRuntime without invoking its handler. Test-only deterministic providers used in pure-path scenarios declare that contract explicitly.

This tightens the JARVIS provider composition; it does not yet convert the caller-supplied policy callback into an authenticated principal proof or bind the separate ProviderExecutionGateway to the same ActionGate marker as ToolExecutor.



### 25.19 JARVIS recovery authority unified across the operational planes

A composition-level audit found that `JarvisRuntime` owned a recovery controller for the outer request lifecycle, while `SecurityBoundary` silently created its own controller and `ProviderExecutionGateway` received no recovery controller. A recovery incident could therefore fence the JARVIS request wrapper without necessarily advancing the ActionGate security plane or the provider operation plane.

The composition now injects the exact `JarvisRuntime.recovery` instance into:
- `SecurityBoundary.recovery`, used by ActionGate;
- `ProviderExecutionGateway.recovery_controller`, checked around provider dispatch and result admission;
- the retained `provider_resilience` compatibility executor.

The compatibility executor is not the operational dispatch path and is permanently bound to require the ActionGate dispatch marker; direct calls are denied before provider invocation. Provider registration remains mirrored for compatibility, but no direct effect authority is exposed through that executor.

Regression coverage asserts object identity across all three recovery references and attempts direct execution through the retained compatibility executor with a permissive caller callback; the call must be denied with zero provider side effects.

This closes a local composition split. It does not by itself establish distributed recovery fencing across devices, persistent epoch replication, or external provider cancellation after dispatch.


### 25.20 JARVIS ProviderExecutionGateway canonical-entry fencing

The JARVIS composition now binds its ProviderExecutionGateway to a private in-process dispatch marker at construction. The registered provider_execute capability handler supplies that marker only after the request has passed through the canonical ToolExecutor/ActionGate route. Direct calls to the bound gateway are rejected before provider resolution, authorization callbacks, ledger preparation or provider invocation. A regression test supplies a permissive callback directly and confirms zero provider side effects.

Pure-provider calls now also emit a bounded ProviderAttempt observation after successful execution. This is a trace receipt only: it is not an external-effect receipt and does not create or imply a durable operation-ledger record. Effectful providers still require their explicit effect class, stable operation identity and durable ledger. The local HTTP end-to-end fixture explicitly declares its test provider pure, rather than relying on the now-strict default unknown classification.

The marker is an in-process composition guard, not a process/OS sandbox. Python code with unrestricted introspection in the same interpreter remains inside the trusted boundary. This change fences the public JARVIS gateway entry point in the intended composition; it does not prove that the callback itself is cryptographically authenticated or that provider-side effects can be cancelled after dispatch.


### 25.21 ProviderRouter public resolution is metadata-only — 2026-12-20

A further handler-reference escape remained after direct `ProviderRouter.execute()` was disabled: public `resolve()` returned the complete `Provider` record, including its callable handler. Since `ProviderExecutionGateway.router` is reachable from the gateway object, code could resolve a capability and invoke that handler without entering the gateway, its ActionGate marker, recovery checks, effect-class policy or operation ledger.

The public resolution contract now returns immutable `ProviderMetadata` containing provider name, capabilities, idempotency support, effect class and contract version, but no handler reference. The trusted `ProviderExecutionGateway` and `ResilientProviderExecutor` dispatch paths use the separate private `_provider_for_dispatch()` lookup. Regression tests assert public metadata has no callable handler and that lookup itself causes no provider side effect.

This is API-level reference confinement, not a Python sandbox. Underscore-prefixed methods and object internals remain reachable to hostile code in the same interpreter. The router, gateway and provider handlers must remain inside the trusted runtime boundary; untrusted plugins require process/OS isolation. This change closes the ordinary public-resolution leak, not every possible same-process reference escape.


### 25.22 Protected AgentFabric also fences direct AgentCore.run — 2026-12-20

The prior protected AgentFabric check rejected calls made through `AgentFabric.dispatch()`, but registration still retained a generic `AgentCore.run()` object reference. A caller holding that AgentCore could invoke `brain.act()` directly, bypassing the protected-fabric rejection.

When a binding is registered into an AgentFabric configured with `protected_dispatch=True`, the fabric now permanently binds that AgentCore to the protected profile. Its public `run()` method rejects with `agent_core_requires_canonical_worker_dispatch` before entering the cognition/action loop. Regression coverage verifies both the fabric-level dispatch denial and direct AgentCore denial, with zero calls to `brain.act()`.

This does not make arbitrary Python brain plugins sandboxed: same-process code can still access object internals or invoke a separately retained brain reference. The protected AgentCore is therefore a fail-closed API guard, not an OS/process isolation boundary. The canonical protected execution route remains the separate typed worker path; no generic AgentCore fallback is introduced.


### 25.23 Provider registration contract is immutable and bounded — 2026-12-20

The provider boundary now rejects Provider subclasses and mutable capability collections at registration. Provider names and capability identifiers must be exact strings with bounded UTF-8 encodings; the capability collection must be an exact non-empty frozenset; idempotency support must be an exact boolean; and effect class / contract version remain explicitly validated. Malformed Unicode is normalized to the provider-contract rejection rather than leaking an encoding exception. This keeps public ProviderMetadata immutable and prevents a registered mutable capability collection from changing routing semantics after admission.

### 25.24 Protected AgentCore binding is atomic with registration — 2026-12-20

The protected AgentCore flag is now bound under the AgentCore lock, and `run()` checks it under that same lock before entering the cognition/action loop. AgentFabric publishes the protected binding only after duplicate/capacity checks pass and while holding its registration lock. This prevents a concurrent direct `run()` from racing past protected registration and avoids mutating an agent when registration fails. It remains an in-process guard; process isolation is still required against hostile code holding the brain or object internals.


### 25.25 Protected OperationalAgentFabric rejects arbitrary dispatch callbacks — 2026-12-20

The protected convenience dispatch previously accepted any caller-supplied Python callable as `worker_dispatch`. Although the default composition left it unset, supplying a callable did not prove that it constructed a complete ActionSpec, WorkerExecutionEnvelope, authenticated principal, qualification snapshot, live recovery binding, capability metadata and canonical ActionGate request. A callback could simply invoke `selected.run()` or perform arbitrary effects.

The callback injection has been removed. Protected `OperationalAgentFabric.dispatch()` now always fails closed with `canonical_worker_adapter_unavailable`; the normal HYPERSYNTH path continues to use its explicit canonical worker flow where the full execution context exists. The status field reports no generic callback as a configured canonical worker. Tests verify the protected convenience route neither invokes the selected agent nor any former callback.

### 25.26 Recovery authority type binding is exact at runtime boundaries — 2026-12-20

`SecurityBoundary` and `HypersynthRuntime` reject RecoveryController subclasses or unrelated objects at construction. `Hypersynth` applies the same exact-type check, while `CanonicalWorkerAdapter` requires an exact RecoveryController specifically when strict WorkerExecutionEnvelope dispatch is requested; its compatibility/test-only path retains duck-typed recovery adapters. A subclass could override `snapshot()` / `require_normal()` and forge NORMAL state or ignore epoch fencing. The runtime also distinguishes an explicitly supplied controller from `None`, rather than using truthiness to silently replace a falsey controller. Regression tests exercise forged RecoveryController subclasses. This narrows polymorphic substitution; it does not protect against hostile monkey-patching or object mutation inside the trusted Python process.


### 25.27 AgentMesh routing contract validation is exact and bounded — 2026-12-20

AgentMesh is a selector, not an authority or executor. Its public boundary now accepts only exact `AgentNode` and `AgentTask` records, exact `AgentRole` values, and bounded UTF-8 identifiers/objectives. It rejects derived records, string lookalikes for enum values, malformed Unicode and oversized metadata before touching routing cursors. The route result remains metadata-only and cannot itself execute an agent. Tests confirm malformed requests do not advance round-robin selection.


### 25.28 Direct Hypersynth construction enforces the same recovery authority type — 2026-12-20

The composition facade and SecurityBoundary already rejected RecoveryController subclasses, but direct construction of the lower-level `Hypersynth` kernel still accepted them through an `isinstance` check. Because the kernel owns the recovery reference used by the canonical worker adapter and run-level epoch checks, direct construction must enforce the same exact authority type. The kernel now rejects subclasses before publishing its worker adapter; regression coverage exercises direct kernel construction as well as the facade. This closes a lower-level constructor inconsistency, not same-process mutation of a valid controller.


### 25.29 Memory record validation rejects malformed identities and derived contracts — 2026-12-20

The in-process `MemoryStore` now applies exact record and metadata types consistently with the encrypted persistence adapter. UTF-8 identifier checks reject malformed surrogate sequences as ordinary validation failures rather than leaking `UnicodeEncodeError`; derived `MemoryItem` records, noncanonical kind/source types, noncanonical numeric types and non-exact capacity values are rejected before publication. Batch and insert-if-absent paths use the same boundary checks. This is input-contract hardening; it does not make the volatile working-memory store durable. Protected profiles continue to require encrypted persistent memory.

### 25.30 Runtime preserves the explicitly supplied recovery authority — 2026-12-20

`NORYXRuntime` now distinguishes `None` from an explicitly supplied recovery controller rather than selecting a default controller through truthiness. This prevents a falsey but valid exact controller from being silently replaced and keeps the same authority reference shared with SecurityBoundary. Regression coverage verifies object identity through runtime composition.


### 25.31 Gateway composition preserves explicitly supplied runtime dependencies — 2026-12-20

The HTTP gateway and browser runtime adapter previously selected defaults with Python truthiness (`runtime_adapter or RuntimeAdapter()`, `runtime or OperationalNORYXRuntime()`). A valid injected runtime that evaluated false could therefore be silently replaced by a different runtime, breaking the intended identity, recovery and policy authority composition. Both constructors now distinguish explicit `None` from supplied instances. Regression tests exercise falsey runtime and adapter objects. This is dependency-composition correctness, not a substitute for validating the injected runtime's security posture.


### 25.32 Runtime composition preserves falsey-but-valid dependencies — 2026-12-20

A cross-layer audit found that constructors used Python truthiness to choose defaults for injected dependencies. This is unsafe for stateful objects that intentionally implement `__len__`: an empty `MemoryStore` evaluates false, so `HypersynthRuntime(memory=memory)` could silently replace the supplied store with a fresh volatile store. In a protected deployment, the outer runtime could report its encrypted persistent memory while the cognitive kernel actually wrote to a different in-process store.

The runtime, HYPERSYNTH facade/kernel, and provider executor now select defaults only when the argument is explicitly `None`. This preserves exact injected object identity for memory, audit, verifier, router, limits, clock, planner, decomposer, supervisor, cognitive engines, UIF components and provider routing. Regression tests assert that an empty supplied MemoryStore remains the same object through HypersynthRuntime and its kernel, and the protected NORYXRuntime test asserts the encrypted memory store identity across all three layers. This closes a concrete composition mismatch; persistence, encryption, key lifecycle and commit atomicity remain separate gates.
