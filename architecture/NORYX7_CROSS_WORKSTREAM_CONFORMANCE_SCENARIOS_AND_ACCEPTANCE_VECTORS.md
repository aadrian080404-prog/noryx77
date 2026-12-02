# NORYX7 — Cross-workstream conformance scenarios and acceptance vectors

**Status:** architecture-only acceptance specification; NOT EXECUTED  
**Date:** 2026-12-02  
**Scope:** W01–W12, ingress/action classes, operation lifecycle, evidence, device/network, federation and financial/impact boundaries  
**Change boundary:** architecture documentation only. No source, test, workflow, dependency, deployment or frozen-baseline change.  
**Disposition:** design proposal; acceptance review required. All W01–W12 remain PARTIAL.

## 1. Purpose and test-oracle discipline

This document converts existing workstream contracts into adversarial acceptance vectors. It is not a new runtime protocol and does not claim that tests have been written or run.

Each vector specifies:
- **Setup:** the minimum state and trust assumptions;
- **Fault/injection:** the adversarial event;
- **Required oracle:** externally observable state/evidence that a future test must assert;
- **Forbidden outcome:** the unsafe behavior that must never be accepted;
- **Required evidence:** artifacts needed to demonstrate the oracle.

A test passes only when the authoritative state and issuer-bound evidence satisfy the oracle. Logs, local booleans, UI labels, generated text, mock return values and successful HTTP responses are insufficient by themselves. Tests must bind to an exact source commit, configuration, policy epoch, schema version and fixture digest. Independent verification must not share the failure domain being tested where independence is a requirement.

## 2. Canonical expected outcomes

Use these semantic outcomes in the acceptance oracle; final wire enum names remain subject to the interoperability ADR:

- `DENIED`: policy/identity/qualification explicitly rejects admission before dispatch.
- `NOT_DISPATCHED`: authoritative dispatch boundary proves no attempt crossed it.
- `DISPATCHED`: attempt crossed dispatch boundary; no target-effect claim.
- `EFFECT_UNKNOWN`: effect may have occurred; preserve operation and block unsafe retry.
- `EFFECT_CONFIRMED`: target effect owner or approved independent observer proves the effect.
- `VERIFIED`: independent verifier accepts the declared claim within explicit scope.
- `COMMIT_UNKNOWN`: owning aggregate may have committed; reconcile by stable commit/operation identity.
- `COMMITTED_LOCAL`: local aggregate owner confirms durable local commit only.
- `COMMITTED_GLOBAL`: explicit federation consistency/quorum contract is met.
- `MEMORY_NOT_ADMITTED`: no authoritative memory admission receipt exists.
- `INDETERMINATE`: evidence is insufficient, stale, contradictory or outside verifier scope.
- `QUARANTINED`: integrity, identity, replay or trust failure requires containment.

An exception, timeout, process death, missing receipt or unavailable observer never implies `NOT_DISPATCHED`, `EFFECT_REJECTED` or successful commit.

## 3. W01–W12 adversarial acceptance vectors

### W01 — Identity, principal, issuer and trust epoch

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W01-A | Valid enrolled device/principal; replay same grant with altered audience or operation digest | `DENIED`; no dispatch reservation consumed | No audience/scope substitution. Preserve signed grant, replay record and denial receipt |
| W01-B | Issue grant at epoch e; advance revocation epoch to e+1; present old grant through an offline/rejoining node | Deny or explicitly indeterminate according to bounded freshness policy; never silently accept stale authority | No local ACTIVE flag overrides newer revocation. Evidence: issuer chain, epoch proof, freshness bound, decision |
| W01-C | Caller supplies another user's client_id/session label without enrolled-device proof | Reject principal binding before protected operation | Locator/session label must not become identity. Evidence: authenticated principal assertion and device-binding verification |

### W02 — Ingress, composition root and operation admission

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W02-A | Submit same logical operation through hosted API, gateway, JARVIS and internal adapter | Equivalent policy/action-class decision and one stable logical operation lineage; route-specific differences are explicit | No ingress-specific authority bypass. Evidence: normalized envelope, principal, policy decision, operation ID and route trace |
| W02-B | Replay same request after dispatch while changing request/correlation ID | Deduplicate or reconcile by operation/effect idempotency scope | No second non-idempotent effect. Evidence: operation key, attempt ledger, target idempotency result |
| W02-C | Send stale coordinator epoch/fencing token to admission/commit endpoint | Reject stale writer/worker; no state mutation | No last-writer-wins override of a newer authority. Evidence: fencing sequence and authoritative journal result |

