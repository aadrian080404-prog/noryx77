# NORYX7 — Gap Occurrence Inventory and Preliminary Duplicate-Cluster Audit

**Status:** bounded inventory and preliminary normalization; not a completed semantic deduplication  
**Scope:** the 90 architecture paths changed in PR #212 at source HEAD `094a995a66a6e7a6a6c1edc18c459df140344f74`  
**Canonical source registers:** System-Wide Gap Discovery Register and Architecture Decisions Backlog  
**Rule:** preserve every historical occurrence; never infer that similar labels are one issue without matching invariant, failure mode, authority/data boundary and closure proof.

## 1. Inventory method and limits

The complete 90-path changed-file list for PR #212 was enumerated. All 90 paths were under `architecture/`; the file contents were fetched at the branch ref and scanned for explicit `GAP-...`, `ADR-Bnn` and `Bnn` identifiers. The inventory includes historical and current architecture artifacts, not the entire repository or every unchanged historical document.

The two canonical registers were separately parsed in full:

- System-Wide Gap Discovery Register blob: `de98aeb3aee1c5ec5dfae98f31e8879674636e27`.
- Architecture Decisions Backlog blob: `69ce4d34dc66f32ba8560c1d8d25c8a07b78b106`.
- Cross-Stream Gap Dependency/Deduplication Graph blob: `e4c6c5c5ab089dfd28976ce1fcf03e11301f56a3`.

These counts are **identifier-token counts**, not canonical issue counts or closure percentages:

| Inventory | Observed count | Meaning |
|---|---:|---|
| PR #212 changed architecture paths | 90 | Bounded scan universe at the stated source HEAD |
| Distinct `GAP-...` tokens in the canonical gap register | 234 | Historical/current named gap identifiers; not semantically deduplicated |
| Distinct numeric decision references in the backlog | 106 | B01–B106 all appear at least once |
| Independent backlog decision slots | 104 | B01–B104; B105/B106 are explicitly consolidation candidates, not new independent ADR authorities |

The 234 gap identifiers include records with overlapping wording and scope. They must not be reported as 234 distinct underlying defects. Likewise, the 106 numeric decision references must not be described as 106 accepted ADRs: the backlog is an open-decision register, and B105/B106 are explicitly marked as consolidation proposals.

## 2. Important decision-register collision

The backlog contains B01–B106 references, but its own text states:

- B105 is a proposal concerning durable security events/incident lifecycle that overlaps existing ADR-B70.
- B106 is a proposal concerning evidence-backed release/self-improvement admission that overlaps existing ADR-B72 and ADR-B78.
- Both must be reconciled into the existing decisions after owner/source review, rather than treated as independent decision authorities.

Therefore the canonical decision inventory remains ADR-B01–B104. B105/B106 are aliases/candidates pending explicit disposition. Any cross-document reference that presents them as independent ADRs is a register-consistency defect to correct during the next controlled update. No renumbering is authorized.

A second notation issue exists: some documents refer to B56/B62 without the `ADR-` prefix while the backlog titles these as ADR-B56 and ADR-B62. Treat these as formatting aliases of the same decision slots, not separate decisions; normalize references to the backlog's canonical spelling.

## 3. Preliminary duplicate/overlap clusters

The following are candidate relationships discovered across the bounded 90-document set. They are **not deduplication decisions**. Each cluster requires a source-occurrence ledger and comparison of invariant, trigger, authority boundary, consequence and closure test.

