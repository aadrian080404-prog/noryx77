# NORYX7 Unified Cognitive–Decision–Action Lifecycle and Cross-Plane Conformance Architecture

**Status:** architecture-only cross-stream synthesis; proposal, not accepted ADR  
**Scope:** W01–W12; primary W01/W02/W03/W04/W05/W06/W07/W09, with W08/W10/W11/W12  
**Change boundary:** architecture documents and closure registers only

## 1. Purpose

Define one auditable lifecycle from incoming intent to verified, committed outcome and carefully admitted learning. This document binds the existing operation identity/commit, authority/receipt, federated cognition, agent fleet, Mirror World and memory architectures into one end-to-end contract.

The system must never conflate:
- understanding a request with accepting it;
- generating a plan with authorizing it;
- assigning an agent with granting it authority;
- dispatching a call with producing an external effect;
- receiving output with verifying its correctness;
- verification with durable commit;
- durable commit with permission to learn or generalize;
- simulation with observation of the real world;
- agent consensus with independent corroboration.

**Canonical invariant:** each transition has one accountable owner, typed inputs, explicit preconditions, a typed output receipt, a durable correlation identity, a failure/unknown state and a declared next authority. No stage can self-certify the result of a later stage.

## 2. Source snapshot and bounded implementation observations

The following source files were fetched from the architecture branch during this pass. Blob SHA identifies the inspected content:

| Source | Blob SHA | Bounded observation |
|---|---|---|
| `core/operational_runtime.py` | `0106879b43b8de90a87a11ca9c361be72ab37072` | Composes planner, operational fabric and runtime; composition exists locally, not proof of a universal ingress root. |
| `core/operational_fabric.py` | `a2f6a46c1fdec47f3fe1f95f6c20f9848673f127` | Local supervisor/router/agent execution path; does not by itself prove global leases, durable capacity or external effect reconciliation. |
| `core/planning.py` | `e9dbf86b1a90ce6d9e8a7af8445ddb73cbcaedd5` | Plan/step structures and planner contracts; a plan object is not proof of feasibility, authorization or execution. |
| `core/supervisor.py` | `f9350dfd1a31105a2d5b8d2e11674a6d38fcae5e` | Local agent selection/admission decision; not a federated scheduler or lease issuer. |
| `core/agent_runtime.py` | `c6e0b0edd40fdcfc2264e8dc19ba5ae43b0187da` | Local agent lifecycle/heartbeat primitives; not durable distributed worker lease/fencing. |
| `core/system_fabric.py` | `cf28bd8a144480467b6bd2cf3726b510a7b7924f` | Validates shared local object composition; does not establish cross-region authority or ingress parity. |
| `ecosystem/front_runtime.py` | `e8594cd69b271070691137ed752fc65027cb5d30` | Front adapters bind dispatch to runtimes; not proof every hosted, gateway, browser and JARVIS route uses one canonical pipeline. |
| `ecosystem/runtime_dispatch.py` | `9f4f628c322aabb571fce64d54c3d6740cb142fd` | Checks dispatch authorization/topology and produces a dispatch receipt; receipt evidence is not an external effect/verification/commit proof. |
| `jarvis/core/orchestrator.py` | `393221d528343e2854582a1fae9ae9ad8d719ff3` | Standalone JARVIS plan validation and sequential policy-mediated execution; distinct composition path. |
| `noryx7_runtime/engine.py` | `128e0522cb2234e115ae2b2e770279374a633a4d` | Bounded ordered execution with authorization/replay/reservation/verifier/journal/commit interfaces; not proof every other surface uses this engine or that all adapters are globally durable. |

These observations are limited to the exact blobs and call paths above. Related architecture documents contain broader but snapshot-bounded findings. No source code was modified and no runtime test was run in this pass.

## 3. Canonical lifecycle at a glance

`RECEIVED → NORMALIZED → UNDERSTOOD → DECOMPOSED → DELIBERATED → PLANNED → AUTHORIZED → ADMITTED → RESERVED → DISPATCHED → EFFECT_PENDING → EFFECT_CONFIRMED | EFFECT_REJECTED | UNKNOWN_OUTCOME → VERIFIED | REJECTED | INCONCLUSIVE → COMMIT_PENDING → COMMITTED_LOCAL → COMMITTED_FEDERATED (when required) → LEARNING_REVIEW → MEMORY_ADMITTED → CLOSED`

This is a logical lifecycle, not a requirement that every operation use every state. Read-only answers, local-only tasks and offline work may use narrower paths. Skipped states require an explicit policy-defined transition; they must never be silently inferred from a missing receipt.