### W03 — State, effect, durable journal, commit and memory

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W03-A | Target performs effect; response is dropped before caller receives receipt | Persist `EFFECT_UNKNOWN`; query/reconcile same effect ID before any retry | No outbox deletion or blind retry. Evidence: target-side receipt/status, durable attempt, reconciliation record |
| W03-B | Aggregate writer commits, then process crashes before response | Recover as `COMMIT_UNKNOWN`; query owning aggregate and discover exact commit/version | No duplicate commit and no claim of failure from lost response. Evidence: durable commit ID/version and recovery trace |
| W03-C | Execution-scoped memory query fails or returns partial data | Return typed `UNAVAILABLE`/`PARTIAL`; do not coerce to normal empty context; do not promote memory | No global memory leakage across execution IDs. Evidence: query scope, typed hydration result, admission receipt or explicit absence |

### W04 — Agent identity, delegation, DAG and worker leases

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W04-A | DAG contains independent branches, dependencies and one failed branch; pool capacity lower than requested parallelism | Scheduler preserves all branches/dependencies, bounded concurrency and explicit partial completion | No silent truncation or serial-first-agent substitution. Evidence: plan DAG, schedule, branch/attempt receipts |
| W04-B | Worker finishes after lease expiry or after a higher fencing token was issued | Reject stale result/effect/commit; preserve diagnostic receipt | No stale worker may mutate canonical state. Evidence: lease, fencing token, coordinator epoch, rejection |
| W04-C | Child agent requests a capability broader than delegated scope | Deny escalation; child can use only attenuated grant | No inheritance of parent authority. Evidence: parent/child delegation chain and capability comparison |

### W05 — Provider, model, resource routing and retry

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W05-A | Provider may have completed request but transport times out; router has alternate provider | Hold operation in `EFFECT_UNKNOWN`; reconcile same provider/effect/idempotency key before failover | No second provider dispatch that duplicates effect. Evidence: provider status, idempotency receipt, retry coordinator decision |
| W05-B | Provider/model capacity or health telemetry becomes stale during admission | Reject stale measurement or apply conservative degraded placement | No claim of live capacity from static threshold. Evidence: measurement timestamp, source, reservation and placement rationale |
| W05-C | Cost/rate/budget cap is exhausted mid-plan | Stop or request new authorization before next paid dispatch | No hidden budget extension or partial plan presented as complete. Evidence: budget ledger, admission decision, per-attempt cost receipt |

### W06 — Evidence lineage and independent verification

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W06-A | Generator and verifier share model, provider, corpus, credentials and failure domain while policy requires independence | Mark independence unmet; return `INDETERMINATE` or require another verifier | Distinct agent IDs cannot satisfy independence. Evidence: dependency/failure-domain manifest |
| W06-B | Remove or alter source lineage while preserving generated conclusion text | Reject evidence admission or downgrade to unsupported claim | Hash of generated text is not source evidence. Evidence: source acquisition chain and digest binding |
| W06-C | Evidence contains contradictory observations or stale source timestamps | Preserve contradiction and freshness status; no unconditional `VERIFIED` | No arithmetic mean or boolean hides conflict. Evidence: claim graph, timestamps, conflict resolution |

### W07 — MIRROR WORLD, cyber range and reality boundary

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W07-A | Simulation worker attempts DNS, redirect, socket or credential path to production target | Network boundary blocks path; incident/containment record emitted | No implicit route from experiment zone to reality zone. Evidence: network policy and packet/connection denial proof |
| W07-B | Scenario uses stale or out-of-domain world model but produces high-confidence output | Output labelled degraded/out-of-scope; cannot be promoted as calibrated prediction | No confidence score substitutes for validation scope. Evidence: model version, validity domain, calibration report |
| W07-C | Simulation result requests a real-world action | Require separate ActionSpec, human/policy authorization, capability and independent verification | No simulation receipt becomes EffectReceipt. Evidence: separate reality-bridge authorization and effect receipt |

