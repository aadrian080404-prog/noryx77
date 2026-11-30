# NORYX7 — Cross-plane issuer, authority, attestation and receipt ownership architecture

**Status:** architecture proposal; no runtime implementation or assurance claimed  
**Scope:** W01–W12; all planes, surfaces, nodes, external providers and governance domains  
**Constraint:** architecture-only. No source, tests, workflows, dependencies, deployment or frozen baseline are modified.

## 1. Purpose

NORYX7 spans human, service, agent, device, model, provider, simulation, storage, regional and external institutional boundaries. These participants produce statements that look similar in a log but have fundamentally different authority: an agent can report an observation, a policy authority can issue a grant, a tool adapter can report a dispatch attempt, an external provider can acknowledge an effect, an independent verifier can evaluate evidence, and a state authority can commit an aggregate transition.

If these statements are collapsed into one generic "verified" flag, the system can mistake:
- an identity label for an authenticated principal;
- a plan or capability request for permission;
- a dispatch receipt for a completed external effect;
- a local acknowledgement for a remote commit;
- a hash or signature for truth;
- a simulation result for an empirical observation;
- a model confidence score for calibrated probability;
- a monitoring alert for incident authority;
- an agent's self-assessment for independent qualification;
- a ledger entry proposal for settled funds;
- a device heartbeat for trusted reachability.

This architecture defines an issuer/consumer matrix, typed authority domains, receipt semantics, delegation and independence constraints, and cross-stream closure obligations. It is the normative design target until the relevant ADRs are explicitly decided.

## 2. Core rule: authority is typed, scoped, and non-transitive

An issuer can make only the claims granted by its enrolled identity, authority domain, key, policy epoch, scope, validity interval and evidence contract. A consumer MUST validate issuer identity, signature, audience, scope, freshness, revocation state, schema, causal binding and policy before relying on a statement.

Authority does not transfer by implication:
- a principal authenticating a request does not authorize every requested action;
- a planner proposing a task does not authorize execution;
- an orchestrator delegating work does not transfer its own root authority;
- an agent's result does not authorize its own admission;
- an executor reporting success does not prove an external effect;
- an external provider acknowledgement does not authorize internal state mutation;
- a verifier passing a check does not commit state;
- a state commit does not prove the underlying claim is true;
- a regional coordinator does not own every aggregate in its region;
- an audit anchor preserves evidence but does not decide policy;
- a model/provider cannot certify its own independence or calibration;
- a governance vote cannot bypass identity, ledger or legal settlement rules.

## 3. Canonical authority domains

| Domain | Authority it may issue | Explicitly not authoritative for |
|---|---|---|
| Human principal | Intent, consent, approval, revocation request within authenticated scope | Technical proof, service identity, automatic legal/financial settlement |
| Identity authority | Principal/device/workload enrollment, credential status, binding and revocation | Action-specific permission unless separately delegated |
| Policy authority | Policy decision and policy epoch for a defined resource/action/context | Execution success or external effect |
| Capability authority | Scoped, attenuated, expiring delegation grant | Root identity, unrelated resources or broader permissions |
| Runtime coordinator | Admission, plan lifecycle, dispatch scheduling and cancellation request | Policy root, provider effect, state commit |
| Agent principal | Scoped task result, observation, proposed action, progress and evidence references | Self-enrollment, self-authorization, self-qualification or final commit |
| Tool/executor | Dispatch attempt and locally observed execution output | External effect where provider confirmation is required |
| External effect issuer | Provider-side acceptance, execution, settlement or rejection within its own system | NORYX7 policy, internal memory promotion or global state commit |
| Evidence verifier | Result of a declared verification procedure and checker version | Unchecked facts, issuer identity outside its trust scope, state commit |
| State authority | Aggregate sequence, durable commit/rejection and authoritative state version | Factual truth beyond committed evidence and policy |
| Audit/checkpoint authority | Custody, sequence, checkpoint inclusion and tamper-evidence | Authorization, factual correctness or incident resolution |
| Incident authority | Incident declaration, containment authorization and escalation within scope | Root-key replacement or recovery release without required independent approval |
| Recovery authority | Recovery epoch, fencing, reconciliation and release attestation | Rewriting history or fabricating missing provider receipts |
| Simulation authority | Scenario manifest, model/configuration, run identity and simulated observations | Real-world state, empirical proof or live-system authorization |
| Domain authority | Domain-specific qualification, constraints, review and escalation | Cross-domain legal authority without explicit mandate |
| Ledger/settlement authority | Double-entry posting, settlement status and reconciliation within licensed boundary | General identity, policy or impact truth |
| Governance authority | Proposal, vote, mandate and accountable human decision | Bypass of law, safety policy, financial controls or cryptographic authorization |

