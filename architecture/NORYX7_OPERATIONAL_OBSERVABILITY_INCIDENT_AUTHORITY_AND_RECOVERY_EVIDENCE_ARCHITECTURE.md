# NORYX7 Operational Observability, Incident Authority and Recovery Evidence Architecture

**Status:** proposed architecture; source-reconciled, not implemented or operationally verified  
**Scope:** W01–W12 cross-plane observability, incident command, alert delivery and recovery assurance  
**Change boundary:** architecture-only; no runtime, tests, workflows, dependencies, deployment or frozen baseline changes

## 1. Purpose

Define how NORYX7 detects, records, correlates, escalates and closes operational/security incidents across device, edge, regional, cloud, provider and critical/private deployments without confusing telemetry with proof, alerts with delivery, or local recovery state with global authority.

This architecture complements the federated continuity and authority-handoff contract. It does not create a global orchestrator or a central all-seeing surveillance plane. It defines interoperable evidence and authority boundaries while preserving node sovereignty, data minimization and independent trust domains.

## 2. Source-bounded implementation findings

The review is bounded to the source blobs listed below. It does not infer that external logging, paging, SIEM, cloud monitoring, reverse-proxy or incident-management services are absent.

| Source | Existing primitive | Boundary not established by inspected source |
|---|---|---|
| `core/observability.py` | Typed security events, severity, component, timestamp and evidence digest in a bounded append-only in-process list | No durable persistence, authenticated producer identity, sequence authority across restart, causal correlation, delivery acknowledgement or external anchoring |
| `core/alerting.py` | Alert severity/channels, verified-event gate, escalation policy and in-process alert list | Delivery adapters are external; queue durability, retry, receipt, recipient acknowledgement, escalation timeout and deduplication are not established |
| `core/recovery.py` | Explicit local RecoveryController state machine and monotonically increasing in-process epoch; guarded operation serializes with transitions | Local epoch is not a distributed incident authority, signed recovery permit, cross-node lockdown or independent recovery attestation |
| `core/audit.py` | In-process append-only hash chain and HMAC checkpoint creation/verification through a KeyProvider | Audit events remain in memory; checkpoint creation does not itself publish to an independent external anchor or prove durable retention |
| `ecosystem/global_scale.py` | In-process region/cell health and capacity selection, degradation controller, local metrics buffer and synthetic failure scenario generator | No durable cross-region event transport, authenticated health attestation, independent incident authority, alert-delivery proof or measured SLO evidence |
| `ecosystem/global_closure.py` | Structural import/symbol/path/browser-isolation gate | A passing structural report is not operational telemetry, recovery proof, service-level evidence or end-to-end failure containment |

### 2.1 Key semantic distinctions

- An event being appended locally does not prove that it reached a durable audit authority.
- A digest binds content but does not authenticate the producer, establish the truth of the event or prove capture time.
- A verified boolean in an alert record is not a signed verifier receipt.
- Creating an alert is not delivering it; delivery is not recipient acknowledgement; acknowledgement is not incident resolution.
- A local RecoveryController reaching VERIFIED does not prove that every relevant node, provider, region, aggregate owner or human authority has approved resumption.
- Synthetic scenarios can exercise a model or test harness but do not establish production fault coverage unless actual fault injection and observed evidence are recorded.
- A healthy endpoint is not proof that its dependencies, authorization, state, egress, audit and recovery paths are ready.

## 3. Design principles

1. **Evidence before status:** every externally reported operational state must identify its evidence, producer, time quality, scope and freshness.
2. **Separate telemetry, audit and decision:** metrics/events support detection; audit preserves accountable history; authority records decide containment and release.
3. **No self-certification:** a component cannot unilaterally certify its own integrity, incident closure or return to trusted operation.
4. **Fail closed on evidence loss:** buffer exhaustion, broken sequence, missing signature or unavailable required audit sink must cause explicit degraded status and capability-specific policy.
5. **No silent drop:** event and alert loss must be observable through sequence gaps, delivery state and backlog pressure.
6. **Bounded data collection:** collect only operationally necessary metadata; separate sensitive payloads and keep payload access purpose-bound.
7. **Independent failure domains:** critical audit/alert evidence must not depend solely on the component or region whose failure it is meant to reveal.
8. **Federated ownership:** incident authority is scoped to deployment/domain; global coordination aggregates signed incident facts but does not acquire all local control.
9. **Measured recovery:** SLO, RTO, RPO and detection/acknowledgement/resolution times are measured from defined events, never inferred from design.
10. **Capability-specific resumption:** a service may resume read-only or low-risk capabilities while a different aggregate remains quarantined.

