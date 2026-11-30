# NORYX7 Federated Capacity, Agent Lease, Placement and Continuity Control Architecture

**Status:** architecture-only cross-stream synthesis; proposal, not accepted ADR  
**Scope:** W01–W12; primary W03/W04/W05/W08/W09/W11 with W01/W02/W06/W07/W10/W12 dependencies  
**Change boundary:** architecture documents and closure registers only

## 1. Design objective

Define one federated capacity and execution-control model that can grow from a small local installation to a logical fleet of up to 1,000 agent identities and beyond, while preserving device sovereignty, bounded delegation, explicit resource costs, regional autonomy and safe partition behavior.

NORYX7 must not create a new central super-orchestrator. It needs interoperable local schedulers, regional coordination cells and domain authorities with explicitly scoped powers. Global coherence comes from shared contracts, signed leases, operation identities, receipts and reconciliation—not from assuming every node shares memory or trusts one server.

The 1,000-agent target is a **logical scale qualification target**, not an assertion that 1,000 model invocations, GPU workers or physical processes are presently available. Effective concurrency is the minimum of admitted worker slots, provider quotas, resource capacity, tenant limits, network leases, budget, task dependencies and policy.

## 2. Source snapshot and observed boundaries

The following source files were fetched from the architecture branch for this pass; blob SHA identifies the inspected content:

| Source | Blob SHA | Observed boundary |
|---|---|---|
| `core/agent_fabric.py` | `3704dd7bf66815274cc319c9583c45ae575f3d36` | Local registry declares MAX_FABRIC_AGENTS=1024; this is a registration bound, not distributed scheduling or active worker capacity. |
| `core/coordination.py` | `c5743872a5b50765db04e4a42739e9ad238ad983` | Local plan coordination truncates to a configured prefix and executes the agent loop sequentially; no durable fleet lease protocol is established here. |
| `core/agent_mesh.py` | `25c9162750708e53742862f9f413fdf5200ca08f` | Small in-process role mesh; selection is not capacity/failure-domain scoring or distributed scheduling. |
| `core/resource_router.py` | `4f7bf28200edd05f1236d9779437e4aa43bba8ab` | Deterministic DEVICE/EDGE/CLOUD selection from request attributes; no live reservation, placement attestation or cost/quota proof. |
| `ecosystem/global_scale.py` | `7393cda34d4b57e2310d20cafccc0489a1ab813e` | Explicitly bounded control-plane primitives; module documentation says production adapters must supply cloud/database/scheduler/network implementations. |
| `ecosystem/global_fabric.py` | `d0f10d09cc739616f88f3e24966e3302e4aadb30` | In-process global metadata/digest/replica and identity/device/capability registries; not durable replicated payload storage or consensus. |
| `core/egress.py` | `e50095f8a0265adfcac4812aa06778cece58fe83` | In-memory egress allowlist primitive; not an OS-enforced packet boundary or proof every socket path is mediated. |
| `core/device.py` | `4f7d82ec5a1e40b595c4c341ab7d3ed551f3ac14` | Local device capability checks use supplied time/epoch and local grants; not global trusted time, hardware attestation or federated revocation. |

These observations agree with the existing agent-scale, global-composition, temporal-consistency, federated-continuity, memory reconciliation and disconnected-by-default documents. Their older source snapshots must not be silently treated as current HEAD evidence; source SHAs are retained for reinspection.

## 3. Federated topology: three coordination levels, no global superuser

### 3.1 Device/local cell

Each participating device or node owns:
- local identity and device security boundary;
- local execution slots and resource telemetry;
- locally stored data and user-controlled participation;
- short-lived network presence leases;
- local operation journal/outbox and recovery state;
- ability to disconnect, drain, revoke participation and continue permitted offline tasks.

A device may refuse work without surrendering data or local control. Participation is opt-in, scoped, revocable and compensated only through separately authorized economic rules.

### 3.2 Regional coordination cell

A region coordinates:
- worker and resource discovery within its jurisdiction;
- quota-aware admission and bounded reservations;
- placement across device/edge/cloud tiers;
- regional health, capacity and failure-domain diversity;
- regional queues and backpressure;
- regional state replicas and recovery watermarks.