| Candidate cluster | Example identifiers in the current corpus | Preliminary relationship | Proposed accountable owner | Discriminating closure proof |
|---|---|---|---|---|
| Ingress principal and route parity | `GAP-INGRESS-ROUTE-PARITY`, `GAP-DIRECT-CHAT-INGRESS-PARITY`, `GAP-HTTP-INGRESS-PRINCIPAL-AND-POLICY-PARITY`, `GAP-W01-W02-ALL-INGRESS-IDENTITY-AND-POLICY-PARITY`, `GAP-W01-W02-UNIFIED-INGRESS-AND-PRINCIPAL-BINDING` | Likely PARENT_CHILD / SHARED_PREREQUISITE; individual routes may retain distinct occurrences | W01; W02 co-owner for ingress/runtime mapping | Every ingress has an authenticated principal/actor/session mapping, audience/scope/epoch and revocation test; route-specific exceptions remain explicit |
| External effect, retry and idempotency | `GAP-PROVIDER-EFFECT-RECONCILIATION`, `GAP-PROVIDER-RETRY-IDEMPOTENCY`, `GAP-PROVIDER-FAILOVER-UNKNOWN-EFFECT-AND-IDEMPOTENCY`, `GAP-W02-W05-UNKNOWN-EFFECT-AND-SAFE-FAILOVER`, `GAP-OPERATION-EFFECT-STATE-MACHINE-AND-UNKNOWN-OUTCOME` | Likely PARENT_CHILD / SHARED_PREREQUISITE; provider-specific receipts may remain separate | W05; W02 owns logical operation identity; W03 owns durable reconciliation | Fault injection proves timeout-after-effect, stable operation/idempotency key, unique attempt ID, authenticated provider receipt and no duplicate effect |
| Offline outbox/inbox and remote commit | `GAP-OFFLINE-REMOTE-COMMIT-RECEIPT-AND-DURABLE-OUTBOX`, `GAP-W03-W08-DURABLE-OFFLINE-OUTBOX-AND-SIGNED-SYNC-COMMIT`, `GAP-W03-W08-DURABLE-OFFLINE-OUTBOX-INBOX-AND-COMMIT-ACK`, `GAP-W02-W03-DURABLE-OUTBOX-INBOX-AND-STAGE-SPECIFIC-ACKNOWLEDGEMENT` | Likely PARENT_CHILD; local durability, remote acceptance and remote commit are distinct stages | W03; W08 owns device/offline semantics; W09 owns receipt authenticity | Crash/restart and partition tests prove durable intent, stage-specific acknowledgements, tombstones and receipt-bound remote commit |
| Memory custody, scope and epistemic admission | `GAP-MEMORY-CUSTODY-CONSOLIDATION`, `GAP-MEMORY-SEMANTIC-PARITY`, `GAP-MEMORY-TIER-TRANSFER-AND-DURABLE-CUSTODY`, `GAP-W03-W04-TASK-SCOPED-MEMORY-AND-CANONICAL-COMMIT`, `GAP-W03-W06-EPISTEMIC-MEMORY-ADMISSION-AND-INVALIDATION` | SHARED_PREREQUISITE / INTERSECTING_SCOPE; storage custody and knowledge admission must not be merged into one issue | W03; W06 owns evidence/epistemic admission | Isolation tests across tenant/principal/task/execution; durable replica and deletion proof; commit-bound evidence admission and invalidation |
| Egress and network enforcement | `GAP-EGRESS-ENFORCEMENT-COVERAGE`, `GAP-RESEARCH-URL-EGRESS-ENFORCEMENT`, `GAP-W09-OS-ENFORCED-EGRESS-CONTROL-AND-BYPASS-INVENTORY`, `GAP-W08-WEBVIEW-SUBRESOURCE-AND-DIRECT-TRANSPORT-MEDIATION`, `GAP-W08-DEFAULT-DENY-NETWORK-PRESENCE-LEASE` | SHARED_PREREQUISITE / INTERSECTING_SCOPE; OS enforcement, app mediation and research URL policy are different enforcement points | W09; W08 owns device/surface adapters | Bypass inventory plus DNS/IP/socket/subresource/background reconnect tests on each supported platform; network lease expiry and revocation proof |
| Audit, incident and key custody | `GAP-OBSERVABILITY-DURABLE-INCIDENT-CHAIN`, `GAP-W03-W09-DURABLE-LOSS-DETECTABLE-SECURITY-EVENT-JOURNAL`, `GAP-W03-W09-INDEPENDENT-AUDIT-ANCHOR-AND-CHECKPOINT-CUSTODY`, `GAP-KEY-LIFECYCLE-DURABILITY` | SHARED_PREREQUISITE; event durability, independent audit custody and key lifecycle are related but separately closable | W09; W03 owns durable journal; W11 owns replicated operations | Independent retrieval of append-only checkpoints, trusted time/key epoch, durable event/alert delivery, revocation and recovery proof |
| Verification, evaluation and evidence independence | `GAP-SEMANTIC-INDEPENDENT-ORACLE`, `GAP-SEMANTIC-RESULT-ADMISSION`, `GAP-EVALUATION-HOLDOUT-ASSURANCE`, `GAP-EVALUATION-HOLDOUT-ISOLATION-AND-CASE-EXECUTION`, `GAP-W04-W06-VERIFIER-INDEPENDENCE-AND-ATTESTATION-BINDING` | PARENT_CHILD / INTERSECTING_SCOPE; semantic truth, test execution, holdout custody and verifier independence differ | W06; W07 owns formal checker/simulation boundary | Independent verifier lineage, held-out data custody, executed campaign receipt, semantic oracle and calibrated error analysis |
| Release assurance and self-improvement admission | `GAP-RELEASE-ATTESTATION-CHAIN`, `GAP-SELF-IMPROVEMENT-RELEASE-ATTESTATION`, B105/B106 proposals | Existing decision overlap: B105→B70; B106→B72/B78 | W11; W09 owns trust chain; W07 owns self-improvement sandbox | Signed artifact/build provenance, policy approval, independent validation, staged promotion, rollback and incident evidence |