## 4. Canonical operational evidence model

### 4.1 OperationalEvent

Required fields:
- event_id, schema_version, event_type, severity, component_id, deployment_id, node_id, region_id;
- producer_principal, producer_key_id, producer_role and producer_attestation reference;
- event_time, observed_time, ingested_time and time_quality;
- operation_id, execution_id, attempt_id, aggregate_id and correlation/causation IDs when applicable;
- policy_version, artifact_digest, composition_manifest_digest and authority_epoch;
- evidence_ref/digest, classification, retention class and privacy purpose;
- sequence, previous-event digest, signature and issuer domain.

Event time and ingestion time are separate. Wall-clock time is descriptive; monotonic local time measures durations; causal IDs and signed sequence establish lineage. No global total order is implied by timestamps.

### 4.2 OperationalStateObservation

A health observation declares:
- subject and scope (node, process, route, capability, provider, aggregate, region);
- measured state and metric;
- measurement method, producer identity and instrumentation version;
- sample interval, freshness deadline and time quality;
- dependencies and dependency versions;
- observed evidence and confidence/limitations;
- signature or authenticated transport binding.

Health states must distinguish UNKNOWN, HEALTHY, DEGRADED, UNAVAILABLE, STALE, QUARANTINED and NOT_MEASURED. Missing data is never normalized to HEALTHY.

### 4.3 IncidentRecord

An incident binds:
- incident_id, domain, severity, lifecycle status and classification;
- triggering events and evidence references;
- affected components, nodes, routes, aggregates, principals and data classes;
- incident commander/authority, delegated responders and scope;
- containment actions and their Authorization/Effect/Verification receipts;
- timeline, causal hypotheses, known unknowns and dissent;
- recovery plan, approval requirements, release criteria and post-incident review;
- immutable supersession/correction lineage.

Incident status is not a free-form mutable label. Every transition records actor, authority, reason, evidence and previous status.

### 4.4 AlertDeliveryRecord

Separate records represent CREATED, QUEUED, SENT, PROVIDER_ACCEPTED, DELIVERED, RECIPIENT_ACKNOWLEDGED, ESCALATED, FAILED and EXPIRED. Each transition carries channel, destination reference, provider receipt, attempt number, idempotency key and timestamps.

A channel's "sent" response must not be presented as recipient acknowledgement. Emergency-call behavior remains opt-in and governed by applicable law, consent and deployment policy.

### 4.5 RecoveryAttestation

A recovery attestation binds:
- incident and affected trust domain;
- recovered component/node/aggregate and exact scope;
- source checkpoint and state watermark;
- verified artifact/composition digest;
- current identity, key, policy and revocation epochs;
- unresolved operation/effect/conflict inventory;
- tests/observations and their issuer identities;
- independent reviewer/authority and decision;
- permitted capabilities, expiry and next review checkpoint.

A recovery attestation is not a blanket "system safe" certificate. It authorizes only the declared scope and capabilities.

## 5. Plane separation and trust model

### Detection plane
Collects bounded metrics, traces, security events, provider observations and node health. Detection can raise suspicion but cannot grant authority or close incidents.

### Evidence plane
Persists signed events, causal links, checkpoints, receipts, alert transitions and recovery attestations. It exposes retention, integrity, access and external-anchor status.

### Incident-control plane
Classifies incidents, assigns a scoped commander, authorizes containment and coordinates responders. Authority is deployment/domain-specific and independently authenticated.

### Recovery plane
Restores state, rotates credentials, reconciles effects, re-attests nodes and proposes capability release. It cannot self-approve a high-impact return to service.

### User/owner notification plane
Routes approved notices through declared channels and tracks delivery/acknowledgement independently. Notification failure does not erase the incident.

## 6. Incident authority and separation of duties