A regional coordinator is not automatically principal authority, ledger owner, global policy issuer or owner of every aggregate. It may lease execution capacity but cannot mint a broader user capability.

### 3.3 Federated authority/domain plane

Federated authorities publish signed, versioned information for their domain: identity/revocation, policy, trust roots, provider capability, schema, regional membership and aggregate ownership. Authorities remain domain-specific. Cross-domain operations require explicit delegation and verifiable receipts.

No global coordinator may silently become the single writer for identity, user memory, finance, policy, audit and device state simultaneously.

## 4. Canonical resource and execution entities

| Entity | Meaning | Authority |
|---|---|---|
| AgentIdentity | Logical agent principal and trust lineage | W01 issuer |
| AgentProfile | Role, model/provider, skills, qualifications, constraints | W04/W10 issuers |
| AgentInstance | Specific process/worker incarnation | Worker identity authority |
| ExecutionSlot | Bounded unit of concurrent work during a lease | Node/region capacity authority |
| ResourceOffer | Signed available capacity with expiry and constraints | Device/node owner |
| CapacityReservation | Temporary exclusive or quota-bounded allocation | Capacity authority |
| ExecutionLease | Permission for one worker incarnation to execute a defined task scope | Scheduler authority, constrained by W01 policy |
| FencingToken | Monotonic authority epoch preventing stale worker writes | Lease/aggregate authority |
| PlacementAttestation | Evidence of actual region/tier/worker and artifact identity | Node attestor / deployment authority |
| NetworkPresenceLease | Short-lived egress scope for an identified workload | W08/W09 network authority |
| Operation/Attempt | Logical operation and one attempt | W02 lifecycle authority |
| EffectReceipt | Provider/target observation of external effect | W05 provider/observer |
| VerificationReceipt | Claim-specific independent check | W06 verifier authority |
| CommitReceipt | Durable aggregate state transition | W03/W11 aggregate owner |
| ResourceUsageReceipt | Measured CPU/GPU/memory/network/provider usage and billing dimensions | Node/provider meter |

A profile, heartbeat, online flag or registry entry is not a reservation, lease, attestation or proof of work.

## 5. Admission and placement pipeline

Every task follows this sequence:

1. **Normalize:** bind canonical operation ID, principal, task DAG, data class, requested effects and deadline.
2. **Authorize:** validate consent, capability, policy epoch, delegation and destination audience.
3. **Qualify:** match task requirements to agent skill/qualification evidence; reject self-asserted or revoked qualifications for high-risk work.
4. **Estimate:** compute required execution slots, model invocations, memory, CPU/GPU, storage, network egress, provider quota, energy and cost envelope.
5. **Constrain:** apply tenant/domain quotas, provider quotas, regional policy, data residency, privacy and offline restrictions.
6. **Discover:** obtain fresh signed ResourceOffers from eligible nodes/regions.
7. **Score:** rank only eligible offers using locality, latency, cost, capacity headroom, energy, trust, failure-domain diversity and policy constraints.
8. **Reserve:** atomically reserve capacity against a versioned resource pool; reject stale offers and oversubscription.
9. **Lease:** issue short-lived ExecutionLease bound to worker incarnation, task/attempt, operation, resource scope, policy epoch, network scope, expiry and fencing token.
10. **Attest:** worker proves expected artifact/configuration and actual placement before receiving sensitive payload or secrets.
11. **Dispatch:** execute only the leased task scope and report typed receipts.
12. **Verify/commit:** independent verification and aggregate commit occur under their own authorities.
13. **Meter/release:** publish usage receipt; release or expire capacity; reconcile unused reservation and cost.
14. **Reconcile:** on uncertainty, preserve operation identity and resolve effect/commit state before retry.

No work starts because a scheduler merely found an agent in a registry. No scheduler may issue a lease exceeding the upstream principal's capability or policy.

## 6. Scheduling and 1,000-agent concurrency model

### 6.1 Preserve the full DAG

The scheduler must retain every task node, dependency, branch, deadline and required evidence. It may split a DAG into bounded scheduling batches, but it must not silently truncate the plan to the first N steps. Independent nodes may run concurrently; dependent nodes wait for required receipts.

### 6.2 Hierarchical admission