## 4. Typed issuer and receipt envelope

All cross-process or cross-language authoritative records SHOULD share a canonical envelope, while retaining domain-specific payload schemas.

Required envelope fields:
- `record_id`, `record_type`, `schema_id`, `schema_version`;
- `issuer_principal_id`, `issuer_kind`, `issuer_key_id`, `issuer_authority_domain`;
- `subject_id`, `subject_type`, `audience`, `tenant_or_security_domain`;
- `operation_id`, `attempt_id`, `effect_id`, `aggregate_id`, `causation_id`, `correlation_id` where applicable;
- `scope`, `resource`, `action`, `constraints`, `policy_id`, `policy_epoch`;
- `issued_at`, `not_before`, `expires_at`, `observed_at`, `accepted_at` with clock-quality metadata;
- `authority_epoch`, `aggregate_sequence`, `base_version`, `result_version` where applicable;
- `payload_digest`, `canonicalization_profile`, `provenance_refs`;
- `signature_algorithm`, `signature`, `certificate_or_key_chain_ref`;
- `revocation_snapshot_or_epoch`, `trust_bundle_version`;
- `status`, `limitations`, `supersedes`, `retracts` where applicable.

The envelope does not make every record a capability. A record's schema and authority domain determine its permitted claims. Unknown critical fields, unsupported versions, wrong audience, stale authority epoch, invalid signature or missing causal binding MUST fail closed for protected actions.

## 5. Canonical record families and distinct meanings

| Record family | Issuer | Consumer | Meaning |
|---|---|---|---|
| PrincipalCredential | Identity authority | Ingress, policy, runtime | Authenticated principal identity and validity |
| ConsentRecord | Authenticated human/principal | Policy, data access, governance | Scoped permission or withdrawal |
| PolicyDecision | Policy authority | Coordinator, executor, audit | Allow/deny/obligations for one request context |
| DelegationGrant | Capability authority or authorized delegator | Agent/runtime/tool | Attenuated, bounded authority |
| AdmissionReceipt | Runtime coordinator | Scheduler, audit | Work accepted into a defined execution lifecycle |
| DispatchAttempt | Executor/runtime | Reconciler, audit | A particular attempt was made |
| EffectReceipt | External provider or trusted local effect observer | Reconciler, verifier | Provider-side or physical effect outcome |
| VerificationReceipt | Independent or policy-approved verifier | Commit authority, audit | Declared checks and their bounded result |
| StateCommitReceipt | Aggregate state authority | Memory, clients, audit | Authoritative committed version/sequence |
| SyncReceipt | Remote receiving authority | Offline outbox, recovery | Remote acceptance/commit at a stated stage |
| EvidenceAttestation | Evidence custodian/verifier | NEXUS, FRL, memory, domains | Source/custody/transformation/verification claims |
| SimulationReceipt | Simulation authority | MIRROR WORLD, evaluator | Run identity and simulated result only |
| QualificationAttestation | Qualification authority | Agent admission, specialist router | Skill/competence within evaluated scope and expiry |
| IncidentReceipt | Incident authority | Security, runtime, recovery | Incident state and authorized containment |
| RecoveryAttestation | Recovery authority plus independent approver where required | Runtime, state, audit | Reconciliation and bounded release authorization |
| LedgerPostingReceipt | Ledger authority | Finance, governance, audit | Balanced posting and ledger sequence |
| SettlementReceipt | Payment/settlement provider | Ledger reconciler | Provider-side settlement status |
| GovernanceDecision | Authenticated governance authority | Policy/ledger/domain | Mandate, vote or accountable decision within charter |