- Event producers may report facts but cannot set global incident status.
- Detection rules may propose severity and affected scope; an authorized incident authority confirms or adjusts it with a reasoned record.
- A containment executor can perform only the exact action authorized by an incident permit.
- The component under investigation cannot issue its own independent recovery attestation.
- High-impact, financial, identity-root, private/critical and physical-world recovery requires a second independent approver or explicitly defined emergency authority.
- Emergency override is scoped, time-bounded, recorded and reviewed after the event. It does not erase ordinary authorization requirements for unrelated actions.
- Incident commander succession must be explicit. Loss of a commander does not silently transfer authority to the first healthy node.
- If authority is ambiguous or the required quorum is unavailable, containment remains in force for the affected scope.

## 7. Event durability, sequence and backpressure

1. Assign event identity and producer sequence before acknowledging durable acceptance.
2. Persist locally to a crash-safe journal/outbox under a declared durability class.
3. Sign or authenticate the event envelope and bind it to a producer/deployment identity.
4. Replicate to independent evidence sinks according to the event's criticality and residency rules.
5. Track per-sink receipt, durable watermark, backlog and missing sequence ranges.
6. Preserve ordering within each producer/aggregate stream; use causal links across streams instead of inventing a global total order.
7. On capacity pressure, reserve space for critical security/audit events, apply declared sampling only to permitted telemetry, and emit explicit loss/gap records.
8. If required audit capacity is exhausted, deny or reduce the affected high-risk capability rather than continue silently without evidence.
9. Consumers acknowledge only after durable processing; retries use event IDs and idempotent handlers.
10. Retention/compaction must preserve signed checkpoints and proof that deleted ranges were retained under approved policy.

Metrics may be sampled; security events, authorization decisions, external effects, state commits, revocations and incident transitions require loss-detectable treatment.

## 8. Alert delivery and human escalation

- Alert generation and delivery are separate workflows.
- Each delivery attempt has stable alert_id, channel, destination reference, idempotency key and provider message ID where available.
- Retry policy is bounded and channel-specific; duplicate delivery is possible and must be deduplicated at the receiver where supported.
- Delivery failure escalates through an alternate authorized channel if policy allows.
- No single provider acceptance response is treated as proof a human saw the message.
- Recipient acknowledgement records identity, time, incident scope and acknowledgement type.
- If all channels fail, the incident remains OPEN/UNACKNOWLEDGED and the system enters the declared degraded/containment mode.
- Emergency-call channels require explicit policy, opt-in and local legal controls.
- Sensitive payloads are not placed in notification content by default; notices carry a scoped reference to an authenticated incident view.

## 9. Recovery lifecycle and release gates

1. DETECTED — evidence producer records event; confidence and limitations remain explicit.
2. TRIAGED — authorized authority classifies severity, scope and incident owner.
3. CONTAINMENT_AUTHORIZED — scoped permit names capabilities/actions, duration and approvers.
4. CONTAINMENT_EXECUTED — executor returns effect receipt; failures/unknown outcomes remain visible.
5. INVESTIGATING — evidence, causal hypotheses, timeline and affected trust domains are assembled.
6. REMEDIATION_PLANNED — proposed changes bind exact artifacts, state and rollback path.
7. REMEDIATION_APPLIED — change receipts and observed results are recorded.
8. RECOVERY_VALIDATION — independent checks verify keys, identity, state, causal completeness, external effects, dependencies and data residency.
9. RELEASE_PROPOSED — requested capability set and evidence are submitted to release authority.
10. VERIFIED_RESUME — authorized authority signs scoped RecoveryAttestation; expiry and re-check conditions apply.
11. POST_INCIDENT_REVIEW — root causes, false positives/negatives, evidence gaps and action items are recorded.

No direct transition from DETECTED, CONTAINMENT_EXECUTED or REMEDIATION_APPLIED to VERIFIED_RESUME is permitted. A local `RecoveryController.verify(True)` is a local state transition, not this federated release protocol.

## 10. Service objectives and operational measurements