Admission is bounded at each level:
- global/domain budget;
- tenant/principal budget;
- region/cell budget;
- provider/model budget;
- node/worker execution slots;
- per-operation fan-out and verifier budget.

Effective active concurrency is:

`C_active ≤ min(C_domain, C_tenant, C_region, C_provider, C_node, C_network, C_budget, C_DAG)`

The system reports distinct counters:
- registered identities;
- qualified profiles;
- live instances;
- attested instances;
- offered slots;
- reserved slots;
- valid leases;
- active attempts;
- active model invocations;
- provider-confirmed effects;
- verified results;
- committed results.

Never label any one of these simply "agents online" or "concurrency" without its definition.

### 6.3 Fan-out and backpressure

Fan-out is permitted only where the task graph contains independent work or a declared ensemble policy. Every child task receives a bounded budget and lineage. Queue depth, provider throttling, latency, failure rate, verification backlog and cost trigger backpressure.

When overloaded:
- stop admitting low-priority work;
- reduce fan-out and model sampling;
- defer noncritical indexing/replication;
- preserve reserved capacity for recovery/security/identity operations;
- never drop or mark successful a task with an unresolved external effect;
- expose degraded state and estimated queue delay.

## 7. Lease, fencing and stale-worker control

An ExecutionLease contains:
- lease_id, issuer, region/cell, node_id and worker_instance_id;
- principal_ref, operation_id, task_id and attempt_id;
- allowed actions, data classes, resource ceilings and destination audience;
- policy/capability epochs and delegation chain;
- issued_at, monotonic expiry/deadline profile, nonce and revocation reference;
- fencing token and expected aggregate version;
- artifact/configuration digest and attestation requirements.

Rules:
1. Lease is short-lived and cannot be extended by the worker itself.
2. Renewal requires fresh authority/revocation/policy checks.
3. Lease expiration immediately prevents new privileged effects.
4. Fencing tokens increase monotonically within the authority domain.
5. A stale worker may submit late evidence, but cannot write current authoritative state.
6. Reassignment creates a new attempt and lease; it does not create a new logical operation.
7. High-risk tasks require explicit kill/drain and independent post-expiry reconciliation.
8. Worker clock alone cannot prove lease validity; trusted time/epoch profile is required.

## 8. Resource placement and data sovereignty

Placement is a constrained optimization problem, not a DEVICE/EDGE/CLOUD threshold alone.

Hard constraints:
- user consent and device participation;
- data residency/jurisdiction;
- classification and encryption requirements;
- trusted execution/attestation requirement;
- provider and model allowlist;
- network presence lease;
- capability/policy freshness;
- budget ceiling and provider quota;
- aggregate/secret access boundaries.

Soft objectives:
- locality and latency;
- cost and energy;
- queue delay and capacity headroom;
- carbon/energy source where measurable;
- failure-domain diversity;
- provider/model independence for verification.

Sensitive payload should be minimized and released only after reservation, attestation and authorization. A placement score never overrides a hard constraint. A cloud or regional node does not become owner of device data merely by processing it.

## 9. Memory and state distribution

Memory placement is separate from execution placement. A node allowed to execute a task is not automatically allowed to retain its input, output or derived claims.

Each memory object has:
- owner/tenant and canonical aggregate ID;
- data classification, residency and retention;
- content digest and provenance chain;
- encryption/key reference and access policy;
- schema/version and causal parents;
- replica policy and current commit level;
- correction/deletion tombstones and legal hold metadata.

Use separate paths for:
- device-private working memory;
- regional encrypted cache/read replica;
- durable authoritative aggregate;
- derived/indexed/search representation;
- public or explicitly shared knowledge.

Replica labels/digests do not prove replicated payload durability. A replica may be promoted only through explicit ownership handoff, integrity check and freshness/causal validation. Memory admission follows the canonical operation commit and W06 evidence policy.

## 10. Disconnected-by-default network and workload connectivity

Network permission is a lease on a workload, not a permanent property of a device or agent.

A NetworkPresenceLease binds:
- principal and workload/worker identity;
- operation/attempt and declared purpose;
- destination, protocol, port and data class;
- provider/model audience and allowed byte/rate budget;
- start/expiry, policy epoch and revocation reference;
- local enforcement point and evidence of enforcement.