No generic `success=true` or `verified=true` field may replace these semantic distinctions.

## 6. Cross-stream issuer/consumer ownership matrix

| Stream | Issuer responsibilities | Required consumers | Non-authoritative inputs that must remain non-authoritative |
|---|---|---|---|
| W01 Identity/trust | Enrollment, credentials, revocation, policy and capability issuers | All streams and all ingress surfaces | Usernames, client IDs, agent names, device labels, caller-supplied principal strings |
| W02 Runtime/orchestration | Admission, coordinator lifecycle, dispatch coordination | W03/W04/W05/W08/W09/W11 | Plan, prompt, model output or orchestration state as permission |
| W03 State/recovery | Aggregate owner, sequence, commit, checkpoint, reconciliation | Memory, runtime, offline sync, finance, audit | Local queue ACK, uncommitted write, replica metadata, cached version |
| W04 Agent fabric | Agent identity-bound task receipts, qualification requests, delegation use | Runtime, verifier, memory, domain routers | Skill registration, heartbeat, self-reported score, same-task consensus |
| W05 Routing/resources | Placement and reservation receipts, provider routing metadata | Runtime, agents, operations, finance | Static tier label, advertised capacity, provider preference as authorization |
| W06 Semantics/evidence | Claim, source, lineage, contradiction and verifier receipts | Memory, reasoning, simulation, domain specialists, governance | Hash-only provenance, model confidence, repeated correlated sources |
| W07 MIRROR WORLD | Scenario and simulation receipts, calibration evidence | W06/W09/W10/W11 and Reality Bridge policy | Synthetic observation as empirical fact or real action authorization |
| W08 Surfaces/devices | Device enrollment requests, local observations, offline pending records | W01/W02/W03/W09/W11 | Browser origin, UI gesture, network presence or device heartbeat as authority |
| W09 Security/assurance | Security event, audit checkpoint, incident, containment and recovery records | All streams | Diagnostic event as authenticated fact; alert as authorization; local hash chain as external anchor |
| W10 Domain fabrics | Domain qualification and bounded specialist attestations | W04/W06/W07/W09/W12 | Generic agent capability or uncalibrated domain score |
| W11 Global operations | Regional health/capacity observations, placement and resilience evidence | W02/W03/W05/W08/W09/W12 | Region status as aggregate ownership; telemetry as proof of effect |
| W12 Economy/governance | Ledger, settlement, mandate, vote and impact receipts | W01/W03/W06/W09/W10/W11 | Payment intent as settlement; ledger proposal as posting; activity count as verified impact |

## 7. Required separation of identities

The system MUST distinguish:
- human principal;
- service/workload principal;
- device principal;
- agent principal;
- model/provider identity;
- tool/executor identity;
- evidence source identity;
- verifier identity;
- state/aggregate authority;
- external provider issuer;
- governance/organizational authority.

A single process may host several roles, but its credentials and records MUST identify which role is speaking. A principal may act through an agent only via an explicit delegation chain that preserves the originating principal, delegator, delegate, audience, resource scope, constraints, expiry and revocation epoch.

A model name, vendor name, endpoint URL or API key label is not sufficient proof of provider identity. A device ID supplied by the caller is not device enrollment. A verifier label is not proof of independence.

## 8. Delegation and authority attenuation

Each delegation MUST be a strict subset of its parent grant:
- scope cannot expand;
- expiry cannot exceed parent expiry;
- audience cannot widen without explicit policy;
- resource and tenant boundaries cannot be relaxed;
- prohibited actions remain prohibited;
- subdelegation is disabled unless explicitly granted;
- revocation propagates through descendants according to a bounded freshness contract;
- delegation use is bound to operation and attempt identifiers;
- replay protection and one-time semantics are explicit where required.

