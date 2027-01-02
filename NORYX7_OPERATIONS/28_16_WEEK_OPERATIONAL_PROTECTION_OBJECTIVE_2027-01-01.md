# 28 — 16-week operational protection objective and scale gates
Date: 2027-01-01

## Corrected mission requirement
The target is not a demonstration-only pilot. The 3–4 month objective is an operational NORYX7 protection capability, deployed within explicitly authorized environments, able to process and protect a multi-million-record data estate and protect selected systems, network segments and infrastructure assets.

This is an engineering target, not a claim that the current repository already meets it. No critical infrastructure, financial circuit, industrial control system or customer data estate is considered protected until the relevant deployment has passed its own acceptance tests, threat model, safety review and operational authorization.

## Strategic position
The desired long-term position is global strategic relevance and leadership through demonstrable security, reliability, interoperability, cost efficiency, standards participation and voluntary adoption. Do not design coercive lock-in, hidden access, forced dependency or a single unaccountable control plane. Preserve customer sovereignty, data portability, auditability, revocation and multi-vendor interoperability. These properties improve institutional trust and reduce antitrust and concentration risk.

## Definition of the 16-week operational objective
By the end of the window, the intended deliverable is a bounded but real production deployment, not a global Matrix completion claim:
- Multi-million-record ingestion, indexing, policy evaluation, integrity verification and recovery demonstrated against a declared dataset profile.
- Protection services deployed for a defined number and type of endpoints, workloads, APIs and network segments, with measured coverage and explicit exclusions.
- Identity, authorization, ActionGate, DefenseGate, Recovery leases, provider fencing, independent verification, durable journal and post-commit memory sequencing integrated in the actual execution path.
- Monitoring, incident response, key rotation/revocation, backup/restore, rollback, disaster recovery and operator runbooks exercised.
- Independent penetration/security review and workload/performance tests with reproducible reports.
- Signed deployment inventory, threat model, data-flow map, evidence bundle and service-level objectives.

## Four parallel execution waves

### Wave A — Weeks 1–2: close the control-plane integration gaps
- W01–W03: principal-bound intent, policy, worker identity and one canonical dispatch path.
- W04: DefenseGate composition in OperationalNORYXRuntime with a trusted zone resolver; fail closed on missing/stale zone authority.
- W05–W06: lease-aware provider dispatch; revalidate Recovery epoch immediately before dispatch; define recipient-side atomic fence contract.
- W07–W09: independent receipt/verifier binding, commit sequencing and qualification revision revalidation at effect boundary.
- W10–W12: deployment threat model, data classification, KMS/HSM integration plan, observability and test environment.
Exit gate: integration tests demonstrate deny-by-default across the full protected effect path, including crash, replay, stale epoch, revoked principal, suspended qualification and unavailable verifier.

### Wave B — Weeks 3–6: make the protected core deployable
- Complete durable recipient adapter for supported effect classes; never label a reference SQLite recipient as generic production fencing.
- Complete encrypted journal/memory lifecycle, signed provider receipts, independent verifier policy and reconciliation.
- Establish key custody, rotation, revocation, recovery and least-privilege operator roles.
- Package repeatable deployment profiles for endpoint, server/workload and gateway; provide safe rollback.
- Establish telemetry with privacy minimization, tamper-evident audit and alert routing.
Exit gate: reproducible install/upgrade/rollback, disaster-recovery exercise, independent security review of the protected path, and no unresolved critical/high findings in the deployment scope.

### Wave C — Weeks 7–10: prove scale and resilience
- Benchmark the declared multi-million-record workload: ingestion, lookup, policy decision, integrity scan, evidence write, recovery and restore.
- Measure throughput, p50/p95/p99 latency, CPU, memory, storage growth, queue depth, error rate and recovery time; publish raw test configuration and results.
- Run concurrency, load, soak, crash/restart, network partition, replay, failover and restore tests.
- Validate network/egress enforcement at the actual OS/network boundary; application policy alone is not proof of host-wide enforcement.
- Validate node enrollment, identity, synchronization and revocation across multiple nodes.
Exit gate: all declared SLOs met under repeatable load; no silent data loss; recovery and reconciliation meet declared RPO/RTO; all deviations documented.