Terminal/holding states include CANCELLED_BEFORE_EFFECT, DENIED, EXPIRED, QUARANTINED, DISPUTED, COMPENSATION_PENDING and MANUAL_REVIEW. UNKNOWN_OUTCOME is nonterminal until reconciled or explicitly closed under an authorized risk policy.

Each transition records operation_id, current state/version, actor, authority, input receipt references, output receipt, causal parent, policy epoch and reason. Attempt-level states are separate from logical operation state.

## 4. Stage contracts and accountable ownership

### S00 — Intent receipt and provenance (W01/W02/W08)

Input may be text, voice, image, document, API request, device event or authorized system observation. Capture original bytes/reference, content digest, modality, source, capture method, user/device principal, consent/purpose, ingress, time context and transformation lineage. Do not treat a client-supplied user label as authenticated identity.

Output: IntentReceipt. Failure: malformed/unauthenticated input is rejected or quarantined; uncertain identity cannot gain privileged capabilities.

### S01 — Normalization and canonical identity (W02/W03/W09)

Resolve principal, tenant, intent_id, operation_id, idempotency key, modality references, locale/units, deadlines, risk/data class and requested effects. Preserve raw input and normalized form as separate immutable records. Deduplicate only with canonical scope and authorized idempotency policy; similar wording is not proof of same operation.

Output: NormalizedIntentReceipt. Failure: ambiguity remains explicit and requests clarification or a safe bounded interpretation.

### S02 — Understanding and epistemic assessment (W06/W10)

Produce a structured interpretation:
- objective and desired outcome;
- entities, constraints, scope and non-goals;
- known facts and evidence provenance;
- assumptions and uncertainties;
- missing information and ambiguity;
- safety, privacy, jurisdiction and impact classification;
- conditions that would falsify the interpretation.

Separate user-stated facts, retrieved claims, inference and model-generated hypotheses. Do not invent missing user intent. Output: UnderstandingReceipt with claim/evidence references and uncertainty dimensions.

### S03 — Decomposition and dependency graph (W02/W04/W05)

Convert objective into typed task DAG with inputs, outputs, dependencies, required capabilities, effect class, resource/cost envelope, deadline, data residency, evidence criteria, retry policy and stop conditions. Distinguish independent branches from dependent steps. Every subtask inherits an attenuated authority scope; child tasks cannot broaden parent authority.

Output: TaskGraphReceipt. Failure: unsplittable or unbounded task is deferred, narrowed or rejected.

### S04 — Deliberation and alternative hypotheses (W04/W06/W07/W10)

Generate alternatives, competing causal hypotheses, counterexamples and predicted observations. Record branch lineage, premises, evidence, falsifiers, model/provider/tool versions and resource budget. Identify common-cause dependencies among agents. An ensemble is not independent merely because it has multiple IDs.

Output: DeliberationReceipt including accepted/rejected/parked branches and unresolved dissent. High-impact uncertainty triggers abstention or human review.

### S05 — Plan synthesis and feasibility (W02/W04/W05/W11)

Select a plan based on evidence, dependencies, capability, capacity, locality, provider quotas, deadlines, cost and failure domains. Verify DAG completeness and resource feasibility. The planner may propose; it cannot grant permission or reserve resources. Simulated feasibility is explicitly SIMULATED.

Output: PlanReceipt binding exact plan digest, assumptions, alternatives, constraints, expected effects, verifier criteria and rollback/compensation strategy. A plan with missing dependencies is not dispatchable.

### S06 — Policy decision and delegation (W01/W09/W12)

Authorize the exact principal, operation, task, action, resource, data class, destination and time window. Validate consent, purpose, least privilege, policy/revocation freshness, delegation chain, separation of duties and budget authority. Bind authorization to plan digest and policy epoch. User confirmation is required for designated consequential actions.

Output: AuthorizationReceipt or DenialReceipt. Plan revision, destination change, scope increase or expired policy requires reauthorization. Agent/scheduler cannot self-issue authority.

### S07 — Qualification, admission and resource reservation (W04/W05/W10/W11)

Check worker identity, skill qualification, artifact/configuration attestation, failure-domain suitability, resource offer freshness, quota, cost, residency and network presence lease. Reserve capacity atomically and issue execution lease/fencing token. No sensitive payload is released before required authorization and attestation.

Output: AdmissionReceipt, CapacityReservation and ExecutionLease. Capacity registration/heartbeat alone is insufficient. Failure returns to scheduling or safe defer; no phantom slot.

### S08 — Dispatch and execution (W02/W04/W05/W08)