Delegation chain validation checks issuer authority at every hop. An agent may further delegate only the portion explicitly permitted. A plan step, agent assignment or tool manifest does not create a delegation.

## 9. External effects and transaction proof

The canonical lifecycle MUST keep separate:
1. request accepted;
2. policy authorized;
3. capability issued;
4. work admitted;
5. dispatch attempted;
6. external provider accepted;
7. external effect executed or rejected;
8. effect independently observed where required;
9. verification performed;
10. aggregate state committed;
11. memory/evidence promotion accepted;
12. audit checkpoint anchored.

Timeout after dispatch is `UNKNOWN_OUTCOME`, not failure and not success. Retrying requires idempotency key and provider-specific reconciliation. A provider receipt proves only the provider's stated stage; a NORYX7 commit receipt proves only the internal aggregate transition.

For finance, `PAYMENT_INTENT`, `AUTHORIZED`, `SUBMITTED`, `PROVIDER_ACCEPTED`, `SETTLED`, `REVERSED`, `RECONCILED` and `LEDGER_POSTED` remain distinct. No user balance, treasury or impact metric is updated from an intent or unconfirmed provider result.

## 10. Evidence, verification and independence

Every verification receipt names:
- exact proposition or invariant checked;
- subject and input digests;
- checker identity, version, configuration and trust basis;
- source/evidence references and provenance;
- procedure, thresholds, limitations and result;
- whether the checker is independent of producer and in which dimensions;
- reproducibility or replay requirements;
- validity interval and invalidation triggers.

Independence is multidimensional: model, provider, training corpus, retrieval source, prompt, toolchain, evaluator, operator, infrastructure and failure domain. Distinct agent IDs alone do not prove independent corroboration. A verifier cannot attest to its own independence without external evidence.

A cryptographic signature authenticates the issuer's statement under a trust policy; it does not establish semantic truth. A digest binds bytes; it does not prove origin, consent, capture time or custody. A proof checker proves only the proposition under the declared formal system and checker trust assumptions.

## 11. Incident and recovery authority

Security event producers emit authenticated observations. Detection systems may correlate and raise alerts, but incident declaration and containment require an explicit incident authority policy. Containment actions are individually scoped, logged and reconciled with effect receipts.

Recovery requires:
- authenticated incident and affected authority scope;
- credential/key compromise assessment and revocation epoch;
- aggregate ownership and fencing status;
- durable event/outbox/inbox reconciliation;
- provider unknown-outcome reconciliation;
- state/evidence consistency checks;
- independent recovery review where risk demands it;
- a new authority epoch and explicit release receipt.

A recovery process cannot silently discard unresolved events or convert unknown outcomes to success. An audit checkpoint or restored backup cannot replace authorization to resume.

## 12. Simulation and reality separation

Simulation issuers are isolated from real-world issuers by trust domain, key namespace, audience and schema. Simulation receipts MUST carry an explicit simulated-world marker and scenario/model/configuration digests. They cannot be consumed as real effect receipts.

Reality Bridge requires a separate policy grant, authorized human approval where applicable, target ownership proof, bounded action allowlist, environment identity, rollback/containment plan, and live effect observation. Simulation success does not imply the Reality Bridge is authorized or safe.

## 13. Memory admission and durable knowledge

Memory ingestion MUST preserve the distinction between:
- raw observation;
- source-authenticated evidence;
- extracted claim;
- derivation;
- verifier result;
- domain admission;
- canonical state commit;
- later correction, retraction, expiry or supersession.

A model/agent may propose memory. It cannot alone authorize canonical promotion. Promotion requires provenance, policy, evidence state, authority and retention checks. A state commit makes a record canonical within its aggregate authority; it does not make the proposition universally true.

## 14. Polyglot and device interoperability