### Wave D — Weeks 11–16: controlled operational rollout
- Deploy first to owned or explicitly authorized assets and isolated staging environments.
- Expand in rings: observe-only → enforce on low-risk workloads → enforce on approved production scope.
- For infrastructure and financial circuits, begin with monitoring, integrity, identity and policy enforcement around the system. Do not directly actuate safety-critical industrial/electrical processes without domain-certified safety controls, independent interlocks and operator authorization.
- Conduct external red-team exercise, incident simulation, key compromise drill, rollback and disaster recovery.
- Produce customer/institutional evidence packs and interoperability interfaces.
Exit gate: signed acceptance by asset owner, security authority and operations; documented coverage, residual risk, rollback, incident ownership and service support.

## W01–W12 concurrent workstream acceptance
| Workstream | 16-week deliverable |
|---|---|
| W01 Identity | Proof-bound enrollment, device/principal binding, revocation and key lifecycle |
| W02 Intent/policy | Runtime-owned intent and mandatory policy validation at all protected boundaries |
| W03 Agent/worker | Single auditable dispatch authority and qualification-aware worker admission |
| W04 Defense | DefenseGate enforced in canonical runtime with authoritative zone registry |
| W05 Recovery | Durable epoch-aware lease bound to dispatch |
| W06 Provider/recipient | Supported recipient adapter with atomic fence+effect semantics and reconciliation |
| W07 Evidence | Independently verified provider receipts and verifier attestations |
| W08 Journal/memory | Durable commit before memory publication; crash-safe replay/reconciliation |
| W09 Qualification | Current revision checked at effect boundary; stale/suspended skills blocked |
| W10 Network/offline | Real OS/network enforcement and tested supported offline/partition behavior |
| W11 Federation/finance | Fixed-epoch quorum, membership governance, auditable settlement evidence; no unsupported finality claims |
| W12 Deployment | KMS/HSM, observability, packaging, runbooks, restore and multi-node evidence |

## Required measurement sheet
No numerical capacity claim is allowed until it is measured. For each workload profile record:
- Dataset size, record size distribution, classification and retention.
- Endpoint/node count, concurrent principals and concurrent operations.
- Ingest and lookup throughput; policy/authorization latency; p50/p95/p99.
- CPU, memory, storage, network bandwidth and replication overhead.
- Integrity scan rate, journal growth, backup duration and restore duration.
- Failure injection results, data-loss count, replay rejection and recovery time.
- Security findings by severity, tested attack paths and residual risk.
The term “millions of data” must be expressed as a dataset profile and service capacity, not conflated with millions of simultaneously protected endpoints or physical circuits.

## Non-negotiable release gates
- No deployment to third-party assets without explicit authorization and agreed scope.
- No claim of end-to-end protection based solely on unit tests, code presence, a dashboard or a passing CI run.
- No claim of recipient fencing without atomic enforcement at the effect recipient.
- No claim of OS/network control from application-level egress policy alone.
- No unreviewed autonomous actuation of safety-critical infrastructure.
- No single administrator, node or model can silently override identity, policy, audit or recovery controls.
- No customer lock-in by withholding data, keys, logs or portability.
- Every release gate is evidence-backed and tied to the exact deployed artifact digest.

## Current repository status at planning time
- PR #213 source HEAD: `6c1ece25d585501f820e0dddfbd2f3605bfe93f5`.
- Base: `7d900bc75843ea968aa5886d251dbfac83a5d93c`.
- PR open, draft, unmerged.
- At source HEAD: five GitHub Actions workflows completed successfully; Foundation Verification was in progress at last query.
- This document changes the target and acceptance plan only. It does not itself implement or prove any runtime integration or deployment capability.