## 4. Rules for completing semantic deduplication

For each identifier occurrence, record:

- original identifier and exact source document/blob SHA;
- source section/line or stable heading anchor;
- original wording and affected workstreams;
- invariant and precondition;
- triggering event/failure mode;
- affected authority, state, data and enforcement boundary;
- observable consequence;
- proposed owner and dependent owners;
- acceptance proof, producer, independent verifier and environment;
- relation to every candidate issue: SAME_ISSUE, PARENT_CHILD, SHARED_PREREQUISITE, INTERSECTING_SCOPE, CONFLICTING_PROPOSAL, SUPERSEDED or NOT_DUPLICATE.

A candidate can become SAME_ISSUE only when all five tests pass: invariant equivalence, trigger/failure-mode equivalence, same authority/data boundary, same observable consequence and same closure proof. Similar labels alone are insufficient.

Do not assign deterministic canonical issue IDs from titles. Use registry-assigned immutable IDs only after the owner accepts the normalized issue. Preserve old IDs as occurrences/aliases and never delete their provenance.

## 5. Register consistency requirements

1. Gap register owns the source occurrence and discovery status.
2. Decision backlog owns decision identity, priority, decision owner and OPEN/DECIDED/DEFERRED disposition.
3. Component ownership registry owns accountable component/plane responsibility, not the issue's evidence state.
4. Source traceability ledger owns source path/blob/symbol anchors.
5. Closure index points to current canonical artifacts and records exact bounded status.
6. Cross-stream closure graph owns normalized issue relationships and dependencies; it must not silently overwrite the registers above.

The same issue may have several occurrences and affected streams, but exactly one accountable owner. Dependencies are not duplicates. Conflicting proposals require a decision, not a merge.

## 6. Next closure sequence

- First normalize B105/B106 and B56/B62 notation without changing existing decision numbers.
- Next construct a full occurrence table for all 234 gap tokens in the canonical register and all gap identifiers in the 90 changed architecture files.
- Resolve the eight candidate clusters above using exact source anchors and acceptance tests.
- Build a dependency graph with cycle detection and explicit bootstrap protocols for intentional cycles.
- Reconcile the five governing registers and verify counts from the full occurrence table.
- Only then report unique canonical issue count, unresolved occurrence count, dependency critical path or closure percentage.

## 7. Disposition

This is a bounded inventory and preliminary overlap audit, not a completed deduplication. The 234 identifiers are not 234 confirmed unique defects; the 106 numeric decision references are not 106 accepted ADRs. B105/B106 remain consolidation candidates. No issue is marked closed by this report. W01–W12 remain **PARTIAL**. No source code, tests, workflows, dependencies or deployment are changed.


## 2026-12-01 — Register-level full occurrence extraction

The new [Canonical Gap Register Occurrence Ledger](NORYX7_CANONICAL_GAP_REGISTER_OCCURRENCE_LEDGER.md) scans every line of the canonical system-wide gap register at blob `c683815bbf77462d624c4a705bb56d07884df1ca`. It preserves **234 token occurrences across 234 distinct identifier strings**, with register line, nearest preceding section heading and same-line W01–W12 tags where explicitly present. This is a complete extraction of the canonical register at that blob, but **not** a complete cross-document corpus inventory and not semantic deduplication. No SAME_ISSUE classification or unique canonical defect count is asserted; all dispositions remain PENDING.