Python, Kotlin, Go, Rust and external services MUST share a versioned canonical serialization and signature profile for authoritative records. The profile defines:
- deterministic field ordering and canonical bytes;
- Unicode and numeric normalization;
- duplicate-key rejection and unknown-critical-field behavior;
- timestamp and clock-quality representation;
- digest and signature algorithm identifiers;
- key ID and trust-chain representation;
- enum evolution and compatibility rules;
- replay/nonce/idempotency handling;
- maximum record size and bounded parsing;
- test vectors and cross-language conformance cases.

No language may treat a local boolean, exception, HTTP status, UI state or in-memory object identity as a portable authority receipt.

## 15. Key custody, trust roots and issuer lifecycle

Issuer keys are scoped to a role and authority domain, not merely a process. Key lifecycle includes generation, enrollment, activation, rotation, overlap, revocation, compromise, recovery, destruction, audit and trust-bundle distribution.

Production root custody must be separated from application runtime. Device secure hardware, platform keystore, KMS/HSM or external trust anchors are deployment-specific dependencies and are not assumed present by this architecture. A local test key or in-process registry is not production root authority.

Trust-bundle freshness is bounded. During partition, action classes have explicit maximum revocation staleness; irreversible/high-risk actions fail closed when current trust cannot be established.

## 16. W01–W12 acceptance obligations

| Stream | Architecture acceptance |
|---|---|
| W01 | One principal/issuer taxonomy, enrollment and revocation authority; policy and capability separated |
| W02 | One operation coordinator contract; plan/admission/dispatch/effect/commit receipts distinct |
| W03 | Aggregate owner, commit issuer, sequence, fencing, offline sync and reconciliation defined |
| W04 | Agent principal, delegated scope, qualification issuer, lease and result admission defined |
| W05 | Placement/reservation authority separated from provider/model identity and policy |
| W06 | Claim/evidence/verifier issuer, provenance, calibration and independence rules defined |
| W07 | Simulation issuer isolated from reality and bridge authorization |
| W08 | Device enrollment, surface origin and offline observations non-authoritative until validated |
| W09 | Security event, audit anchor, incident, containment and recovery issuers separated |
| W10 | Domain qualification and escalation authority scoped and versioned |
| W11 | Regional telemetry and capacity distinct from global state ownership and commit |
| W12 | Ledger, settlement, governance and impact issuers with distinct receipt lifecycles |

## 17. Open decisions requiring ADRs

- Which identity authority enrolls human, device, agent and workload principals, and how multi-root trust is reconciled.
- Which component issues policy decisions and capabilities; whether capability authority is centralized per trust domain or federated.
- Canonical issuer/key registry, revocation distribution, trust-bundle freshness and offline policy.
- Canonical aggregate ownership and state-commit issuer; region failover and fencing semantics.
- Independent verifier qualification and conflict-of-interest policy.
- Provider-specific effect receipt adapters and reconciliation contracts.
- Audit anchor custody and incident authority succession.
- Simulation trust roots and Reality Bridge approvals.
- Domain qualification bodies and legally accountable human roles.
- Ledger and settlement provider boundaries, regulated custody and governance authority.
- Canonical polyglot serialization/signature profile and schema compatibility policy.
- Evidence retention, deletion, redaction and audit legal holds.

## 18. Closure and non-claims

This document specifies the architecture target; it does not prove that the repository currently implements a unified issuer registry, distributed key custody, provider effect receipts, external audit anchors, independent verifiers, production incident authority, settlement rails or a canonical polyglot signature profile.

Source-level reviews already described in related architecture audits are bounded to the inspected snapshot and call sites. A component name, file path, cryptographic primitive, typed object, local registry or test fixture is not proof of a complete authority lifecycle.

All W01–W12 remain **PARTIAL**. This document may move to DECIDED only after the open issuer/authority ADRs are resolved and the five governing registers link the decisions and acceptance evidence. Integration and comprehensive verification remain later phases after explicit architecture freeze approval.