Default state is DISCONNECTED. A workload obtains a narrow lease immediately before network-dependent execution. On completion, idle/lock, revocation, lease expiry or policy freshness loss, egress closes. Local computation and explicitly permitted offline tasks continue.

The design must distinguish application-level mediated egress, OS/VPN/container enforcement and physical radio control. Ordinary mobile apps cannot universally toggle Wi-Fi/cellular radios; no guarantee may exceed platform capabilities. Inbound reachability remains denied by default.

## 11. Partition, failover and regional rejoin

During partition:
- nodes retain local sovereignty and can execute only tasks covered by pre-issued offline capabilities and budgets;
- high-impact irreversible actions fail closed unless an explicit offline authority exists;
- region cannot mint global identity, policy, settlement or revocation authority;
- local commits remain LOCAL_PENDING_SYNC until remote authority accepts a signed receipt;
- leases cannot be renewed from stale policy or expired revocation data;
- outbox entries persist until authenticated commit acknowledgement;
- duplicate/reordered operations reconcile by stable operation/effect identity;
- a returning node must prove current epoch, journal continuity, artifact identity and revocation freshness.

Failover is not a blind copy of the old leader's privileges. Authority handoff requires a signed transfer, higher fencing epoch, previous-owner cessation or quorum proof, aggregate version/watermark and audit receipt. Split-brain must stop writes rather than choose the most recent wall-clock timestamp.

## 12. Failure domains and independence

For agent ensembles and regional resilience, classify correlated dependencies:
- model family and provider;
- cloud/control plane and region;
- credentials, API gateway and network route;
- training corpus and retrieval index;
- prompt/template and tool chain;
- build artifact and runtime;
- identity issuer and signing key;
- verifier implementation and evidence source.

Two agent IDs are not independent if they share the same decisive failure domain. The verifier independence policy must specify which domains must differ for the claim's risk class. A second call to the same provider is replication, not independent corroboration.

## 13. Economic and physical resource accounting

Before dispatch, estimate a bounded cost envelope covering:
- model/provider invocation and retry;
- CPU/GPU and accelerator time;
- RAM, storage, replication and egress;
- verification and red-team/simulation cost;
- energy and cooling where measurable;
- operator, region and recovery reserve.

After execution, emit signed ResourceUsageReceipt and reconcile estimate versus actual. Budget exhaustion stops new work; it does not erase pending effect/commit reconciliation. Device owners need transparent opt-in, resource limits, pause/revoke controls and explicit compensation rules. No node may silently donate compute or data.

## 14. Cross-stream ownership

| Stream | Federated scale responsibility |
|---|---|
| W01 | Principal, device and workload identity; delegation attenuation; revocation freshness |
| W02 | Operation/DAG orchestration, scheduling APIs, admission state and retry lineage |
| W03 | Durable journal, memory custody, aggregate versions, replica promotion and recovery |
| W04 | Agent profiles, qualification references, instances, leases, fencing, fan-out and worker lifecycle |
| W05 | Resource offers/reservations, provider quotas, placement, effect reconciliation and usage receipts |
| W06 | Independent verifier placement, claim coverage, evidence independence and calibration |
| W07 | Simulation-only capacity separated from real-world actuation and observation |
| W08 | Device sovereignty, offline budget, network presence lease and sync/rejoin |
| W09 | Trust roots, artifact attestation, key lifecycle, egress enforcement and audit anchors |
| W10 | Specialist qualification issuer, domain-specific constraints and evidence freshness |
| W11 | Regional membership, capacity cells, federation, quorum, failover and global operations |
| W12 | Budget authority, ledger/settlement receipts, provider/device compensation and impact accounting |

## 15. Open architecture decisions