Define objectives per capability, deployment and data/risk class. Candidate measurements include:
- detection latency (first observable condition → durable event);
- triage latency (durable event → authorized classification);
- containment latency (authorization → verified containment effect);
- alert delivery and human acknowledgement latency by channel;
- evidence completeness and sequence-gap rate;
- audit replication lag and durable watermark age;
- unresolved UNKNOWN_OUTCOME count/age;
- recovery validation duration and quarantine duration;
- restore-point age and data-loss window;
- recovery time by capability and aggregate;
- false-positive/false-negative rates for detection rules;
- stale authority/revocation rejection rate;
- provider ambiguity and duplicate-effect rate;
- percentage of resumed capabilities with complete signed recovery attestations.

RTO/RPO and numerical SLO targets remain OPEN until risk owners define them and fault-injection measurements establish achievable bounds. Do not combine low-risk and critical-service measurements into one average.

## 11. Cross-plane correlation and privacy

- Correlation IDs link operation, attempt, effect, verification, commit, incident and alert without merging their meanings.
- Trace context is untrusted input unless authenticated; it cannot select a principal, grant access or alter policy.
- Payloads, credentials, personal data and financial details are excluded from general telemetry by default.
- Evidence references resolve through purpose-bound access controls; digest visibility does not grant payload access.
- Data residency and retention apply to telemetry and incident artifacts as well as business records.
- Redaction is recorded as a transformation with actor, reason, policy and digest lineage; it does not rewrite the original audit history.
- Cross-tenant or cross-device correlation is allowed only where explicit purpose and authority permit it.

## 12. Failure-domain and independence requirements

- The evidence sink must not share the only storage, credentials, network route or administrative identity with the component being audited.
- Alert delivery must not depend solely on the region whose outage triggered the alert.
- Time source failure, key issuer failure, event broker failure and control-plane failure are distinct incident classes.
- Redundant replicas in one administrative/failure domain do not count as independent evidence anchors.
- A quorum of agents sharing one model/provider/corpus is not an independent incident review.
- Recovery reviewers must disclose shared dependencies and conflicts of interest.
- A single telemetry pipeline outage must not make all other planes appear healthy; observability availability is itself measured.

## 13. W01–W12 obligations

| Stream | Required observability and recovery contract |
|---|---|
| W01 Identity/trust | Authenticated event producers, identity/key revocation evidence, incident authority and scoped recovery permits |
| W02 Runtime/orchestration | Operation/attempt/effect correlation, unknown outcomes, dispatch/commit timelines and idempotent containment |
| W03 Memory/state/recovery | Durable audit/outbox, state watermarks, journal integrity, recovery checkpoint and evidence admission |
| W04 Agent Fabric | Worker identity/lease health, stale worker fencing, agent isolation and reassignment evidence |
| W05 Routing/providers/resources | Provider health/effect receipts, resource saturation, secret rotation and failover observability |
| W06 NEXUS/FRL/evidence | Provenance, verifier identity, evidence freshness, causal completeness and conflict disclosure |
| W07 MIRROR WORLD | Synthetic vs observed evidence labeling, model/calibration drift and strict simulation/actuation boundary |
| W08 Surfaces/devices/browser/offline | Device-local telemetry custody, disconnected buffer state, egress/network lease and rejoin evidence |
| W09 Security/crypto/audit/release | Independent audit anchoring, key lifecycle, tamper detection, incident containment and signed recovery |
| W10 Specialist/domain intelligence | Qualification freshness, domain-specific anomaly thresholds, jurisdiction and human escalation |
| W11 Global distribution/operations | Per-region/cell readiness, replication lag, partition detection, SLOs and disaster-recovery evidence |
| W12 Economy/governance/impact | Ledger reconciliation alerts, approval lineage, settlement uncertainty, dispute and impact assurance |

## 14. Proposed closure gaps

These are proposed architecture gaps; reconcile/deduplicate against existing IDs before treating them as separate backlog items.