Dispatch exact task digest under the lease. Record attempt_id, worker incarnation, provider reference, input/output digests, tool/model versions, egress lease and deadline. Keep operation identity stable across attempts. Dispatch receipt proves only accepted dispatch, not completed effect.

Output: DispatchReceipt and AttemptRecord. Late/stale worker output is quarantined unless current fencing/lease permits its use.

### S09 — External effect observation and reconciliation (W05/W08/W09)

For external side effects, obtain provider/target EffectReceipt or an independently acquired observation. Bind provider idempotency reference, target identity, effect digest, result scope and source authority. On timeout, network loss or process crash, transition to UNKNOWN_OUTCOME and query/reconcile before retry. Compensation is a new authorized operation.

Output: EffectReceipt, EffectRejectedReceipt or unresolved UnknownOutcomeRecord. A successful local function return does not prove a remote effect.

### S10 — Verification and evaluation (W06/W07/W09/W10)

Verify the actual claim and effect against predeclared criteria using admissible evidence. Check semantic entailment, source custody, scope, freshness, contradictions, reproducibility, common-cause independence and risk-specific coverage. Distinguish structural checks, simulation, independent observation and domain expert review. Verifier authority and implementation must be separate from the executor for claims requiring independence.

Output: VerificationReceipt with claim coverage, limitations, method, evaluator, independence domains, evidence references and disposition. Boolean success or nonempty output is not enough for high-impact claims.

### S11 — State and knowledge commit (W03/W09/W11)

Commit only the verified state transition to the aggregate owner, with expected version/fencing token, causal parents and admissible VerificationReceipt. Record local/regional/federated commit level. Acknowledgment, replication digest or memory write is not a commit receipt. Conflicts follow aggregate authority policy.

Output: StateCommitReceipt and, if required, FederatedCommitReceipt. Commit failure remains pending/reconciling; do not mark CLOSED.

### S12 — Learning review and memory admission (W03/W06/W10/W11)

Assess whether operation outcome is eligible to become episodic, semantic or procedural memory. Separate user-private, tenant, device, regional and federated scopes. Require retention/deletion policy, provenance, contradiction status, calibration impact and owner approval. Failed, disputed, simulated-only or uncommitted outputs cannot be promoted as verified knowledge.

Output: LearningAdmissionReceipt, MemoryAdmissionReceipt or NonAdmissionReceipt with reason. Procedural learning requires separate qualification and regression evidence; a single successful run is not a validated skill.

### S13 — Closure and audit (W03/W09/W11/W12)

Close only when all required effects, verification, commits, budget reconciliation, receipts and notifications have reached policy-defined terminal states. Pending unknown effects, unresolved high-risk contradictions, missing commit, expired lease or unreviewed consequential change block closure.

Output: ClosureReceipt binding the complete receipt graph, final state, remaining limitations and retention policy.

## 5. Cross-cutting control planes

The lifecycle is governed by orthogonal planes; none substitutes for another.

- **Identity/authority plane (W01/W09):** who may request, authorize, delegate, execute, verify, commit and revoke.
- **Cognitive plane (W02/W04/W06/W10):** understand, branch, reason, plan, qualify and verify.
- **Execution/resource plane (W04/W05/W11):** reserve, lease, place, dispatch, meter and recover.
- **Reality/evidence plane (W05/W06/W07/W08):** observe, simulate, compare, preserve custody and quantify uncertainty.
- **State/memory plane (W03/W11):** journal, aggregate ownership, commit, replicate, reconcile and admit memory.
- **Security/continuity plane (W08/W09/W11):** egress, device sovereignty, cryptographic trust, incident, partition and recovery.
- **Economic/governance plane (W12):** budget, settlement, compensation, decision rights, impact and accountability.

A control-plane decision must be represented by its own receipt and authority. Cognitive output cannot silently become an identity or policy decision.

## 6. Cross-ingress parity and composition rules

Every ingress—hosted API, gateway, browser, JARVIS, device, offline adapter, specialist and internal agent—must map to the same canonical lifecycle contracts. An ingress adapter may provide modality-specific capture and UX, but it cannot bypass principal resolution, operation identity, policy, task authorization, effect reconciliation, verification, commit or memory admission.

Composition requirements:
1. One canonical operation identity protocol across ingress surfaces.
2. One explicit composition root per deployment scope, with declared adapters and object ownership.
3. No hardcoded generic principal in a privileged path.
4. No client/device ID used as authenticated principal without credential binding.
5. Every dispatch receipt references a lease and authorized plan digest.
6. Every external effect receipt names its authoritative observer/provider.
7. Every verification receipt is claim-specific and risk-scoped.
8. Every commit references an admissible verifier receipt and aggregate version.
9. Every memory promotion references a committed operation and admission decision.
10. Surface-specific exceptions are explicit policy branches, never hidden bypasses.