| ADR | Decision | Owners | Status |
|---|---|---|---|
| ADR-FED-001 | Federation membership, region/cell hierarchy and authority discovery | W01, W09, W11 | OPEN |
| ADR-FED-002 | ResourceOffer, CapacityReservation and atomic admission protocol | W02, W04, W05, W11 | OPEN |
| ADR-FED-003 | ExecutionLease format, renewal, fencing and stale-worker rejection | W01, W02, W04, W09, W11 | OPEN |
| ADR-FED-004 | Resource placement policy, residency and attestation levels | W05, W08, W09, W10, W11 | OPEN |
| ADR-FED-005 | Durable queue, backpressure, fairness and priority reservations | W02, W03, W04, W11 | OPEN |
| ADR-FED-006 | Replica custody, promotion, deletion and regional recovery watermark | W03, W09, W11 | OPEN |
| ADR-FED-007 | NetworkPresenceLease enforcement and platform guarantee profile | W01, W08, W09, W11 | OPEN |
| ADR-FED-008 | Independence/failure-domain taxonomy for ensemble and verifier | W04, W06, W09, W10 | OPEN |
| ADR-FED-009 | Resource metering, cost envelope and voluntary device compensation | W05, W11, W12 | OPEN |
| ADR-FED-010 | Scale qualification gates, workload mix and concurrency metrics | W02, W04, W05, W06, W11 | OPEN |

## 16. Scale qualification plan

Qualification is staged; each gate requires reproducible workload, independent evidence and explicit resource budgets.

| Gate | Logical registered agents | Required measured proof |
|---|---:|---|
| G0 | 10 | Identity/qualification, lease lifecycle, single-node bounded DAG |
| G1 | 32 | Multi-worker dispatch, fairness, retry and stale-worker fencing |
| G2 | 100 | Multi-cell placement, quotas, provider backpressure and recovery |
| G3 | 256 | Regional partition/rejoin, replica freshness and independent verification |
| G4 | 500 | Multi-region failover, correlated failure and cost/energy accounting |
| G5 | 1,000 | Sustained active attempt and invocation measurements, bounded p95/p99 latency, no duplicate effects, no stale commits, complete evidence and budget reconciliation |

At every gate report:
- registered, qualified, live, attested, offered, reserved, leased, active and completed counts separately;
- task throughput, model invocations, queue delay, p50/p95/p99 latency;
- CPU/GPU/RAM/storage/network/energy and provider spend;
- retries, unknown outcomes, duplicate attempts/effects and reconciliation duration;
- verification disagreement, false acceptance/rejection and independence coverage;
- partition recovery, stale lease rejection, RTO/RPO measurements;
- fairness by tenant/priority and resource starvation;
- privacy, egress, residency and revocation enforcement results.

No gate passes by synthetic registration count alone. Benchmark evidence must include source/build/configuration digests and raw measurement provenance. Do not use production customer data for load tests without authorization.

## 17. Future adversarial acceptance scenarios

1. Two regional schedulers reserve the final slot concurrently.
2. Worker lease expires while provider request is in flight.
3. Old worker returns after a new fencing epoch and attempts state commit.
4. Provider times out after performing the effect; retry arrives through another ingress.
5. Region partition occurs during reservation, dispatch and commit boundaries.
6. Revoked device reconnects with stale trust cache and clock rollback.
7. Resource offer is stale, forged or overstates accelerator capacity.
8. Model/provider quota falls mid-DAG; backpressure preserves dependencies.
9. Two apparently independent agents share provider, corpus, key or gateway failure domain.
10. Memory replica is promoted with stale causal watermark or missing tombstone.
11. Network lease expires during a long streaming provider call.
12. Device owner revokes compute participation while tasks are queued.
13. Cost ceiling is reached while an external effect remains UNKNOWN_OUTCOME.
14. Regional failover creates two writers for the same aggregate.
15. 1,000 logical profiles are registered but only a smaller measured worker pool exists; dashboard must not misreport concurrency.

These are future test requirements; no test execution or operational qualification is claimed here.

## 18. Closure and non-claims

This document does not implement a global scheduler, distributed lease service, cloud resource provider, regional consensus, durable queue, OS network firewall, hardware attestation, global memory store or compensation marketplace. It does not choose a vendor, protocol or quorum algorithm. Numeric quotas, latency targets, RTO/RPO, energy budgets and compensation rates require measured workload and owner decisions.

It reconciles existing agent-scale, composition-root, temporal, continuity, memory and disconnected-network architecture. It does not revise historical unique-gap totals or claim all source callsites are inventoried.

**W01–W12 remain PARTIAL.** Architecture-only boundaries remain in force. Integration begins only after architecture decisions and ownership are approved; full adversarial verification follows integration.