| Gap | Streams | Required closure |
|---|---|---|
| GAP-W01-W09-AUTHENTICATED-OBSERVATION-PRODUCER-IDENTITY | W01/W06/W09/W11 | Producer identity, key, role, deployment and signed event provenance |
| GAP-W03-W09-DURABLE-LOSS-DETECTABLE-SECURITY-EVENT-JOURNAL | W03/W09/W11 | Crash-safe sequence, replication receipts, gap detection and bounded backpressure |
| GAP-W03-W09-INDEPENDENT-AUDIT-ANCHOR-AND-CHECKPOINT-CUSTODY | W03/W09/W11 | Independent checkpoint custody and externally verifiable retention |
| GAP-W01-W09-FEDERATED-INCIDENT-AUTHORITY-AND-SUCCESSION | W01/W09/W11 | Scoped incident commander, issuer, succession, quorum and no self-approval |
| GAP-W02-W09-CONTAINMENT-ACTION-PERMIT-AND-EFFECT-RECEIPT | W01/W02/W05/W09 | Exact authorization and verified effect for containment actions |
| GAP-W03-W09-ALERT-DELIVERY-ACKNOWLEDGEMENT-AND-ESCALATION | W03/W08/W09/W11 | Durable alert state, channel receipt, recipient acknowledgement and fallback |
| GAP-W06-W09-RECOVERY-ATTESTATION-AND-INDEPENDENT-RELEASE | W01/W06/W09/W10/W11 | Scoped signed recovery proof and independent approval |
| GAP-W09-W11-CAPABILITY-READINESS-AND-OBSERVABILITY-DEPENDENCY | W09/W11 | Per-capability readiness and explicit observability degradation behavior |
| GAP-W06-W10-DETECTION-RULE-CALIBRATION-AND-DRIFT | W06/W10/W11 | Ground-truth cases, false-positive/negative tracking and drift governance |
| GAP-W09-W11-CROSS-REGION-INCIDENT-EVIDENCE-AND-FAILURE-DOMAIN-SEPARATION | W03/W09/W11 | Independent evidence/alert paths across failure domains |
| GAP-W03-W09-INCIDENT-RETENTION-PRIVACY-AND-REDACTION-LINEAGE | W03/W06/W09/W12 | Purpose, retention, residency, access and immutable redaction provenance |
| GAP-W11-SLO-RTO-RPO-AND-FAULT-INJECTION-MEASUREMENT | W02/W03/W09/W11 | Risk-class objectives and measured recovery/failure evidence |

## 15. Acceptance criteria for later integration and verification

- Event schema binds producer identity, deployment, scope, time quality, causal IDs and evidence reference.
- Durable event journal survives restart and exposes sequence gaps, backlog and replica watermarks.
- Critical audit records have an independently controlled checkpoint/retention path.
- Alert transitions distinguish sent, delivered and recipient acknowledged; delivery failure remains visible.
- Incident authority and succession are explicit and cannot be self-assigned by the affected component.
- Containment action requires scoped authorization and returns an effect/verification receipt.
- Recovery release requires independent, signed, scope-limited RecoveryAttestation.
- Observability loss degrades affected capabilities according to policy; it cannot default to HEALTHY.
- Fault injection covers event sink loss, buffer exhaustion, clock skew, key rotation, alert provider outage, split-brain incident authority, recovery restart and false health signals.
- SLO/RTO/RPO values are measured by risk class and capability; no unsupported readiness claim.
- Privacy/residency/retention tests cover telemetry, traces, alerts and evidence artifacts.
- W01–W12 report structural, integration, operational and external assurance independently.

## 16. Open decisions

- Which event/trace schemas and canonical wire encoding are authoritative across Python/Kotlin/Go/Rust?
- Which events require durable synchronous acknowledgement versus bounded asynchronous replication?
- Which independent evidence anchors and alert providers are permitted per deployment/residency domain?
- Who issues incident authority, commander succession and high-impact recovery approval?
- What are the event retention, redaction, privacy, access and deletion rules?
- What constitutes independent review across shared model/provider/infrastructure dependencies?
- What are the per-capability SLO, RTO, RPO, detection, acknowledgement and containment targets?
- Which observability loss conditions block financial, critical, identity-root or physical-world actions?
- How are human escalation and emergency notification consented, audited and tested?
- Which external assurance or regulatory obligations apply to each private/critical deployment?

No vendor, telemetry backend, event broker, SIEM, paging system, consensus algorithm or numeric SLO is selected.

## 17. Closure boundary

This document is a source-bounded architecture proposal. It does not implement a durable event bus, external audit anchor, incident command service, notification delivery provider, distributed recovery authority or production SLO. No tests were run in this pass. W01–W12 remain **PARTIAL**; architecture completion, integration and comprehensive verification remain separate gates.