Conformance is tested as a matrix of surface × lifecycle stage × authority × receipt × failure behavior, not by checking that imports or route handlers exist.

## 7. State invariants and forbidden shortcuts

| Invariant | Forbidden shortcut |
|---|---|
| Stable operation identity across retries | New operation ID on each timeout/retry |
| Plan digest bound to authorization | Authorize intent then silently mutate plan |
| Child capability attenuation | Agent inherits parent/global privilege |
| Reservation before bounded execution | Dispatch based on registry presence |
| Lease/fencing checked at effect and commit | Trust late response from stale worker |
| Unknown external outcome reconciled | Blind retry after timeout |
| Simulation labeled separately | Treat simulated result as real observation |
| Verification is claim/evidence-specific | Boolean or output-present as truth proof |
| Commit owned by aggregate authority | Executor writes canonical memory directly |
| Learning follows commit/admission | Promote raw model output to semantic memory |
| Corrections invalidate dependents | Last-write-wins/delete dissent |
| Closure requires terminal receipts | Report success with pending effect/commit |

## 8. Failure, uncertainty and stop semantics

The lifecycle must define stop behavior by risk and stage:
- Before authorization: reject, clarify or park.
- After authorization but before dispatch: revoke lease/reservation and close without effect.
- During dispatch with no evidence of provider receipt: query provider before retry.
- After possible external effect: UNKNOWN_OUTCOME; freeze duplicate effects and reconcile.
- During verification: preserve output as unverified; seek evidence or abstain.
- During commit: retain pending receipt and reconcile with aggregate owner.
- During memory admission: keep result committed but not learned; record non-admission.
- During federation partition: local-only commit remains local pending sync; no fabricated global commit.
- On policy/revocation staleness: deny new privileged transitions and isolate in-flight work according to effect-risk policy.
- On high-impact disagreement: quarantine or escalate; never average away dissent.

Cancellation is not rollback. Rollback restores a prior state under authority. Compensation is a new operation with its own authorization, effect, verification and commit. Human escalation is a typed state with an owner, deadline and allowed decision scope.

## 9. Risk and autonomy tiers

Autonomy is granted per action class, not to the system as a whole.

| Tier | Permitted behavior | Required control |
|---|---|---|
| A0 Observe | Read authorized data and summarize | Source/purpose/consent checks |
| A1 Analyze | Infer, compare and simulate | Provenance, uncertainty and simulation labeling |
| A2 Prepare | Draft plans and proposed changes | No external effect; human/authority review where required |
| A3 Execute reversible bounded action | Act within narrow preapproved scope | Capability, budget, lease, receipt and rollback |
| A4 Consequential/irreversible action | Financial, legal, safety-critical or broad external effects | Explicit transaction-level approval, independent verification, dual control and recovery plan |
| A5 Govern system change | Modify policy, trust root, verifier, architecture or production release | Named owner, independent review, signed artifact, staged rollout and rollback |

No global “autonomous” flag overrides action-tier requirements. Risk can increase at runtime and force a return to a higher approval tier.

## 10. Decision and learning feedback loops

Three loops remain distinct:

**Operational loop:** intent → plan → authorized action → effect → verification → commit. It optimizes task completion without changing system policy or canonical learning rules.

**Epistemic loop:** observations → evidence → hypotheses → challenge → scoped verification → knowledge admission. It may update claim confidence/status but cannot itself authorize action.

**Evolution loop:** performance/evidence → change proposal → impact analysis → simulation → independent review → owner authorization → staged release → requalification. It cannot modify its own authority or verification oracle.

Metrics from one loop do not prove success in another. A fast execution does not prove truth; high accuracy on one benchmark does not prove operational safety; successful release does not prove long-term impact.

## 11. Governance, economics and impact linkage

Every consequential DecisionRecord links:
- principal, authorization and delegated scope;
- plan/branch/claim versions and dissent;
- operation and effect IDs;
- verification and commit receipts;
- budget reservation and actual usage;
- beneficiaries/affected parties where known and lawful;
- impact measurement source, baseline, uncertainty and attribution limits;
- compensation/settlement authority and receipt;
- retention, correction and appeal process.

Financial or social-impact claims are not inferred from task completion. Ledger posting, settlement, device compensation and public impact reporting require separate W12 authority and independently auditable evidence. No agent may self-approve payment or claim impact from its own output.

## 12. Open decisions and relationship to existing ADR families