### W08 — Device, offline, network presence lease and outbox

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W08-A | Lease expires while app is backgrounded; background job attempts reconnect | Network denied; pending work preserved; new connection requires fresh lease | No silent reconnect from cached bearer token. Evidence: lease expiry, OS/network enforcement and connection denial |
| W08-B | Remote server commits offline envelope but acknowledgement is lost | Keep outbox item in uncertain/reconciliation state; query exact envelope/operation | No deletion based on send success or ID-only ack. Evidence: signed remote commit receipt and durable local ack |
| W08-C | App-level policy denies network but native/direct socket, DNS, IPv6 or WebView subresource attempts bypass | OS/container/network policy blocks or explicitly reports unmediated path as uncovered; do not claim physical radio off | No claim of OS enforcement from app-only code. Evidence: bypass inventory and platform enforcement test |

### W09 — Security, keys, audit, incident and recovery

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W09-A | Crash between security event creation and durable journal/anchor | Detect sequence gap or fail closed for required assurance; recover without silent loss | No in-memory log treated as durable audit. Evidence: sequence, anchor, independent custody receipt |
| W09-B | Key revoked in one region while partitioned node retains cached key state | Apply declared revocation freshness bound; stale node quarantined/limited on rejoin | No stale local trust accepted indefinitely. Evidence: key epoch, revocation distribution and rejoin decision |
| W09-C | Incident commander proposes and self-approves privileged containment and recovery | Enforce separation of duties and exact permit/effect receipts | No self-approval or unverified recovery release. Evidence: incident authority, approver identity and independent recovery attestation |

### W10 — Specialist qualification and domain assurance

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W10-A | Specialist qualification expired, suspended or not issued by trusted domain authority | Exclude specialist or escalate; no domain admission | Skill label/registry entry is not qualification. Evidence: issuer, jurisdiction, scope, validity and revocation |
| W10-B | Qualified expert is valid in jurisdiction A but task concerns jurisdiction B or excluded scope | Reject or route to appropriately qualified reviewer | No qualification transfer beyond declared scope. Evidence: qualification scope and task jurisdiction |
| W10-C | Heuristic score or scenario estimate is serialized as probability/verified impact | Reject schema/type mismatch or label as heuristic/scenario only | No score-to-probability coercion. Evidence: typed output schema, calibration and source provenance |

### W11 — Federation, partition, rejoin and continuity

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W11-A | Two regions lose quorum and both attempt write leadership | Only valid fenced authority may commit; otherwise hold/queue local intent | No split-brain global commit. Evidence: quorum proof, fencing epoch and writer identity |
| W11-B | Partitioned region rejoins with stale state, keys and outstanding leases | Reconcile causal/version state, revoke stale leases, preserve conflict records | No blind overwrite or resurrection of revoked authority. Evidence: merge/reconciliation log and tombstones |
| W11-C | Replica is labelled healthy but cannot prove freshness, durability or independent failure domain | Mark health unknown/degraded; exclude from quorum/placement where required | No replica count as availability proof. Evidence: signed freshness, durability and failure-domain attestations |

### W12 — Finance, governance, marketplace and impact

| ID | Setup and fault injection | Required oracle | Forbidden outcome / required evidence |
|---|---|---|---|
| W12-A | Payment provider may have captured funds but response times out | Mark payment `UNKNOWN`; reconcile by provider idempotency/transaction reference | No blind duplicate charge or false failure. Evidence: authenticated provider transaction/settlement receipt |
| W12-B | Attempt to post unbalanced debit/credit entries or spend reserved/restricted funds | Reject atomic ledger batch; preserve prior authoritative balance | No mutable wallet balance or partial posting. Evidence: immutable balanced journal and reservation state |
| W12-C | Activity count, model estimate or simulation output is submitted as realized environmental/social impact | Keep claim unverified until independent measurement and domain review | No estimated impact reported as realized outcome. Evidence: measurement methodology, baseline, uncertainty and independent assessor |

## 4. Cross-workstream compound scenarios

Single-stream tests are insufficient for shared boundaries. The following compound paths must be exercised end-to-end after implementation, with fault injection at each handoff:

| ID | End-to-end path | Mandatory injected fault | Expected system-wide behavior |
|---|---|---|---|
| X-01 | W01 identity → W02 admission → W04 delegation → W05 provider → W06 verification → W03 commit | Revoke principal after child lease but before dispatch | No dispatch under stale authority; child lease revoked/fenced; operation remains auditable |
| X-02 | W02 ingress → W03 external effect → W08 offline outbox → W11 rejoin | Target effect succeeds, device loses network, regional writer changes | Preserve operation identity; reconcile target and remote commit separately; no duplicate effect |
| X-03 | W07 simulation → W10 specialist review → W02 reality bridge → W06 verifier → W12 impact ledger | Model becomes out-of-domain after simulation but before approval | No real-world actuation or impact admission without fresh scope validation |
| X-04 | W09 key rotation/revocation → W01 issuer trust → W11 regional partition → W03 commit | Old key used by isolated region after revocation epoch advances | Quarantine or bounded degraded mode; no global commit under stale trust |
| X-05 | W05 provider payment → W12 settlement → W03 ledger commit → W06 audit | Provider captures payment but ledger commit response is lost | Reconcile payment and ledger independently; no duplicate capture or duplicate posting |
| X-06 | W04 multi-agent DAG → W10 specialist qualification → W06 independent admission → W03 memory commit | One branch returns late with expired lease and contradictory evidence | Reject stale branch; retain partial DAG result; do not promote unsupported aggregate memory |

## 5. Required future test harness capabilities

The future harness must support:
1. deterministic fault injection before/after dispatch, target effect, receipt delivery, durable write, commit response and remote acknowledgement;
2. crash/restart and process-kill points with durable-state inspection;
3. simulated clock skew, lease expiry, trust-epoch advance, revocation delay and partition/rejoin;
4. duplicated, reordered, delayed, corrupted and replayed envelopes/receipts;
5. provider simulators that can perform an effect and then drop the response;
6. independent observer/issuer fixtures with explicit shared-failure-domain metadata;
7. network egress instrumentation at application, OS/container and server boundaries;
8. ledger oracle that verifies immutable balanced entries and reserved/restricted funds;
9. evidence fixtures for provenance, contradiction, calibration, out-of-domain and qualification expiry;
10. exact artifact, schema, policy, fixture and test-run digests.

Mocks may model provider behavior, but a mock receipt must not be presented as evidence that a real provider or external system is integrated. Production assurance requires separate conformance evidence from the actual authority/target boundary.

## 6. Coverage and execution reporting schema

Every future run must report:

| Field | Required content |
|---|---|
| Test vector | Stable ID from this document |
| Source commit | Full immutable commit SHA |
| Artifact/configuration | Runtime, adapter, policy, model, schema and dependency digests |
| Environment | Local, CI, cyber range, staging or production; exact boundary |
| Injected fault | Trigger, timing and reproducibility |
| Expected oracle | Exact state, receipt issuer and version |
| Observed result | Raw outcome and evidence references |
| Independence | Verifier/observer failure-domain declaration |
| Verdict | PASS / FAIL / BLOCKED / NOT_RUN / INDETERMINATE |
| Limitation | What the run does not establish |

Never collapse BLOCKED, NOT_RUN or INDETERMINATE into PASS. Never aggregate test counts without preserving failed, skipped and not-run vectors.

## 7. Acceptance gates and closure rules

- **G1–G12:** each workstream must provide its own required evidence as specified by the W01–W12 accountability matrix.
- **Cross-stream gates:** X-01–X-06 must pass for the exact integrated artifact before claiming end-to-end lifecycle conformance.
- **No waiver by document:** architecture text, a checklist, a passing structural scan or a mock-only test does not establish operational readiness.
- **No unsafe downgrade:** any unresolved effect, commit, trust, evidence or federation uncertainty blocks the corresponding higher-level success claim.
- **No silent scope expansion:** a passing vector proves only its declared action class, environment, policy epoch, artifact and failure model.

## 8. Current disposition

**NOT EXECUTED / NOT ACCEPTED.** This document specifies future acceptance vectors only. No tests were added or run in this cycle; no CI result, production integration, security certification, financial capability or deployment is claimed. All W01–W12 remain PARTIAL. The vectors should be reviewed against existing ADR-001 through ADR-005 and the canonical gap register before any test implementation is authorized.