This document creates a **conformance package**, not a competing duplicate ADR namespace. It consolidates decisions already opened in:
- ADR-OP-001–009: operation identity, retry, timeout, effect and commit reconciliation;
- ADR-OWN-001–010: component/authority ownership and composition roots;
- ADR-ING-001–007: ingress identity, parity and runtime composition;
- ADR-FED-001–010: federated capacity, lease, placement and continuity;
- ADR-KG-001–011: epistemic records, memory, Reality Bridge and governed evolution.

New cross-cutting decision records required before architecture freeze:
- **ADR-LC-001:** canonical lifecycle state/transition schema and receipt graph.
- **ADR-LC-002:** action autonomy tiers and transaction-level approval matrix.
- **ADR-LC-003:** lifecycle conformance profile for every ingress and deployment composition root.
- **ADR-LC-004:** terminal/holding state semantics, closure criteria and human escalation SLA.
- **ADR-LC-005:** cross-loop governance and prohibition of self-authorization/self-modification.

All five are OPEN. Existing ADRs retain their original owners and status; this synthesis does not accept or supersede them.

## 13. Cross-stream ownership matrix

| Stream | Lifecycle ownership |
|---|---|
| W01 | Principal, consent, authorization, delegation, autonomy tier and revocation |
| W02 | Canonical operation state machine, intent normalization, task DAG and lifecycle orchestration |
| W03 | Journaling, aggregate ownership, state commit, memory admission, correction and closure evidence |
| W04 | Agent identity/instance, qualification binding, branch execution, lease consumption and attempt records |
| W05 | Provider/tool contract, reservation, dispatch, external effect and usage receipt |
| W06 | Understanding evidence, hypotheses, claim verification, evaluator independence and admission criteria |
| W07 | Simulation boundary, world model, Reality Bridge and discrepancy lifecycle |
| W08 | Surface ingress, device capture/consent, offline execution and network presence |
| W09 | Trust roots, signed receipts, artifact attestation, audit, cryptographic binding and release control |
| W10 | Specialist domain ontology, scope, qualification, evidence and calibration |
| W11 | Federation, regional authority, cross-node commit, recovery and global conformance |
| W12 | Budget/settlement, consequential decision governance, compensation and impact evidence |

## 14. Future end-to-end acceptance matrix

These are future test requirements; no tests were executed in this architecture-only pass.

1. Same intent across API, gateway, browser and JARVIS resolves to correct principal/operation identity without privilege drift.
2. Different users submitting identical text never collide in authority or private memory.
3. Plan mutation after authorization forces reauthorization.
4. Sub-agent cannot exceed parent capability, data scope, budget or deadline.
5. No agent dispatch occurs without valid reservation and lease.
6. Stale/late agent response cannot commit after fencing epoch advances.
7. Provider timeout after effect triggers reconciliation, not duplicate retry.
8. Successful dispatch with no provider effect receipt remains unverified.
9. Simulation output cannot satisfy real-world observation requirement.
10. Verifier sharing executor's decisive failure domain is rejected for high-risk claims.
11. Verification of one claim cannot authorize unrelated claims or effects.
12. Commit without matching aggregate version/fencing token fails.
13. Memory admission without a commit receipt fails.
14. Correction/revocation propagates to dependent claims, decisions and derived indexes.
15. Partitioned node cannot report federated commit without authenticated acceptance.
16. Network presence expiry blocks new egress and records in-flight outcome uncertainty.
17. Budget exhaustion blocks new work but preserves reconciliation of already possible effects.
18. Human escalation cannot be bypassed by retry, alternate ingress or agent reassignment.
19. Learning proposal cannot modify policy, trust root, verifier or its own deployment authority.
20. Closure is blocked by unresolved high-impact effect, verification or commit states.
21. Resource, cost, latency, evidence and impact receipts remain linked to one operation lineage.
22. Every ingress conforms to the same required receipt chain or declares a reviewed policy exception.

## 15. Closure boundary

This document does not implement a universal runtime, merge HYPERSYNTH/JARVIS execution engines, provide a distributed transaction coordinator, create a global knowledge graph, deploy independent verifiers, enable autonomous production changes or prove cross-ingress parity. It does not choose final wire encoding, consensus algorithm, storage backend, provider or human-approval UX.

The next architecture closure work is a complete mapping of every ingress and action class to the lifecycle matrix, followed by ADR owner decisions and a frozen contract profile. Only after the architecture is complete should implementation integration begin; comprehensive adversarial verification follows integration.

**W01–W12 remain PARTIAL.** Architecture-only boundaries remain in force. No operational readiness or CI success is claimed.
