# NORYX7 — Post-it Inventory & Progressive Integration Baseline

- Snapshot: `main` at `7d900bc75843ea968aa5886d251dbfac83a5d93c`
- Inventory source: recursive Git tree, 426 tracked blob paths (359 files with code/config-like extensions).
- Work branch: `integration/postit-inventory-2026-12-02`
- Classification date: 2026-12-02
- Status: **initial evidence-based inventory; not a production-readiness declaration**.

## 0. Classification rules

A component is not considered integrated merely because a file, class, design document, or test exists.

| State | Meaning |
|---|---|
| NOT_FOUND | No identifiable implementation or contract found in this snapshot. |
| ISOLATED | Implementation exists, but no verified path to its intended neighbours was established. |
| PARTIAL | Some real connections exist; persistence, enforcement, recovery, scale, or cross-fabric wiring remains incomplete. |
| INTEGRATED_UNVERIFIED | A code path appears wired, but current reproducible evidence has not been run in this snapshot. |
| VERIFIED_HISTORICAL | A prior test record documents a passing path; it has not been rerun as part of this inventory. |
| VERIFIED_CURRENT | Reproducible tests were run against this exact snapshot and passed. |

Only VERIFIED_CURRENT may be used as a current green status. This inventory contains no new test execution; therefore it deliberately does not assign VERIFIED_CURRENT.

Each Post-it should ultimately be split to the smallest independently testable component. The cards below are first-pass subsystem cards, not the final atomic inventory.

## 1. Repository snapshot

- 426 tracked blob paths.
- 359 paths match code/config-like extensions.
- Main areas include `core/` (150 files), `tests/` (69), `jarvis/` (37), `noryx-browser/` (30), `noryx7_runtime/` (29), `devtools/` (25), `architecture/` (19), `ecosystem/` (15), and `.github/workflows/` (8).
- Existing test inventory is substantial, but file counts do not establish coverage, correctness, or integration.
- `NORYX7_CONTEXT/ARCHITECTURE_STATUS.md`, `NORYX7_CONTEXT/VERIFIED_TESTS.md`, and `NORYX7_OPERATIONS/00_CURRENT_STATE.md` contain useful prior evidence. Their stated baseline is dated 2026-09-08 and must be treated as historical until rerun on this snapshot.
- README describes the current foundation as an engineering prototype, not production-ready.

## 2. Cross-workstream Post-it board

### W01 — Identity, authority, authorization

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W01-01 Agent cryptographic identity | `core/identity.py`: Ed25519 identities, explicit trust registry, revocation | PARTIAL | Test persistence, key rotation, revocation propagation, recovery and multi-process authority. |
| W01-02 Action authorization | `core/actions.py`, `core/policy.py`, JARVIS policy/runtime contracts | VERIFIED_HISTORICAL | Rerun grant/deny/revoke/isolation tests on this SHA; verify one canonical authorization path end-to-end. |
| W01-03 Principal/session binding | Runtime and identity-related tests exist | PARTIAL | Trace principal from ingress through plan, child tasks, tool calls, state commit and audit. |
| W01-04 Authority federation | No complete external authority/KMS/HSM federation established by this inventory | NOT_FOUND / GAP | Define trust-root ownership, rotation, revocation distribution, recovery and quorum contracts. |

### W02 — Ingress, HYPERSYNTH and runtime

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W02-01 HYPERSYNTH kernel | `core/hypersynth.py`, `core/hypersynth_runtime.py` | PARTIAL | Trace one canonical request through all stages and record actual adapters/dependencies. |
| W02-02 Runtime composition | `core/runtime.py`, `core/operational_runtime.py`, `noryx7_operational.py` | PARTIAL | Verify one deployable composition and remove competing/duplicate orchestration paths. |
| W02-03 JARVIS vertical path | Historical docs record JARVIS → Core → Runtime → ActionGate → ToolExecutor → verification → state commit | VERIFIED_HISTORICAL | Rerun focused vertical E2E and confirm exact commit SHA. |
| W02-04 Gateway ingress | `gateway/runtime_adapter.py` now binds returned task ID, execution ID and `runtime_result` verification to the submitted browser request | PARTIAL | Verify authenticated client principal propagation through the complete live gateway and browser path. |

### W03 — Memory, state, effects and commit

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W03-01 Working memory | `core/memory.py`: bounded in-process store with execution isolation | PARTIAL | Define lifecycle, eviction, process-restart expectations and tenant/principal isolation. |
| W03-02 Encrypted memory persistence | `core/secure_memory.py` can now use an optional file-backed SQLite ciphertext store with WAL/FULL durability; caller supplies the key provider and key ID | PARTIAL | Wire this backend into the canonical runtime lifecycle, use an external stable key authority, and test crash/rotation/backup recovery. |
| W03-03 State journal | `core/state_journal.py`: SQLite WAL/FULL, transaction-serialized append, contiguous sequence fencing, recovery and optional AEAD-encrypted state snapshots | PARTIAL | Supply production KMS/HSM keys, protect DB roots, test crash/backup/restore and multi-process writer conflicts. |
| W03-04 Memory-after-commit invariant | State and memory APIs exist; full atomic cross-store guarantee not established | PARTIAL | Define outbox/transaction protocol so unverified or uncommitted results never enter durable memory. |
| W03-05 External side-effect ledger | No complete shared effect ledger established here | NOT_FOUND / GAP | Introduce operation IDs, idempotency keys, indeterminate status and reconciliation receipts. |

### W04 — Agent Fabric, DAG and coordination

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W04-01 Agent identity and skills | `core/agent_fabric.py`, `core/agent_skills.py`, `core/agent_runtime.py` | PARTIAL | Build initial small trusted cohort and verify capability-to-skill-to-authority mapping. |
| W04-02 Agent mesh routing | `core/agent_mesh.py` now uses thread-safe per-role round-robin among matching agents | PARTIAL | Add health/load-aware selection, leases, fencing, concurrency and auditable scheduling policy. |
| W04-03 Task assignment | `core/coordination.py` retains every plan step while limiting the distinct agent pool | PARTIAL | Add DAG dependency readiness, bounded parallel execution, leases, fencing and cancellation. |
| W04-04 Native AgentFabric dispatch | `core/agent_fabric.py` can optionally require an approved/monitored qualification record for the explicitly requested skill before dispatch | PARTIAL | Persist qualification decisions, bind approvals to signed reviewer attestations, and connect the gate to production authority. |
| W04-05 Skill qualification | Registry supports declarative skill registration; default handler is a no-op | PARTIAL | Separate declared, implemented, tested, benchmarked and authorized skill states. |
| W04-06 Agent scaling | Capacity constants allow large bounds; capacity is not demonstrated concurrency | NOT VERIFIED | Benchmark 2 → 4 → 8 → 16 → 32 agents before 90/250/1000 scale claims. |

### W05 — Model, provider, tools and resource routing

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W05-01 Model Fabric | `noryx7_runtime/model_fabric.py`, `core/llm/model_fabric_bridge.py` | PARTIAL | Trace model request, provider selection, credentials, timeout, cost and output provenance. |
| W05-02 Tool/capability registry | `core/tools.py`, ActionGate and runtime bridge | VERIFIED_HISTORICAL | Rerun canonical tool path and ensure no secondary authority bypass exists. |
| W05-03 Provider execution | `core/provider_execution.py`, `core/provider_router.py` | PARTIAL | Verify provider identity, capability mapping, timeout and structured error classification. |
| W05-04 Provider failover | `core/provider_resilience.py` now uses stable logical operation IDs and fails over only after typed proof of `not_applied`; generic exceptions stop as indeterminate | PARTIAL / BLOCKER | Add durable operation ledger, provider-specific reconciliation and settlement receipts. |
| W05-05 Resource routing | `core/resource_router.py`, `core/router.py` | PARTIAL | Replace uncalibrated static thresholds with measured health, latency, cost, capacity and policy constraints. |

### W06 — Evidence, provenance and verification

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W06-01 Verification engine | `core/verification.py` and extensive contract tests | PARTIAL | Distinguish structural checks from semantic correctness and independent evidence. |
| W06-02 Attestation/trust chain | `core/attestation.py`, `core/trust_chain.py`, identity primitives | PARTIAL | Bind attestations to artifact, execution, policy version, actor and verifier identity. |
| W06-03 Evidence custody | Audit/execution trace modules exist | PARTIAL | Add source capture, immutable content digest, timestamps, custody and reproducibility metadata. |
| W06-04 Independent verification | Collaboration and verifier paths exist | PARTIAL | Prevent shared-model/shared-context correlated errors; test independent verifier failure. |

### W07 — MIRROR WORLD and simulation

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W07-01 Simulation primitives | `core/cyber_range.py` provides bounded synthetic-target security simulation | PARTIAL | Keep simulation isolated; attach scenario, model version, assumptions and reproducible result evidence. |
| W07-02 General MIRROR WORLD | No dedicated calibrated general-purpose MIRROR WORLD implementation identified in the tracked tree | NOT_FOUND / GAP | Define first narrow domain model, data sources, calibration, uncertainty and validation against held-out observations. |
| W07-03 Forecast qualification | FINCH/evaluation modules exist, but no general calibrated forecasting claim is established | PARTIAL | Add calibration curves, baseline comparisons, drift checks and uncertainty reporting. |

### W08 — Device, browser, offline and network

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W08-01 Browser client | `noryx-browser/` Android project and navigation tests | PARTIAL | Verify browser → gateway → identity → policy → tool path and enforce browser isolation at runtime. |
| W08-02 Device registry | `core/device_fabric.py` is an in-process capability/online registry | PARTIAL | Bind device identity, attestations, revocation, secure enrollment and durable state. |
| W08-03 Offline execution | `core/offline.py`, offline anchors and tests | PARTIAL | Verify durable encrypted queue, crash recovery, replay protection, conflict resolution and reconciliation. |
| W08-04 Egress enforcement | `core/egress.py` is an in-memory allow-list primitive | PARTIAL / BLOCKER | Wire to actual DNS resolution, socket connect, redirect and IP-range enforcement; test bypass attempts. |
| W08-05 Network on-demand | No verified OS/network controller implementing default-off connectivity found | NOT_FOUND / GAP | Prototype an opt-in device-level controller with emergency access, local allowlist, fail-safe recovery and measurable exposure reduction. |

### W09 — Security, keys, audit and continuity

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W09-01 Cryptographic primitives | `core/crypto.py` plus optional SQLite encrypted-record backing retain key material outside the database; the SQLite backend stores envelope metadata and ciphertext | PARTIAL | Integrate external KMS/HSM, key rotation/revocation, protected DB paths, backup and recovery. |
| W09-02 Audit and incident path | `core/audit.py` authenticated checkpoint primitive plus encrypted state-journal metadata binding | PARTIAL | Persist checkpoints in an independent external anchor and test key rotation, retention and incident replay. |
| W09-03 Supply chain | `core/supply_chain.py`, CI workflows | PARTIAL | Verify SBOM, build provenance, signed release artifacts, dependency pinning and approval gates. |
| W09-04 Cyber range | Synthetic-only bounded simulation exists | PARTIAL | Add repeatable defensive scenarios and regression gates without touching real third-party targets. |
| W09-05 Recovery/continuity | Recovery controller and journal primitives exist | PARTIAL | Test process crash, node loss, key revocation, restore and recovery-epoch races. |

### W10 — Specialist qualification and capability growth

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W10-01 Skill registry | `core/agent_skills.py` plus `core/skill_qualification.py` now separate declared skills from evidence-gated qualification states | PARTIAL | Add version-bound signed evidence, durable qualification history and monitored capability benchmarks. |
| W10-02 Specialist qualification | `core/skill_qualification.py` implements evidence-gated lifecycle and optional AgentFabric dispatch gate | PARTIAL | Persist qualification history, verify signed independent reviewer attestations and federate approval authority. |
| W10-03 Capability acquisition | No verified safe self-expansion loop established | NOT_FOUND / GAP | Require proposal, sandbox, test corpus, independent review, signed approval and rollback before activation. |

### W11 — Federation, quorum and reconciliation

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W11-01 Distributed primitives | Offline, device, identity and state primitives exist | PARTIAL | Define node protocol, membership, trust domains and version negotiation. |
| W11-02 Quorum/consensus | No complete federation quorum implementation identified in the tracked tree | NOT_FOUND / GAP | Specify Byzantine/crash fault assumptions, membership changes, quorum thresholds and stale-node handling. |
| W11-03 Replication/durability | Metadata and storage primitives exist; distributed payload durability is not established | NOT_FOUND / GAP | Implement content addressing, integrity manifests, replication/erasure coding and read-after-write verification. |
| W11-04 Reconciliation | Offline conflict primitives exist | PARTIAL | Define deterministic conflict classes, authority precedence and auditable merge proofs. |

### W12 — Financial Integrity Fabric and impact ledger

| Post-it | Snapshot evidence | State | Next action |
|---|---|---|---|
| W12-01 Payment operation identity | No complete payment operation/settlement flow identified | NOT_FOUND / GAP | Define immutable operation ID and idempotency semantics. |
| W12-02 Provider side-effect reconciliation | Generic provider retry exists, but no settlement receipt workflow established | BLOCKER | Query provider after timeout; never infer failure from missing response; reconcile before retry. |
| W12-03 Ledger and audit | State journal is not a financial double-entry ledger | NOT_FOUND / GAP | Design append-only double-entry ledger, balanced postings, reversals and independent reconciliation. |
| W12-04 Impact measurement | No calibrated impact accounting path identified | NOT_FOUND / GAP | Define source evidence, units, attribution, uncertainty and independent audit. |

## 3. Cross-workstream dependency edges

These are the first edges that should become explicit contract tests:

1. Ingress → Identity → Principal context → HYPERSYNTH (W01/W02).
2. HYPERSYNTH → Plan/DAG → Agent selection → Skill qualification (W02/W04/W10).
3. Agent action → ActionGate → Authorization → Capability/Provider (W01/W04/W05).
4. Tool/provider result → Evidence/Verification → State commit (W03/W05/W06).
5. Verified commit → durable memory update → audit anchor (W03/W06/W09).
6. Provider timeout → indeterminate effect → reconciliation → ledger settlement (W05/W12).
7. Device identity → local policy → offline execution → reconnect reconciliation (W01/W08/W11).
8. Egress policy → DNS/socket/redirect enforcement → audit evidence (W08/W09).
9. Node identity → membership → quorum → replicated payload integrity (W01/W11).
10. Simulation output → calibration/uncertainty → evidence admission (W06/W07).

## 4. First integration sequence (parallel workstreams, shared gates)

### Wave A — Establish the verified spine
- Rerun focused tests for identity/authorization, HYPERSYNTH runtime, JARVIS vertical path, state journal, secure memory and provider execution.
- Add a single end-to-end test that follows one harmless, explicitly authorized operation from ingress to verified commit.
- Preserve deny-by-default and all existing security boundaries.

### Wave B — Connect ready components
- Wire Model Fabric/provider execution through the canonical runtime and ActionGate.
- Wire encrypted memory and StateJournal into the same operational runtime lifecycle; prove restart recovery.
- Wire browser/gateway identity and principal propagation.
- Wire egress policy into the actual network boundary rather than treating an allow-list object as enforcement.
- Add durable offline outbox/reconciliation before claiming offline continuity.

### Wave C — Establish the first capable agent cohort
- Start with 4 roles: coordinator/planner, implementer/researcher, independent verifier, security/recovery reviewer.
- Keep authority outside the agent; skills never imply permission.
- Require task IDs, execution IDs, leases/fencing, bounded budgets, result provenance and independent verification.
- Add one agent only when a benchmark shows a missing capability or throughput bottleneck.
- Increase cohort sizes only after measuring task completion, error rate, token/cost, latency, coordination overhead and recovery.

### Wave D — Build missing fabrics
- MIRROR WORLD narrow-domain prototype with calibration.
- Device identity and on-demand network controller.
- Federation membership/quorum/replication.
- Specialist qualification lifecycle.
- Financial operation ledger and settlement reconciliation.

### Wave E — Continuous conformance
- Contract tests at every module boundary.
- Architecture fitness checks for dependency direction and forbidden imports.
- Regression tests on every change.
- Fault injection for crash, timeout, duplicate delivery, revocation, offline transitions and partial commits.
- Rebuild this Post-it board from code/test evidence on every release candidate.

## 5. Priority order

| Priority | Work | Why |
|---|---|---|
| P0 | Current test rerun + verified vertical spine | Establishes trustworthy baseline. |
| P0 | Identity/authority propagation | Every downstream action depends on it. |
| P0 | State/memory durability and commit boundary | Prevents false learning and lost state. |
| P0 | Provider indeterminate-effect handling | Prevents duplicate external side effects. |
| P1 | Agent selection, DAG, bounded concurrency | Enables safe capability growth. |
| P1 | Browser/gateway and real egress enforcement | Connects user-facing substrate safely. |
| P1 | Offline durable queue and reconciliation | Enables resilient device operation. |
| P2 | Federation and replication | Required for multi-node sovereignty. |
| P2 | Specialist qualification and MIRROR WORLD | Adds verified domain capability. |
| P2 | Financial ledger and impact accounting | Requires stronger evidence and reconciliation. |

## 6. Non-negotiable acceptance rules

- No green state without a test or reproducible evidence artifact tied to the exact commit.
- No agent skill is an authorization grant.
- No external side-effect retry while the previous attempt is indeterminate.
- No memory promotion before verification and durable commit.
- No network-on-demand claim until the OS/network boundary enforces it and bypass tests pass.
- No federation or 1000-agent claim from capacity constants alone.
- No production claim from unit tests alone.
- Keep the frozen architecture baseline unchanged.
- Do not merge the documentation-only PR #212 as a substitute for code integration.

## 7. Immediate next tickets

1. **INV-001:** Generate atomic Post-it inventory for all 426 tracked paths, mapping source files, tests, imports and contracts.
2. **INT-001:** Re-run current focused test suites and record exact command, SHA, count and failures.
3. **INT-002:** Build canonical end-to-end vertical acceptance test.
4. **AGENT-001:** Replace lexicographic first-agent selection with explicit, testable scheduling policy.
5. **AGENT-002:** Define minimal four-role cohort and qualification gate.
6. **MEM-001:** Prove encrypted memory persistence and state-journal restart recovery in the operational runtime.
7. **PROVIDER-001:** Introduce indeterminate-effect state and reconciliation before retry/failover.
8. **DEVICE-001:** Connect browser/gateway principal propagation and real egress enforcement.
9. **FED-001:** Specify node identity, membership and quorum contracts before implementing distributed consensus.
10. **FIN-001:** Specify payment operation IDs, double-entry ledger and settlement receipts before any live payment integration.

**Current conclusion:** the repository has a substantial set of real foundations and tests, but multiple fabrics remain partial or absent. The fastest safe route is to close the verified spine, connect existing components, and only then grow the agent cohort and implement the missing distributed/financial/simulation fabrics.


## 8. Implementation update on the integration branch

The initial board above describes the `main` snapshot. The following changes were subsequently made on this PR branch and supersede the corresponding base-snapshot observations:

| Segment | Files changed | Implementation change | Verification status |
|---|---|---|---|
| W04 — Agent Mesh | `core/agent_mesh.py`, `core/test_agent_mesh.py` | Added thread-safe, per-role round-robin routing instead of always selecting the lexicographically first agent. | Tests added; not yet executed. |
| W04 — Agent Fabric | `core/agent_fabric.py`, `core/test_agent_fabric.py` | Added atomic round-robin cursor among agents eligible for the requested skill. Existing identity, trust, principal and failed-agent gates remain in the dispatch path. | Tests added; not yet executed. |
| W05/W12 — Provider effects | `core/provider_resilience.py`, `tests/test_provider_resilience.py` | Added stable logical operation IDs and explicit effect states. Automatic failover is allowed only for a typed provider failure proving `not_applied`; generic exceptions and `applied/unknown` outcomes stop for reconciliation. | Tests added; not yet executed. |

### Important scope limits

- Round-robin routing improves distribution fairness only. It does **not** implement parallel execution, load-aware scheduling, leases, fencing, failure detection or distributed coordination.
- Provider operation IDs are passed to provider handlers, but a provider's actual idempotency/reconciliation API still needs an adapter and durable operation ledger.
- `ProviderOutcomeIndeterminate` exposes the unresolved operation and attempt evidence; no settlement reconciler or financial ledger is implemented by this change.
- No current-green claim is made. GitHub Actions workflow runs for the latest branch head have not appeared in the connector result at the time of this update.
- The remaining W01–W12 gaps and priority order remain open. No files on `main` or the frozen baseline were changed.


### W04 — Plan completeness correction

A further code inspection found that `AgentCoordinator.assign()` used `plan.steps[:max_agents]`, silently omitting every planned step after the agent cap. This confused the number of participating agents with the number of tasks.

- `core/coordination.py` now assigns **every** plan step across a bounded pool of at most `max_agents` agents.
- `core/test_coordination_boundaries.py` now checks that a five-step plan remains five assignments even with a two-agent cap.
- Execution remains sequential in this implementation. This change prevents silent plan truncation; it does not yet implement DAG scheduling or parallel workers.
- Tests remain unexecuted pending an available CI run.


### W05 — Canonical provider router hardening

A second provider path, `ProviderRouter.execute()`, also had generic exception-driven failover. It is now single-attempt by default and propagates the provider exception. Callers needing safe failover must use `ResilientProviderExecutor`, which requires explicit proof of `not_applied` and preserves the logical operation ID.

- Changed: `core/provider_router.py`.
- Added: `tests/test_provider_router.py` for one-shot execution, no implicit failover and explicit provider exclusion.
- Added validation that the resilient executor receives a callable authorization function before dispatch.
- Tests are still not executed; no CI result is inferred.


## 6. Implementation addendum — offline verification-to-commit boundary

- `core/runtime.py`: the offline commit callback now reconstructs and validates the concrete `VerificationResult` for the `runtime_result` stage before calling `StateStore.commit`. The state record stores the actual verifier stage, validity and reason rather than a hard-coded positive claim.
- The offline state no longer assigns confidence `1.0` to a structural non-empty-output check; confidence is left at `0.0` because no calibrated confidence estimate is produced. The final state uses the accepted `completed` lifecycle value before the StateStore applies its commit transition.
- `tests/test_runtime_offline.py` now asserts the recorded evidence and uncalibrated confidence value; the existing opaque-object rejection test continues to cover fail-closed behavior.
- Scope: this improves truthful evidence at the commit boundary; it does **not** make `VerificationEngine.verify_output` a semantic/independent verifier. That remains a W06 requirement. Tests have been edited but not executed on this branch.


## 7. Implementation addendum — durable encrypted memory and specialist qualification

### W03 / W09 — optional durable encrypted record backend
- `core/secure_storage.py` now supports an optional file-backed SQLite backend using WAL and `synchronous=FULL`; the in-memory backend remains the compatibility default.
- SQLite stores ciphertext and envelope metadata. The caller-supplied `KeyProvider` remains outside the database; the database does not create, persist, or recover encryption keys.
- `core/secure_memory.py` exposes the optional path and explicit close lifecycle. Restart recovery is possible only when the caller re-supplies the same valid key ID/key through its key authority.
- Record IDs and namespace metadata remain visible in SQLite; only serialized memory payloads are encrypted. This is not whole-database metadata confidentiality.
- Tests were added for restart retrieval, payload plaintext exclusion and rejecting the `:memory:` SQLite mode. An earlier 812-test CI result applies only to its recorded historical SHA; it is not evidence that these later additions passed.

### W04 / W10 / W01 — specialist qualification gate
- New `core/skill_qualification.py` models `proposed → sandboxed → tested → approved → monitored`, with suspension and terminal revocation.
- Testing requires an explicit passing-test assertion and evidence digest. Approval requires a configured approver callback and a reviewer distinct from the agent.
- `AgentFabric` can optionally require an approved/monitored record for the exact requested skill; missing qualification, omitted skill, suspension or revocation fails closed. Existing deployments without the optional registry preserve their prior behavior.
- Qualification is not authorization: principal authorization, trusted agent identity and downstream ActionGate checks remain necessary.
- The registry is currently in-process and its evidence digest is a reference/integrity identifier, not a cryptographic reviewer signature. Durable signed qualification, version lifecycle and authority federation remain open.
- Focused tests cover lifecycle transitions, reviewer separation, stale-state conflicts and dispatch gating; tests have not been executed.

### Remaining cross-segment gates
- W02/W06: the offline verifier still proves output presence/shape, not semantic correctness or independent corroboration.
- W05/W12: provider operation IDs are stable across attempts, but there is no durable shared operation ledger or provider settlement reconciliation yet.
- W07: no calibrated general-purpose simulation model has been established.
- W08: egress allow-list is not yet enforced at DNS/socket/redirect boundaries; network-on-demand remains a device-controller design gap.
- W11: federation membership, quorum and distributed payload durability remain unimplemented.
- No new tests or CI checks are claimed as passing in this addendum.


## 8. Implementation addendum — commit confidentiality, sequence fencing and gateway binding

### W03 / W06 / W09 — authenticated durable state
- `StateJournal.append` now begins an SQLite `IMMEDIATE` transaction before checking duplicate execution IDs, capacity and the next sequence. It rejects gaps/conflicts instead of relying only on a late unique-index failure.
- Journal read/recovery operations fail closed after close; close is idempotent and supports context-manager use.
- Optional authenticated encryption is now available through a caller-supplied `AuthenticatedCipher` and `key_id`. The state payload is encrypted before persistence. Associated data binds execution ID, task ID, verification stage, sequence, principal ID and principal-key fingerprint.
- The canonical and operational runtimes accept this encryption configuration and expose explicit close lifecycle. Existing callers without a cipher retain legacy plaintext journal compatibility; sensitive deployments must configure external stable keys. The SQLite database still exposes row-level routing metadata.
- Tests were added for restart recovery, absence of selected plaintext markers, wrong/missing keys, metadata tampering, sequence fencing and closed-journal behavior. They have not been executed.

### W02 / W06 — browser ingress result binding
- `RuntimeAdapter` now rejects a runtime result whose task ID or execution ID differs from the submitted request.
- It accepts only a well-formed verification object with `valid is True` and stage `runtime_result`; truthy strings or agent-stage checks are not sufficient.
- Caller-supplied execution IDs must be nonempty bounded strings; only an omitted (`None`) ID is generated.
- Focused tests cover forged identities, invalid verification stages/values and malformed IDs. They have not been executed.

### Lifecycle and remaining scope
- `NORYXRuntime.close()` closes its durable journal; `OperationalNORYXRuntime.close()` stops hosted agents and closes inherited resources even if agent shutdown raises.
- W07 calibrated MIRROR WORLD, W08 OS-level network-on-demand and socket/DNS/redirect egress enforcement, W11 federation quorum and payload replication, and W12 financial double-entry settlement remain open. No claims of implementation are added for those areas.
- No new tests or CI checks are claimed as passing in this addendum.


## 9. Provider contract correction — explicit idempotency support and timeout safety

- `Provider` now declares `supports_idempotency_key` explicitly, defaulting to false for compatibility with existing handlers. The resilience adapter passes `operation_id` only to providers that opt in; legacy handlers continue receiving the original `{"payload": ...}` shape.
- HTTP providers opt in and send the stable operation identity through the `Idempotency-Key` request header, without modifying the JSON business payload. The remote provider must actually honor that header; the header alone is not proof of deduplication.
- Generic exceptions and HTTP timeouts remain indeterminate. They do not trigger secondary execution because the primary may already have applied the effect. Only an explicit `not_applied` classification permits failover.
- Updated JARVIS and HTTP E2E expectations to reject generic timeout failover and preserve backward-compatible handler payloads. These updates address failures observed in the Python CI job on the preceding commit; the corrected head still requires a fresh completed run.
- W05/W12 remain PARTIAL: there is no durable cross-process operation ledger, provider status-query reconciliation, settlement receipt or double-entry ledger yet.


## 10. Current CI evidence — head `c7a0ef3cd5052eafff869b7ef333ba4b4481ace2`

- `NORYX7 tests`: **812 passed**.
- `NORYX7 Core Verification`: **812 passed**.
- `NORYX7 JARVIS Polyglot Verification`: Python, Rust and Go jobs **passed**.
- `NORYX7 Source Secrecy`: **passed**.
- `NORYX7 Runner Smoke`: **passed**.
- `NORYX7 Foundation Verification`: still pending at the time of this snapshot; no pass is claimed.
- These results apply to the stated head only. They do not prove production deployment, external KMS/HSM integration, distributed coordination, or end-to-end live-device/network behavior.



## 11. W05 / W12 — durable provider operation ledger

- Added `core/provider_operation_ledger.py`: a file-backed SQLite ledger with WAL and `synchronous=FULL`. It stores operation identity, principal, capability, target, canonical request digest, provider, attempt count, effect state and reconciliation receipt digest; it does not persist the business payload.
- Supported states are `prepared`, `dispatched`, `succeeded`, `not_applied`, `indeterminate`, `reconciled_not_applied` and `reconciled_applied`.
- Reusing an operation ID with a different principal, capability, target or canonical payload is rejected. A dispatched/indeterminate/succeeded operation cannot be blindly dispatched again.
- `ResilientProviderExecutor` accepts the ledger as an optional dependency and persists the transition before/after provider execution. Generic exceptions are recorded as `indeterminate`; explicit `not_applied` is the only ordinary failure state that permits another attempt.
- An indeterminate or crash-left `dispatched` operation can be reconciled only through a configured independent-reconciler callback and a 64-character receipt digest. This covers a process crash after dispatch but before recording the provider response. A reconciled-applied operation is terminal; reconciled-not-applied can resume under the same logical operation identity.
- Added `tests/test_provider_operation_ledger.py` for restart persistence, operation-ID conflict, replay fencing, independent reconciliation, executor state recording and safe failover.
- Authorization is evaluated before the ledger marks an attempt dispatched, so a denied action is not confused with a provider-side `PermissionError`; provider-side permission failures after dispatch are treated as indeterminate effects.
- Limits: the ledger is optional and is not yet wired into every runtime/provider entrypoint; receipt digests bind evidence references but do not authenticate the external provider; no provider status-query adapter, settlement workflow, double-entry financial ledger, external key management or cross-database atomic transaction is claimed.
- CI completed on head `e6e8c29a6b6e14a85a335095d5dd04458bf935c4`: the full test suite and Core Verification each report **820 passed**. JARVIS Python/Rust/Go, Source Secrecy and Runner Smoke also passed. Foundation Verification remains pending. These results apply to this exact head only.



## 12. Current CI evidence — head `e6e8c29a6b6e14a85a335095d5dd04458bf935c4`

- `NORYX7 tests`: **820 passed**.
- `NORYX7 Core Verification`: **820 passed**.
- `NORYX7 JARVIS Polyglot Verification`: Python, Rust and Go jobs **passed**.
- `NORYX7 Source Secrecy`: **passed**.
- `NORYX7 Runner Smoke`: **passed**.
- `NORYX7 Foundation Verification`: **pending**; no pass is claimed.
- The 820-test run includes the provider operation ledger tests added in this cycle, including restart recovery, operation-ID conflict, replay fencing, independent reconciliation, failover gating and provider-side permission-error classification.
- These results apply only to the stated head. They do not prove that the optional ledger is wired into all production entrypoints, that external provider idempotency is honored, or that W12 settlement/double-entry accounting is complete.



## 13. W01–W04 / W06 / W10 — persistent qualification and commit-before-memory integration

### W03 / W06 — memory follows verified commit
- `NORYXRuntime` now accepts an explicitly configured encrypted persistent memory backend through `memory_store_path`, `memory_store_cipher` and `memory_store_key_id`. If a path is supplied without a cipher and key ID, initialization fails closed. The default remains the in-memory `MemoryStore` for compatibility.
- `EncryptedMemoryStore` now exposes the runtime's `put/get/list/delete/len` memory contract, binds reads to `execution_id`, and can use a constructor-bound key ID so runtime writes do not bypass encryption.
- Removed pre-commit memory writes from `Hypersynth.run`. `NORYXRuntime.run_hypersynth` now persists memory only after `StateStore.commit` and the orchestration transition to `COMMITTED` succeed. Offline execution follows the same order inside its commit callback.
- If memory persistence fails after a valid state commit, the state commit remains authoritative; the runtime records `memory_post_commit_persistence_failure` and returns `memory_persisted=false`. Memory failure cannot retroactively invalidate or silently erase an already durable state commit.
- Added `core/test_runtime_memory.py` for encrypted runtime persistence/restart, execution isolation, required key material and an assertion that memory writes observe an already committed state.

### W01 / W04 / W10 — durable specialist qualification
- `SkillQualificationRegistry` now optionally persists its lifecycle in SQLite WAL with `synchronous=FULL`; default in-memory behavior remains compatible.
- State transitions use a persistent compare-and-swap on both expected status and revision. A stale writer cannot overwrite a concurrent transition.
- Eligibility reads refresh the durable record, so a separate registry instance observes suspension/revocation rather than continuing to rely on stale process-local state.
- Added tests for restart recovery, revision preservation, stale transitions and cross-instance suspension visibility.
- Limits: SQLite persistence is not a distributed consensus protocol; approval callbacks remain caller-supplied; reviewer evidence digests are not signed attestations; no KMS/HSM, cross-node authority or hardware-rooted identity is claimed.

### W02 / W03 / W06 — cycle invariant
- Runtime state commit is the authoritative boundary for the completed result. Memory persistence is a subsequent effect and cannot precede the commit.
- This is not a single atomic transaction across state journal and memory database. A crash between state commit and memory write may leave a committed result without its memory projection; recovery must treat the state journal as authoritative and memory as rebuildable derived state.
- W05/W12 provider ledger remains optional and not yet injected into every canonical runtime entrypoint.
- W07 calibrated simulation, W08 OS/network enforcement, W09 external key custody and runtime egress enforcement, and W11 federated quorum/payload durability remain open. No implementation claim is added for those boundaries.

### Verification status for this cycle
- Code changes on this cycle triggered a fresh CI run at the current branch head. The test, Core Verification, JARVIS Polyglot and Source Secrecy jobs were still in progress at the time this note was written; Runner Smoke had completed successfully; Foundation Verification was pending.
- No new passing test count is claimed until the full workflow has completed.



## 14. W08 — default-closed, time-bounded network authorization

- `EgressPolicy` now supports an explicit on-demand network lease. Egress authorization requires both an exact component/host/port/protocol allow rule and a currently valid lease; no lease means deny.
- A lease has a bounded identity and absolute expiry, can be closed immediately, and cannot authorize traffic after expiry. Opening/closing the lease changes policy authorization only.
- `noryx7_runtime.adapters.PlatformExecutionAdapter` now supplies its injected clock to the egress policy and checks the lease before invoking the platform. A closed or expired lease blocks the platform side effect.
- Updated `core/test_egress.py` and `noryx7_runtime/test_platform_egress.py` for default-closed behavior, explicit lease activation, expiry, immediate closure, protocol/port binding and malformed lease rejection.
- Important boundary: enforcement now occurs at the NORYX7 platform action adapter, but this is not an OS network switch or a socket firewall. DNS resolution/IP pinning, redirect validation, socket-level enforcement and physical radio control remain open under W08/W09; alternate processes can still have network paths outside this adapter.

## 15. Cross-segment integration state

- W01/W10 persistent specialist lifecycle and W04 dispatch qualification now share a durable qualification source when the SQLite registry is configured. W04 still uses explicit skill names and rejects unqualified agents.
- W02/W03/W06 now have a stronger commit boundary: verified runtime state is committed first; memory is a subsequent, rebuildable projection. A memory failure is audited and reported without pretending the state commit was rolled back.
- W05/W12 use the optional durable provider-operation ledger for replay fencing and effect-state reconciliation; runtime-wide dependency injection and settlement accounting remain open.
- W07 MIRROR WORLD still lacks calibration against trusted real-world datasets and independent model validation. Simulation output must remain a hypothesis, not an authoritative forecast.
- W11 still lacks distributed membership, quorum intersection proofs, signed node attestations, durable payload replication and partition/recovery tests. The local SQLite qualification ledger is not federation.
- W09 still needs external key custody, revocation/recovery, durable security event delivery and enforced egress at the platform boundary.
- On code head `a5f2fd3cd0c85a183e2b98af9962f5e4e6e6bfd9`, the full test suite and Core Verification each completed with **827 passed**. JARVIS Python/Rust/Go, Source Secrecy and Runner Smoke also passed. Foundation Verification remained in progress at the time of this update.


### W08 adapter-enforcement follow-up
- The lease is no longer only a standalone policy primitive: the platform adapter now checks it using the injected clock before any `network.request` platform action.
- A valid lease is still necessary but not sufficient for production-grade isolation. OS-level network disablement and DNS/IP/redirect/socket enforcement remain explicit unimplemented gates.
- The corrected platform-adapter integration is included in code head `a5f2fd3cd0c85a183e2b98af9962f5e4e6e6bfd9`, which passed the full test suite and Core Verification with 827 tests each.


## 16. Verification snapshot — code head `a5f2fd3cd0c85a183e2b98af9962f5e4e6e6bfd9`

- Full `NORYX7 tests`: **827 passed**.
- `NORYX7 Core Verification`: **827 passed**.
- `NORYX7 JARVIS Polyglot Verification`: Python, Rust and Go **passed**.
- `NORYX7 Source Secrecy`: **passed**.
- `NORYX7 Runner Smoke`: **passed**.
- `NORYX7 Foundation Verification`: still in progress at snapshot time; no success claim.
- The latest PR head after this code snapshot is documentation-only; the code verified at the stated SHA includes encrypted runtime memory, commit-before-memory ordering, SQLite specialist qualification and the time-bounded egress lease enforced by the platform adapter.



## 17. W07 / W11 — calibrated-claim boundary and federation vote validation

### W07 — FINCH forecast semantics
- `Forecast` now explicitly carries `calibration_status="uncalibrated"` and `score_semantics="heuristic_severity_mean_not_probability"`.
- The existing severity-mean output is therefore identified as a bounded heuristic score, not a statistically calibrated probability or validated real-world forecast.
- Added a regression assertion to `core/test_finch.py`.
- Still open: trusted historical datasets, train/validation separation, calibration curves, baseline comparisons, drift monitoring, uncertainty intervals and independent validation. No MIRROR WORLD calibration is claimed.

### W11 — fixed-epoch majority quorum primitive
- Added `core/federation_quorum.py` with member-bound `NodeVote` records, proposal digest binding, fixed membership epoch, caller-supplied signature verification, duplicate-vote rejection and a strict majority threshold.
- Three or more distinct members are required. For a three-node membership, two matching valid votes are required; split or insufficient votes return `no_quorum`, never implicit approval.
- Votes from nonmembers, duplicate nodes, stale epochs, mismatched proposal digests and invalid signatures fail closed.
- Added `core/test_federation_quorum.py` for approval, rejection, split votes, replay/membership mismatch and signature failure.
- Limits: this is a local vote-validation primitive only. It does not provide authenticated transport, distributed membership changes, durable vote storage, Byzantine fault-tolerant consensus, quorum reconfiguration, partition recovery or payload replication. Do not treat it as a completed federation layer.

### Current verification boundary
- The last fully observed passing code snapshot remains `a5f2fd3cd0c85a183e2b98af9962f5e4e6e6bfd9` with 827 tests in both test and Core Verification workflows.
- The FINCH and federation-quorum additions are newer than that snapshot and require a fresh completed CI run before they can be called verified.


## 18. Verification snapshot — code head `3af17ae59c3b9c5e152b9ebc9505f91575f27ecf`

- Full `NORYX7 tests`: **834 passed**.
- `NORYX7 Core Verification`: **834 passed**.
- `NORYX7 JARVIS Polyglot Verification`: Python, Rust and Go **passed**.
- `NORYX7 Source Secrecy`: **passed**.
- `NORYX7 Runner Smoke`: **passed**.
- `NORYX7 Foundation Verification`: still pending at the time of this snapshot; no pass is claimed.
- This run includes the FINCH forecast-label and federation-quorum additions. These are unit/integration verification results for the current code, not proof of calibrated real-world forecasts or distributed federation deployment.



## 19. Progressive cross-fabric additions — next bounded integration cycle

### W04 — dependency-aware bounded concurrency
- `AgentCoordinator` now supports a configurable `max_concurrency` bounded by `max_agents` (default 2).
- Only plan steps whose declared dependencies have completed enter the same worker batch. Independent branches may run concurrently; dependent branches wait for their prerequisites.
- Result identity, execution binding, ActionGate authorization, agent trust re-check and output verification remain enforced per step. Results are returned in plan order.
- Tests added for two independent branches overlapping, dependency ordering and worker-count bounds.
- Limits: this is bounded in-process thread concurrency, not a distributed DAG scheduler, durable lease/fencing protocol, cancellation guarantee, or 90–1000-agent deployment. A branch already executing may finish after another branch fails.

### W08 / W09 — durable egress policy state
- `EgressPolicy` now optionally supports a file-backed SQLite store for exact component/host/port/protocol rules and the active expiring network lease.
- Independent policy instances sharing the same database observe lease creation/closure and rule revocation through database reads; writes use SQLite transactions.
- Added restart, cross-instance revocation, lease closure and in-memory-path rejection tests.
- Limits: platform adapter still checks policy before invoking the platform action, but this is not an OS firewall, DNS/IP pinning, redirect validation, socket enforcement, VPN kill switch or physical radio control. SQLite file protection and clock trust remain deployment responsibilities.

### W11 — durable federation vote evidence
- Added `FederationVoteJournal`, a SQLite WAL/FULL journal keyed by fixed membership epoch, proposal digest and node identity.
- Votes are signature-checked by the existing `FederationQuorum` before durable insertion. Exact resubmission is idempotent; conflicting second votes from one node are rejected.
- Quorum is recomputed from the complete persisted vote set after each submission and after process restart.
- Added tests for quorum accumulation across submissions, restart recovery, conflicting votes and invalid-signature non-persistence.
- Limits: this is durable vote evidence and local quorum evaluation only. It does not provide network consensus, leader election, membership reconfiguration, Byzantine fault tolerance, partition recovery or payload replication.

### W07 — FINCH empirical score calibration
- Added `FINCHScoreCalibrator`, an isotonic regression mapper from FINCH's heuristic severity score to observed event frequencies.
- A training dataset must contain both outcomes and meet a minimum sample count. A separate holdout dataset is required; the model is marked validated only when its Brier score improves over the holdout base-rate baseline.
- Calibrated forecasts retain the source heuristic semantics, holdout digest and model digest. An unvalidated fit cannot be promoted to a calibrated forecast.
- Added tests for monotonic bands, holdout gating, reversed holdout rejection, evidence-ID uniqueness and non-finite score rejection.
- Limits: this is a local empirical calibration primitive, not a validated operational forecasting model. Dataset quality, representativeness, drift monitoring, confidence intervals, temporal leakage controls, independent review and persistence remain open.

### Verification status for this cycle
- New code and tests have been committed to the integration branch, but the CI workflows for these latest additions have not yet completed. No passing count is claimed for this cycle.
- Prior CI evidence for 834 tests applies only to its exact recorded code head and must not be used as evidence for these newer changes.
- No changes were made to `main` or the frozen architecture baseline.



## 20. Verification snapshot — code head `234a9f5732dce644223a7ecc8d014b6f8b43b2f6`

- Full `NORYX7 tests`: **850 passed**.
- `NORYX7 Core Verification`: **850 passed**.
- JARVIS Polyglot Verification: Python, Rust and Go **passed**.
- Source Secrecy: **passed**.
- Runner Smoke: **passed**.
- Foundation Verification: still pending at the time of this snapshot; no pass is claimed.
- The 850-test run includes the new bounded-concurrency/dependency tests, FINCH holdout calibration tests, durable egress-policy tests and durable federation-vote journal tests.
- This is repository CI evidence for the stated head. It does not establish a deployed distributed scheduler, calibrated real-world forecasts, OS-level network isolation or production federation consensus.



## 21. Qualification-to-dispatch and durable-operation integration

### W01 / W04 / W10 — qualification is now an operational dispatch gate
- `OperationalAgentFabric` accepts an optional `SkillQualificationRegistry`.
- When configured, a task's declared `task_type` is treated as the required skill name. Only agents with that skill at version `1` in `approved` or `monitored` state are considered.
- Candidate selection rotates among eligible agents; the cursor update is atomic under concurrent dispatch.
- The preferred agent is honored only if it is qualified. Otherwise dispatch tries other qualified agents and fails closed if none qualify.
- Qualification is checked again when the result is admitted. Suspension/revocation during execution therefore prevents the result from being admitted.
- `OperationalNORYXRuntime` now accepts an externally managed qualification registry and passes it into its canonical operational fabric. This allows a file-backed SQLite registry to be supplied by the deployment.
- Added tests for no-qualification denial, approved-agent rotation, preferred-agent fallback and mid-execution suspension. An operational-runtime test verifies the registry is wired into the HYPERSYNTH supervisor path.
- Limits: qualification remains opt-in at runtime construction; skill names are currently matched to task types and version `1`; registry authority and evidence digests are not yet backed by signed external reviewer attestations or a federated trust root. The injected registry is caller-owned and must be closed by its owner.

### W05 / W12 — stable idempotency identity
- When `ResilientProviderExecutor` is configured with a durable `ProviderOperationLedger`, callers must now supply the stable logical `operation_id`; random IDs are retained only for non-ledger/in-memory usage.
- This closes a recovery ambiguity where a process could crash after dispatch and the caller would not know the generated operation identifier needed to query or reconcile the durable record.
- Added a test proving a ledger-backed execution is rejected before provider invocation when the stable operation ID is missing.
- Limits: durable ledger use is still opt-in at the provider-executor boundary; it is not yet a mandatory shared service for every JARVIS, browser, payment or external-provider entrypoint.

### Verification status
- New qualification dispatch and stable-operation-ID tests have been added to the integration branch.
- CI has not yet returned a run for the latest branch head at the time of this update. Do not reuse the previous 850-test result as evidence for these newer changes.



## 22. CI defect and correction record

- The first CI run after qualification-to-runtime wiring failed during Python compilation because the generated `OperationalAgentFabric` call contained literal backslash-n characters instead of source newlines.
- The failure was isolated to `core/operational_runtime.py` line 28; the implementation logic itself had not yet reached the test phase.
- Corrected the source formatting and committed the fix. The next CI run is now executing against the corrected head.
- The failed run is retained as a real failure, not reclassified as a pass. No new test count is claimed until the corrected head completes its workflows.



## 23. Version-bound specialist qualification

### W01 / W04 / W10 — dispatch now binds to an explicit skill version
- The canonical `OperationalAgentFabric` reads the optional task constraint `_noryx7_skill_version`; when omitted, it uses version `1` for backward compatibility.
- The value must be a non-empty string of at most 64 UTF-8 bytes. Malformed values fail closed before agent selection.
- Candidate selection and result admission both query the exact (agent, skill, version) qualification record. A qualified agent for version `2` cannot be dispatched for a task requiring version `1`, or vice versa.
- The dispatch audit records the required version when qualification enforcement is enabled.
- Added tests for exact-version acceptance, wrong-version rejection and malformed-version rejection.
- Limits: the task type remains the skill identifier; version metadata is supplied by the task contract and is not yet resolved through a signed package manifest or external skill registry. The qualification approval callback remains a deployment trust boundary, not a cryptographic reviewer attestation.
- Corrected-head CI is running; no pass count is claimed until completion.



## 24. HYPERSYNTH coordinator integration gate — source-level finding

### Verified source topology at branch head `5e6eb7ba6a177cb5e12ce2325615bc8ddc60794e`
- `core/coordination.py` contains bounded in-process thread execution, dependency-ready batching, per-step ActionGate execution, agent identity rechecks, result provenance checks and plan-order result reconstruction.
- `core/hypersynth.py` does not instantiate or invoke `AgentCoordinator`. Its allocation path selects agents through `self.supervisor.select`; its execution path iterates the assignments sequentially.
- `core/operational_runtime.py` binds the HYPERSYNTH supervisor to `OperationalAgentFabric`, but does not bind the coordinator into the kernel execution path.
- The coordinator's current `_execute_one` invokes `agent.run(child)` directly. It does not route through HYPERSYNTH's optional `ToolExecutor`, interaction-context adapter or `RecoveryController` wrapper. Replacing the kernel loop with this method as-is would create a second execution path and could bypass existing controls.
- The kernel currently derives the default planner bound as `min(max_steps, max_agents)`. This couples the number of plan steps to the number of distinct agents, although the coordinator's own assignment contract correctly treats those as separate bounds. The relationship must be reviewed before expanding plans; no silent plan truncation is acceptable.
- The kernel's sequential loop preserves ordered execution, but the inspected loop does not itself schedule ready independent steps concurrently. The planner contract does represent dependencies and validates that dependencies refer to earlier steps.

### Required integration design — no bypass allowed
1. Keep one canonical HYPERSYNTH execution pipeline. The coordinator must become a scheduler/orchestrator beneath the kernel, not an alternate executor with its own authority model.
2. Introduce an explicit, fail-closed execution classification for every plan step: pure computation, read-only external operation, idempotent side effect, or non-idempotent/unknown side effect. Unknown classifications remain sequential and cannot be speculatively retried.
3. Permit parallel batches only for steps whose independence is proven by the plan DAG and whose operation contracts explicitly permit concurrent execution. A generic `compute` action label is not proof of purity.
4. Every worker must use the same principal/session binding, skill-version qualification, ActionGate, ToolExecutor capability resolution, recovery epoch check, execution ID and result-admission path as sequential execution.
5. For external effects, require a stable operation ID and durable ledger state before dispatch. A timeout or worker exception after dispatch is indeterminate until provider-specific reconciliation proves applied or not-applied. Cancellation of a future is not rollback.
6. A failed required branch prevents aggregate verification and commit. Already-dispatched effects are reconciled; they are never represented as cancelled merely because sibling futures were cancelled.
7. Preserve plan-order result assembly, verify each result against its exact step/agent/execution identity, and run independent aggregate verification before commit.
8. Keep memory as a post-commit projection. A worker, partial result or pre-commit hypothesis must not mutate durable memory.

### Acceptance tests required before enabling kernel concurrency
- Independent pure steps overlap up to the configured worker limit; dependent steps never start before prerequisites complete.
- The worker limit is enforced under repeated runs and agent-pool sizes smaller than the plan.
- A task with an unknown or side-effecting operation is not parallelized by default.
- A ToolExecutor-backed step still passes through capability authorization and the recovery guard.
- Identity revocation or skill suspension during execution blocks result admission.
- A failure in one branch blocks commit while already-dispatched side effects retain an indeterminate/reconciliation state.
- Duplicate delivery and retry reuse the same stable operation ID; no second dispatch occurs without proof of not-applied.
- State commit precedes memory projection; injected memory failure leaves the committed state authoritative and is surfaced explicitly.
- Deadline expiry, recovery-epoch change and worker exception fail closed without accepting partial aggregate results.
- The same tests pass for sequential fallback and bounded parallel execution.

### Cross-workstream consequences
- W01/W04/W10: principal, agent identity and exact skill-version qualification must be rechecked at dispatch and result admission.
- W02: the coordinator must be invoked by the canonical HYPERSYNTH kernel, with no second orchestration path.
- W03/W06: only fully verified aggregate results can reach the authoritative state commit; memory follows commit.
- W05/W12: provider-backed side effects require stable operation identity, durable ledger transitions and reconciliation before retry/settlement.
- W07: simulation and FINCH outputs remain evidence/hypotheses, not authorization to execute a side effect.
- W08/W09: egress leases and network policy remain enforced at the actual execution boundary; concurrency must not create an alternate network path.
- W11: local worker concurrency is not federation, distributed scheduling, or a 90–1000-node execution guarantee.

### Status
- Source inspection: completed for the canonical coordinator, HYPERSYNTH kernel, operational runtime, planner and provider-resilience boundary.
- Integration finding: confirmed; coordinator is not wired into the HYPERSYNTH run loop.
- Safe direct wiring: rejected because the current coordinator execution method does not preserve all kernel adapters and recovery controls.
- Implementation status: design and acceptance gate recorded; no claim that kernel concurrency, durable side-effect reconciliation across every entrypoint, or production readiness has been implemented by this note.
- Verification status: the six successful workflows reported for the stated HEAD remain valid for that exact SHA. This documentation update requires its own CI result; no new test count is claimed.
- Protected refs: `main` and the frozen architecture baseline are not targets of this work.



## 25. Cross-workstream integration cycle — plan bounds and operational evidence (2026-12-03)

### W02 / W04 — HYPERSYNTH plan and agent-pool bounds corrected
Source review found that the kernel still conflated `max_agents` with the number of executable plan steps in three places: the default planner bound, the plan admission check, and agent selection. This contradicted the coordinator contract, which treats the participating agent pool and the plan-step count as independent dimensions.

Changes committed on this branch:
- `core/hypersynth.py`: planner/action budget now follows `max_steps`, and verified plans are admitted up to `max_steps`, not `max_agents`.
- `core/hypersynth.py`: selected agents are capped to the first `max_agents` eligible agents (with an explicitly preferred agent placed first); all valid plan steps remain scheduled through that bounded pool.
- `core/operational_runtime.py`: operational planner uses the configured `max_actions_per_task` limit instead of an unexplained hard cap of two plan steps.
- `core/test_hypersynth.py`: regression test creates a three-step plan with a one-agent pool and two eligible agents; it asserts all three steps complete and only one agent participates.

Commit sequence:
- `79a3d36409ba9322fef140e504993a47131b7f26` — decouple plan-step budget from agent-pool size.
- `4a8b05be61e516e9b60f7669998ea062318ccb1c` — align operational planner with configured action budget.
- `95a2a1797480ae7a00f3f01563f0c5be879651eb` — initial regression test.
- `4420307faa676f31631b9cf3b04eab7cd98eedad` — enforce the selected-agent pool bound.
- `c075fd761be1cb54966c1c08c0197bb2298a566f` — strengthen regression test with two eligible agents.

### Cross-workstream source review — current limitations retained
- W01/W10: SQLite qualification persistence and exact skill-version dispatch are present; reviewer authorization is still a configured trust callback, not a signed independent authority or federated attestation.
- W03/W09: encrypted SQLite storage persists ciphertext and requires caller-managed key material; KMS/HSM, key rotation/revocation/recovery and external durable security-event delivery remain open.
- W05/W12: provider operation journal supports stable IDs, replay fencing and independent reconciliation authorization; provider-specific status queries, settlement, double-entry accounting and universal entrypoint coverage remain unproven.
- W06: the final output verifier in the reviewed path still provides structural admission rather than semantic or independent correctness proof.
- W07: FINCH calibration implementation exists, but validated real-world holdout datasets, drift monitoring and ongoing recalibration are not established by source presence alone.
- W08: persisted egress leases remain application/adapter-level controls, not OS firewall, DNS/IP pinning, redirect validation, socket enforcement or physical radio control.
- W11: durable signed-vote evidence and fixed-epoch quorum evaluation exist; membership changes, partition recovery, distributed consensus safety/liveness and payload replication remain open.
- W02/W04: the kernel still executes its own assignment loop sequentially. The above bound correction is not coordinator integration and does not enable parallel HYPERSYNTH execution.
- No claim is made for 90–1000-agent scaling, production readiness, or all-entrypoint integration.

### Verification status
- The regression test has been added but has not yet been executed by a returned CI run in this cycle.
- The latest branch commit at the time of this note is `c075fd761be1cb54966c1c08c0197bb2298a566f`.
- Earlier six-workflow success remains scoped to exact HEAD `5e6eb7ba6a177cb5e12ce2325615bc8ddc60794e`; it is not evidence for the new code commits.
- Next acceptance gate: run NORYX7 tests, Core Verification, Foundation Verification, JARVIS Polyglot, Source Secrecy and Runner Smoke on the new HEAD, then inspect the three-step regression and operational runtime behavior.
- Protected refs: `main` and the frozen architecture baseline are not targets.



## 26. W08 egress test-discovery correction — 2026-12-03

- Review of `core/test_egress.py` found that the module-level `if __name__ == "__main__": unittest.main()` guard appeared before two lease tests. Those test functions were therefore defined inside the guard block, not as `EgressTests` methods, and were not discovered by normal pytest collection.
- Moved the unittest entrypoint to the end of the module so both existing tests are class methods and are collected by pytest:
  - lease expiry and immediate close behavior;
  - invalid lease identity and expiry rejection.
- No egress authorization semantics were changed. In particular, the existing test intentionally treats `now == expires_at` as still valid and rejects at the next time unit; this behavior is preserved pending an explicit lease-time contract decision.
- Commit: `bd678d6a2902bb99f115b46a62fc4cd40b623aec`.
- Verification: source layout re-read after the change; the new commit still requires CI execution. No new test count is claimed.
- W08 remains adapter/application enforcement; no OS firewall, DNS/IP pinning, redirect validation, socket enforcement or radio control is claimed.



## 27. HYPERSYNTH single-agent multi-step admission — CI regression correction (2026-12-03)

### Failure analysis from CI on the first plan-bound correction
The initial regression exposed a second hidden coupling:
- `CrossChecker.verify()` rejected duplicate agent IDs across distinct subtask results.
- The kernel legitimately assigns multiple distinct plan steps to one bounded agent pool, including a one-agent pool.
- Per-step authorization and result admission already bind each result to its exact child task and selected agent; repeated use of the same trusted agent across distinct child task IDs is not an identity collision.
- The prior acceptance test asserted that a plan with three steps must be rejected when `max_agents=2`. That encoded the old incorrect coupling and contradicted the coordinator's pool-vs-plan contract.

### Correction
- Removed the cross-step duplicate-agent rejection from `CrossChecker`; distinct result task IDs, execution identity, verification stage and one-to-one plan-step mapping remain enforced.
- Replaced the obsolete duplicate-agent rejection test with a positive test for one agent completing two distinct plan steps.
- Replaced the old plan-over-agent-count rejection acceptance test with a positive three-step/one-agent-pool acceptance test.
- The HYPERSYNTH regression test now uses two eligible agents with `max_agents=1` and expects all three steps to be executed by the single selected agent.
- Commits:
  - `bd4f4e14b50e2a83a926e6ad10bc455810c44341` — CrossChecker contract.
  - `71daa3589a7ce6c7093a39b37806433ffff46915` — CrossChecker regression.
  - `4446211313a3d31f3f480d12c491f807f738263b` — HYPERSYNTH acceptance contract.

### Verification
- Previous CI on HEAD `2268850d8fb7086ad685fe6b79027b0bb6c6525f`: 857 passed, 2 failed. Failures were the new one-agent/multi-step regression and the now-obsolete acceptance expectation. This was not a passing build.
- Corrective commits above require a fresh CI result. No new pass count is claimed.
- The coordinator is still not wired into the HYPERSYNTH kernel; this correction enables safe sequential reuse of a bounded agent pool, not parallel kernel execution.



## 28. W04 coordinator test-discovery correction — 2026-12-03

- Inspection of `core/test_coordination_boundaries.py` found that `IdentityAgent` was declared before four coordinator test methods. Those methods were indented under `IdentityAgent`, not `CoordinationBoundaryTests`, so pytest did not collect them as tests.
- Moved the helper class before `CoordinationBoundaryTests` and restored the four methods to the test case:
  - bounded agent pool preserves all plan steps;
  - independent plan steps execute concurrently within the worker bound;
  - dependency edges prevent premature execution;
  - concurrency greater than the selected agent pool is rejected.
- This is a test-discovery repair only; no coordinator execution semantics were changed.
- Commit: `7a9bef6dd85d34d690de797e6ca0071932989033`.
- Source layout was re-read after the change and the methods now appear under `CoordinationBoundaryTests`. The updated HEAD requires CI before their execution is considered verified.
- Important scope: these tests exercise the standalone `AgentCoordinator`; they do not prove that HYPERSYNTH uses it. Coordinator integration remains blocked on a canonical worker adapter that preserves HYPERSYNTH ToolExecutor, interaction context, RecoveryController, supervisor admission, and side-effect reconciliation.



## 29. Verification update after W04 test-discovery repair (2026-12-03)

- Latest code/test commit: `7a9bef6dd85d34d690de797e6ca0071932989033`.
- Inventory commit: `ad5cd81f5e83bf7df8b94dafddc3370630dc4e58`.
- NORYX7 Tests: **865 passed**.
- Core Verification: **865 passed**.
- JARVIS Polyglot: Python **22 passed**, Rust and Go jobs succeeded.
- Runner Smoke: success.
- Source Secrecy: success.
- Foundation Verification: still reported as pending at the latest poll; do not mark the six-workflow gate fully green until it completes.
- The increase from 861 to 865 corresponds to the four coordinator tests restored to pytest discovery. These tests now exercise the standalone coordinator's bounded pool, parallel independent steps, dependency ordering and concurrency limit.
- No HYPERSYNTH concurrency integration is claimed. The standalone coordinator's current worker path still calls `agent.run(child)` directly and does not preserve the HYPERSYNTH ToolExecutor, interaction-context, RecoveryController and supervisor-admission path. A direct wiring would therefore create a second execution pipeline and is not acceptable.
- Before wiring, the integration must provide a single canonical worker callback (or equivalent adapter) that retains task/principal/execution identity, UIF constraints, ActionGate, ToolExecutor capability resolution, RecoveryController epoch checks, post-execution supervisor admission and result provenance. Parallel eligibility must be explicit and fail closed; unknown or side-effecting steps must not be parallelized. A future cancellation cannot be treated as rollback.
- Current branch remains a draft PR. Protected refs `main` and `architecture-freeze-2026-09-06` remain untouched.


## 30. Canonical worker result-admission hardening — 2026-12-04

### Source finding
- CanonicalWorkerAdapter already centralizes the direct-agent ActionGate path and the ToolExecutor capability path, with the optional RecoveryController guard.
- Before this change, the direct-agent path returned worker_step_executed whenever ActionGate reported allowed=True. The adapter did not itself require a well-formed AgentResult, nor bind the returned agent ID, child task ID, execution ID, completed status and agent_result verification stage to the dispatched worker.
- The HYPERSYNTH caller subsequently invokes supervisor admission, but the canonical adapter is a shared boundary and must not label a malformed or misattributed worker result as a successful step before that later check.

### Implementation
- Added CanonicalWorkerAdapter._verify_result_identity() and invoked it after ActionGate authorization and before returning a successful WorkerStepExecution.
- The adapter now fails closed for:
  - non-AgentResult or malformed result objects;
  - a result attributed to a different agent;
  - a result for a different child task;
  - a result carrying a different execution ID;
  - any status other than completed;
  - missing, malformed, invalid or wrong-stage result verification.
- The ToolExecutor capability path remains distinct and unchanged: it still requires a valid capability verification result and constructs the canonical AgentResult from the dispatched agent/task/execution identity.
- Added parametrized regression cases for all eight malformed/misattributed/unverified outcomes.
- Commits:
  - 54be3456c0a0d809eae6aecbff75e58754174d2e — adapter result identity admission.
  - c66377136ba27b9909f49dec994186c12edfa6a1 — negative result-boundary tests.
  - 5d0dd94f17afa162a325799d13d82d8c46e4bc52 — test fixture cleanup.
  - 1f7cf75b32e12246d44bc02f461e062b85664afb — removal of a duplicate exception-handler fragment found during source reinspection.

### Exact-head verification status
- PR #213 head after these commits: 1f7cf75b32e12246d44bc02f461e062b85664afb.
- GitHub Actions workflow-run lookup returned no runs for this exact head at the time of this update. No new test count or CI success is claimed.
- The prior successful CI evidence for HEAD 26c53192cbeb1557f82924fa7efe28ac87054cbf does not cover these changes.
- This change hardens worker-result admission only. It does not complete WorkerExecutionEnvelope construction/binding, qualification and identity attestation, provider-ledger integration, independent semantic verification, durable state/memory atomicity, or HYPERSYNTH parallel execution.

### Concurrent workstream audit and next dependencies
- W01/W10 — Qualification and attestation: durable SQLite qualification and version-bound dispatch are present; signed independent reviewer attestations, authority rotation and federated trust lifecycle remain open.
- W02 — Canonical worker: adapter result provenance is now checked locally; envelope construction and live revalidation are still not wired into the HYPERSYNTH loop.
- W03/W09 — State, memory and keys: encrypted persistent memory and durable StateJournal paths exist, but key authority/lifecycle and cross-store atomic commit remain open; plaintext-compatible StateJournal configuration must be removed or explicitly prohibited in production profiles.
- W04 — Recovery/fencing: bounded concurrent admission and epoch fencing exist locally. The current adapter still uses the serialized run_if_normal guard; replacing it requires an operation classification and explicit recovery transition/cancellation contract.
- W05/W12 — Provider and financial finality: the SQLite operation ledger and provider identity binding exist, but the canonical adapter/runtime does not yet bind every external effect to the ledger. Provider status reconciliation, signed receipts, settlement and double-entry finality remain open.
- W06 — Independent verification: current output checks are structural and the worker's own verification claim is not independent semantic proof. A separate verifier boundary and evidence provenance are required before commit eligibility.
- W07 — FINCH: holdout separation and calibration mechanics exist; no trusted independently sourced production holdout dataset is established.
- W08 — Egress: application-level allow-list/lease enforcement exists; OS firewall, DNS/IP pinning, redirect/socket enforcement and physical radio control remain unimplemented.
- W11 — Federation: durable vote evidence and fixed-epoch quorum checks exist; membership reconfiguration, distributed consensus, transport and replicated state remain open.

### Required integration order
1. Build the envelope from actual runtime-owned task, principal, selected agent, qualification record/revision, UIF route, interaction context, action fingerprint, capability metadata and recovery snapshot. Do not synthesize missing IDs, versions, digests or effect classes.
2. Validate the envelope before dispatch and re-resolve live qualification, identity trust, capability version, recovery epoch and provider operation state at the relevant authorization boundary.
3. Make the adapter's success result an input to supervisor admission, not a commit token. Keep independent verification and durable StateJournal commit as separate gates.
4. Bind non-pure effects to a caller-stable provider operation ID and the durable ledger. Indeterminate outcomes must stop for reconciliation; cancellation is not rollback.
5. Enable bounded parallel execution only after each plan step passes the same envelope/authorization path and effect classification. Unknown or externally side-effecting steps remain sequential/denied until safe reconciliation exists.
6. Persist memory only after the durable state commit, with key ID and recovery lifecycle checks.


## 31. Capability metadata foundation — 2026-12-04

### Implementation
- CapabilityRegistry now records immutable metadata for each registration: capability name, version, effect class and existing risk class.
- Added metadata(name) as a read-only descriptor lookup; resolve(name) and risk(name) retain their previous behavior.
- Effect classes are constrained to the closed vocabulary: pure, idempotent, non_idempotent, unknown.
- Legacy registrations default to version 1 and effect_class unknown. This is intentionally conservative: existing handlers are not silently reclassified as pure or idempotent.
- Added focused tests for metadata lookup, backward-compatible defaults, bounded version validation, closed effect-class validation and unknown capability lookup.
- Commits:
  - 54b7c919d91618a010e6da1206b109a2d0c27485 — registry metadata.
  - c0712fa74a2bdbb5e41ef08fca828e7fb1541839 — metadata tests.

### Scope and remaining gate
- This is the metadata prerequisite for binding capability version/effect class into WorkerExecutionEnvelope; it does not yet create or validate an envelope in the HYPERSYNTH dispatch path.
- Unknown/non-pure effect classes must not be treated as parallel-safe. A provider operation ID must come from the caller's durable operation identity and be bound to ProviderOperationLedger; it must not be generated as an untracked local hash.
- Existing ToolExecutor dispatch semantics and the direct-agent ActionGate path are unchanged.
- The new tests and code have not yet been executed by CI on this exact branch head. No pass count is claimed.
- The full integration gate remains open for runtime-owned qualification evidence, identity trust revalidation, canonical UIF/context/action digests, recovery epoch binding, provider-ledger dispatch, independent semantic verification and durable commit/memory sequencing.
- External platform dependencies remain separate: KMS/HSM key authority and recovery, OS-level egress enforcement, federated membership/consensus, and trusted independently sourced FINCH holdout data cannot be certified by repository-local unit tests alone.


## 32. Canonical evidence serialization and current runtime integration gate — 2026-12-04

### Exact code head and verification snapshot
- Code head inspected: `9c5b80c411ed031d4d7636c0cab1bfd4e6a9f3b4`.
- `core/canonical_digest.py` introduces deterministic, fail-closed JSON serialization for exact built-in JSON values; it rejects unsupported objects, custom container subclasses, non-finite floats, invalid UTF-8 strings and integers outside the signed 64-bit range. This is a repository-local canonicalization contract, not an RFC 8785 claim.
- `core/evidence_digest.py` uses that serializer for context snapshot and action-spec digests.
- `core/provider_operation_ledger.py` now uses the same canonical serializer for the request digest. A payload that cannot be represented under the strict contract is rejected before the SQLite operation record is inserted.
- Regression tests cover custom dict subclasses, NaN, out-of-range integers and nested arbitrary objects; the ledger remains empty after rejection.
- Relevant commits: `88df9c7db91beb39fcd79645a86b54c21e2f8580` (canonical digest), `0eb695e43dec157204f60653f39a164b470067df` (digest tests), `1d27f71a4ae858369254aef81cb6f86c9c62e038` (provider ledger canonical payload digest), `9c5b80c411ed031d4d7636c0cab1bfd4e6a9f3b4` (strict payload rejection tests).
- Exact-head GitHub Actions snapshot: NORYX7 Tests, Core Verification, JARVIS Polyglot, Source Secrecy and Runner Smoke completed successfully. Foundation Verification completed compile and full pytest steps successfully; the NORYX Browser verification step was still running at the last observation. Do not mark the six-workflow gate green until Foundation completes.
- PR #213 remains open, draft and unmerged. Its base SHA is `7d900bc75843ea968aa5886d251dbfac83a5d93c`; the frozen baseline commit remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`. Neither protected ref was targeted by this work.

### Cross-workstream source audit at this head
- W01/W10 — Qualification and identity: the operational fabric checks skill/version eligibility at selection and again at result admission. The registry evidence is not a signed independent reviewer attestation, and the worker envelope is not yet populated from the live qualification record.
- W02 — Canonical worker: `CanonicalWorkerAdapter` is used by the HYPERSYNTH execution loop and preserves the ToolExecutor capability path, direct-agent ActionGate path, optional RecoveryController guard and result identity checks. `WorkerExecutionEnvelope` remains a data contract: the loop does not yet construct it or call `validate_runtime_bindings`.
- W03/W09 — State, memory and keys: encrypted persistence is available when a cipher/key ID is supplied; `StateJournal` still supports a plaintext compatibility mode when both are omitted. External KMS/HSM authority, rotation, revocation and recovery remain open.
- W04 — Recovery: bounded in-process concurrent admission and epoch fencing exist. The canonical adapter still uses serialized `run_if_normal`; it does not yet use the concurrent admission API. This is intentional until operation identity, effect classification, provider reconciliation and recovery cancellation semantics are bound end to end.
- W05/W12 — Provider effects and financial finality: the durable SQLite ledger binds completion to the provider recorded at dispatch and now hashes strict canonical request payloads. The ledger is not universally wired into every canonical runtime effect; provider-specific status reconciliation, signed provider receipts, settlement and double-entry finality remain open.
- W06 — Independent verification: current verification is structural and locally executed. No separately operated semantic verifier or independently sourced proof authority is established.
- W07 — FINCH: calibration/holdout mechanics and train/holdout evidence separation exist; a trusted, independently sourced real-world holdout set is not established.
- W08 — Egress: application-level policy and expiring leases exist; OS firewall, DNS/IP pinning, redirect/socket enforcement and physical radio control are not established.
- W11 — Federation: durable signed-vote evidence and fixed-epoch quorum checks exist; distributed consensus, membership reconfiguration, transport and replicated state are not established.

### Next safe integration sequence
1. Add no synthetic values to the envelope. First expose runtime-owned sources for principal identity, qualification revision/evidence, stable UIF route identity, ContextSnapshot digest, capability metadata and recovery epoch.
2. Construct and validate the envelope before dispatch; re-resolve the live authorities at dispatch and result admission. Missing or changed bindings must reject before the worker callback.
3. Bind every externally effective operation to a caller-stable provider operation ID and the durable ledger before enabling retries or parallel execution.
4. Keep StateJournal encryption policy explicit by runtime profile; do not silently change legacy callers, but do not describe plaintext compatibility as a secure production profile.
5. Preserve independent verification and durable state commit as separate gates. Memory remains post-commit only.
6. Only then consider bounded HYPERSYNTH concurrency through the same adapter, with dependency/effect classification and recovery-transition tests.

### Acceptance boundary
- This checkpoint proves strict local serialization and rejection-before-ledger-insert for the covered payload classes. It does not prove provider idempotency, external reconciliation, semantic verification, key custody, cross-store atomicity, distributed execution or production readiness.


## 33. Full-cycle closure audit — 2026-12-04

### Current branch and CI evidence
- PR #213 head at audit start: `354bee61123f0f56f5eb25e2a24d0eb8bfd7d3e0`; PR remains open, draft and unmerged.
- On this exact head, NORYX7 Tests, Core Verification, JARVIS Polyglot, Source Secrecy and Runner Smoke completed successfully.
- Foundation Verification is still running. Python compilation and the complete pytest step have completed successfully; NORYX Browser verification is still running. The six-workflow gate is therefore not yet fully green.
- The previous Foundation run on `9c5b80c411ed031d4d7636c0cab1bfd4e6a9f3b4` has since completed successfully, including browser verification. That result does not transfer to `354bee6`.
- Protected base remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`; frozen baseline remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`.

### Runtime path inspection — W01/W02/W04/W05/W06/W10/W12
- `Hypersynth.run()` does call `CanonicalWorkerAdapter.execute()` for each allocated step. The adapter preserves two execution paths: registered capability through `ToolExecutor` (which invokes its ActionGate) and direct agent execution through `ActionGate`; optional RecoveryController fencing and result identity checks remain present.
- The execution loop still does not construct `WorkerExecutionEnvelope` or call `validate_runtime_bindings()`. The envelope remains an unused-by-runtime data contract.
- The execution loop has the actual task, action, selected agent, routed task constraints, ContextSnapshot, subtask route, optional recovery epoch and capability registry available in different scopes. It does not yet expose all of them as one immutable, revalidated execution binding.
- `OperationalAgentFabric` checks skill/version eligibility at selection and result admission, but the exact qualification record/revision/evidence digest is not returned as an immutable dispatch receipt to the adapter.
- The current UIF `SpecialistRoute` has domain, strategy, budget and rationale, but no stable route identifier or signed route authority. A route ID must not be synthesized from a display string and then treated as proof.
- `IdentityRegistry` can verify an agent trust anchor. The adapter currently passes `agent.identity` to ToolExecutor when present, but does not independently bind a principal ID, agent identity, and trust-registry result into an envelope before callback execution.
- The provider ledger has strict canonical request hashing and provider-bound completion transitions, but the canonical adapter does not prepare/begin/finish ledger operations for every external capability. No ledger-backed operation ID may be inferred from an arbitrary task ID.
- Recovery has a bounded concurrent admission API, but the canonical adapter still uses `run_if_normal`. Keep HYPERSYNTH sequential until envelope validation, effect classification, provider reconciliation and in-flight recovery semantics are connected end to end.

### Newly confirmed W06 integrity issue — confidence provenance
- In `Hypersynth.run()`, each accepted subtask evidence item is currently assigned strength `1.0` when its local result gate passes; the aggregate `DomainAssessment` is then constructed with confidence `1.0` and uncertainty `0.0`.
- The local result gate verifies result structure, identity, status and the result's declared verification record. It is not a calibrated probability estimate and is not an independent semantic proof.
- `UniversalIntelligenceFabric.assess()` uses uncertainty and evidence strength when calculating evidence coverage and commit eligibility. Therefore these constants can make the fabric assessment appear more certain than the underlying verification warrants.
- This is a release-blocking evidence-provenance issue for claims of independent verification or high-assurance commitment. Do not paper over it by replacing the constants with other guessed numbers. The next implementation must define typed evidence provenance and derive confidence/uncertainty only from a calibrated, validated source; absent such a source, the assessment must remain explicitly uncalibrated and must not gain commit authority from a fabricated score.
- No code change is claimed for this issue in this audit commit.

### Remaining workstream closure conditions
- W01/W10: pass a live qualification receipt and trusted identity binding into the worker envelope; re-check both before result admission; later add signed independent reviewer attestations and trust-authority lifecycle.
- W02: construct the envelope from actual runtime-owned values, validate it before dispatch, and revalidate mutable authorities at result admission. Missing fields must fail before invoking the worker.
- W03/W09: choose explicit secure runtime profiles for encrypted StateJournal/memory; integrate external key authority, rotation, revocation and recovery. Preserve legacy compatibility only as an explicitly non-production profile.
- W04: after operation identity/effect semantics are bound, use bounded concurrent admission for independent plan steps and test that recovery fences new work and drains/invalidates in-flight work correctly.
- W05/W12: prepare the stable provider operation in the ledger before external dispatch; bind provider identity and response to the same operation; reconcile indeterminate outcomes before retry; add signed provider receipts and settlement/double-entry finality.
- W06/W07: separate structural checks from semantic verification; eliminate unproven confidence constants; require independently sourced holdout evidence and calibration before probability language or confidence-driven commitment.
- W08: retain application-level policy, but add enforceable OS/network controls (firewall, DNS/IP/redirect/socket handling) before claiming device-level connectivity sovereignty.
- W11: retain the existing fixed-epoch vote journal as local evidence; add authenticated transport, membership lifecycle, replicated state and a real consensus protocol before distributed-consensus claims.

### Cycle outcome
- Completed in this cycle: exact-head repository/PR/CI refresh; source-level audit across the canonical execution, identity, qualification, context/UIF, recovery, provider ledger and state-journal boundaries; recorded the confidence-provenance blocker and concrete closure criteria for W01–W12.
- Not completed and not represented as complete: runtime envelope integration, universal provider-ledger wiring, independent semantic verification, trusted FINCH data, OS-level egress enforcement, external KMS/HSM, distributed consensus, cross-store atomic finality, and production readiness. These require additional code, tests, external authorities or infrastructure; a documentation pass cannot truthfully close them.


### Canonical worker-envelope binding audit — exact HEAD `5b1351245a0a337fe7cfa478679133e42ef0f9ee`

This pass traced the actual `Hypersynth.run()` allocation/execution path against `WorkerExecutionEnvelope`, `CanonicalWorkerAdapter`, `OperationalAgentFabric`, UIF routing, identity and recovery. It is a source audit, not a claim that the envelope is already active in production execution.

- **W02 — actual canonical call path:** HYPERSYNTH captures the recovery epoch at run start, builds a root context snapshot, creates one child task per plan step, asks the operational fabric/supervisor to select an agent, captures a qualification snapshot, and invokes `CanonicalWorkerAdapter.execute()`. The adapter still receives no `WorkerExecutionEnvelope`; therefore its declared binding contract is not yet the runtime authority boundary.
- **W01/W10 — qualification:** `OperationalAgentFabric.qualification_snapshot()` captures the approved/monitored record after selection, and `admit()` compares the current record to that exact snapshot after execution. This is a real dispatch-to-admission revocation/revision check. The envelope's `qualification_revision` and `qualification_evidence_digest` are not yet populated from that record or checked by the adapter.
- **W01 — principal:** the envelope requires an explicit `principal_id`, but the inspected HYPERSYNTH child-task path does not currently propagate an ingress principal into the adapter call. Substituting the agent ID or a default would conflate principal and worker identity; the binding must remain blocked until a real authenticated principal source is threaded through the runtime.
- **W01 — worker identity:** the router/supervisor checks the selected agent and the adapter checks result agent/task/execution identity. The envelope can additionally check an `AgentIdentity` against `IdentityRegistry`, but the adapter call does not yet supply those envelope bindings as one mandatory validation step.
- **W02/W06 — context and action:** `ContextSnapshot` and `ActionSpec` have canonical digest functions, and the envelope validator can compare the action digest and optional context digest. The current adapter path does not create or validate the envelope against the exact child action/context pair. The root context and per-step interaction context must not be silently treated as interchangeable.
- **W02 — UIF route:** `SpecialistRoute.route_id` is a deterministic digest of route semantics, and each subtask has a route record. The envelope has a `uif_route_id` field, but `validate_runtime_bindings()` currently does not compare it to the actual route object. This is a concrete missing check, not an already enforced binding.
- **W02/W05 — capability/effect:** capability metadata can be compared by the envelope validator when supplied, but the canonical adapter does not currently require the envelope or bind the metadata and stable provider operation ID to the actual dispatch. A declared `provider_operation_id` is not proof of ledger preparation or provider idempotency.
- **W04 — recovery:** the run captures one epoch and the adapter's existing `run_if_normal` fence validates it for each execution. The bounded `run_concurrent_if_normal` primitive exists and is tested, but the canonical HYPERSYNTH loop remains sequential. Do not switch to parallel execution as part of envelope wiring.
- **Integration decision:** do not synthesize missing principal, qualification, route or provider bindings. The next code gate is to create the envelope only at the canonical allocation boundary from the actual selected agent, authenticated principal, qualification snapshot, exact subtask route, context/action digests, capability metadata and captured recovery epoch; validate it immediately before execution and revalidate mutable authorities at result admission. If any source is absent or changes, reject before side effect or reject result admission.
- **Required negative tests:** missing principal; principal/agent confusion; qualification revision or evidence digest change between select and admission; wrong skill version; route-ID substitution; context/action digest mismatch; identity revocation; stale recovery epoch; capability version/effect mismatch; non-pure effect without a ledger-prepared stable operation ID; and a result whose agent/task/execution identity differs from the envelope.
- **W03/W05/W06/W07/W08/W09/W11/W12 remain concurrent gates:** encrypted state/memory durability and external key authority; provider reconciliation/finality; independent semantic verification; trusted holdout provenance; OS-level egress enforcement; KMS/HSM lifecycle; distributed federation consensus; and cross-system financial finality remain separate acceptance criteria. No weaker workstream may authorize commit on behalf of another.
- **Exact-HEAD CI:** all six workflows on `5b1351245a0a337fe7cfa478679133e42ef0f9ee` completed successfully. NORYX7 Tests and Core Verification each report **1,029 passed, 1 warning, 12 subtests passed**; Foundation Verification completed compile, full pytest and NORYX Browser verification successfully; JARVIS Polyglot, Source Secrecy and Runner Smoke passed. The warning is an upstream OpenTelemetry deprecation; GitHub also reports Node.js 20 action deprecation during cleanup. Neither is a test failure.
- PR #213 remains open, draft and unmerged. `main` and the frozen architecture baseline remain untouched.


## 34. Runtime-envelope validation hardening — 2026-12-05

### Exact branch changes
- Code commit `d48df7e6b674dbea7504acddddb1321c0529b670`: qualification-envelope validation now accepts only an exact `SkillQualification` snapshot with built-in string identity/status/digest fields and an exact positive integer revision. It no longer calls `str()` on an arbitrary revision object. The registry lookup must return the exact qualification record type; missing, malformed or substituted records fail closed.
- Test commit `91673e1d0b4cc142ec3bd18cbf78992f3579425d`: added negative tests for boolean, float, zero and negative qualification revisions, plus a malformed registry result.
- The previous exact-head six-workflow CI success applies to `a525053591afa921511d4c17f3536232f54cc56b`; it does not cover these two new commits. Fresh CI is required before this cycle is called verified.

### Corrected runtime integration map
- The UIF route now has a deterministic `SpecialistRoute.route_id`, and `WorkerExecutionEnvelope.validate_runtime_bindings()` now compares a supplied exact route object against the envelope route ID. This check is implemented but remains optional until the adapter passes the route as a mandatory runtime binding.
- The validator also compares a supplied qualification snapshot and re-reads the registry. The HYPERSYNTH allocation path already has the selected agent, exact route and qualification snapshot in scope, but `CanonicalWorkerAdapter.execute()` still does not receive or validate the envelope.
- The envelope validator's optional arguments are still optional. Therefore the existence of these checks does not yet prove that every canonical worker invocation supplies route, qualification, identity, context, capability and recovery evidence.
- The inspected HYPERSYNTH entry point does not yet expose an authenticated `principal_id` to the adapter. The principal must come from the authenticated ingress/runtime context; the worker's `agent_id` or `AgentIdentity.agent_id` is a different namespace and must never be substituted.
- The adapter does not yet derive a provider operation ID from a ledger-prepared operation, nor does it validate effect metadata before dispatch. Non-pure operations remain blocked from envelope construction unless a stable operation ID is actually prepared and reconciled by the provider ledger.

### Next safe gate
1. Add a typed authenticated-principal object at the runtime ingress and thread its immutable principal ID through `OperationalNORYXRuntime` → `Hypersynth.run()` → child worker allocation. No fallback or agent-ID alias.
2. At the allocation boundary, build one envelope from the actual child task/action, selected agent identity, qualification snapshot, subtask route, canonical interaction-context snapshot, capability registry metadata and captured recovery epoch.
3. Make the canonical adapter require the envelope and all authorities for the configured operational profile; validate before any callback, then revalidate qualification, identity and recovery at result admission.
4. Bind non-pure effects only after the provider ledger has prepared the exact stable operation ID and provider request digest. Reject unknown effect classification.
5. Keep the current HYPERSYNTH loop sequential until this single envelope path and provider/recovery boundaries are fully tested. The separate coordinator is not a substitute.

### Workstream state
- W01/W10: qualification snapshot validation hardened; authenticated principal and mandatory live identity binding still open.
- W02: route/qualification validator checks added; canonical adapter/envelope integration still open.
- W03/W09: unchanged; persistent encrypted state profile, external key authority and key recovery remain open.
- W04: bounded recovery admission exists; canonical worker adapter still uses serialized `run_if_normal`; no HYPERSYNTH parallelism.
- W05/W12: durable provider ledger exists but is not universally wired; provider operation preparation, status reconciliation, signed receipt and settlement remain open.
- W06/W07: independent semantic verifier and trusted holdout/calibration provenance remain open.
- W08: application-level egress only; OS/network enforcement remains open.
- W11: fixed-epoch durable vote journal only; distributed consensus and membership lifecycle remain open.


### Identity-boundary hardening and current parallel review — 2026-12-05

#### W01 — cryptographic identity field canonicalization
- `AgentIdentity.is_well_formed()` now requires exact built-in `str`, `bytes` and `int` field types. A boolean version can no longer pass as integer version 1, and hostile string/bytes subclasses are rejected before invoking overridden methods.
- Added regression tests for boolean version, hostile string subclass and bytes subclass.
- Code commit: `d1149549d5d35b5a1fb68100d2c8fb6f0c196d9c`.
- Test commit: `2825fda5d49cb05ea11e6b4819122a9296f38eae`.

#### W02 — canonical worker envelope source audit
- The HYPERSYNTH allocation path has all the local ingredients for an envelope except an authenticated runtime principal: child task/action, selected agent, qualification snapshot (when configured), subtask UIF route, context snapshot and captured recovery epoch.
- The current adapter still does not accept or validate `WorkerExecutionEnvelope`; it executes through the existing ToolExecutor or ActionGate route. This is intentionally not described as end-to-end envelope integration.
- The envelope's optional authority arguments remain optional. Making them mandatory at the adapter boundary must happen together with a real principal source, capability registry metadata, exact identity registry and effect/ledger binding; fabricating a principal or substituting agent identity is forbidden.
- HYPERSYNTH remains sequential. The separate coordinator and local recovery concurrent-admission primitive are not wired into the canonical execution loop.

#### Cross-workstream status refresh
- W03/W09: canonical state serialization and encrypted memory persistence exist in configured profiles; plaintext-compatible StateJournal mode and external KMS/HSM/key recovery lifecycle remain open.
- W04: bounded local recovery admission and separately tested coordinator scheduling exist; canonical HYPERSYNTH integration, distributed leases and cross-process fencing remain open.
- W05/W12: provider ledger and stable operation-ID fencing exist, but ledger coverage is optional; provider-native status reconciliation, signed receipts and settlement/final accounting remain open.
- W06: the independent-verifier callback seam exists; no production-grade independent semantic proof authority is connected, so commit remains blocked without it.
- W07: calibration/holdout separation checks exist; independently sourced trusted holdout provenance remains open.
- W08: application-level egress policy and leases exist; OS/network-layer enforcement remains open.
- W11: durable vote evidence and fixed-epoch quorum checks exist; distributed consensus, transport and membership reconfiguration remain open.
- W10: qualification snapshots and live registry re-checks exist; signed independent reviewer attestations and federated trust lifecycle remain open.

#### Verification boundary
- Exact HEAD `64390b8225238d6a4f59c4f4bef952859c99fa39`: NORYX7 Tests, Core Verification, JARVIS Polyglot, Source Secrecy and Runner Smoke completed successfully. Foundation Verification remained pending with no jobs returned. No six-workflow green claim is made for this HEAD.
- The W01 identity changes above are newer than that verified HEAD and require a fresh CI run. Prior successful test counts do not transfer to these commits.
- PR #213 remains open, draft and unmerged. `main` and the frozen architecture baseline remain untouched.


### UIF route and capability metadata boundary hardening — 2026-12-05

- W02: `SpecialistRoute.is_well_formed()` now requires exact built-in strings for domain, strategy, budget and rationale. Hostile string subclasses are rejected before invoking overridden methods; the stable route ID remains derived only from canonical routing semantics.
- Added regression coverage proving a hostile route string cannot pass well-formedness or obtain a route ID.
- W02: `WorkerExecutionEnvelope.validate_runtime_bindings()` no longer reads capability metadata through arbitrary `getattr()`. When metadata is supplied it must be the exact `CapabilityMetadata` contract with built-in string fields, and all four fields must match the envelope/action.
- Updated envelope tests to use the real capability metadata contract and reject an arbitrary substituted object.
- Code commits: `0b3985b4e2d92223ef44f160a355e69bc3ca67e9` (UIF route), `8928cd6a7bcf163682ebeaeb632c9d4f12babcc5` (capability metadata).
- Test commits: `3e333e52d3fc709c779ff03a58059233702d75ac`, `1bf413f5815a5e5ddc694c935b1b2469de93527f`.

### Verification snapshot before these latest edits

- Exact HEAD `57070c777e9702c2a648a9c1569591aa33d44d1e`: NORYX7 Tests **1032 passed**, Core Verification **1032 passed**, JARVIS Python/Rust/Go passed, Source Secrecy passed, Runner Smoke passed.
- Foundation Verification's full pytest step passed; NORYX Browser verification was still running at the last job snapshot. No Foundation overall pass is claimed for that HEAD.
- The UIF and capability metadata changes above are newer than `57070c7` and require fresh six-workflow CI. No previous test count is transferred to them.
- PR #213 remains open, draft and unmerged; main and the frozen architecture baseline remain untouched.


### Agent attestation representation hardening — W01

- `AgentAttestation.is_well_formed()` now requires an exact `AgentIdentity` and exact built-in `bytes` for statement/signature. `AgentIdentityAuthority.verify()` rejects attestation subclasses before calling their methods.
- Added regression tests for bytes subclasses and an extended attestation subclass.
- Code commit: `adcab0dccfc40e7c3261908715b93ec8012eb1ac`.
- Test commit: `79a62b77b81179cd579fe7c10a7d69487cfc5320`.
- This further hardens local identity representation validation; it does not add persistent trust anchors, key rotation/revocation authority, signed reviewer qualification or authenticated runtime-principal propagation.


### Trust-registry and worker dispatch boundary hardening — 2026-12-05

- W01: identity registry operations now require exact `AgentIdentity` / exact text identifiers; identity verification requires the canonical `IdentityRegistry` implementation when a registry is supplied. Attestation signing rejects non-exact statement bytes.
- Added tests for derived identity objects, hostile text/bytes subclasses, and substituted trust-registry objects.
- Code commits: `36b10383fd11b187d663123c2a269f34456cd0a0`, `4245a81bcde9a1b8f7cf2e550b1f9204065ad7dd`, `37c840245251d5dd4eccdddfb4c3d362805bdba3`.
- Test commits: `48341b666a4df6ce88b6e0894c69ef76d5517ffb`, `f8bae6149f2a9264198da8c42e862ad90ce8948d`.
- W02: `CanonicalWorkerAdapter.execute()` now rejects derived TaskSpec/ActionSpec classes, non-exact execution IDs, and non-exact agent IDs before reaching ActionGate or ToolExecutor.
- Added negative regression coverage asserting the gate is never invoked for these malformed dispatch inputs.
- Code commit: `9bb806fa3596aa92a3476f2830464f389a097424`; test commit: `d7b2182961c544a69d068195101b8c9466642799`.

### Runtime integration boundary remains open

- The HYPERSYNTH call site still invokes `CanonicalWorkerAdapter.execute()` without a `WorkerExecutionEnvelope`.
- HYPERSYNTH still does not obtain a verified authenticated principal from an upstream principal authority. Agent identity must not be substituted for that principal.
- Therefore the newly hardened adapter input checks are not equivalent to mandatory envelope binding. No production claim is made for end-to-end envelope enforcement.
- W03/W09 persistent key authority, W04 distributed recovery fencing, W05 provider receipt reconciliation, W06 independent semantic verifier, W07 holdout provenance, W08 OS egress enforcement, W10 reviewer attestation lifecycle, W11 distributed membership consensus and W12 settlement finality remain separate acceptance gates.


### Provider gateway dispatch-input hardening — W05/W12

- `ProviderExecutionGateway.execute()` now requires exact built-in non-empty strings for principal ID, capability, logical target and authorization capability. A supplied operation ID must also be exact non-empty text.
- These checks occur before provider resolution, authorization callbacks and provider dispatch.
- Added regression coverage for malformed IDs and hostile principal string subclasses, asserting no provider side effect.
- Code commit: `8f7cabb4f67828864d0b6efd1a600401f97bd0d1`.
- Test commits: `2f84440724ea046bc96216304072e040bb449a56`, `fbbefff4d9ce780601bb0da07a26e28bf6ecf25d`.
- This protects the gateway's local input boundary only. It does not create signed provider receipts, external reconciliation authority or financial settlement finality.


### StateJournal storage/key-identifier input hardening — W03/W09

- `StateJournal` now requires exact built-in strings for its filesystem path and configured key ID, preventing string-subclass method dispatch at journal initialization.
- Added negative tests for hostile path and key-ID subclasses. Existing plaintext compatibility and explicit cipher/key pairing are unchanged.
- Code commit: `360c5904ee7d7df52f272e04ac1ae40e41145900`.
- Test commit: `e77f265419c66e2b5b20c9ad373926748e771cac`.
- This does not change the documented custody boundary: key storage remains caller-managed; no external KMS/HSM, durable key rotation authority or cross-store atomic commit is claimed.


### Key lifecycle, federation and egress boundary hardening — W08/W09/W11

- W09: `KeyLifecycle` now validates exact built-in key identifiers on register/rotate/retire/revoke/require-active/history lookup and requires exact positive integer versions. No KMS/HSM or durable key authority is implied.
- W11: federation membership and vote evaluation now require exact built-in tuple/list, `NodeVote`, and integer epoch representations; booleans and integer subclasses are not accepted as epochs.
- W08: egress policy now requires exact integer capacity/expiry/clock values, exact lease identifiers, and exact `EgressRequest` instances at authorization.
- Added negative regression tests for derived request/vote/sequence classes, hostile key/lease identifiers, bool/float/negative epochs and expiry, and integer subclasses.
- Code commits: `9529490f341e1346759b8e3141ef966c76b40c9f`, `5b916ed63548cfaee26ed11b14ce2746c9d12ec5`, `ef9b9c5a7919e9a020dfbd187b6dc0ef914b30a2`.
- Test commits: `90f00a742d5f2081f514e8e08ba454069a90ed73`, `09b618ae5f08f3d2d69e9c96bb051458988e9b6e`, `878d6e4eaf638ff123ec3594211f36771014d58a`.
- These changes harden local input boundaries only. They do not add distributed membership reconfiguration/consensus, OS-level network enforcement, external key custody or provider/financial finality.


### Worker envelope direct-validation hardening — W01/W02

- `WorkerExecutionEnvelope.validate_runtime_bindings()` now rejects derived `TaskSpec` and `ActionSpec` objects and requires the canonical `IdentityRegistry` implementation when identity evidence is supplied. This prevents a caller-provided object with an always-true `is_trusted()` method from being treated as a trust authority.
- Added tests for derived contract classes, substituted trust registries and the canonical registry success path.
- Code commit: `512d7fdc0f690061d0cc0fc949c9cae1cd23790f`; test commit: `7bd612d25f1cfb76632fcec742d8a2f8793a7cda`.
- The HYPERSYNTH runtime still does not construct and pass an envelope to the adapter, nor does it obtain a verified authenticated principal from an upstream principal authority. This remains a mandatory integration gate; the agent identity is not substituted for principal identity.


### Verification, Recovery, State Journal and Provider authority boundaries — W02/W03/W04/W05/W06

- W06/W02: `VerificationEngine` now requires exact built-in `TaskSpec`, result collection, `AgentResult`, `VerificationResult`, and canonical expected identity strings. This closes subclass/hostile-string acceptance at the aggregate result gate; it is structural validation, not an independent semantic verifier.
- W04: `RecoveryController` now accepts only an exact built-in integer for its concurrency bound, rejecting booleans, floats, integer subclasses and out-of-range values. This does not enable concurrent HYPERSYNTH dispatch or establish distributed fencing.
- W03: `StateJournal` now requires an exact positive integer capacity and exact `StateCommit` objects at append. SQLite durability and optional authenticated encryption remain as previously documented; key custody and cross-store atomic commit remain external/open.
- W05/W12: `ProviderExecutionGateway` now accepts only the canonical `ProviderOperationLedger` implementation as its reconciliation authority, rejecting derived/substituted ledger objects. This does not establish signed external receipts or settlement finality.
- Added regression tests for derived result/collection classes, hostile expected identities, invalid recovery bounds, invalid journal capacities and substituted provider ledger authorities.
- Code commits: `9e9b25aabad6a8cee5ab128f477de39e211f588a`, `168b546674908053e289b12e6fde82b497e530eb`, `75bf9f6ce43c7e97e4b8c9daeaec8bcab2e0003f`, `fd73717cc7e4f0a4d8765c4a9b33e8c96f2d78c1`.
- Test commits: `b0eccaeb63acaced0efe9fa737070c8993ae54c2`, `3d5c6b16cbc38605f9c1b24b16f527291d2cc2b9`, `57366a8ac305fdf00748e2dfbf27669bcaedd38f`, `2b64b247bd959483a4a227af33ee4078a040e65d`.
- All changes are local boundary hardening. They do not replace authenticated principal propagation, production independent verification, distributed recovery, OS egress enforcement, KMS/HSM, or financial finality.


### FINCH event and calibration input boundary — W07

- FINCH now requires exact built-in text and numeric representations for observation fields, event graph capacities, anomaly baseline, forecast horizon and forecast limit; derived observation objects are rejected by graph admission.
- Added regression coverage for hostile text subclasses, integer/float subclasses, derived observations and derived forecast limits.
- Code commit: `425e1eee9118dbdbf8be34247d3910d6787c9420`; test commit: `70471a8e1922be2d7ffb524772d77efd98becde2`.
- This hardens local deterministic input handling only. It does not improve the statistical validity of FINCH forecasts, establish trusted holdout provenance, or make heuristic severity averages into calibrated probabilities.

## 30. Complete worker-binding contract and qualification authority hardening

- W01: `WorkerExecutionEnvelope.validate_runtime_bindings()` now requires the exact canonical `SkillQualificationRegistry` type whenever qualification evidence is supplied. A duck-typed or substituted object can no longer impersonate the qualification authority.
- W02: added `validate_complete_runtime_bindings()` as a strict pre-dispatch contract. It requires exact context snapshot, capability metadata, trusted agent identity and identity registry, recovery epoch, UIF specialist route, qualification snapshot and canonical qualification registry, then revalidates their bindings and digests against the task/action/envelope.
- Regression tests now exercise a real qualification lifecycle, revision/evidence change detection, registry closure, substituted registry rejection, complete binding acceptance and fail-closed missing-binding rejection.
- Code commit: `e728f172f52d526440f62da1c362212912d85d34`.
- Test commit: `c452587c1280763d9712ee83e1080ac04142bc15`.
- This is a hardened contract, **not yet runtime integration**: `CanonicalWorkerAdapter.execute()` `Hypersynth.run()` do not yet construct/pass this complete envelope.
- The authenticated principal source is still unresolved. The current capability path passes `agent.identity` to `ToolExecutor`; this is not accepted as proof of the authenticated request principal. No fallback from agent ID to principal ID is permitted.
- The complete-binding method is not a production authority token and does not replace ActionGate, supervisor admission, Recovery fencing, Provider Ledger reconciliation, State Commit or independent verification.
- No new test result is claimed until GitHub Actions completes on the resulting exact HEAD. `main` and `architecture-freeze-2026-09-06` remain untouched.

## 31. Session-client label propagation and principal-authentication gap — W01/W02

- The gateway verifies a signed session token and obtains its client_id claim. This value is a session client label: session issuance currently checks possession of a shared bootstrap token but does not prove possession of a client-specific key or otherwise authenticate the unique client/device. It must not be described as a cryptographically authenticated principal.
- The session client label is now propagated explicitly through RuntimeAdapter → NORYXRuntime.run_hypersynth() → HypersynthRuntime.run() → Hypersynth.run() → CanonicalWorkerAdapter.execute().
- Browser-origin tasks must carry the same _noryx7_client_id in their task constraints and the separately supplied session_client_id. Missing, malformed or substituted labels are rejected before agent dispatch.
- The session client label remains separate from the worker AgentIdentity. ToolExecutor/ActionGate still receive the trusted agent identity for their existing identity-bound authorization contract. No agent-ID-to-client-ID fallback is introduced.
- Gateway, hosted gateway and runtime-adapter tests assert that the session client label reaches the runtime. Kernel and worker-boundary tests assert missing/substituted labels fail before agent execution.
- Initial propagation commits: 0bec74ff3a947b518a601d52090a56141e2c79e6, 2dae2fa5df85949f7aee60b9d1f89d5c1412473b, b100afc299e08f12c47dc330eb7eba683774bf65, f2d0c67a92a8361263c7bc57c22ff056a8f164c2, dd0911f06b1ad24d093e8104f7d9e2ef7408c9d1.
- Naming/semantic correction commits: 583e9ebad1334f6767b319c1879625c7a029a699, a6a5808efd0369fbecec660e596791bfae91ab98, b1bd0ed9ee3ce0006035edfb094f4e014217c709, 461558a3825517fea52e0292f386ab8a9aa48a69, e971cf39d59fab51689e25d4a3882a204eea5bee.
- Regression-test updates: e2efa6dbb0a79ca8b6f080cc293a3c1e3940e615, 13366d51fa7544e2759f43aa633665ea28684162, e282b4d4b8d82995c667a41faaa1c06a28cf5728, 7030652092490d14c832efb0b8e08756d806f795, 01c5fb5af07cff0423fb3589ebb1e1f5e2694aef.
- The actual authenticated principal source is still unresolved. Session client ID is not used as WorkerExecutionEnvelope.principal_id and does not become an authorization principal. Per-step envelope construction/validation, cryptographic client/device authentication, qualification/capability evidence binding and provider-effect reconciliation remain open gates.
- CI on exact head 9380dbef5d2a5a9feca71f190aa49b0e8bfa5246: both Python suites **1,091 passed**, 1 warning and 17 subtests passed; JARVIS Python/Rust/Go, Source Secrecy and Runner Smoke passed. Foundation completed Python compile and full pytest successfully; Android Browser Gradle verification was still running at the last observation. Earlier Foundation retry on head 926f6b26331753323c29a0a326b505433de40c67 succeeded after a transient Maven Central HTTP 429; that result does not verify the later code changes.
- main and the frozen architecture baseline remain untouched. PR #213 remains draft and unmerged.

### Exact-head verification and authority-boundary audit — 2026-12-05

- PR #213 exact head at this audit: `6244a787f2df6794f46b06e4d535675176836cf1`.
- All six Actions workflows for that exact head completed successfully: NORYX7 Tests, NORYX7 Core Verification, NORYX7 Foundation Verification, JARVIS Polyglot Verification (Python/Rust/Go), Source Secrecy and Runner Smoke.
- NORYX7 Tests: **1,091 passed, 1 warning, 17 subtests passed**. Core Verification: **1,091 passed, 1 warning, 17 subtests passed**. Foundation's complete pytest suite: **1,091 passed, 1 warning**; Python compilation and Android Browser verification both succeeded (`BUILD SUCCESSFUL`).
- The warning is an upstream FastAPI telemetry deprecation (`opentelemetry._logs`); CI also reports Node.js 20 action deprecation notices. Neither caused a failed job.
- This is current CI evidence for the exact head above, not a production-readiness claim.

#### Identity semantics — confirmed source-level boundary

- `SessionAuthority.issue()` authenticates possession of the shared bootstrap token and signs a short-lived session containing a caller-supplied `client_id`. It does not verify a per-client/device key or proof of possession.
- `session_client_id` is therefore a session correlation/binding label only. It must not be copied into `WorkerExecutionEnvelope.principal_id`, used as an authorization principal, or described as cryptographic device authentication.
- Gateway → Runtime → HYPERSYNTH → CanonicalWorkerAdapter currently propagates and compares that label for browser-origin tasks. This proves request/session-label consistency, not individual client identity.
- `WorkerExecutionEnvelope.validate_complete_runtime_bindings()` exists and validates the presence/consistency of context, capability metadata, agent identity/registry, recovery epoch, UIF route and qualification snapshot/registry. Source inspection confirms this validator is not invoked by the canonical HYPERSYNTH dispatch loop. The envelope is therefore not yet the mandatory runtime authority boundary.
- The envelope's `principal_id` remains a required string supplied to validation; there is not yet a cryptographic principal authority that can issue it. Do not synthesize it from `session_client_id`, `agent_id`, execution IDs, or caller-provided metadata.
- Two browser adapter test names were corrected because they tested absence/substitution of the session client label, not absence/substitution of an authenticated principal. Runtime behavior was not changed by that naming correction.

#### Parallel workstream gates

- **W01 — principal authority:** define device/client enrollment, public-key registration, signed challenge with server nonce, expiry and replay protection, revocation and key rotation. Only an authority-verified immutable principal claim may populate the envelope. Shared bootstrap remains provisioning/session bootstrap, not individual authentication.
- **W02 — canonical envelope:** build one envelope per HYPERSYNTH step from trusted runtime-owned sources; require exact context/action digests, capability metadata, agent identity, current recovery epoch, UIF route and qualification evidence. Invoke complete validation before worker dispatch and revalidate mutable authority at admission. Fail closed while principal authority is absent.
- **W03/W09 — durable state and keys:** retain encrypted persistence boundaries; next work is external key authority, rotation/revocation/recovery, protected DB roots and crash/restore tests. No KMS/HSM or cross-store atomicity claim.
- **W04 — recovery and scheduling:** concurrent recovery admission exists as a primitive, but canonical HYPERSYNTH remains sequential. Wire only after envelope propagation, effect-independence proof, fencing and provider reconciliation tests.
- **W05/W12 — external effects:** bind stable operation IDs to the ledger and actual provider dispatch; add provider-specific status reconciliation, signed receipts and settlement/finality. Unknown outcomes remain indeterminate; no blind retry.
- **W06/W07 — verification and calibration:** replace structural output checks with separately operated semantic verification; establish independently sourced, provenance-controlled holdout data before calibrated FINCH claims.
- **W08 — network boundary:** application-level egress policy is not OS firewall/socket/DNS/IP enforcement. Keep OS-level enforcement and default-off network control explicitly open.
- **W10/W11 — trust and federation:** add independently signed reviewer attestations, authority lifecycle, membership changes and distributed consensus before claiming federated trust or consensus.
- All workstreams continue to share the same execution authority path; no parallel coordinator, provider route or memory writer may bypass ActionGate, Recovery, Provider Ledger, verification or State Commit.



### Principal-proof protocol and complete worker binding — 2026-12-05

- Added the design contract at [NORYX7_OPERATIONS/04_AUTHENTICATED_PRINCIPAL_AND_WORKER_BINDING.md](04_AUTHENTICATED_PRINCIPAL_AND_WORKER_BINDING.md). It specifies independent key enrollment, nonce-bound Ed25519 proof of possession, one-time challenge consumption, session claims, revocation/rotation, and the complete per-step worker evidence set.
- This is a design artifact, not implementation. The current SessionAuthority still uses a shared bootstrap token and caller-supplied client label. No authenticated principal is issued today.
- Source inspection found that WorkerExecutionEnvelope.validate_complete_runtime_bindings() is not called by the live HYPERSYNTH dispatch loop. CanonicalWorkerAdapter.execute() currently receives session_client_id but no complete envelope. W02 therefore remains an open integration gate.
- Do not populate principal_id from session_client_id, agent_id, task metadata or any caller-supplied string. Implement W01 authority and W02 envelope wiring as a dependent sequence; keep the existing ActionGate, ToolExecutor, qualification, Recovery, Provider Ledger and State Commit boundaries intact.
- Parallel work continues under W03–W12 exit criteria in the design contract. No concurrency, external finality, OS-level egress enforcement, KMS/HSM, calibrated independent verification, or federated consensus claim is added by this documentation change.
- The preceding exact-head CI evidence applies to 6244a787f2df6794f46b06e4d535675176836cf1 only. The new documentation commit requires its own CI result before it can be marked VERIFIED_CURRENT.


### Session authority input hardening — 2026-12-05

- W01 code hardening in gateway/auth.py now rejects non-exact built-in string inputs for bootstrap credentials, client labels and session tokens; rejects non-exact integer TTL/expiry values (including bool); and validates the exact session claim set plus non-empty nonce. This prevents Python subclass/coercion behavior and malformed signed claim shapes from being accepted.
- Added tests/test_session_authority.py for positive issuance, strict input types, TTL boundaries, exact claims, malformed claim sets and expired sessions.
- Security boundary remains unchanged: these sessions still authenticate only possession of the shared bootstrap secret and protect server-issued session contents. session_client_id remains a caller-provided label, not a principal. This patch does not add enrolled client keys, proof-of-possession, challenge replay storage, or device authentication.
- W02 envelope integration and W03–W12 remain separate open workstreams; no authority or completion claim is inferred from this W01 hardening. Exact-head CI is required for the new code and tests.


## 32. Browser session boundary hardening — 2026-12-06

- `gateway/server.py` no longer coerces JSON `bootstrap_token` or `client_id` values with `str(...)`. The SessionAuthority receives the original parsed value and rejects non-exact strings.
- Session creation now reports `session_issued` and `identity_kind=untrusted_client_label`; it no longer calls this state `authenticated`.
- `gateway/runtime_adapter.py` documents the value as a session client label, not a principal.
- Regression test added for numeric client-label rejection through the actual HTTP endpoint, plus assertions on the session response semantics.
- This is a W01/W02 boundary correction, not proof-of-possession. The existing shared bootstrap secret still gates session issuance, and the live HYPERSYNTH path still lacks a verified principal and a complete WorkerExecutionEnvelope.
- CI status must be read from the exact resulting PR head. No implementation is classified operational until all required checks pass on that exact SHA.


## 33. Ed25519 principal proof prototype — 2026-12-06

- W01 added an isolated gateway/principal_proof.py prototype: authority-registered Ed25519 public keys, principal/key/version binding, monotonic key versions, revocation, server-timed single-use challenges and bounded replay state.
- The challenge statement is domain-separated and binds the principal, key/version, audience, HTTP method, request target, SHA-256 of exact body bytes, issued/expiry times, nonce, challenge ID and session_client_id as metadata only.
- Verification consumes a challenge before checking its signature and holds the registry lock across signature verification, preventing a concurrent revocation from racing a successful proof.
- Tests cover positive proof, binding fields, replay, invalid signature, expiry, revocation, capacity, exact body type and key ownership/version checks.
- **Not integrated and not production-ready:** both registry and replay store are in-memory; restart loses enrollment/revocation/challenge history; no cross-process atomicity; no admin enrollment workflow; no HTTP challenge/proof endpoint; no session issuance from authenticated claims; no per-request proof; no W02 envelope propagation. The current /v1/session still uses the shared bootstrap flow and untrusted_client_label.
- The prototype must not be used as a live authorization authority until durable transactional storage, authenticated enrollment, gateway integration, request binding at the actual HTTP boundary and end-to-end negative tests are complete.
- Code commit: 123e4afc97010398d79aaef41f6ec56b5355a77e; test commit: 04538bf966b0965a12b04c5007e0d54159bf8ec7; revocation-race/server-clock hardening: 05026dba54c2e00492ba733d4997a4329602a91c, 776d0c917562f38aacd28af7c3960ed9c1d2d078; test corrections: 89ebc76c981e5f68b5ad0025d740d60531fa2278, 5e8d38f4b73445e5a6a45228917ec50c632ffa2a.
- Exact-head CI is pending; this workstream is not marked VERIFIED_CURRENT.



## 34. 2026-12-06 — durable local authority, strict state journaling and key lifecycle

### W01 — principal proof persistence (code head `744d4eb404a77336f6b9f89edfe0408501230a36`)
- `PrincipalKeyRegistry` now supports optional SQLite persistence for public-key enrollment records and monotonic revocation state, using WAL and `synchronous=FULL`.
- `PrincipalProofAuthority` now supports an optional SQLite challenge store. Challenge issuance prunes expired records and enforces the pending-capacity limit inside one write transaction. Verification atomically removes a known challenge before checking signature type, length, expiry or cryptographic validity.
- SQLite transactions serialize challenge consumption and registry revocation across separate process-local objects. A durable challenge store rejects an in-memory key registry; both sides must be configured for persistence.
- Regression tests cover restart recovery, cross-instance revocation, shared challenge capacity, concurrent one-shot consumption and rejection of a durable challenge store paired with an in-memory registry.
- **Still not a live authentication authority:** no authenticated enrollment governance or administrative route, no HTTP challenge/proof endpoint, no principal-backed SessionAuthority issuance, no per-request proof middleware, and no W02 principal propagation. The SQLite stores are local durability primitives, not distributed consensus or external key custody.

### W03 / W09 — durable state and key lifecycle
- `StateJournal` now accepts an exact-boolean `require_encryption` policy. When enabled, it rejects a missing cipher or key ID before opening the journal.
- `NORYXRuntime` exposes the policy and validates its type. `OperationalNORYXRuntime` defaults it to enabled whenever a persistent state-journal path is configured. The lower-level journal and generic runtime retain an explicit compatibility mode; plaintext compatibility is therefore not globally removed.
- `KeyLifecycle` now supports optional SQLite-backed lifecycle metadata with transactional registration, rotation, retirement and revocation. Current-version and historical queries read the database, so revocation and rotation are visible across instances. Raw key material remains outside this component.
- Regression tests cover strict encryption configuration, operational-runtime default denial of plaintext journals, key-lifecycle restart, cross-instance revocation and concurrent serialized rotation.
- These changes improve local durability and fail-closed configuration; they do not supply KMS/HSM, protected key custody, OS-level filesystem controls or distributed key authority.

### Exact-head verification snapshot
- Code head `744d4eb404a77336f6b9f89edfe0408501230a36`: NORYX7 tests **1,134 passed, 17 subtests passed**; Core Verification, JARVIS Polyglot, Runner Smoke and Source Secrecy succeeded.
- Foundation Verification remained pending with no jobs returned at the snapshot. Its success is not claimed. A later documentation/workflow-only head must receive its own exact-head checks before being marked VERIFIED_CURRENT.
- PR #213 remains open, draft and unmerged. Its base is `main` at `7d900bc75843ea968aa5886d251dbfac83a5d93c`; compare at this snapshot was 408 commits ahead and zero behind. The frozen architecture baseline remains untouched.

### W01–W12 status and dependency gates after this cycle
- **W01:** durable local registry/challenge persistence implemented; authenticated enrollment, gateway proof routes and principal session issuance remain open.
- **W02:** complete worker-envelope validator exists but is not yet invoked by the canonical HYPERSYNTH dispatch loop. Do not synthesize principal identity from `session_client_id`, `agent_id` or caller metadata.
- **W03:** operational persistent state journals now default to encryption-required; generic compatibility mode and cross-store atomic commit/recovery remain open.
- **W04:** bounded recovery admission exists, but canonical HYPERSYNTH plan execution remains sequential. The separate coordinator is compute-only and is not the canonical worker pipeline.
- **W05:** provider ledger and stable operation IDs exist, but ledger enforcement is not universal; provider-specific reconciliation and signed receipts remain open. Unknown outcomes must not be blindly retried.
- **W06:** verification remains structural at the current output boundary; independent semantic verification and reproducible proof remain open.
- **W07:** FINCH calibration has a holdout gate, but independently sourced trusted holdout data and real-world calibration evidence remain open.
- **W08:** application-level egress rules/leases exist; OS firewall, DNS/IP pinning, redirect/socket enforcement and physical radio control remain open.
- **W09:** local key-lifecycle metadata is now SQLite-persistent; external KMS/HSM, protected custody, rotation/recovery integration remain open.
- **W10:** skill qualification and approval callback gates exist; independently signed reviewer attestations and federated authority remain open.
- **W11:** fixed-epoch quorum checks and durable vote journaling exist; distributed consensus, transport, membership lifecycle and replicated state remain open.
- **W12:** financial operation ledger primitives exist; provider-signed receipts, settlement/finality and complete double-entry reconciliation remain open.

### Dependency-aware execution order
- W01 enrollment authority → W02 mandatory per-step envelope → W04 canonical controlled concurrency.
- W03 durable commit/recovery + W09 key custody + W05 provider ledger/reconciliation → W12 signed financial receipt and settlement.
- W06 independent verification gates admission/commit; W07 requires a separate trusted holdout pipeline.
- W08 requires OS/network enforcement beyond the current Python adapter.
- W10 signed qualification authority and W11 distributed membership/consensus remain independent trust-plane gates.
- Analysis, documentation and tests may proceed concurrently; execution paths must not bypass their owning authority boundaries.


## 35. Principal challenge record integrity and operational encrypted memory — 2026-12-06

### W01 — Signed challenge metadata integrity
- `gateway/principal_proof.py` now reconstructs the domain-separated challenge statement from the consumed challenge record and requires byte-for-byte equality with the stored signed statement before accepting a proof.
- This detects durable-store metadata alteration (for example changing audience, principal, key/version, method, target, request digest or timestamps independently of the signed statement). The challenge remains consumed on integrity failure.
- Regression test tampers with SQLite audience metadata and verifies fail-closed rejection plus one-shot consumption.

### W03 — Encrypted memory reaches the operational composition root
- `OperationalNORYXRuntime` now accepts and forwards `memory_store_path`, `memory_store_cipher` and `memory_store_key_id` into the base runtime, making the existing encrypted SQLite memory adapter selectable through the canonical operational runtime rather than only the base runtime.
- Operational composition tests cover restart recovery, ciphertext-only persistence, execution-scoped retrieval and rejection of incomplete encryption configuration.
- `core/secure_memory.py` now rejects derived MemoryItem records, noncanonical key IDs and malformed metadata; importance must be a finite exact numeric value in [0,1], and persisted JSON NaN/Infinity is rejected.
- This is optional configuration, not a claim that every deployment has encryption enabled. The caller still supplies key custody; InMemoryKeyProvider remains test-only and does not provide production KMS/HSM custody.

### Verification boundary
- Changes in this section are not marked verified until all CI workflows complete on the exact new PR head. No merge or baseline modification is authorized by this work.

## 36. W01 — challenge expiry after authority-lock wait (2026-12-06)

- `PrincipalProofAuthority.verify_and_consume()` now samples authoritative server time inside the `with_active_key` callback, after acquiring the key-registry lock/SQLite transaction.
- This prevents time spent waiting for a contended authority database from extending a challenge's effective lifetime.
- Added a regression test that advances the server clock to challenge expiry while simulating authority-lock acquisition; proof verification must fail as expired and the consumed challenge cannot be replayed.
- This is a narrow W01 timing-boundary correction. It does not connect principal proof to `/v1/session` or `/v1/execute`, does not establish enrollment governance, and does not complete the W02 worker-envelope binding.
- CI completed successfully on exact HEAD `debe2438018ffd103b48a7b92f127d562f0cefc8`: NORYX7 Tests and Core Verification each report `1141 passed, 17 subtests passed`; JARVIS Python/Rust/Go, Runner Smoke, Source Secrecy and Foundation Verification all succeeded (Foundation run `47706284648`).

## 37. W08 — egress lease expiry after policy-lock wait (2026-12-06)

- `EgressPolicy.authorize()` now samples its clock only after acquiring the policy lock, so time spent waiting for local policy serialization cannot preserve a stale pre-lock lease timestamp.
- Added a regression test with a lock-acquisition delay that advances the clock to the exact expiry boundary; authorization must fail.
- This is an application-policy timing correction only. It does not install an OS firewall, pin DNS answers, or enforce redirects/socket/radio controls.
- CI for this change is pending until all workflows finish on the exact resulting PR head.

## 38. W03 — strict persisted state JSON parsing (2026-12-07)

- `StateJournal._deserialize_state()` now rejects JSON `NaN`, `Infinity`, and `-Infinity`, as well as duplicate object keys, through strict parser callbacks rather than allowing Python's permissive JSON decoder to materialize ambiguous persisted state.
- Malformed plaintext journal payloads are normalized to `invalid_state_journal_payload`; recovery remains fail-closed.
- Added tampered-row regression tests that write a non-finite confidence value and duplicate `confidence` keys into SQLite; recovery rejects both.
- Encrypted payload parsing remains authenticated by the existing cipher/AAD boundary; this change does not add cross-store atomic commit, KMS/HSM custody, or external key recovery.
- W08 lease-time sampling is now post-policy-lock; CI status for the W03/W08 code and tests must be evaluated on the exact resulting PR head.

### W03/W08 verification checkpoint (2026-12-07)

- The code/test head `3b72b7bacacc0a20a78baa93bf887fc23c4293ec` completed NORYX7 Tests and Core Verification with `1144 passed, 17 subtests passed` in each workflow; JARVIS Python/Rust/Go, Runner Smoke, and Source Secrecy also passed.
- Foundation Verification was cancelled while the PR head was being advanced by the documentation update. This is not recorded as a pass; a fresh run on the stable resulting PR head is required.
- The duplicate-key rejection hook is applied to both the stored JSON envelope and decrypted state payload; non-finite constants are rejected in both paths.

## 39. W07 — FINCH input admission and atomic graph updates (2026-12-07)

- FINCH analysis entry points now require bounded exact `tuple`/`list` batches containing exact `Observation` records; keyword and graph-edge collections are also constrained to exact built-in sequences.
- `EventGraph.add()` validates every related node before mutating observations or edges, preventing partial graph updates when a later edge is malformed.
- Repaired the FINCH test module structure so the pre-existing hostile-input and derived-record tests are actually collected by pytest; added regressions for iterator inputs, derived observations, malformed batches, and no-partial-mutation behavior.
- These are input-integrity and deterministic-state improvements only. FINCH forecasts remain heuristic severity aggregates, explicitly uncalibrated and not probabilities; trusted holdout provenance and statistical calibration remain open.
- CI for the new W07 commits is pending on the resulting exact branch head.


## 40. W07 — duplicate observation identity rejection (2026-12-07)

- `EventGraph.add()` now rejects an observation whose `observation_id` is already present in the graph, before changing observations or edges. This prevents the graph snapshot from silently collapsing duplicate event identities into one node while retaining multiple event records.
- Added a regression test asserting the explicit rejection reason and proving that both the observations and graph snapshot remain unchanged after the rejected insertion.
- This is a local graph-integrity invariant; it does not establish trusted event provenance, distributed deduplication, calibrated forecasting or independent semantic verification.

### Exact-head verification note — 2026-12-07

- On prior HEAD `5d2bcc2af961a02f3514d2c2094588b2c17012c2`, NORYX7 Tests and Core Verification passed; JARVIS Polyglot, Runner Smoke and Source Secrecy passed.
- Foundation Verification failed only in the Android Browser Gradle dependency-resolution step. The log shows repeated HTTP 429 Too Many Requests responses from Maven Central for Kotlin/ASM/JDOM and related dependencies; Python compilation and the complete pytest suite had succeeded in that job. This is classified as an external dependency-resolution failure, not as a successful Android build.
- GitHub accepted a rerun of the failed Foundation job. The rerun must finish successfully before Foundation is marked verified.
- The duplicate-observation code and regression test were added after that run. Their verification must be read from CI on the resulting exact HEAD; no previous test count is carried forward.


## 41. W03 — reject duplicate JSON keys in encrypted memory records (2026-12-07)

- `EncryptedMemoryStore._deserialize()` now uses an object-pairs hook that rejects duplicate keys in every JSON object, including nested memory content. This removes parser-dependent ambiguity where a repeated key could be interpreted as either its first or last value.
- Added regression coverage for duplicate keys at the schema root and inside nested content. Both are normalized to `invalid_persisted_memory`; no record is returned.
- This complements the StateJournal duplicate-key rejection but does not establish cross-store atomic commit, external key custody, or authenticated provenance of memory content.
- Code commit: `c88901e45ca4290f4462bd022f79ebd961e7369d`.
- Test commit: `f24c475de75002a0e606b98e3338c1c6b6b38d67`.
- CI must be evaluated on the resulting exact branch HEAD; previous green runs do not verify these commits.


## 42. W03 — enforce the encrypted-memory root schema (2026-12-07)

- `EncryptedMemoryStore._deserialize()` now accepts only the exact schema-v1 root field set. Unknown root fields and missing required fields fail closed instead of being silently ignored.
- `memory_id` and the storage record ID must both be non-empty UTF-8 strings bounded to 256 bytes and must match exactly. Invalid Unicode encoding and oversized identifiers are rejected.
- Preserved the schema-v1 compatibility case where older records omit `execution_id`; the field defaults to the empty execution scope. Newly serialized records continue to include it.
- Added regression coverage for unknown root fields, missing `content`, oversized IDs, and the legacy no-`execution_id` record, alongside the duplicate-key tests in section 41.
- Code commit: `717982f704e322de906153c3f3e420999f96be90`.
- Test commit: `245d31a5f3a71d3b71df496a01948ef4410476b4`.
- This is a local persisted-record schema boundary. It does not authenticate memory provenance, add external key custody, or provide cross-store atomic commit.
- CI for the new code/test head is running; no result from an earlier head is carried forward.


## 43. W03 — strict read-side memory identifiers (2026-12-07)

- `EncryptedMemoryStore.get()` and `delete()` now validate exact built-in UTF-8 identifiers before calling the storage layer; empty, oversized, malformed-Unicode, and string-subclass identifiers fail closed.
- `list()` validates kind and execution-scope filters instead of silently accepting malformed filter values. Read-side execution IDs use the same bounded identifier contract.
- Serialization normalizes malformed Unicode/content encoding failures to `memory_content_not_persistable` and validates metadata before persistence.
- Regression tests cover hostile string subclasses, invalid Unicode, empty/oversized IDs, and invalid filters.
- Code commit: `d0296e76741f9333289fee6abb19e045f4d21dfd`.
- Test commit: `3f7d39403e81fc7569806d79953a55203f430227`.
- This hardens the local memory API boundary; it does not solve key custody, provenance authentication, or cross-store transactions.

## 44. W07 — FINCH finite-number overflow handling (2026-12-07)

- Added a shared exact-type finite-number predicate that treats integer-to-float overflow as invalid input rather than leaking `OverflowError` from numeric validation.
- Applied it to observation timestamps/severity, anomaly baseline, and forecast horizon. Ordinary finite `int`/`float` values remain supported; booleans and numeric subclasses remain rejected.
- Added adversarial tests using extremely large integers across all four input boundaries.
- Code commit: `be42ff3636de2f98299fc00a4496ff855fb945f1`.
- Test commit: `ce11f9018e4bd4e610cf02ded6dffccd96378776`.
- This is input validation, not calibrated forecasting or an independently sourced holdout guarantee.


## 45. Cross-workstream checkpoint — authenticated principal into canonical worker (2026-12-07)

### Exact-head verification
- Code HEAD verified: `84633ecdede9dcc4c4ee3f6e2be0c7e94a105ba4`.
- NORYX7 Tests: **1205 passed, 30 subtests passed**.
- NORYX7 Core Verification: **1205 passed, 30 subtests passed**.
- JARVIS Polyglot Verification (Python/Rust/Go): success.
- Runner Smoke: success.
- Source Secrecy: success.
- Foundation Verification: success, including Python compilation, complete pytest suite and NORYX Browser verification.
- All six workflows on this exact HEAD completed with conclusion `success`. Test counts are from the exact-head NORYX7 Tests log; no result is inferred from an earlier commit.

### Implemented and observed on this HEAD
- W02/W04: `CanonicalWorkerAdapter.execute()` validates the optional authenticated principal as a well-formed `AgentIdentity`, and the HYPERSYNTH call site forwards `authenticated_principal` to the adapter.
- W02/W04: when a principal is present, the adapter passes it into the ActionGate authorization call; the ToolExecutor capability path also receives the principal. When absent, the ActionGate call preserves the legacy argument contract.
- W01/W04/W10: the operational fabric selects the specialist and supplies the qualification snapshot used again at result admission. The optional qualification registry remains an explicit authority; no qualification is fabricated when it is absent.
- W02: the canonical path still performs plan-step execution sequentially. Recovery checks, supervisor admission, identity re-checks and result identity validation remain in the canonical path.

### Verified integration gap — WorkerExecutionEnvelope
- `WorkerExecutionEnvelope` and both partial and complete runtime-binding validators exist, but source inspection confirms the canonical HYPERSYNTH execution loop does not construct an envelope or call either validator.
- The complete validator requires concrete context snapshot, capability metadata, trusted agent identity plus registry, recovery epoch, UIF specialist route, and a qualification snapshot plus registry. The current call site has not yet assembled and bound all of those values into one immutable per-step contract.
- Therefore the envelope is not yet an enforced canonical dispatch boundary. It must not be described as integrated merely because its data type and validators exist.
- Next W02 gate: resolve every field from its authoritative runtime owner, bind task/action/context/route/capability/identity/qualification/recovery evidence to the same step, validate immediately before dispatch, and revalidate mutable authority at result admission. Missing or stale evidence must reject before any side effect. Add positive, missing-field, mismatched-digest, changed-qualification, revoked-identity and stale-recovery-epoch tests before enabling the path.

### Concurrent status across W01–W12
- W01: principal proof/challenge and authenticated-principal propagation have local components; end-to-end enrollment/session authority and signed external principal lifecycle are not established.
- W02: canonical worker adapter and recovery guards are active; full immutable envelope enforcement and a canonical bounded-concurrency scheduler remain open.
- W03: encrypted persistent memory and durable StateJournal protections exist; cross-store atomic commit and external key authority remain open.
- W04: bounded coordinator/recovery admission primitives exist; canonical HYPERSYNTH remains sequential and no distributed worker leases are claimed.
- W05: durable provider-operation ledger and safe replay/failover rules exist as optional components; universal entrypoint wiring and provider-specific status reconciliation remain open.
- W06: result identity, structural checks and supervisor re-verification exist; independent semantic verification and externally verifiable proofs remain open.
- W07: FINCH input integrity and holdout-separation checks exist; trusted independent real-world holdout data and calibrated forecasting remain open.
- W08: application-level policy and expiring leases exist; OS/network-layer firewalling, DNS/IP pinning, redirect/socket enforcement and physical radio control remain open.
- W09: encrypted storage and key-ID binding exist; external KMS/HSM custody, rotation, revocation and recovery remain open.
- W10: version-bound specialist qualification and dispatch/result gates exist; signed independent reviewer authority and federated qualification governance remain open.
- W11: fixed-epoch quorum checks and durable vote journaling exist; distributed consensus, membership reconfiguration and replicated state remain open.
- W12: stable operation identity and conservative indeterminate-effect handling exist; provider-signed receipts, settlement, double-entry reconciliation and financial finality remain open.

### Repository protection
- PR #213 remains open, draft and unmerged.
- `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`.
- `architecture-freeze-2026-09-06` remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`.
- This section records verified code topology and explicit remaining gates; it does not claim production readiness, distributed atomicity, distributed consensus, or 90–1000-agent scale.



## 46. Concurrent integration audit — authority ownership and dispatch gates (2026-12-07)

### Exact checkpoint result
- The documentation commit `0ddc7b22733f746a66a487c1f1e799bf59be7b7e` completed all eight checks successfully: Python, Rust, Go, secret scan, Runner Smoke, both test workflows, and Foundation Verification.
- Foundation job `146849122418` completed every step successfully, including full pytest and NORYX Browser verification. The earlier in-progress status was only an observation taken before this job finished.
- This audit is based on the source tree at that exact checkpoint. No production readiness or cross-node guarantee is inferred from CI success.

### W02 — envelope contract audit
- `WorkerExecutionEnvelope` is frozen and slot-backed. It binds task/execution/step, principal, agent, skill/version, qualification revision/evidence digest, recovery epoch, UIF route, context digest, action digest, capability/version/effect class and optional provider operation ID.
- `validate_runtime_bindings()` validates supplied evidence and re-resolves qualification against its registry when that authority is supplied. Optional arguments intentionally make this useful for isolated component tests; that method alone is not a complete dispatch gate.
- `validate_complete_runtime_bindings()` explicitly requires context snapshot, capability metadata, trusted agent identity and identity registry, recovery epoch, UIF specialist route, qualification snapshot and qualification registry, then invokes the binding checks.
- The current `CanonicalWorkerAdapter.execute()` signature does not accept an envelope, and HYPERSYNTH does not invoke either envelope validator in its per-step dispatch loop. This is the verified integration gap.
- Required next implementation: introduce a single per-step dispatch context from the actual runtime owners; resolve the capability metadata from the same registry used by ToolExecutor; use the actual ContextSnapshot, SpecialistRoute, authenticated principal, trusted agent identity, recovery epoch and qualification snapshot/registry; derive the stable provider operation ID from the provider ledger for non-pure effects; construct and validate the envelope before ActionGate/ToolExecutor side effects. At result admission, re-resolve mutable authorities and reject if identity, qualification revision, route, capability metadata or recovery epoch changed. Do not copy IDs/digests from untrusted task parameters.
- Current HYPERSYNTH creates a structural `DomainAssessment` with confidence 0 and uncertainty 1, marks evidence provenance `structural_only_uncalibrated`, and returns `completed_uncommitted` when Universal Intelligence is not commit-eligible. Preserve this hold until an independent calibrated verifier supplies trusted provenance.

### Cross-workstream audit — current authority owners and missing production boundaries
- W01 / principal: principal-proof authority and authenticated-principal propagation exist. They do not yet constitute a complete enrollment governance and authenticated session lifecycle across every public execution endpoint.
- W02 / worker dispatch: HYPERSYNTH → CanonicalWorkerAdapter → ActionGate/ToolExecutor is the canonical execution path. The envelope must be enforced inside this path, not by adding a second executor or bypassing the adapter.
- W03 / state and memory: StateJournal uses SQLite transactions, WAL and FULL synchronous mode; encryption is opt-in unless `require_encryption=True`. A deployment must explicitly require authenticated encryption and supply a production key authority. SQLite atomicity does not make StateJournal, provider ledger and encrypted memory one cross-store transaction.
- W04 / recovery and scheduling: recovery epoch checks fence current worker operations, but the inspected HYPERSYNTH loop still executes its assignment list sequentially. Bounded concurrency must wait for shared admission, cancellation, recovery fencing, deterministic aggregation and per-operation idempotency tests; do not increase agent count before these invariants hold.
- W05 / provider ledger: the ledger is a distinct durable operation authority. Before side effects, dispatch must reserve or load the stable operation identity; after uncertain outcomes, it must reconcile with the provider rather than blindly replay. The existence of the ledger module is not proof every provider path uses it.
- W06 / verification: worker result identity and stage are checked, and supervisor admission is separate from ActionGate authorization. A self-reported `agent_result` verification is not independent semantic truth, external attestation or financial settlement proof.
- W07 / FINCH: input shape, duplicate observation identity and atomic local graph mutation have hardening. The calibration module implements a local fitting method, but independent trusted holdout provenance, leakage-resistant evaluation and ongoing calibration monitoring remain separate gates.
- W08 / egress: EgressPolicy provides allow-list and lease validation with optional SQLite persistence. It is not an OS firewall and does not itself enforce DNS pinning, redirects, socket creation, subprocess egress or physical radio state.
- W09 / keys: authenticated encryption and key IDs are present in storage paths. Production custody, KMS/HSM integration, key rotation/revocation, backup and recovery are external authority requirements, not supplied by an in-process key provider.
- W10 / qualification: SkillQualificationRegistry supports revisioned durable records and independent approver callback checks. Its local record and callback do not yet constitute a signed, externally verifiable reviewer attestation or federated governance.
- W11 / federation: FederationQuorum validates signatures supplied to it and evaluates a fixed membership epoch. It is a local evaluator, not distributed consensus, transport, replicated membership or conflict-free reconfiguration.
- W12 / financial integrity: stable operation identity and conservative unknown-effect handling are necessary but insufficient for settlement. Provider-signed receipts, reconciliation, double-entry invariants, reversal handling and externally meaningful finality must be separately implemented and tested.

### Ordered concurrent acceptance gates
1. W01/W02/W10: establish authenticated principal → trusted agent → current qualification → immutable envelope binding; prove revocation and stale revision rejection before side effects.
2. W03/W05/W12: establish stable operation reservation, durable state transition, provider uncertainty reconciliation and post-commit memory ordering; test crash/restart between every boundary.
3. W04/W06: only then introduce bounded concurrency, with recovery fencing, independent result verification, cancellation and deterministic aggregation.
4. W07/W08/W09: establish trusted calibration provenance, enforceable egress at the actual network boundary, and external key custody before claiming operational trust.
5. W11: establish authenticated membership changes, durable replicated state and consensus/finality semantics before describing federation as distributed consensus.

All five gates can be developed concurrently as isolated, testable workstreams, but integration must follow their authority dependencies. A green local test or documentation checkpoint must never be treated as a substitute for an unimplemented external authority.

### Repository protection
- Continue only on `integration/postit-inventory-2026-12-02` and PR #213.
- Do not merge, force-push, modify `main`, or modify `architecture-freeze-2026-09-06`.


## 47. Concurrent integration checkpoint — live branch audit (2026-12-09)

### Exact-head verification
- PR #213 head observed from GitHub: `d01e7b4060e4314c30cccd37f2915f41d51c2241`.
- All six workflows associated with this exact PR head completed with conclusion `success`: NORYX7 Tests, Core Verification, Foundation Verification, JARVIS Polyglot Verification, Runner Smoke and Source Secrecy.
- This checkpoint supersedes the earlier pending Android/Foundation observation for prior commit `8ed11b7fc360d8e643f1251eb0f12d0d182bec8e`. No test count is copied forward; exact counts must be taken from the current run logs.
- The latest commit on PR #213 is a W02 test-fixture correction in `tests/test_worker_execution_envelope.py`; it changes hostile-input test construction to populate `TaskSpec.constraints` rather than the separate input field.
- PR #213 remains open, draft and unmerged. The work remains on `integration/postit-inventory-2026-12-02`; `main` and the frozen architecture baseline are not modified.

### W01 — principal proof is not yet a gateway session authority
- `gateway/principal_proof.py` implements Ed25519 challenge issuance/completion, request method/target/body/audience binding, one-time challenge consumption, key-version lookup and revocation checks. Its module contract explicitly describes these as proof primitives, not the gateway/session issuance path.
- `gateway/auth.py` still issues and verifies a session whose identity kind is `untrusted_client_label`; its claims contain `client_id`, not an authenticated principal.
- `gateway/server.py` still creates sessions through `SessionAuthority.issue()` and forwards the verified client label to `RuntimeAdapter`. The principal-proof authority is not invoked by this route.
- `gateway/runtime_adapter.py` explicitly treats `client_id` as a label, not a principal. It forwards the label as `session_client_id`, which is a binding check, not principal authentication.
- Therefore Ed25519 proof verification must not yet be described as authentication of the browser session or of the runtime `client_id`. Required next gate: connect enrollment/key authority → challenge → signature verification → authenticated session claims → runtime principal object, preserving audience, method, target, body digest, client binding, expiry, one-time use and revocation. A session must not be issued as authenticated if any link is absent.

### W02 — envelope exists and has a strict adapter gate, but deployment activation is not established
- `core/worker_execution.py` defines a frozen, slot-backed `WorkerExecutionEnvelope`, a complete runtime-binding validator, and a `CanonicalWorkerAdapter.execute()` path that rejects missing or mismatched principal, context, capability, trusted identity, recovery epoch, UIF route and qualification evidence before dispatch.
- `core/hypersynth.py` constructs and passes the envelope only when `require_worker_envelope=True`; the constructor default remains `False`.
- The live source audit found no `require_worker_envelope` wiring in `core/operational_runtime.py`. Strict-envelope tests prove opt-in construction in the separate `HypersynthRuntime` test path; they do not prove that the deployed gateway composition enables the strict gate.
- Required next gate: make strict-mode activation an explicit validated runtime configuration, bind it to the authenticated session principal from W01, expose no fallback to label-only identity in protected execution profiles, and prove the real gateway → operational runtime → HYPERSYNTH path with positive and fail-closed E2E tests.

### Concurrent W03–W12 status and next actions
- W03: SQLite StateJournal and encrypted memory primitives exist. StateJournal encryption remains configurable; production profiles must require authenticated encryption and an external key authority. Cross-store atomicity with provider ledger and memory remains unproven.
- W04: HYPERSYNTH still executes its canonical plan loop sequentially. The separate coordinator's parallel path is not a substitute for canonical ToolExecutor, recovery, identity and side-effect boundaries.
- W05/W12: provider operation ledger and conservative indeterminate-effect handling exist, but the ledger is not universally wired into every provider entrypoint. Provider status reconciliation, signed receipts and settlement finality remain open.
- W06: current result verification includes structural and identity checks; independent semantic verification and externally verifiable evidence remain open. The existing UIF commit hold must remain fail-closed.
- W07: FINCH rejects malformed and duplicate observations and protects local graph mutation. Forecast scores remain heuristic severity aggregates; trusted independent holdout provenance and calibrated forecasting are not established.
- W08: EgressPolicy persists application-level rules and leases. It is not OS firewall, DNS/IP pinning, redirect/socket enforcement or physical radio control.
- W09: KeyLifecycle persists key metadata and an audit chain, but does not custody key material. External KMS/HSM integration, key rotation/revocation authority and disaster recovery remain open.
- W10: qualification records and dispatch/result gates exist, but approval is not yet a signed external reviewer attestation or federated governance authority.
- W11: fixed-epoch quorum evaluation and durable vote journaling exist; distributed consensus, membership reconfiguration, authenticated transport and replicated state remain open.

### Parallel work plan — no premature promotion
1. W01/W02: finish the proof-to-session-to-runtime principal chain and activate strict envelope enforcement in the protected operational profile. Reject label-only sessions before protected execution.
2. W03/W05/W12: bind stable operation reservation, durable state transition, provider reconciliation and post-commit memory ordering; exercise crash/restart at each boundary.
3. W04/W06: preserve sequential canonical execution until recovery fencing, independent verification, cancellation and deterministic aggregation are demonstrated together.
4. W07/W08/W09: continue independent calibration provenance, actual network-boundary enforcement and external key authority work.
5. W10/W11: bind qualification approvals to verifiable authority and specify membership-change/finality semantics before any distributed-governance claim.

A successful CI run verifies the tested repository state; it does not activate optional runtime configuration or prove external authorities, network controls, provider settlement, distributed consensus or production readiness.


### Transaction ownership and read-snapshot hardening — W03/W04/W09/W10
- W03: StateJournal.get() and recover() reuse an enclosing SQLite transaction and only commit/roll back a transaction they opened. Point reads continue to validate the journal in the same snapshot; a regression test proves a caller-owned transaction remains open after get().
- W04: durable RecoveryController.run_if_normal() rejects entry when the caller already owns a SQLite transaction (recovery_transaction_already_active). It does not execute the guarded callback or absorb the caller's transaction; a regression test checks both properties and confirms the durable recovery state is unchanged.
- W09: KeyLifecycle.require_active() now reuses a caller-owned transaction. get_version(), snapshot() and history() bind audit-chain validation and record reads to one SQLite snapshot, preserving caller ownership where applicable. Regression tests cover caller-owned authorization and atomic snapshot/history reads.
- W10: SkillQualificationRegistry.run_if_unchanged() now reuses a caller-owned transaction and only commits or rolls back a transaction it owns. The qualification revision check and callback therefore remain inside an enclosing canonical commit boundary when one is supplied.
- These changes address transaction ownership and intra-database snapshot consistency only. They do not provide cross-database atomic commit, distributed fencing, external key custody or signed reviewer attestations.
- Exact code/test commits in this cycle: W03 1f871e5 / 2cb1ec4 / e51ba08; W04 1f871e5 / 2cb1ec4 / e51ba08; W09 ca6e141 / 2d11c48 / 713af31 / f69ac7c; W10 4797c95 / f6c8476.
- CI must be checked against the exact current branch HEAD before treating this cycle as verified. Earlier successful workflows on preceding commits do not transfer to these changes.
- W01/W02 remain the principal integration blocker: the gateway still issues label-only sessions, and strict WorkerExecutionEnvelope enforcement remains opt-in in the HYPERSYNTH path. Do not treat either as closed.


### Transaction composition checkpoint — W03 (2026-12-09)
- `StateJournal.append()` now detects whether its SQLite connection already belongs to a caller-owned transaction.
- When no transaction exists, append retains its own `BEGIN IMMEDIATE` / commit / rollback boundary, preserving the existing standalone durability contract.
- When a caller transaction already exists, append participates in it and does not commit or roll back the caller's transaction. The full journal recovery check, duplicate execution check, sequence check and insert remain inside that same transaction.
- Added a regression test that appends inside an outer transaction, reads the appended record in that transaction, then rolls back and verifies the record is absent.
- This is transaction composition on one SQLite connection only. It does **not** create atomicity across StateJournal, provider ledger, memory store, key lifecycle or external provider effects.
- Verification: exact code/test commit `51f3ad60a6f7389432a94f0d40d78c9866c61c62` passed all six workflows after Foundation completed, including Android Browser verification. NORYX7 Tests and Core Verification each reported 1,418 passed and 34 subtests passed. The later documentation-only HEAD `5e57d4062b5e39d00c454d7dc7380d7a89ade34d` also has all six workflows successful. These counts describe the code/test commit, not a new untested source change.
- W01/W02 remain blocked on authenticated principal/session integration and mandatory strict worker-envelope construction. User principal identity and worker `AgentIdentity` remain distinct types and must not be coerced.



## 48. Principal-domain separation audit — W01/W02 (2026-12-09)

### Exact-head verification
- Inspected PR #213 at HEAD `33d68993da9d020831a9029711e55be34d4aaca3`.
- All six workflows associated with this exact HEAD completed successfully: NORYX7 Tests, Core Verification, JARVIS Polyglot Verification, Runner Smoke, Source Secrecy and Foundation Verification.
- PR #213 remains open, draft and unmerged. This audit does not modify `main` or `architecture-freeze-2026-09-06`.

### W01 — two different identity authorities are still being conflated at the HYPERSYNTH boundary
- `gateway/principal_proof.py` defines `AuthenticatedPrincipal(principal_id, key_id, key_version, challenge_id, audience, authenticated_at)` and Ed25519 proof verification. Its module contract still states that the proof primitives are not wired into gateway/session issuance.
- `gateway/auth.py` issues an HMAC-authenticated session with the exact identity kind `untrusted_client_label`; the signed claims contain `client_id`, not an authenticated user principal.
- `gateway/server.py` verifies that label-only session and forwards `client_id` to `RuntimeAdapter`. `gateway/runtime_adapter.py` forwards it only as `session_client_id`.
- The HYPERSYNTH argument named `authenticated_principal` is currently validated as `core.identity.AgentIdentity`, and the registry named `principal_registry` is validated as `core.identity.IdentityRegistry`. This is the worker-agent trust registry, not the Ed25519 user-principal key registry.
- In the strict-envelope construction, `WorkerExecutionEnvelope.principal_id` is populated from `authenticated_principal.agent_id`. That value is a worker agent identity, not the user principal ID emitted by `PrincipalProofAuthority`.
- Consequently, the current strict path can verify a trusted worker identity, but it does not yet bind a cryptographically authenticated user principal to the session, task, action or audit chain. The names alone must not be interpreted as proof of that binding.

### W02 — envelope construction exists, protected deployment activation remains absent
- `Hypersynth` constructs a per-step `WorkerExecutionEnvelope` and complete runtime bindings only when `require_worker_envelope=True`.
- The constructor default remains `False`; `core/operational_runtime.py` does not expose or enable a protected strict-envelope profile, and `gateway/runtime_adapter.py` does not pass an authenticated principal.
- The worker adapter validates the envelope when supplied, but this does not make the envelope mandatory for the ordinary HYPERSYNTH path.
- Do not simply pass `AuthenticatedPrincipal` into the current `AgentIdentity` parameter, cast it, or add its `principal_id` to an `IdentityRegistry` intended for worker identities. That would collapse two trust domains.

### Required contract correction before activation
1. Define separate typed values and registries: an authenticated user principal from the Ed25519 authority, and a worker `AgentIdentity` from the worker trust registry.
2. Bind the authenticated principal to the session token only after successful challenge verification; preserve audience, HTTP method/target, request-body digest, client-label binding, expiry, one-time challenge consumption and current key revocation.
3. Propagate the authenticated principal as a distinct runtime argument from the verified session. The browser's `client_id` remains an untrusted label and cannot fill this field.
4. Extend the immutable execution envelope to bind both identities explicitly (user principal ID/key version and worker agent ID), with independent registry revalidation before dispatch and at result admission.
5. Enable mandatory envelope enforcement only in an explicitly configured protected operational profile. Missing proof, missing registry, stale key/qualification, mismatched task or incomplete bindings must reject before any side effect. Keep a separately declared compatibility profile if legacy execution must remain available; do not silently downgrade.
6. Add gateway-to-runtime E2E tests for valid proof, wrong audience, wrong method/target/body, replayed challenge, revoked key, label substitution, worker identity substitution, missing envelope and attempted strict-mode downgrade.

### Concurrent W03–W12 gates retained
- W03: StateJournal caller-owned transaction composition is verified on the prior code/test commit; cross-store atomicity remains unproven.
- W04: canonical HYPERSYNTH assignment execution remains sequential; do not enable parallel dispatch until recovery fencing and effect independence are enforced by the canonical adapter.
- W05/W12: durable provider ledger and stable operation identity exist, but universal provider entrypoint wiring, provider status reconciliation, signed receipts and settlement finality remain open.
- W06: structural and identity checks do not constitute independent semantic proof; preserve `completed_uncommitted` where the calibrated independent verifier is absent.
- W07: FINCH integrity and local calibration primitives do not establish independently sourced holdout data or production calibration.
- W08: application-level egress policy is not OS firewall, DNS/IP pinning, redirect/socket enforcement or physical radio control.
- W09: key metadata/audit lifecycle is not external KMS/HSM custody, key recovery or independently anchored audit.
- W10: qualification gating is not a signed, externally verifiable reviewer-attestation system.
- W11: fixed-epoch quorum evaluation and durable vote evidence are not distributed consensus or membership reconfiguration.

The six green workflows establish the tested repository state only. They do not close these authority, deployment-configuration or external-system gates.


## 49. HTTP principal proof integration and live revocation gate — W01 (2026-12-09)

This section supersedes only the earlier W01 statements in section 48 that said the Ed25519 proof was not connected to HTTP session issuance. The W02 user/worker identity separation and runtime propagation gaps in section 48 remain open.

### Implemented on the integration branch
- `POST /v1/session/challenge` accepts a pre-enrolled `key_id` and `key_version`, plus the exact intended session request body encoded as base64. It issues a one-time challenge bound to method `POST`, target `/v1/session`, exact body SHA-256, audience and session client label.
- `POST /v1/session` receives the original raw request bytes and challenge/signature headers. The gateway rejects duplicate JSON object keys and non-finite JSON constants; it does not reserialize the request before checking the signed body digest.
- The authenticated HTTP profile requires a durable `PrincipalProofAuthority`: both key enrollment/revocation state and one-time challenge consumption must be backed by SQLite. The bootstrap-only session path is rejected when this profile is configured.
- The HMAC session records the Ed25519-derived user principal, key/version, challenge, audience, request method/target/body digest and proof validity interval.
- Before every `/v1/execute`, the gateway rechecks the principal key against the live key registry. A revoked or mismatched key is rejected before RuntimeAdapter dispatch. This closes the earlier gap where revocation after session issuance did not affect an already-issued session.
- E2E tests cover successful challenge/session issuance, legacy downgrade rejection, duplicate JSON keys, exact raw-body mismatch, and key revocation before runtime dispatch.

### Explicitly not closed
- This is a local durable authority, not a distributed key authority or external KMS/HSM.
- Enrollment remains out-of-band and authority-controlled; the HTTP challenge endpoint does not enroll caller-provided keys.
- The verified user principal is present in the session claims, but `gateway.execute()` still forwards only the client label into `RuntimeAdapter`. The user principal is not yet a distinct runtime argument, not bound into `WorkerExecutionEnvelope`, and not independently revalidated at worker result admission.
- Worker `AgentIdentity` remains a separate trust domain. Do not cast the user principal into `AgentIdentity`, reuse the worker `IdentityRegistry`, or describe the runtime path as user-authenticated until the dual-identity envelope is implemented.
- W02 mandatory envelope activation and explicit protected operational profile remain open.
- CI status must be read from the exact code/test HEAD. At the time this section was written, the workflows for code/test HEAD `dbd24d91789cbbef13c27534cb3204a93e479642` were still running; no green result is asserted here.

### Next parallel gates
1. W01/W02: introduce a typed user-principal runtime value distinct from worker identity; bind both into the execution envelope and require live registry checks before dispatch and result admission.
2. W03/W04: retain same-connection transaction composition; separately specify and test cross-store commit and distributed recovery fencing.
3. W05/W12: continue provider ledger reconciliation, receipt provenance and settlement finality; no provider effect may be called final from dispatch acknowledgement alone.
4. W06/W07: connect an independently sourced semantic verifier and holdout provenance; absent either, preserve commit-ineligible behavior.
5. W08/W09: close OS-level network enforcement and external key custody/recovery; application policy and local SQLite do not prove either.
6. W10/W11: establish externally verifiable qualification attestations and membership-change-safe distributed consensus before enabling federation authority.

All six CI workflows, when green, establish only the tested repository state. They do not prove production deployment, external authority, distributed operation or real provider settlement.


## 50. Principal revocation lease and dispatch serialization — W01/W03 (2026-12-09)

### Implemented
- Added `PrincipalProofAuthority.active_principal_lease()`. It validates the principal/key binding while holding the principal-key registry lock.
- With durable SQLite authority, the lease opens `BEGIN IMMEDIATE` and keeps the write reservation across the protected gateway dispatch. A revocation from another SQLite connection therefore cannot commit between the live-key check and the end of that dispatch.
- The lease commits on successful dispatch and rolls back on any `BaseException`; registry lock and SQLite transaction are released when the context exits.
- `NoryxGateway.execute()` now executes the protected runtime call inside this lease. Revocation and dispatch are serialized rather than relying on a check-then-act snapshot.
- Runtime-originated `PermissionError` values are preserved. Only the two principal-key failure reasons are mapped to `authenticated_principal_revoked`; worker/action authorization denials are not relabeled as user-key revocation.
- Added a cross-connection SQLite concurrency test: a second registry's revoke waits while the lease is held, then commits after dispatch exits. Added a gateway test preserving worker authorization error semantics.

### Boundaries
- This serializes a local SQLite trust anchor and local gateway dispatch. It is not a distributed lease or a multi-region revocation protocol.
- A long-running dispatch intentionally delays revocation commit. Production policy still needs bounded execution time and explicit cancellation semantics.
- The verified user principal still does not flow as a separate typed runtime identity into HYPERSYNTH/WorkerExecutionEnvelope. The worker AgentIdentity remains distinct. W01/W02 end-to-end execution identity is not closed.
- The lease does not establish semantic verification, provider finality, cross-store atomic commit, OS-level egress enforcement or external KMS/HSM custody.

### Verification record
- On code/test HEAD `2fe4bd8d4f504ff7888ecb9f16355dafc2796398`, NORYX7 Tests, Core Verification, Runner Smoke, Source Secrecy and JARVIS Polyglot completed successfully. Foundation was cancelled by the workflow runner; it is not counted as green.
- A follow-up gateway error-propagation test was added after that HEAD. The latest code/test HEAD must be checked independently before claiming a complete CI pass.


## 51. Revocation lease validation checkpoint — code/test HEAD 801736c (2026-12-09)

- Fixed the missing `contextmanager` import discovered by CI during the first lease test collection. The failure was a test-collection NameError, not a behavioral test failure.
- Tightened gateway exception mapping so runtime/worker `PermissionError` is propagated unchanged; only the principal-key inactive/mismatch failures become `authenticated_principal_revoked`.
- Added an E2E regression test proving that a worker authorization denial is not misclassified as a revoked user principal.
- Exact code/test HEAD: `801736c1de254c0d8b39827aba282aafacd41ced`.
- On that exact HEAD, NORYX7 Tests and Core Verification each completed with **1,438 passed and 34 subtests passed**. JARVIS Python/Rust/Go, Runner Smoke and Source Secrecy succeeded.
- Foundation Verification was cancelled by the runner before Android Browser verification. Its job was explicitly re-requested for the same code/test HEAD; until that rerun completes successfully, this checkpoint is not a six-workflow green state.
- The following documentation-only checkpoint records this result; it does not change the tested source code.


## 52. Full Foundation rerun completed — exact HEAD 8362015 (2026-12-09)

- The Foundation Verification rerun for exact code/test HEAD `836201524b0d4bb81a1ed6336d1647e266ff57c7` completed successfully, including **Verify NORYX Browser**.
- NORYX7 Tests: **1,438 passed, 34 subtests passed**.
- Core Verification: **1,438 passed, 34 subtests passed**.
- JARVIS Polyglot Verification: success.
- Runner Smoke: success.
- Source Secrecy: success.
- Foundation Verification: success; Python compilation, full pytest suite and Android Browser verification all completed.
- This is a six-workflow green checkpoint on the exact code/test HEAD `8362015`. The documentation-only commit that follows records this result and is not itself a code/test rerun.


## 53. Dual user/runtime/worker identity propagation and concurrent FINCH graph — W01/W02/W07 (2026-12-09)

### W01 — Typed end-user principal
- Added `core.contracts.AuthenticatedUserPrincipal`, an immutable typed projection of the verified session claims: user principal ID, key ID/version, challenge ID, audience, session client label, request method/target, signed request-body digest and proof validity interval.
- The type explicitly is not a signature, credential or authority token. The gateway still verifies the Ed25519 challenge, HMAC session and live key status.
- `NoryxGateway.execute()` constructs this object only from the verified session claims and dispatches it separately from the client label.
- `RuntimeAdapter`, `NORYXRuntime.run_hypersynth()`, `HypersynthRuntime.run()` and `Hypersynth.run()` now carry the typed user principal through the canonical path.
- Invalid claim types, malformed Unicode, wrong audience/method/target, invalid digest and client-label substitution are rejected.

### W02 — Three distinct identities in the strict execution envelope
- `principal_id` is the trusted runtime/service principal; `agent_id` is the worker identity; `user_*` fields bind the authenticated end-user. The three roles are deliberately separate.
- The envelope now binds user principal ID, key ID/version, challenge ID, session client ID and the exact signed session request-body SHA-256 digest.
- `validate_complete_runtime_bindings()` compares the immutable envelope with the typed user principal. Missing binding, user substitution or request-body digest substitution fails closed.
- The gateway's durable active-principal lease serializes key revocation against the complete protected dispatch. The immutable user binding is revalidated by the worker adapter at dispatch and result admission while that gateway lease remains held.
- The protected operational profile is now an explicit `require_worker_envelope=True` configuration. It requires a qualification registry and creates a separate runtime/service-principal registry; it does not reuse the worker identity registry. Missing authenticated user principal on a protected browser request is rejected.
- The compatibility profile remains available when the protected profile is not enabled. It must not be described as having mandatory envelope enforcement.

### W07 — FINCH/EventGraph concurrency
- Added a re-entrant lock around EventGraph duplicate/capacity checks and publication, plus snapshots and observation reads.
- Concurrent producers can no longer pass the duplicate-ID check simultaneously or expose partially interleaved snapshots.
- Added a two-thread regression test proving exactly one duplicate observation is accepted and no partial edge state is published.

### Verification
- Exact source/test checkpoint: `08f4fd25be5962d0e2188b40f5e6a2592b33f887`.
- NORYX7 Tests: **1,455 passed, 34 subtests passed**.
- Core Verification: **1,455 passed, 34 subtests passed**.
- JARVIS Polyglot, Runner Smoke and Source Secrecy: success.
- Foundation Verification: pending at the time of this checkpoint; Android Browser verification is not claimed green for this exact SHA.
- The following documentation-only commit records this checkpoint; it does not alter source or test code.

### Remaining boundaries
- The protected profile is opt-in; deployment configuration must actually enable it and provide durable proof, qualification, provider and recovery authorities.
- The user-principal object is a typed projection trusted only when it originates from the gateway path. It is not independently cryptographically verified by arbitrary in-process callers.
- W03 cross-store atomic commit, W04 distributed fencing, W05 provider reconciliation, W06 production-grade independent semantic verification, W07 independent holdout calibration, W08 OS/socket egress enforcement, W09 external KMS/HSM, W10 independent attestations, W11 distributed consensus/membership and W12 financial finality remain separate closure gates.


## 54. Foundation status correction for checkpoint 08f4fd2 (2026-12-09)

- The Foundation Verification run associated with `08f4fd25be5962d0e2188b40f5e6a2592b33f887` was subsequently marked **cancelled** before GitHub created a job; the run reports zero jobs.
- This is not a successful Android verification and must not be counted as one.
- The other five workflows on that exact source/test SHA completed successfully; Tests and Core Verification each reported 1,455 passed and 34 subtests passed.
- A fresh Foundation job must execute and complete the Android Browser step before this source/test checkpoint can be called six-workflow green.


## 55. UIF verdict freshness binding and StateStore boundary hardening — W03/W06 (2026-12-09)

### W06 — Bind independent semantic verdict to exact inputs
- Added `independent_verification_binding(task, assessments)`, deriving canonical SHA-256 digests for the complete TaskSpec and the ordered DomainAssessment/evidence batch.
- `UniversalIntelligenceFabric.assess()` now accepts a positive independent-verifier result only when its `VerificationResult.details` echoes both exact binding entries in addition to the required exact contract type, valid flag and independent stage.
- A previously valid verdict cannot be replayed against a different task or substituted assessment/evidence batch.
- This is a freshness/binding constraint, not a cryptographic signature and not proof that the verifier is operationally independent. The verifier callback remains an explicitly trusted dependency; absence, exception, malformed result or stale digest fails closed.
- Regression tests cover task substitution and evidence-batch substitution. Runtime-memory verifier fixtures were updated to return the required binding details.

### W03 — StateStore identity and confidence input hardening
- `StateStore._valid_id` now accepts only exact built-in strings, catches malformed UTF-8/surrogate input and enforces byte bounds without invoking hostile subclass methods.
- Digest/fingerprint validation requires exact built-in strings.
- State commits reject derived `NORYXState` classes, non-exact verification-stage strings, and non-finite, boolean or unrepresentably large confidence values.
- Regression tests verify malformed Unicode, hostile string subclasses, derived state contracts and huge integer confidence all fail without mutating the store.

### Verification
- Source/test HEAD: `8dc1c76b5933f20a57b143ac9319e75cc79dc149`.
- NORYX7 Tests: **1,462 passed, 34 subtests passed**.
- Core Verification: **1,462 passed, 34 subtests passed**.
- JARVIS Polyglot, Runner Smoke and Source Secrecy: success.
- Foundation Verification: pytest passed; Android Browser step was still running when this checkpoint was recorded. No Android success is claimed for this SHA until that step completes.
- The later documentation-only commit records this exact source/test checkpoint and does not change code.

### Remaining W06 boundary
- A digest echo prevents accidental/stale cross-input verdict reuse but does not authenticate the verifier or make it independent. Production deployment still needs a separately governed verifier identity, isolation, provenance and calibration/holdout evidence.



## 56. Post-commit memory reconciliation — W03 (2026-12-09)

### Implemented
- Added `StateStore.list_commits()`, returning a sequence-ordered defensive snapshot of committed state records.
- Added `NORYXRuntime.reconcile_committed_memory()`. It reconstructs the two deterministic memory records from each committed `final_answer`, checks existing records for exact equality, and atomically publishes only missing records through `put_many`.
- A conflicting existing record is rejected rather than silently overwritten.
- Added a restart regression test with separate encrypted SQLite StateJournal and memory databases. The test begins with one of two expected memory records, restarts the runtime, repairs the missing record, and confirms a second reconciliation is idempotent.
- Source commits: StateStore snapshot `ab7110d76744e5bab024c45daf8ec34b347fec2f`; runtime reconciliation `d79b1415311c4a427b4082cf4656824947c09242`; regression test `96c8e70e7643cc5bf886f03e01e4555c96f0a5cd`.

### Boundaries
- This is an explicit recovery operation; it is not automatically invoked at runtime startup.
- StateJournal remains authoritative. StateJournal and the memory database are still separate transactions; no cross-database ACID commit is claimed.
- Reconciliation does not yet provide a cross-process compare-and-set protocol for concurrent repairers. The exact-record check is a fail-closed consistency check, not a distributed lock.
- Recovery requires the committed state to retain its final answer. The method rejects commits whose final answer is unavailable rather than fabricating memory.
- A successful repair does not prove provider settlement, independent semantic verification, distributed fencing, OS-level egress enforcement or external key custody.

### Verification
- Exact source/test HEAD: `96c8e70e7643cc5bf886f03e01e4555c96f0a5cd`.
- NORYX7 Tests: **1,501 passed, 34 subtests passed**.
- Core Verification: **1,501 passed, 34 subtests passed**.
- JARVIS Polyglot, Runner Smoke and Source Secrecy: success.
- Foundation Verification: Python compilation and complete pytest suite succeeded; Android Browser verification was still running when this record was written. No six-workflow green claim is made for this HEAD until the Android step completes.
- The documentation update that follows records this exact source/test checkpoint and does not change code.

### Next coordinated gates
1. W03/W05: close durable cross-store recovery and provider-operation reconciliation without treating receipt digests as provider signatures.
2. W01/W02/W04: retain separate user, service and worker identities; complete canonical execution-envelope enforcement and distributed recovery fencing.
3. W06/W07/W10: establish independently governed verifier provenance, holdout evidence and externally verifiable specialist qualification.
4. W08/W09: move beyond application-level egress leases and local key providers to OS/network enforcement and external KMS/HSM custody.
5. W11/W12: establish membership-safe distributed consensus and independently reconciled financial settlement/double-entry finality.



## 57. Cross-process attestation nonce-store initialization — W09/W10 (2026-12-10)

### Failure observed on exact PR HEAD `a810c7e6ac05e87d5a36b35d3bead33ab392c57d`
- The NORYX7 Tests workflow completed with **1,517 passed, 34 subtests passed and 1 failed**.
- The failing regression was `tests/test_attestation.py::test_runtime_identity_nonce_is_single_use_across_os_processes`.
- Both spawned processes opened the same new SQLite file. One failed during `PRAGMA journal_mode=WAL` with `sqlite3.OperationalError: database is locked`; the other then failed at the synchronization barrier. The nonce uniqueness assertion was therefore never reached.
- The other five workflows on that exact SHA completed successfully, but their results do not turn the full test workflow green.

### Corrective implementation
- Source commit: `62252de9249c7bd7f970faf5673326b7dfd8119e` (`core/attestation.py`).
- Added bounded retry with exponential backoff for SQLite BUSY/LOCKED outcomes while enabling WAL.
- The helper requires SQLite to report WAL mode explicitly; non-transient errors and timeout remain failures.
- Initialization closes the connection and propagates the error if WAL/schema setup cannot complete. It does not silently fall back to a weaker journal mode.
- The existing OS-process nonce single-use regression remains the acceptance test; it was not weakened or skipped.

### Verification status
- The corrective source commit is present on `integration/postit-inventory-2026-12-02`.
- No workflow run has yet been returned for source commit `62252de9249c7bd7f970faf5673326b7dfd8119e`.
- Therefore the retry implementation is **not yet CI-verified** and no passing test count is claimed for it.
- The previous 1,517-pass / 1-failure result belongs only to `a810c7e6ac05e87d5a36b35d3bead33ab392c57d`; it must not be transferred to the corrective commit.

### Remaining coordinated gates — unchanged
1. W03/W05: make post-commit memory reconciliation safe against concurrent cross-process repairers; complete provider status reconciliation and distinguish provider success, settlement and accounting finality.
2. W01/W02/W04: finish canonical worker-envelope enforcement across the actual HYPERSYNTH runtime while preserving ActionGate, ToolExecutor, UIF, identity and Recovery semantics; only then evaluate bounded pure-step concurrency.
3. W06/W07/W10: independently govern verifier identity/provenance, validate FINCH calibration on audited holdout populations, and bind qualification evidence to external authority.
4. W08/W09: establish OS/network-level egress enforcement and external KMS/HSM custody, rotation, revocation and recovery.
5. W11/W12: establish authenticated membership transitions, quorum-intersection safety, distributed proposal/payload recovery and independently reconciled financial settlement with idempotent double-entry records.

No distributed, cryptographic, production-readiness or financial-finality claim is inferred from this corrective change.


## 58. Shared SQLite WAL initialization and Foundation gate preservation — W03/W05/W08/W09/W11 (2026-12-10)

### Shared persistence boundary
- Added `core/sqlite_utils.py::enable_wal` as the shared SQLite WAL initializer.
- The helper retries only transient `SQLITE_BUSY` / `SQLITE_LOCKED` outcomes with bounded exponential backoff, requires SQLite to report the exact `wal` journal mode, and rejects invalid/non-finite retry bounds.
- Adopted the shared initializer in:
  - W03: `StateJournal`;
  - W05/W12: `ProviderOperationLedger`;
  - W08: `EgressPolicy`;
  - W09: `EncryptedRecordStore` and runtime attestation nonce storage;
  - W02/W04: durable `RecoveryController`;
  - W11: `FederationVoteJournal`.
- This removes duplicated one-shot WAL transitions at these constructors. It does not change their transaction, authorization, consensus or external-effect semantics.
- Added `tests/test_sqlite_utils.py` for persistent WAL mode, reopen behavior, connection type and invalid timeout inputs.
- Source commits include helper `f0720a8b4d80af1e175945d2f95f2a9f470c97f1`, attestation adoption `f1a6aec1880bd5aba0aada1c66f96c32a2e0390a`, and the focused test `9ec62acdf4ed613c3e5195d5e8a5875e8d693cd1`; subsequent hardening rejects non-finite retry bounds.

### Foundation workflow cancellation correction
- Source inspection found `.github/workflows/noryx7-foundation.yml` used one concurrency group per PR ref with `cancel-in-progress: true`.
- A newer commit on the same PR ref could therefore cancel an active Foundation job, including the Android Browser verification, before the result was available.
- Changed the policy to `cancel-in-progress: false`: an active Foundation gate is allowed to finish; a newer PR update may queue behind it. This avoids treating a cancelled Foundation run as a pass and preserves the exact source SHA associated with each result.
- Workflow commit: `91a2c98070b7447c4797b88865eec2454c0cc549`.

### Verification status and limits
- The shared WAL helper and six persistence integrations are committed on `integration/postit-inventory-2026-12-02`.
- The focused SQLite helper tests are committed; no CI result is yet available for the latest branch HEAD, so no passing count is claimed for this cycle.
- The prior attestation test result (**1,518 passed, 34 subtests passed**) applies only to source commit `62252de9249c7bd7f970faf5673326b7dfd8119e`, before the shared-helper refactor.
- Foundation on that prior commit was cancelled. The workflow-policy correction has not yet produced a completed Foundation result.
- The retry helper does not establish cross-process recovery leases, provider settlement, OS-level egress enforcement, external KMS/HSM custody, distributed consensus or financial finality.
- `main` and the frozen architecture baseline remain untouched.


## 59. Post-commit memory repair concurrency boundary clarification — W03/W09 (2026-12-10)

- Re-inspection of the current implementation confirms `NORYXRuntime.reconcile_committed_memory()` calls the required `put_many_if_absent` contract rather than a read-then-write sequence.
- For the durable encrypted SQLite memory backend, `EncryptedRecordStore.put_many_if_absent` holds `BEGIN IMMEDIATE` across existence checks, authenticated decryption of existing records, capacity validation and insertion. The primary key on `(namespace, record_id)` and the SQLite write transaction serialize competing connections/processes; identical replays are no-ops and conflicting plaintext is rejected.
- `core/test_secure_storage.py::test_sqlite_put_many_if_absent_is_atomic_across_connections` exercises the multi-connection atomic-insert boundary.
- Therefore the earlier blanket statement that committed-memory repair lacks a cross-process compare-and-set protocol is too broad for the durable encrypted SQLite backend. This specific memory publication race is addressed by the existing transaction.
- In-memory `MemoryStore` remains process-local and does not provide cross-process coordination.
- This does **not** make StateJournal and the separate memory database one ACID transaction. A crash can still occur after the authoritative state commit and before memory publication; explicit reconciliation remains the recovery mechanism.
- No change is made to commit authority, verifier semantics, provider settlement or external key custody.


## 60. Exact-HEAD verification and cross-workstream status refresh — W01–W12 (2026-12-10)

### Exact source and CI evidence
- PR #213 exact HEAD: `e5ce4ce0faf3ce7d2850d5937b4c18028f9a4160`.
- All six workflows associated with this exact HEAD completed with conclusion `success`: NORYX7 tests, NORYX7 Core Verification, NORYX7 Foundation Verification, JARVIS Polyglot Verification, Source Secrecy and Runner Smoke.
- NORYX7 tests: **1,528 passed**.
- Core Verification: **1,528 passed, 34 subtests passed**.
- Foundation: **1,528 passed** and Android Browser Gradle verification ended with **BUILD SUCCESSFUL**.
- JARVIS Python: **22 passed**; Rust and Go jobs completed successfully.
- These results apply to the exact HEAD above. They do not imply production readiness or close the architectural limitations below.

### Current source-boundary status
- W01: Ed25519 principal-proof and durable SQLite key/challenge primitives exist, but authenticated enrollment governance, HTTP challenge/proof integration, principal-backed gateway sessions and per-request proof are not established in the live gateway.
- W02: `WorkerExecutionEnvelope` is constructed in the canonical HYPERSYNTH path and passed to `CanonicalWorkerAdapter` when `require_worker_envelope=True`. This is opt-in, not the default runtime policy. Strict mode revalidates principal/agent identity, qualification, context, UIF route, capability metadata, Recovery epoch and action digest. The user principal is a distinct optional binding and strict browser mode requires it. The canonical plan loop remains sequential.
- W03: shared bounded SQLite WAL initialization is adopted by StateJournal, provider ledger, egress, encrypted storage, attestation nonce storage, durable recovery and federation vote journal. Durable encrypted memory uses transactional `put_many_if_absent` for idempotent post-commit repair. StateJournal and memory remain separate databases; no cross-database ACID commit is claimed. Plaintext-compatible StateJournal configuration remains possible unless encryption is configured.
- W04: Recovery has bounded in-process concurrent admission for in-memory controllers; SQLite-backed controllers fail closed for that API because cross-process durable leases are absent. HYPERSYNTH still executes sequentially; no scheduler integration or distributed leases are claimed.
- W05: ProviderOperationLedger and ResilientProviderExecutor support stable operation IDs, effect-state fencing and explicit reconciliation. Wiring remains optional and is not universal across all provider/tool entrypoints. Provider-specific signed status, settlement and accounting finality remain open.
- W06: verification and commit boundaries reject incomplete or non-independent evidence where configured. The current general output verifier is not itself a separately operated semantic proof system; no universal independent verification guarantee is claimed.
- W07: FINCH calibration has train/holdout separation and baseline gates, but no trusted, independently sourced production holdout population or drift governance is established.
- W08: application-level egress rules and expiring leases persist and are enforced by NORYX7 adapters. OS firewall, DNS/IP pinning, redirect/socket enforcement and physical radio control are not established.
- W09: encrypted record storage, key IDs and local persistence exist. External KMS/HSM custody, rotation authority, revocation and disaster recovery remain open.
- W10: qualification lifecycle and exact skill-version checks exist, with optional durable registry support. Independent signed reviewer attestations and federated authority lifecycle remain open.
- W11: fixed-membership-epoch quorum evaluation and durable signed-vote journaling exist. Distributed consensus, membership reconfiguration, partition-safe quorum transitions and replicated payload recovery are not established.
- W12: stable provider operation identity and durable attempt/reconciliation records exist. Signed provider receipts, settlement reconciliation and independently auditable double-entry finality remain open.

### Cross-workstream release gates
1. Wire authenticated principal proof into the live gateway/session/request path before describing browser clients as principal-authenticated.
2. Keep strict worker-envelope enforcement explicit until every supported runtime profile supplies the complete authority set; add full HYPERSYNTH end-to-end equivalence and negative-path evidence.
3. Preserve sequential HYPERSYNTH execution until worker scheduling can prove atomic budget reservation, dependency safety, recovery fencing, cancellation/drain and external-effect reconciliation. Durable Recovery currently rejects process-local concurrent admission.
4. Require provider-ledger routing for every capability classified as externally effectful; reconcile crash-after-effect and lost-response states with provider-specific evidence.
5. Establish independent verifier provenance, trusted FINCH holdout data, OS/network egress enforcement, external key custody, membership-safe distributed quorum and settlement/accounting finality.

No claim of production readiness, impenetrable security, distributed execution, cross-database atomicity or financial finality is made. `main` and `architecture-freeze-2026-09-06` remain untouched.


## 61. Principal-proof SQLite WAL convergence — W01/W09 (2026-12-10)

- Source review found that `PrincipalKeyRegistry` and `PrincipalProofAuthority` still performed direct one-shot `PRAGMA journal_mode=WAL` initialization, despite the shared bounded initializer already being adopted by the other durable SQLite stores.
- Both principal-proof constructors now call `core.sqlite_utils.enable_wal`, which retries only transient SQLite BUSY/LOCKED outcomes with bounded backoff and requires the exact WAL mode. No journal-mode downgrade is accepted.
- Added a regression test that observes both constructors using the shared initializer and verifies the resulting WAL mode.
- This is a startup-contention hardening change for the W01 trust-anchor and one-time challenge stores. It does not change proof statements, challenge consumption, key revocation, principal session claims or the active-principal lease.
- Code commits: `b9596210b5393fad7e1e72ecd9c5e331a426084d` and `e88dcb2bfde1445ba3ff9d22d87e862e3a9fe3f6`.
- Exact-head CI is required; no passing count is claimed for these new commits until the workflows complete.



## 62. Exact-HEAD green cycle and W01–W12 reconciliation — 2026-12-11

### Exact source and CI evidence
- PR #213 exact HEAD: `7efeb7c934142ea470f16e25838786e973778893`.
- All six workflows for this exact pull-request HEAD completed with conclusion `success`: NORYX7 tests, NORYX7 Core Verification, NORYX7 Foundation Verification, JARVIS Polyglot Verification, Source Secrecy and Runner Smoke.
- NORYX7 tests: **1,554 passed and 34 subtests passed**.
- Core Verification: **1,554 passed and 34 subtests passed**.
- JARVIS Polyglot: **28 Python tests passed**; Rust and Go jobs succeeded.
- Foundation: complete Python suite succeeded; NORYX Browser Gradle verification, verification summary and artifact upload all succeeded.
- These results apply only to the exact HEAD above. A subsequent commit requires a new exact-HEAD CI cycle.

### Superseding corrections and current cross-workstream gates
- W01 — The earlier section 60 statement that HTTP challenge/proof integration was absent is superseded. The live gateway now has an opt-in/configurable Ed25519 challenge/proof path, principal-bound session creation and runtime principal binding. This does not mean every browser session is authenticated by default. Durable external enrollment governance, distributed revocation and universally enforced per-request proof remain open.
- W02 — Canonical HYPERSYNTH/worker coordination remains sequential. Worker-envelope enforcement and strict principal/agent/qualification/context/UIF/capability/Recovery/action-digest checks remain profile-gated. No parallel scheduler is enabled.
- W03 — StateJournal and encrypted memory retain separate commit domains. Post-commit repair is idempotent, but there is no cross-database ACID transaction or universal external memory coordinator.
- W04 — Recovery fencing and admission remain fail-closed where durable cross-process leases are unavailable. No distributed lease, cancellation/drain or scheduler integration is claimed.
- W05 — Provider contract class/version is pinned across resilient attempts; stable JARVIS execution/step identity is recomputed at the ToolExecutor ledger boundary, so per-dispatch nonces cannot create a fresh operation. Legacy unknown effect classes remain compatibility-only; strict mode rejects them. Provider-side idempotency, signed receipts and universal status reconciliation remain open.
- W06 — Task and assessment digests are bound to verifier verdicts. This establishes evidence binding, not an independently operated semantic proof authority for every output.
- W07 — FINCH calibration and holdout separation exist; independently governed real-world holdout provenance and drift authority remain open.
- W08 — Application-level egress policies and leases exist; OS/firewall, DNS/IP/socket enforcement and physical radio control remain unproven.
- W09 — Local key lifecycle and encrypted storage exist; external KMS/HSM custody, independent revocation and disaster recovery remain open.
- W10 — Versioned qualification and skill checks exist; independent signed reviewer authority and federation-wide qualification governance remain open.
- W11 — Fixed-membership quorum commitments and durable signed-vote journaling exist; distributed consensus, safe membership reconfiguration and replicated recovery remain open.
- W12 — Durable provider operation records and reconciliation boundaries exist; signed external receipts, settlement and independently auditable double-entry financial finality remain open.

### Integration decision
- Preserve the current canonical serial execution and fail-closed Recovery/identity/effect boundaries.
- Continue W01/W05/W12 integration through the authenticated principal, worker envelope and provider ledger boundaries; do not treat optional wiring as universal enforcement.
- Continue W03/W04/W09 together around crash recovery, key custody and state publication boundaries; do not claim atomicity across independent stores.
- Continue W06/W07/W10 together around evidence provenance, independent qualification and holdout governance.
- Continue W08/W11 around enforceable network boundaries and membership-safe federation; local policy and vote journaling are not substitutes for OS enforcement or distributed consensus.
- PR #213 remains open, draft and unmerged. `main` and `architecture-freeze-2026-09-06` remain untouched. No production-readiness, impenetrable-security, distributed-execution or financial-finality claim is made.


## 63. Strict transactional provider reconciliation — W05/W09/W12 (2026-12-14)

- Added an opt-in require_transactional_reconciliation policy to ProviderOperationLedger. When enabled, construction fails closed unless a transactional authority callback is supplied; the legacy external callback cannot satisfy this policy.
- The transactional authority callback executes on the ledger's SQLite connection while the reconciliation transaction is open. An authorization denial or callback exception aborts the transition.
- Added regression coverage for missing transactional authority, legacy-only authority under strict mode, exact-boolean policy validation, authorization observed inside the write transaction, and rollback of authority-side database writes when authorization denies.
- This is a local SQLite atomicity guarantee only. It does not provide a provider-signed receipt, external revocation atomicity, cross-database ACID, provider idempotency, settlement, or financial finality.
- Strict mode is opt-in and does not silently change legacy runtime configurations. A production integration must explicitly supply a trusted authority implementation and must not treat a digest supplied by the caller as proof that a provider issued a receipt.
- Code commits: f89fbb38b1e64046f53a7476bde76da0f51127bd, 72a1f189853df3f6896f7cf320c45fa5ce4c9bea, 329c048f62100ef47bb9221398c744f1c48aae98.
- Exact-HEAD CI for the latest commit is pending; no passing test count is claimed until it completes.

### Cross-segment follow-through
- W01/W09: the transactional authority must bind reviewer identity to a trusted principal/key lifecycle; a string actor ID alone is not an authenticated reviewer.
- W03/W04: a provider reconciliation event is not a StateJournal or encrypted-memory commit; crash repair across those independent stores remains a separate protocol.
- W06/W07/W10: verifier attestation, FINCH confidence and reviewer qualification remain distinct evidence classes. None can be substituted for a provider's signed effect receipt.
- W08/W11: local database serialization does not establish network enforcement or distributed consensus.
- W12: a reconciled provider operation is not settlement finality; signed provider evidence and independently auditable accounting remain required.



## 64. W03 strict-encryption read enforcement and cross-segment re-audit

**Code commit:** `f19fc5cf3d8482d9c66132526d62fb8c349922f9`  
**Regression-test commit / current code head at this audit:** `7396f03eed1a0533a0d1d625fae82427604d4feb`

### W03 — StateJournal encryption policy

A read-path gap was found: `require_encryption=True` required a cipher and key ID at construction and encrypted new writes, but a pre-existing plaintext row could still be accepted during recovery.

The journal now retains the exact-boolean policy and rejects any non-envelope record during recovery with `state_journal_plaintext_record_forbidden` when strict encryption is enabled. The check is applied before state construction, so a valid-looking plaintext state cannot pass as encrypted evidence.

A regression test creates a plaintext journal using the legacy-compatible mode, reopens it with strict encryption and a configured cipher, and asserts that recovery fails closed. Legacy plaintext compatibility remains available only when strict encryption is not requested. This is a local storage-policy guarantee; it does not provide KMS/HSM custody, key backup, filesystem isolation, or protection against a compromised process holding the decryption key.

### Cross-segment boundaries reconfirmed

- **W01/W09:** principal identifiers and key fingerprints in a journal row are integrity-bound metadata, not proof that the original principal is currently authorized. Key lifecycle and revocation authority remain separate.
- **W03/W04:** the journal's SQLite transaction protects local append/recovery consistency. It does not create an atomic transaction with external provider effects or a distributed Recovery lease.
- **W05/W12:** the operation ledger's reconciliation digest remains caller-supplied evidence. It is not a provider-signed receipt and does not establish settlement or financial finality.
- **W06/W07:** Ed25519 verifier attestations authenticate a pinned issuer and bind task, assessments, execution and Recovery epoch. They do not prove semantic correctness or replace provider effect receipts.
- **W08:** persisted egress policy and lease state do not attest that an OS firewall, remote host, or network path enforced the policy.
- **W11:** signed votes and a local SQLite vote journal do not constitute a Byzantine-fault-tolerant distributed consensus protocol or membership-reconfiguration protocol.

### Verification status

On regression-test commit `7396f03eed1a0533a0d1d625fae82427604d4feb`, both **NORYX7 Tests** and **Core Verification** completed successfully with **1,625 passed, 34 subtests passed**. Runner Smoke, Source Secrecy, and JARVIS Polyglot also completed successfully. Foundation verification was queued at the time this note was written; Android/Foundation must not be called green until its own run completes.

This section records a targeted hardening step, not a production-readiness claim.



## 65. W05/W12 — Provider Effect Receipt: independent signed-evidence primitive

**Code commit:** `1cc6cddd54e4c84b4d9b666d8ae931bad3884784`  
**Regression-test commit:** `201e72053cb928ceb62b74a5b2ea99c4fd442dae`

A separate provider-receipt primitive now exists in `core/provider_receipt.py`. It is deliberately distinct from `core/verifier_attestation.py`: a verifier attestation authenticates an independent verifier's assessment, while a provider receipt authenticates a provider's statement about one external operation result.

The signed statement is domain-separated (`noryx7/provider-effect-receipt/v1`) and binds:
- provider identity, key ID and key version;
- operation ID and canonical request digest;
- provider result digest and execution ID;
- Recovery epoch and outcome (`applied` or `not_applied`);
- issue and expiry times.

`ProviderReceiptTrustStore` uses an immutable snapshot of out-of-band pinned Ed25519 keys and revocations, exact type/shape validation, bounded validity, clock-skew checks, and exact comparison against caller-supplied expected bindings. It fails closed for unknown or revoked keys, malformed envelopes, signature failures, expired receipts, and any binding substitution.

### Explicit limitations and next integration gate

This commit introduces the receipt verifier as an independently testable primitive. It does **not yet** wire receipts into `ProviderOperationLedger.finish()`, provider dispatch, settlement, or W12 financial finality. A valid signature authenticates the provider's statement; it does not prove that the provider's statement is true, that funds settled, or that a remote side effect is irreversible.

Before ledger integration, define durable receipt retention and replay semantics: preserve the signed envelope (not merely a caller-supplied digest), bind it to the ledger's exact request digest/provider/operation/attempt, and make the receipt acceptance plus state/event append atomic in the same local transaction. Recovery epoch and execution identity must be sourced from the authoritative runtime, not caller assertions. Provider key rotation/revocation must be refreshed from a trusted external authority; this in-memory trust snapshot is not live revocation.

### Verification status at documentation time

On test commit `201e72053cb928ceb62b74a5b2ea99c4fd442dae`, NORYX7 Tests and Core Verification completed with **1,639 passed, 34 subtests passed**. JARVIS Polyglot, Source Secrecy, and Runner Smoke also completed successfully. Foundation/Android remained queued behind a retry of the previous Foundation run; its result is not claimed here.


## 66. Foundation CI recovery and exact-HEAD verification — 2026-12-16

**Workflow hardening commit:** `5c7337eaae08e3e69ef518272c7391c336998671`

The Foundation workflow previously failed at the NORYX Browser Gradle dependency-resolution step during a transient Maven Central HTTP 429 response. The failure was environmental throttling, not evidence of a Kotlin compilation or Android test defect.

The Gradle verification step now retries only recognizable HTTP 429 / 5xx repository-throttling failures, with bounded progressive waits and at most three attempts. Other Gradle failures remain immediate failures. This avoids masking source, compilation, test, or configuration defects.

### Exact-HEAD verification

On commit `5c7337eaae08e3e69ef518272c7391c336998671`, all six required workflows completed successfully:
- NORYX7 Tests — success, **1,639 passed, 34 subtests passed**.
- Core Verification — success, **1,639 passed, 34 subtests passed**.
- Foundation Verification — success, including Python compilation/tests and NORYX Browser Gradle verification.
- JARVIS Polyglot Verification — Python, Rust and Go jobs successful.
- Runner Smoke — success.
- Source Secrecy — success.

This confirms the CI recovery on this exact commit; it does not establish production readiness, full external-effect correctness, distributed consensus, Android release qualification, or financial finality.

### Cross-segment consequences

- W03/W04: passing CI does not change the local-only scope of SQLite durability and Recovery fencing.
- W05/W12: provider-signed receipt verification remains a standalone primitive, not yet accepted and retained atomically by the operation ledger.
- W06/W07/W10: successful test execution does not replace independent semantic validation or external qualification authority.
- W08/W11: application egress policy and local vote journals remain distinct from OS enforcement and distributed consensus.
- W09: external KMS/HSM custody, key rotation/revocation authority and disaster recovery remain open.

PR #213 remains open and draft. No merge, force-push, main-branch change, or frozen-baseline change was performed.


## 67. Defense system architecture and protected-gateway downgrade closure — 2026-12-18

### Canonical architecture artifact
- Added `architecture/NORYX7_DEFENSE_SECURITY_SYSTEM_ARCHITECTURE.md` as the system-level integration specification for the Defense Foundation.
- The specification binds P0-P11 defense planes, D0-D9 trust domains, PCTF intent/receipt semantics, identity and authorization, protection-first agent formation, verified learning, Eurelian/Pythagorean operators, preserved fluidodynamic/compressed-state contracts, canonical worker execution, effects/finance, state/memory/audit, key lifecycle, device/transport, offline/mesh/federation, containment/recovery, FINCH, protected profiles, posture attestation and W01-W12 closure criteria.
- It explicitly distinguishes implemented primitives from runtime wiring, platform enforcement and independent deployment evidence. It does not redefine fluidodynamic behavior or compressed states as conventional scheduler/compression features.

### W01/W02 — protected gateway downgrade closure
- Source audit found that `NoryxGateway` rejected bootstrap sessions when a principal-proof authority was configured, but a runtime requiring the strict worker envelope could still be constructed without that authority. In that configuration, the legacy bootstrap-session path remained available.
- The gateway now rejects construction when the runtime reports the protected worker-envelope profile but no durable `PrincipalProofAuthority` is supplied.
- Defense in depth: `create_session` refuses bootstrap issuance while the protected runtime is active, and `execute` refuses an untrusted-client-label session even if that session was issued before the runtime entered the protected profile.
- Added regression tests for protected-runtime construction without principal proof and for a pre-existing bootstrap session presented after the protected profile is activated.
- Code commit: `9487a3b7ed85a8b467a3fc3ac0b3ad424afd7f39`; regression-test commit / exact code HEAD: `02141004be5b0ed20fd7b5d01f6872c9a484626b`.

### Exact-HEAD verification boundary
- On code HEAD `02141004be5b0ed20fd7b5d01f6872c9a484626b`, NORYX7 Tests and Core Verification each completed with **1,747 passed and 34 subtests passed**.
- JARVIS Polyglot (Python/Rust/Go), Runner Smoke and Source Secrecy completed successfully.
- Foundation Verification was still in progress and returned no jobs at the last observation. No Foundation success or six-workflow-green claim is made for this HEAD.
- The PR remains open and draft. `main` and `architecture-freeze-2026-09-06` were not modified.

### Additional source-grounded gaps retained
- `require_worker_envelope` is a strict worker-envelope gate, not by itself a complete protected deployment attestation. It currently requires qualification, persistent encrypted memory, encrypted durable StateJournal configuration and a verifier callback; it does not by itself prove external KMS/HSM custody, durable recovery authority, durable runtime/agent identity, signed independent-verifier authority, universal provider-ledger coverage or OS/socket/device enforcement.
- `NORYXRuntime` currently constructs local RecoveryController and IdentityRegistry instances without durable paths in the inspected composition root. The protected deployment work must make these authorities injectable and validate their durability/authority properties before profile admission; adding a second parallel registry is not acceptable.
- Authenticated browser sessions are server-signed bearer tokens after the one-time Ed25519 session proof. The current gateway rechecks principal-key revocation under a lease, but per-request device proof-of-possession/channel binding is a separate hardening gate if device-bound session semantics are required.
- The current web/runtime factory must continue to report the actual profile and identity mode; health is not proof of protection.



## 68. Cross-fabric execution and recovery admission audit — 2026-12-23

**Audited code HEAD:** `5c8b52d670a4146eedb149fabf4aa5b5658c79ca`

### Exact-HEAD verification

All six GitHub Actions workflows associated with the audited HEAD completed successfully:
- NORYX7 Tests: **1,876 passed, 34 subtests passed**.
- Core Verification: **1,876 passed, 34 subtests passed**.
- Foundation Verification: **1,876 passed**; NORYX Browser Gradle build: **BUILD SUCCESSFUL**.
- JARVIS Polyglot Verification: success.
- Runner Smoke: success.
- Source Secrecy: success.

These are CI results for the exact audited HEAD. They do not establish production deployment qualification or external platform enforcement.

### W02/W05 — canonical provider dispatch remains deliberately fail-closed

Source tracing confirms that `ToolExecutor.execute()` requires all of the following for effectful provider capabilities: an `ActionSpec` with `requires_authorization is True`, a one-shot grant, a well-formed `AgentIdentity`, an `AuthorizationAuthority`, and an authority backed by a trusted identity registry. The ActionGate verifies the grant and uses the authority's identity-registry admission before invoking the executor.

The canonical `CanonicalWorkerAdapter.execute()` currently calls `ToolExecutor.execute()` with the authenticated principal but does not accept or forward an authorization grant. The operational runtime also composes its ActionGate without an AuthorizationAuthority. Consequently, the current canonical HYPERSYNTH worker path cannot complete an effectful provider action: it fails closed at the ToolExecutor boundary. This is an availability/integration gap, not an authorization bypass.

Do not solve this by setting `requires_authorization` automatically, issuing a grant inside the worker, or adding an always-true authorizer. The missing contract is an explicit approval authority that receives the exact immutable action, execution ID, authenticated user approval context and intended agent identity; issues a short-lived grant bound to the exact action fingerprint and execution; transports that grant through the canonical worker adapter; and consumes it atomically against current identity trust immediately before the provider effect. The approval record and grant issuance must be independently auditable. Until that authority exists and is composed into the runtime, effectful worker dispatch remains unavailable by design.

Acceptance tests for the eventual integration:
1. No approval, malformed approval, wrong action fingerprint, wrong execution ID, wrong principal, expired/replayed grant, or revoked identity causes zero provider calls.
2. Approval for action A cannot authorize action B, even when both share a capability name.
3. Grant is consumed once, atomically with the trusted-identity admission boundary; concurrent replay yields at most one provider invocation.
4. Provider timeout/unknown outcome remains indeterminate and cannot trigger blind retry; ledger reconciliation is required.
5. The same canonical ActionGate instance is used by HYPERSYNTH, WorkerAdapter and ToolExecutor.

### W03/W09 — offline reconciliation and recovery boundaries

The current `OfflineRuntime.reconcile_with_state()` fences admission with `_reconciliation_in_progress`, releases the runtime lock before reading the canonical StateStore and queue snapshots, validates exact StateCommit identities, then rechecks runtime/state/queue identity before applying reconciliation. This removes arbitrary state-reader callbacks from the runtime critical section and rejects concurrent execution/reconnect/snapshot replacement during reconciliation. It is local synchronization, not a cross-database atomic transaction; crash consistency still depends on the durable StateStore and queue implementations and their storage/key configuration.

The RecoveryController deliberately denies `run_concurrent_if_normal()` when backed by SQLite (`durable_concurrent_admission_unavailable`). Its bounded concurrent admission counter is process-local; allowing it with only a shared durable state row would imply cross-process fencing that does not exist. Preserve this denial until durable operation leases, cross-process fencing tokens, crash reclamation and recovery-transition draining are implemented and tested. The serialized `run_if_normal()` remains the durable guarded path.

### W04/W10 — agent admission

Operational skill qualification and identity checks remain separate gates: qualification does not grant provider authorization. Qualification is rechecked at result admission, so a suspended/revoked skill cannot submit an accepted result after the qualification state changes. The registry's durability/signature authority and federated lifecycle remain deployment gates, not properties inferred from the passing unit suite.

### W08/W11 — platform and federation boundaries

Application-level egress policy is not an OS firewall, radio kill switch, DNS pinning layer or universal socket boundary. The fixed-epoch vote journal is not distributed consensus, membership reconfiguration or replicated state. Keep these as explicit external enforcement/integration gates.

### Repository safety

At this audit, PR #213 remains open, draft and unmerged. `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`; `architecture-freeze-2026-09-06` remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`. Neither reference was modified.



## 69. Provider receipt transaction and Recovery lease boundary — 2026-12-23

**Source audit:** PR #213 branch `integration/postit-inventory-2026-12-02`; code HEAD `5c8b52d670a4146eedb149fabf4aa5b5658c79ca`.

### W05/W12 — signed provider proof is integrated at the ledger boundary

The strict `ProviderOperationLedger.finish_with_provider_receipt()` path is more complete than the earlier inventory sections implied:
- It opens a SQLite `BEGIN IMMEDIATE` transaction and loads the current operation.
- It obtains execution ID and Recovery epoch from the configured authoritative provider-execution-context callback; callers cannot supply those bindings.
- It verifies the provider-signed receipt against provider identity, operation ID, canonical request digest, independently observed expected result digest, execution ID, Recovery epoch and outcome.
- When configured, it also verifies the independent verifier attestation against the task digest and the same operation/result context.
- It persists the full signed provider envelope (and optional verifier envelope), binds their digests into the ledger transition, and commits the receipt plus operation status in the same SQLite transaction.
- An indeterminate operation can be reconciled only through this proof-aware path under strict receipt policy; the legacy digest-only reconciliation method rejects that mode.

This closes the local ledger acceptance/retention gap for the strict path. It still does not make the provider's statement intrinsically true, guarantee settlement/finality, or make the remote side effect atomic with local SQLite. The provider execution-context callback and trust-store clock/verifier callbacks are invoked while the ledger transaction is open; they must remain bounded and side-effect-free. A future refactor may capture immutable verification context before the transaction, then revalidate operation version and context under the write lock before committing, with concurrency tests for receipt races.

### W02/W03/W05 — Recovery transaction currently spans provider dispatch

The canonical WorkerAdapter wraps `ToolExecutor.execute()` in `RecoveryController.run_if_normal()` when Recovery is configured. In SQLite-backed mode, `run_if_normal()` begins an immediate write transaction and holds it until the wrapped operation returns. Because ToolExecutor may invoke the provider, this can hold the Recovery database write lock across external network I/O.

This is a deliberate safety fence against Recovery transitions interleaving with the guarded operation, but it has two limits:
1. A slow or stalled provider can hold the SQLite write lock for an unbounded interval, blocking Recovery transitions and other writers.
2. A process crash after a remote effect but before the local transaction commits cannot roll back the remote effect; local Recovery transaction rollback is not distributed atomicity. The provider ledger and signed receipt/reconciliation path remain necessary.

Do not simply move provider I/O outside the guard or remove the Recovery check. The replacement design is a durable operation-admission protocol: create a bounded, uniquely identified lease under a short Recovery transaction; bind it to execution ID, Recovery epoch, action digest and provider operation ID; release the database transaction before external I/O; require the provider result/receipt to carry the same fencing token; and make Recovery transitions stop new leases, drain or expire existing leases, and advance the epoch before reopening. Lease expiry alone must not authorize replay of an indeterminate provider operation. Cross-process crash reclamation, clock assumptions and stale-worker fencing need adversarial tests.

### W03/W09 — offline reconciliation and persistent memory

The offline reconciliation path now validates committed StateCommit identities against prepared queue executions and rechecks the StateStore version and runtime/queue identity before reconciliation. This is a local multi-store protocol, not one atomic transaction across StateStore and queue; restart tests must cover crashes before and after queue reconciliation and ensure replay is idempotent.

Encrypted memory's SQLite backend provides WAL/FULL persistence when configured with a stable external key provider. The default in-memory mode remains process-local; record metadata/IDs remain visible. Runtime state commit precedes memory publication, and recovery of a post-commit memory failure must derive only from committed journal state. No claim is made that every runtime composition uses encrypted persistent memory or externally managed key custody.

### Exact-HEAD CI observation

The preceding code HEAD `5c8b52d670a4146eedb149fabf4aa5b5658c79ca` had six successful workflows (see section 68). This section is a source-audit/documentation update. On documentation HEAD `1badfdcb3184e8e76bf83a465afeaa6687c1a178`, NORYX7 Tests, Core Verification, JARVIS Polyglot, Runner Smoke and Source Secrecy completed successfully; Foundation Verification was still in progress at the time of this observation. Do not transfer the previous code-head's six-green result to a later HEAD without checking its own workflow runs.

### Next acceptance gates
1. Add durable Recovery operation leases and fencing before allowing provider I/O outside the current SQLite transaction.
2. Test crash-after-effect/before-local-commit, provider receipt replay, stale lease holder and Recovery epoch transition races.
3. Exercise strict receipt verification and independent-attestation paths through the actual canonical provider executor, not only direct ledger tests.
4. Verify the exact runtime composition uses durable Recovery, identity, provider ledger, trust stores and encrypted memory when the protected profile claims those properties.


## 70. HYPERSYNTH explicit authorization-to-provider integration gate — 2026-12-23

**Source audit:** PR #213 branch `integration/postit-inventory-2026-12-02`; source HEAD `3ea8c8136b8b5f5f208dfeef9a70643554e02344`. This section records source topology and acceptance criteria; it does not change runtime behavior.

### W01/W02/W05 — the provider path is fail-closed but not yet reachable from the canonical HYPERSYNTH flow

The current source establishes the following chain:

1. `core/hypersynth.py` constructs each plan-step `ActionSpec` with its execution ID and action digest inputs, but does not set `requires_authorization=True`.
2. The canonical worker call in `core/worker_execution.py` invokes `ToolExecutor.execute(action, calls_used=..., execution_id=..., principal=...)`; it does not pass an authorization grant.
3. `core/tools.py` intentionally rejects declared `idempotent` / `non_idempotent` capabilities unless all of the following hold: the action explicitly requires authorization, a grant is supplied, the principal is an exact well-formed `AgentIdentity`, the gate has an `AuthorizationAuthority`, and that authority has a trusted identity registry. A durable provider operation ledger and stable operation identity are also required.
4. `core/hypersynth_runtime.py` constructs `ActionGate(self.policy, self.security, self.limits)` without an `AuthorizationAuthority`. `core/runtime.py` likewise creates its runtime gate without one.
5. The internal provider callback `authorize=lambda *_: True` in `ToolExecutor` is reached only inside the dispatch closure passed to `ActionGate.authorize_and_execute`; the external gate consumes the identity-bound one-shot grant before invoking that closure. The callback is not an independent authorization source and must not be treated as one.

**Observed consequence:** pure capabilities can use the canonical worker path, while effectful provider capabilities remain denied before dispatch in the current HYPERSYNTH composition. This is fail-closed behavior, not an authorization bypass. The low-level grant authority exists, but there is no end-to-end approval/grant transport from the generated plan-step action through the worker to the final provider gate.

### Required integration design

Do not solve this by setting `requires_authorization=True` unconditionally, issuing grants automatically, or restoring a permissive authorizer. The missing path must be explicit and action-specific:

- Generate the final immutable ActionSpec first, including canonical parameters, target, risk class, execution ID, and provider operation identity.
- Produce a bounded approval request that displays the exact action digest and human-readable effect. Approval must be explicit, attributable to an authenticated user/authority, expiring, and revocable before admission.
- Have a configured authorization authority issue a one-shot grant bound to the exact ActionSpec, execution ID, principal ID and principal key fingerprint. A grant for a plan, task, or capability name alone is insufficient.
- Carry the grant in a typed worker-execution context, bind it into the worker envelope digest, and reject missing, duplicated, stale, cross-step, cross-principal or altered grants.
- Consume the grant atomically with current identity-trust validation immediately before dispatch. Provider I/O must remain outside identity/authority database locks.
- Persist replay/nonce consumption across process restart when the grant signing key survives restart. The current `AuthorizationAuthority._used` set is process-local; `AuthorizationReplayGuard` is also in-memory and bounded. Neither is restart-safe by itself.
- Record approval evidence, grant digest, operation ID, provider receipt and independent-verifier attestation in the durable audit chain. Do not equate approval with proof of provider effect or semantic correctness.

### Acceptance tests before enabling effectful HYPERSYNTH capabilities

1. No approval callback, no authority, no trusted principal, no grant, expired grant, revoked principal, or changed ActionSpec => provider callback count remains zero.
2. Approval for action A cannot authorize action B, another target, changed parameters, another risk class, another execution ID, another plan step, or another principal.
3. Two concurrent dispatches racing the same grant produce at most one provider invocation.
4. A process restart between grant issuance and attempted use cannot make a consumed grant reusable when signing keys remain stable.
5. Revocation ordered before grant admission prevents dispatch; revocation ordered after admission does not falsely claim retroactive cancellation of an already admitted effect.
6. A crash after provider effect but before receipt/ledger commit leaves the operation indeterminate and blocks blind replay; only verified provider receipt plus independent verifier proof can resolve the strict path.
7. The full tests exercise the actual `Hypersynth.run -> CanonicalWorkerAdapter -> ToolExecutor -> ActionGate -> ResilientProviderExecutor -> ProviderOperationLedger` composition, not isolated unit objects alone.

### W01 identity persistence and protected-profile composition

The inspected `NORYXRuntime` currently creates its worker `IdentityRegistry` in memory; the protected-profile runtime principal registry is also constructed in memory. `IdentityRegistry` supports SQLite persistence, but the canonical runtime does not currently inject a durable registry path or stable provisioned agent identities. Simply adding a SQLite path is not sufficient: startup currently generates fresh agent keys and registers fixed agent IDs, which conflicts with already-persisted trust anchors. The correct integration needs stable identity provisioning/loading, key rotation/revocation policy, and a startup consistency test across process restart.

### Parallel workstream impact

- W01: identity authority persistence and grant-principal binding.
- W02: worker envelope and canonical adapter grant transport.
- W03/W09: durable nonce/replay state and key custody.
- W04: recovery epoch binding at grant admission and provider dispatch.
- W05/W12: provider idempotency, ledger and signed effect receipt remain downstream gates.
- W06: independent semantic verifier must attest the exact task/action/result context, not merely output presence.
- W10/W11: approver authority, reviewer separation and federation of trust/revocation are deployment governance gates.

**Decision:** retain the current fail-closed provider denial. The next code change should implement and test the typed approval/grant path end-to-end only after the authority interface and persistent replay semantics are explicit. Do not enable provider side effects by default.


## 71. Durable replay consumption bound to identity trust — 2026-12-23

**Implementation:** `core/identity.py`, `core/actions.py`, `core/test_authorization_grants.py`.

The identity registry now owns a `consumed_authorization_nonces` table in SQLite mode. Identity-bound grant admission calls `IdentityRegistry.consume_authorization_nonce()`, which inserts a SHA-256 digest of the one-shot nonce inside the same `BEGIN IMMEDIATE` transaction that reads and validates the current trusted identity key.

The authority still validates the grant signature, exact ActionSpec fingerprint, execution ID, principal ID/key fingerprint and expiry before this admission. The durable nonce insertion is then ordered atomically with registry revocation/rotation and is unique across independent registry connections. Provider/agent execution remains outside the registry transaction.

**New acceptance coverage:**
- A grant consumed before process restart remains rejected by a fresh `AuthorizationAuthority` and `IdentityRegistry` using the same persistent database and authority secret.
- Two independent registry/authority instances cannot dispatch the same grant nonce twice.
- Existing cross-instance revocation ordering test still exercises the same `with_trusted_identity` transaction hook.

**Scope limits:** durable replay applies only when the authority is configured with a file-backed SQLite `IdentityRegistry`. An in-memory registry remains process-local. The authority signing secret must be provisioned and retained securely across restart; this change does not provide key custody, HSM/KMS integration, multi-region consensus, or signed revocation distribution. Replay tombstones are retained durably; a bounded retention/compaction policy must not delete entries while a corresponding grant can still be valid.

**CI evidence for code HEAD `5b15c041211b3e126ffd4a4a1cf8c82af051338f`:** NORYX7 Tests, Core Verification, JARVIS Polyglot, Source Secrecy and Runner Smoke passed. Foundation Verification had not yet published a completed job result at the time of this inventory update. This is not a six-of-six CI claim.


### W11 — federation verifier callback isolation and snapshot compare-and-commit — 2026-12-23
- `FederationVoteJournal.submit()` no longer invokes the caller-supplied node-signature verifier while holding the journal lock or a SQLite write transaction.
- Submission now reads a pinned durable snapshot, releases the lock, verifies the merged vote set, then reacquires a write transaction and compare-checks the membership binding and vote snapshot before inserting. Concurrent changes trigger a bounded retry; conflicting votes from one node remain rejected.
- `evaluate_persisted()` pins membership and votes in one SQLite snapshot, releases the journal lock and its transaction, then invokes signature verification. It now rejects calls made while the same connection already has a caller-owned transaction (`federation_evaluation_inside_caller_transaction`) rather than allowing an external verifier to run while that transaction retains SQLite locks.
- Added tests asserting the verifier callback runs outside the journal lock for both submission and persisted evaluation. Existing snapshot, rollback, conflict, restart and malformed-evidence tests remain in place.
- This reduces callback-induced lock inversion and transaction-duration risk; it does not provide distributed consensus, cross-region membership agreement, independent verifier deployment or durable network replication.


### W01 / W02 / W05 — exact-action approval grant reaches canonical provider dispatch — 2026-12-23
- `Hypersynth.run()` now classifies declared `idempotent` and `non_idempotent` capability actions as authorization-required before computing the worker envelope's action digest.
- An injected `authorization_grant_resolver(action, authenticated_principal, authenticated_user_principal)` is the explicit approval boundary. It receives the exact generated `ActionSpec` only after planning/allocation; it receives the distinct authenticated end-user principal (when present) and must return an `AuthorizationGrant` issued only after external approval; the approval service must retain its own evidence binding the human approval to the exact action and grant. Missing resolver, missing exact principal, callback failure or a missing/derived grant reject before worker dispatch. No automatic grant is minted.
- The grant is carried by `CanonicalWorkerAdapter` into `ToolExecutor.execute()` and then the shared `ActionGate`. Existing `AuthorizationAuthority` checks still bind action fingerprint, execution ID, principal key, expiry and one-shot nonce; persistent SQLite registries consume the nonce atomically with the live trust check.
- `NORYXRuntime.run_hypersynth()` exposes the resolver as a trusted composition hook. Browser/user input must not be allowed to supply or replace this callback.
- Added a worker-adapter regression test proving the grant reaches the capability executor unchanged.
- This closes the missing grant-transport edge in the canonical provider path, but it does not create a consent UI, trusted approval service, persistent authority signing-secret management, or guarantee that a supplied resolver actually represents a human approval. The caller must bind the resolver to a real authorization interface. Provider effects remain denied when the authority/ledger/trust prerequisites are absent.


### W05 / W06 / W11 — proof verification outside durable-journal locks — 2026-12-23
- `ProviderOperationLedger.finish_with_provider_receipt()` now pins the operation/event-chain record, releases the ledger lock, then invokes runtime-context callbacks, provider trust-store clock/signature verification and independent-verifier callbacks. It rechecks runtime context and task digest before committing.
- The final SQLite `BEGIN IMMEDIATE` transaction compares the complete operation record with the pinned snapshot before atomically inserting receipt/attestation envelopes and appending the terminal transition. A competing dispatch-state change causes a fail-closed conflict; it cannot be overwritten by stale proof.
- Federation submission now freezes the caller's tuple/list before invoking the external signature verifier. A verifier that mutates the original list cannot add unverified votes to the candidate commit.
- Added regression tests for provider callback lock/transaction isolation, concurrent operation-state mutation during proof verification, and mutable federation input. Existing atomic rollback and quorum tests remain applicable.
- These changes reduce callback lock inversion and TOCTOU exposure inside the local journals. They do not make runtime-context callbacks a distributed Recovery lease, provide multi-region consensus, or replace externally operated provider/verifier authorities.


### W11 — reject external verification inside caller-owned transactions — 2026-12-24
- `FederationVoteJournal.evaluate_persisted()` now fails closed if its SQLite connection is already inside a caller-owned transaction. This avoids invoking caller-supplied signature verification while an outer transaction may retain locks and cause cross-connection lock inversion.
- `FederationVoteJournal.submit()` applies the same boundary before its first signature-verifier callback; a caller-owned transaction is rejected before any external verifier code runs (`federation_submission_inside_caller_transaction`).
- Its internally-owned read transaction still pins membership and votes to one snapshot, commits, releases the journal lock, and only then invokes the signature verifier.
- Updated tests prove the caller-transaction case is rejected and the persisted-vote verifier observes both an unowned journal lock and no active SQLite transaction.
- Added a mutation adversarial test: a signature verifier appends a forged vote to the original mutable input list; only the tuple frozen before the callback is persisted.
- The previous caller-owned-transaction preservation behavior is intentionally removed. Callers must enter federation evaluation at a clean transaction boundary.

### W02 — explicit capability effect classification in the protected profile — 2026-12-24
- `ToolExecutor`'s protected mode (`require_explicit_effect_class=True`) rejects `unknown` effect classes before invoking the capability handler. A capability must be explicitly classified as `pure`, `idempotent`, or `non_idempotent`.
- Added conformance tests proving an unclassified handler is not called and an explicitly pure handler remains executable in strict mode.
- Legacy non-strict mode remains for compatibility and is not a production security profile: an unknown-effect handler can still reach its compatibility path there. The protected HYPERSYNTH profile must enable the strict worker envelope and effect-classification policy; do not describe the legacy mode as protected or production-ready.


### W08 — web research cannot bypass the egress admission boundary — 2026-12-24
- `WebResearchCapability` previously used `urllib.request.urlopen()` directly. That path performed its own DNS resolution and redirect handling without invoking the NORYX7 socket-peer admission callback, so it could bypass the application egress boundary.
- Direct network access was removed from this capability. Until an egress-controlled transport is injected by the trusted composition root, HTTPS research now fails closed with `egress_controlled_research_transport_required`.
- Added a regression test proving HTTPS research cannot open a direct connection when the controlled transport is absent. Cleartext URLs remain rejected.
- This deliberately makes the default web-research capability unavailable; it does not claim that all process sockets are blocked. A future transport must pin/validate resolved peers, validate every redirect hop, and invoke the egress check before sending application bytes. OS-level enforcement remains a separate W08 deployment gate.


### W01 / W02 / W05 — runtime authorization-authority composition gate — 2026-12-24
- Cross-file inspection confirms the exact-action grant path is present: HYPERSYNTH classifies effectful capability steps before envelope construction, calls the injected resolver with the exact `ActionSpec` and authenticated principals, validates the returned `AuthorizationGrant`, and the worker adapter transports that grant unchanged into `ToolExecutor.execute()`.
- `ToolExecutor` requires an effectful action to be explicitly authorization-required, carry a stable operation identity, use the canonical provider executor/ledger, and have an `AuthorizationAuthority` backed by a trusted `IdentityRegistry`. The final `ActionGate.authorize_and_execute()` consumes the grant and persistent nonce before provider dispatch.
- **Composition gap found:** the current `HypersynthRuntime` constructs `ActionGate(self.policy, self.security, self.limits)` without an `AuthorizationAuthority` injection point. Therefore the provider gate's authority prerequisite is not satisfiable through this runtime constructor, even though the resolver-to-worker transport exists. The safe observed behavior is fail-closed rejection (`trusted_provider_action_authorization_required` / authorization denial), not provider execution.
- The separate `NORYXRuntime.action_gate` is also constructed without an authority and is not the same object as the HYPERSYNTH runtime's gate. Do not treat the presence of that gate or of the resolver hook as proof that the provider authorization path is operational.
- Next implementation gate: accept an externally provisioned `AuthorizationAuthority` only from the trusted composition root; require its persistent `IdentityRegistry` to be the exact registry used by the router/worker identities; bind the authority secret lifecycle outside application state; inject the same authority into the canonical HYPERSYNTH gate; reject mismatched registries and protected-mode configurations without it. Add end-to-end tests for approved exact-action dispatch, altered-action rejection, expired/replayed grant rejection, principal revocation before admission, and proof that no provider callback runs on any denial.
- The authority must not be self-created from browser/user input, and the grant resolver must remain a trusted service boundary. A grant proves the authority's signed authorization, not by itself the human approval UI or its legal provenance.
- No code change is claimed in this audit entry. The existing six successful CI workflows remain tied to code HEAD `5113a571685359733e2bb1df1f0f2fe9db3a4661`; this documentation-only update requires a fresh exact-HEAD CI run if committed.


### W08 / W05 — external provider HTTP transport remains outside the egress adapter — 2026-12-24
- A second source-path inspection found that `ExternalProviderCapability.__call__()` still creates a `urllib.request.Request` and calls `urlopen()` directly for configured payment, flight and insurance endpoints.
- The provider call is sequenced by `ResilientProviderExecutor` and is reachable only after the canonical ToolExecutor/ActionGate/provider-ledger gates when composed through that path. Those authorization and idempotency controls do **not** themselves enforce the W08 socket-peer egress policy.
- No call from this handler to `EgressPolicy.authorize_connected_peer()`, the platform execution adapter, or a redirect/peer-pinned transport was found in the inspected source. Therefore the application-level egress admission guarantee must not be extended to these outbound provider sockets. A deployment firewall may add protection, but it is not evidenced by this repository path.
- Next gate: replace direct `urlopen()` with an injected, typed provider transport that obtains an approved destination/lease, resolves and pins bounded peer addresses, validates every redirect hop, checks the connected socket peer before application bytes, bounds response size/time, and reports typed applied/not-applied/indeterminate outcomes to the durable provider ledger. Until then, provider network capability must remain unavailable in the protected profile or be constrained by independently verified OS/network policy.
- No provider transport code was changed in this audit entry. The existing `WebResearchCapability` fail-closed change does not automatically protect the separate `ExternalProviderCapability` path.


### Exact-head verification and cross-fabric checkpoint — 2026-12-24 04:21 CET
- PR #213 current head: `e98dcd256ffe93106dd4199c809345d823c7cd7c`; base remains `main` at `7d900bc75843ea968aa5886d251dbfac83a5d93c`. The PR is open, draft, mergeable and unmerged.
- All six GitHub Actions workflows associated with this exact PR head completed successfully: NORYX7 tests, Core Verification, Foundation Verification, JARVIS Polyglot Verification, Source Secrecy and Runner Smoke.
- The NORYX7 tests workflow reports **1,894 passed and 34 subtests passed**. Foundation's compile, complete pytest suite and NORYX Browser verification steps all completed successfully. These are CI results for this exact PR head, not local test execution.
- The preceding code head `5113a571685359733e2bb1df1f0f2fe9db3a4661` also has six successful workflows. The later PR head `e98dcd2...` has its own complete successful run set, so no result is being carried forward from an older SHA.
- Source-level integration audit: HYPERSYNTH classifies effectful capabilities, asks the trusted grant resolver for a grant bound to the exact generated `ActionSpec`, validates the grant type, and transports it through `CanonicalWorkerAdapter` to `ToolExecutor.execute()`. The worker envelope binds principal, agent identity, qualification revision, capability version/effect class, UIF route, interaction-context digest, recovery epoch and stable provider operation ID.
- The provider authorization path remains intentionally fail-closed in the default runtime composition: `HypersynthRuntime` currently creates its canonical `ActionGate` without an `AuthorizationAuthority`. A resolver hook and grant transport do not constitute an authority. The missing trusted composition-root injection and exact identity-registry binding remain a W01/W02/W05 implementation gate; do not enable provider effects by adding an always-allow callback or self-issuing authority from request data.
- W08 cross-path audit remains important: `WebResearchCapability` direct egress is disabled pending a controlled transport, but `ExternalProviderCapability` still has a separate direct `urllib.request.urlopen()` path. Provider authorization/ledger controls do not substitute for peer-pinned egress admission. Keep external provider networking unavailable in a protected deployment until the typed transport and/or independently attested OS egress policy is in place.
- W11's 2026-12-24 caller-owned-transaction guards and frozen-vote-input tests, W02's strict effect-class tests, and W08's fail-closed web-research transport are included in the tested head.
- Branch integrity check: `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`; `architecture-freeze-2026-09-06` remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`. Neither branch was modified.
- This checkpoint records evidence and implementation gates; it does not claim production readiness, hardware-backed attestation, universal OS-level network isolation, distributed consensus, independent semantic verification, or complete external key lifecycle.


### W08 — close direct external-provider socket bypass — 2026-12-24
- `ExternalProviderCapability` previously used `urllib.request.urlopen()` directly after endpoint/token validation. This was a distinct outbound socket path from `WebResearchCapability` and did not invoke the connected-peer egress admission callback.
- Removed the direct request construction and `urlopen()` call. Configured HTTPS provider capabilities now fail closed with `{provider}_egress_controlled_transport_required` until the trusted composition root supplies a peer-pinned transport.
- Added a regression test for each configured provider class (payments, flights and insurance). The test injects HTTPS endpoint/token configuration and proves the capability refuses dispatch without making a network request.
- Unconfigured providers continue to report the configuration-required error; invalid/non-HTTPS endpoints remain rejected. The capability metadata remains available for discovery, but network execution is deliberately unavailable.
- This closes the repository-level direct-`urlopen()` bypass in this capability. It does not install an OS firewall, constrain unrelated process sockets, implement DNS pinning/redirect validation, or make external provider networking operational. A future injected transport must check the actual connected peer before sending application bytes and preserve typed effect outcomes for the provider ledger.
- Code commits: `f16faf2ff73556d702734c2c1aaaa4e47e459aa5` (runtime fail-closed change), `d747e3a69bea121e81e12adbe92b24c845f1095f` (configured-provider regression test). Exact-head CI is required; no test result is claimed for these commits until the new HEAD workflows complete.


### W01/W02/W05 — exact-registry authorization authority composition — 2026-12-24
- Added an explicit `AuthorizationAuthority` injection point to `HypersynthRuntime`. The runtime accepts an authority only when it is the exact expected type and is bound to the exact `principal_registry` instance supplied at the same composition boundary.
- `AuthorizationAuthority.is_bound_to_identity_registry()` exposes only an identity comparison; it does not reveal the registry contents or permit caller-selected trust anchors.
- The accepted authority is installed into the single canonical `ActionGate` shared by HYPERSYNTH, the canonical worker adapter and `ToolExecutor`. The runtime does not mint grants, infer approval, or auto-authorize actions. The existing grant resolver still has to return an exact `AuthorizationGrant` for the generated action and authenticated principal; the gate performs cryptographic/action binding and one-shot consumption against the same registry.
- Added composition tests proving acceptance of an authority bound to the exact registry, rejection of an authority bound to a different registry, and rejection when no principal registry is supplied.
- This closes the missing dependency-injection seam, not the full human/user approval workflow. A trusted approval service must still validate an authenticated user decision, issue a grant for the exact generated `ActionSpec`, and provide it through the resolver. Durable cross-process replay protection depends on a durable SQLite-backed registry; an in-memory registry is not a production trust store. KMS/HSM protection of the authority secret remains open.
- Commits: `9dcdb6d` (exact registry binding predicate), `2d54dbd` (runtime composition), `7a100ab` (composition tests). CI for the new head is pending.


## 72. Unified cross-workstream cycle — exact HEAD verification and convergence checkpoint — 2026-12-24

**Scope:** W01–W12 reviewed together against the current integration branch, with source checks across HYPERSYNTH, canonical worker execution, provider dispatch, durable ledgers, egress, specialist qualification, FINCH calibration and federation. This is a convergence checkpoint, not a declaration that all deployment gates are complete.

### Exact source and CI evidence

- PR: #213, branch `integration/postit-inventory-2026-12-02`, base `main`.
- Exact PR HEAD: `7e0e3ea7f12361b216da62364367561507b4aa81`.
- Exact base SHA: `7d900bc75843ea968aa5886d251dbfac83a5d93c`.
- All six workflows associated with this exact HEAD completed with conclusion `success`: NORYX7 Tests, Core Verification, Foundation Verification, JARVIS Polyglot Verification, Source Secrecy and Runner Smoke.
- NORYX7 Tests log: **1,897 passed, 37 subtests passed**. Python compile passed. Foundation's complete pytest suite and NORYX Browser verification both passed.
- These are GitHub Actions results for the exact SHA; no local test execution is claimed.
- PR remains open, draft, unmerged. `main` and `architecture-freeze-2026-09-06` are protected from this cycle; no writes were made to either.

### Cross-workstream convergence matrix

| Workstream | Integrated evidence in this cycle | Remaining acceptance gate |
|---|---|---|
| W01 — Identity and authority | SQLite-backed identity nonce consumption; exact-registry binding predicate; optional `AuthorizationAuthority` injection into `HypersynthRuntime`; exact ActionSpec grant checks | Trusted human-approval service, stable provisioned identities, authority-secret KMS/HSM, revocation distribution and protected deployment profile |
| W02 — HYPERSYNTH/runtime | One canonical ActionGate shared with WorkerAdapter and ToolExecutor; effectful actions classified before envelope digest; resolver-to-worker grant transport | Run the complete protected composition with persistent authorities and authenticated approval evidence; HYPERSYNTH plan execution remains sequential |
| W03 — State and memory | Commit-before-memory ordering; recoverable post-commit memory failure; optional encrypted SQLite memory with WAL/FULL | Make durable encrypted memory and state-journal lifecycle mandatory in the protected profile; cross-store outbox/recovery and backup/restore proof |
| W04 — Agent Fabric | Role round-robin, skill-qualified operational selection, revocation re-check, bounded dependency-ready coordinator batches | Connect coordinator scheduling to the canonical HYPERSYNTH path without bypassing Recovery, ActionGate or interaction context; distributed leases/fencing |
| W05 — Provider effects | Stable operation identity, durable provider ledger, typed no-effect/indeterminate outcomes, exact-action grant consumption; direct provider HTTP path now fails closed pending controlled transport | Controlled peer-pinned transport, signed provider receipts, status reconciliation and provider-specific idempotency conformance |
| W06 — Verification | Commit evidence now records actual structural verification state; provider proof bundle can require provider receipts and independent verifier attestations | Independently operated semantic verifier, authenticated provenance, held-out semantic qualification and end-to-end proof verification |
| W07 — FINCH/simulation | Isotonic calibration implementation with separate holdout evaluation gate; synthetic cyber-range primitives | Real independently sourced datasets, drift governance, repeated holdout validation and calibrated deployment evidence |
| W08 — Device/browser/network | Android challenge-bound proof protocol; browser build verification; application egress peer checks; WebResearch and ExternalProvider direct network calls fail closed without controlled transport | Android Keystore signer/enrollment; OS firewall/radio controls; DNS pinning and redirect validation; injected transport checks peer before application bytes |
| W09 — Keys/security/continuity | Encrypted SQLite records and state journal; authenticated audit/checkpoint primitives; source-secrecy CI | External KMS/HSM, key rotation/revocation/recovery, independent audit anchors, SBOM/provenance and restore drills |
| W10 — Qualification | Version-bound qualification lifecycle, optional SQLite persistence, reviewer-separation rule and dispatch/result re-check | Cryptographically signed independent reviewer attestations, durable audit history, federated approval and benchmark evidence |
| W11 — Federation | Fixed-epoch quorum checks, durable signed-vote journal, snapshot compare-and-commit, verifier callbacks outside journal transactions | Distributed membership/reconfiguration, network protocol, fault-model proof, consensus across independent nodes and payload replication |
| W12 — Financial Integrity | Stable operation IDs and durable effect-state ledger with reconciliation proof hooks | Double-entry accounting, settlement finality, independent provider settlement evidence and financial reconciliation |

### Two superseded blockers — now narrowed, not erased

1. **W01/W02/W05 authority composition:** the earlier missing injection seam is closed in source. `HypersynthRuntime` accepts an externally provisioned `AuthorizationAuthority` only when it is bound to the exact `principal_registry` instance supplied at composition. The same authority is installed in the canonical ActionGate shared by HYPERSYNTH, WorkerAdapter and ToolExecutor. Tests cover exact-registry acceptance and mismatched/missing-registry rejection. This does not turn an arbitrary resolver callback into proof of human consent: the resolver remains a trusted composition-root service and must validate authenticated approval before issuing the exact-action grant.

2. **W08 provider egress bypass:** the direct `urllib.request.urlopen()` path in `ExternalProviderCapability` has been removed. Configured payments, flights and insurance capabilities fail closed until a trusted controlled transport is injected. This closes that repository-level direct-call path, not unrelated process sockets or OS-level egress. WebResearch remains similarly unavailable until its controlled transport exists.

### Shared invariants for the next implementation wave

- No effectful provider callback without an exact ActionSpec, authenticated trusted principal, valid one-shot grant, stable operation ID, durable ledger and Recovery admission.
- No retry after an indeterminate provider outcome without independent reconciliation evidence.
- No state/memory promotion from structural output checks alone; semantic commit requires independent evidence.
- No network capability merely because an endpoint is configured; actual connected-peer and redirect admission must precede application bytes.
- No skill qualification treated as authorization; no federation vote journal treated as distributed consensus; no local SQLite durability treated as multi-node durability.
- No protected-profile claim unless the deployed composition proves persistent identities, authorities, keys, Recovery, ledger, verifier trust and encrypted memory are the exact instances used by the execution path.

### Cycle outcome

The code-level spine has advanced materially: the latest exact HEAD passes all six CI workflows, the provider authorization authority can now be composed into the canonical HYPERSYNTH gate, and direct provider-network bypasses are disabled until controlled egress is available. The remaining work is concentrated in trusted external authorities and platform integrations rather than hidden behind optimistic component labels. W01–W12 are **not all production-complete**; the table above is the acceptance ledger for closing them without weakening fail-closed behavior.


### Exact-head CI refresh — `3f819792ff1a5a35cc9e4fab2df8807b5b2e8727`

- PR #213 exact head: `3f819792ff1a5a35cc9e4fab2df8807b5b2e8727`.
- All six workflow runs associated with this exact HEAD completed with conclusion **success**:
  - NORYX7 Tests: **1,897 passed, 37 subtests passed**.
  - NORYX7 Core Verification: success.
  - NORYX7 Foundation Verification: success; compile, complete pytest suite and NORYX Browser verification all completed successfully.
  - JARVIS Polyglot Verification: success.
  - Source Secrecy: success.
  - Runner Smoke: success.
- The Foundation run previously observed as pending has now completed; this supersedes the earlier pending status for this same HEAD.
- The runtime composition changes on this HEAD bind the configured AuthorizationAuthority to the protected runtime principal registry, bind the exact same OperationalAgentFabric instance across runtime/kernel/supervisor, and report canonical worker-adapter and fabric identity wiring in security posture.
- The approval resolver remains an injected composition boundary. The runtime verifies the returned grant at ActionGate and consumes it before dispatch, but a concrete authenticated user-consent ceremony, durable approval record, and external key custody are not established by this wiring.
- PR #213 remains open, draft and unmerged. `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`; `architecture-freeze-2026-09-06` remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`.

### Concurrent cross-workstream continuation gate

- W01/W02/W05: complete the authenticated approval-to-grant path without a default/automatic authorizer; bind user approval to the exact action digest, execution, principal, expiry and one-shot nonce, then test replay, altered-action, revoked-principal and restart cases.
- W03/W09: close the key-lifecycle boundary for encrypted state and memory: external key authority, rotation/revocation/recovery, backup restore and crash consistency. File-backed ciphertext persistence alone does not establish key durability.
- W04: retain one canonical operational fabric and recovery fencing; do not wire parallel plan execution until the canonical worker path preserves ActionGate, ToolExecutor, identity/qualification rechecks, recovery admission and provider reconciliation under concurrent execution.
- W05/W12: verify the provider ledger's state machine across restart and concurrent attempts; add provider-specific status reconciliation and signed effect receipts before claiming durable external-effect finality or settlement.
- W06/W07: separate structural output checks from independently operated semantic verification; require trusted, non-overlapping holdout evidence before FINCH calibration is described as empirical.
- W08: continue from adapter-level egress to a controlled transport boundary that validates DNS answers, redirects and the actual connected peer before application bytes; OS firewall/radio enforcement remains a separate platform gate.
- W10/W11: bind qualification approvals to durable signed reviewer evidence; distinguish the current fixed-epoch vote journal from distributed consensus, membership reconfiguration and replicated state.
- Acceptance rule: every code change must add a focused regression test, preserve the fail-closed behavior, and be verified on its exact new HEAD. A passing prior HEAD is not evidence for a later code commit.

### Cross-workstream continuation — authenticated provider admission (2026-12-25)

- Baseline verification was refreshed on exact code HEAD `3f819792ff1a5a35cc9e4fab2df8807b5b2e8727`: all six workflow runs, including Foundation compile/tests/NORYX Browser verification, completed successfully. The NORYX7 test workflow reported 1,897 passed and 37 subtests passed.
- W01/W02/W05: closed a missing prerequisite in the canonical HYPERSYNTH provider-approval boundary. Before invoking the injected grant resolver for an effectful capability, the kernel now requires both the trusted runtime `AgentIdentity` and a validated `AuthenticatedUserPrincipal` bound to the same non-empty session client ID. A resolver cannot be called on behalf of an agent-only execution with no authenticated user context.
- Added a regression test that supplies a valid runtime identity and a resolver but no authenticated user context; the kernel must reject before invoking the resolver.
- Important scope: a verified user session establishes identity, **not consent**. The resolver remains responsible for validating a separate, explicit approval bound to the exact generated ActionSpec digest, execution ID, runtime principal/key, expiry and one-shot grant. No automatic grant issuance or approval bypass was added.
- W03/W09: persistent encrypted state and memory wiring remain optional/configuration-gated; stable external key custody, rotation, revocation and recovery are still required.
- W04: runtime, kernel and supervisor share the exact OperationalAgentFabric instance; RecoveryController has bounded concurrent admission primitives, but the canonical HYPERSYNTH plan loop remains sequential.
- W05/W12: effectful capabilities require trusted identity-bound grants and the provider ledger; strict provider receipt and independent-verifier paths still need provider-specific reconciliation and external finality.
- W06/W07: structural verification is not independent semantic proof; FINCH calibration still needs trusted, independent holdout evidence.
- W08: adapter-level egress and connected-peer checks do not replace OS firewall, DNS/redirect validation and platform radio enforcement.
- W10/W11: qualification and vote journals are durable in selected SQLite configurations, but external reviewer attestation, distributed consensus, membership reconfiguration and replicated state are not proven.
- Code commits: `6048e2a9057d41ce7e28f641e4bff554d757cdfe` and `4bd3acd4160b744bd4bac4af963252b4c6e05ed7`. Exact-HEAD CI is required; the earlier six-workflow success does not transfer to these changes.
- PR #213 remains draft and unmerged. `main` and `architecture-freeze-2026-09-06` remain untouched.


### Exact-head CI refresh and concurrent W01–W12 audit — 2026-12-25

- PR #213 exact HEAD: `2a1aecbf7ca2f75b5dd63e05386b126057dfce82`; base: `7d900bc75843ea968aa5886d251dbfac83a5d93c`.
- All six workflows associated with this exact HEAD completed with conclusion **success**:
  - NORYX7 Tests: **1,898 passed, 37 subtests passed**.
  - NORYX7 Core Verification: success.
  - NORYX7 Foundation Verification: success, including Python compilation, complete pytest suite and NORYX Browser verification.
  - JARVIS Polyglot Verification: success.
  - Source Secrecy: success.
  - Runner Smoke: success.
- Foundation Verification run `51686233300` was re-polled and its job list confirms every step completed successfully. The earlier pending observation is superseded for this exact HEAD.
- PR #213 remains open, draft and unmerged. Comparison against `main`: 1,740 commits ahead, 0 behind. The frozen branch remains at `0eb4994d951327625e1fe0590f44b54d90f7dd22`; no write was made to either protected ref.

#### Cross-workstream source findings

- **W01/W02/W05 — authorization:** the latest kernel now refuses to call the grant resolver without a well-formed runtime `AgentIdentity`, an `AuthenticatedUserPrincipal`, and a session client ID. The generated `ActionSpec` is marked authorization-required for declared idempotent/non-idempotent capabilities; `ToolExecutor` independently requires a trusted principal, an authority bound to a trusted identity registry, a one-shot grant and a provider operation ledger. The remaining gap is material: `authorization_grant_resolver` is still an injected callable, not a typed, cryptographically verified user-approval proof. The code comment states the required contract, but the kernel does not itself verify an action-bound consent object. A verified login/session is not consent.
- **W03/W09 — state, memory and keys:** encrypted file-backed storage and commit/recovery hooks exist, but key custody remains external. Cross-store atomicity, production KMS/HSM, rotation, revocation distribution, recovery and backup-restore qualification remain open.
- **W04 — agents and recovery:** qualification is checked at selection/result admission and the operational fabric is shared by the protected composition. The convenience dispatch path intentionally rejects protected dispatch without the canonical worker adapter. Sequential HYPERSYNTH execution and the absence of distributed leases/scheduling remain explicit limits.
- **W05/W12 — external effects and finance:** the provider ledger persists effect states and fences indeterminate outcomes. In strict receipt mode, the generic caller-supplied-digest reconciliation method deliberately refuses to resolve an operation; a provider-specific proof-backed reconciliation ceremony and external settlement/finality are still required.
- **W06/W07 — verification and calibration:** verifier attestations bind verdicts to task/assessment/execution evidence, but signatures establish issuer and binding, not semantic truth. Independent verifier operation, governance and trusted holdout datasets remain separate acceptance gates.
- **W08 — egress:** application-level allow-list/lease and connected-peer controls are present. They do not establish OS-level firewalling, authenticated DNS, universal redirect validation, control of arbitrary process sockets or physical radio enforcement.
- **W10/W11 — qualification and federation:** qualification and vote evidence can be persisted in SQLite configurations, but signed external reviewer governance, distributed consensus, membership reconfiguration and replicated payload/state are not established.

#### Next implementation gate — shared proof chain

1. Introduce a typed, signed user-approval statement bound to the canonical digest of the exact generated `ActionSpec`, execution ID, authenticated user principal/key version, runtime principal/key fingerprint, expiry and unique approval nonce. Verify it against a separately provisioned user-key trust authority; consume the nonce durably before issuing the existing one-shot `AuthorizationGrant`. No default resolver, inferred consent or automatic approval is permitted.
2. Carry the approval evidence digest through the immutable worker envelope and audit record, then prove that the same ActionGate/ToolExecutor/provider-ledger instances consume the grant before any provider callback. Add replay, changed-action, changed-principal, expired-key, revocation, restart and concurrent-consumption tests.
3. In the same integration wave, retain the W03/W09 commit-before-memory invariant, W04 recovery fencing, W05/W12 indeterminate-effect fencing, W06 independent-verifier binding, W08 pre-byte egress admission, and W10/W11 authority-epoch binding. Any concurrency change must preserve these checks at dispatch and result admission.
4. Re-run all six workflows on the resulting exact HEAD. This section records evidence and source findings; it does not mark W01–W12 production-complete.


### Concurrent source-level integration audit — 2026-12-25 (follow-up)

This audit was performed against the integration branch source after the exact-head CI refresh. It records source contracts, not claims of live deployment or independent external assurance.

#### W01/W02/W05 — user identity, action consent and provider dispatch

- `AuthenticatedUserPrincipal` is a typed projection of a verified gateway session. Its contract explicitly says it is not itself a signature, credential or authority token. It binds the gateway audience, POST session endpoint, client ID, challenge, request-body digest and validity interval.
- `WorkerExecutionEnvelope` already distinguishes the runtime principal, worker identity and user principal. It binds the canonical action digest and carries user key/session metadata. Its own contract explicitly says the envelope is not an authority token. It currently has no dedicated user-action-approval statement digest, approval nonce or approval-key revocation epoch.
- `AuthorizationAuthority` signs a canonical action fingerprint, execution ID, runtime principal ID/key fingerprint, expiry and one-shot nonce. Its signature is HMAC under the authority secret. This is a runtime grant, not proof that the end user approved the action.
- `HypersynthRuntime` still accepts an injected callable resolver. The authenticated user principal is checked before invoking it, but the callable's output type is checked only as `AuthorizationGrant`; the action-consent evidence is not a first-class input to the grant authority.
- `ToolExecutor` requires explicit effect classification, trusted runtime identity, authorization-required ActionSpec, grant, authority with trusted registry, execution ID, stable action ID and provider ledger for effectful capabilities. `ActionGate.authorize_and_execute` rechecks and atomically consumes the grant with identity admission before invoking the executor. This is a strong runtime gate, but it does not manufacture user consent.
- **Decision:** preserve the existing one-shot grant and atomic consume path. Add a separate signed user-action-approval object and verifier; never overload `AuthenticatedUserPrincipal` or `AuthorizationGrant` to mean consent. The approval must bind the canonical full ActionSpec digest, execution, user key/version, runtime principal/key fingerprint, audience, issued/expiry time and unique nonce. Persist approval nonce consumption/revocation in the authority's durable transaction before grant issuance. Add the approval digest to the worker envelope and audit record.

#### W03/W09 — state, memory and key lifecycle

- `StateJournal` is file-backed SQLite with WAL/FULL, append-only sequence/recovery checks and optional authenticated encryption. Encryption depends on externally supplied cipher/key lifecycle; this is not a KMS/HSM implementation.
- `SecureMemory` supports encrypted SQLite ciphertext persistence, but its key provider and key ID are caller-provided. A persisted ciphertext store is not equivalent to independently recoverable key custody.
- Keep the ordering invariant: verified state commit first, memory promotion second; recover a committed-but-unpromoted memory record from the journal. Do not claim cross-database atomicity unless an outbox/transaction protocol and crash tests prove it.
- **Decision:** next qualification must exercise crash at every boundary (before journal append, after journal commit, before memory promotion, during promotion, during key rotation and during restore), with the same stable key authority across process restart.

#### W04 — runtime, workers and recovery

- `AgentRuntime.start/heartbeat/require_online` call router/identity/clock dependencies outside the lifecycle lock and compare generation before publishing. `require_online` explicitly describes its result as a fresh status check, not an authorization lease.
- `RecoveryController` provides bounded concurrent admission and epoch fencing; the canonical protected plan path remains sequential. The current source does not establish distributed lease ownership or cross-node cancellation.
- **Decision:** keep plan execution sequential until every worker dispatch and result-admission path revalidates identity, qualification revision, action digest and Recovery epoch against the same canonical instances. Then test cancellation, lease expiry, worker replacement and revocation races before raising concurrency.

#### W05/W12 — provider effects and financial finality

- `ProviderOperationLedger` records prepared/dispatched/succeeded/not-applied/indeterminate and reconciled states. Strict receipt mode requires trusted provider receipts and can require verifier attestations. Generic caller-supplied digest reconciliation deliberately raises in strict mode rather than clearing uncertainty.
- **Decision:** implement provider-specific reconciliation as a proof bundle: signed provider status/effect receipt, operation/request digest, provider identity/key version, execution context and independent verifier attestation. Keep indeterminate operations fenced until this proof is accepted. Settlement/finality must remain a separate financial authority, not inferred from provider success.

#### W06/W07 — semantic verification and FINCH

- `VerifierAttestation` binds verifier identity/key version, task digest, assessment digest, execution, Recovery epoch, verdict and expiry. Signature validation proves trusted issuer and evidence binding; it does not prove that the verifier's semantic assessment is correct or independently operated.
- `FinchCalibration` seals one holdout evaluation per fitted model, rejects training/holdout evidence overlap and validates only when holdout Brier score improves on its baseline. This is a useful local statistical gate, not evidence that the holdout source is independent or representative.
- **Decision:** establish separate verifier operators, signed provenance and non-overlapping holdout custody; preserve raw, calibrated and rejected outcomes in the audit trail.

#### W08 — egress and transport

- `EgressPolicy.authorize_connected_peer` derives the peer from the actual connected socket and checks it against a supplied resolved-address snapshot. The source explicitly disclaims OS firewall enforcement and prevention of API bypass.
- **Decision:** all network-capable adapters must use one controlled transport that binds hostname, resolver snapshot, selected IP, TLS identity, redirect chain and connected peer before sending application bytes. Enforce a separate OS/platform egress policy; adapter checks alone are not a device-wide boundary.

#### W10/W11 — qualification and federation

- `FederationQuorum` evaluates signatures against one immutable membership epoch; `FederationVoteJournal` persists membership digests and votes and avoids running caller verifiers while caller-owned SQLite transactions are open. This is a durable local vote journal, not distributed consensus or replicated state.
- `SecureBootChain` requires an externally provisioned anchor and a measurement callback; absent a hardware-backed platform measurement adapter it is not hardware attestation.
- **Decision:** require signed reviewer/qualification evidence with key lifecycle and revocation, then separately qualify membership changes, quorum intersection, partitions, equivocation, node restart and replicated state. Hardware attestation needs a measured-boot adapter rooted in platform hardware.

#### Consolidated acceptance order (parallel workstreams, one proof chain)

1. W01/W02/W05: typed signed action approval → durable nonce/revocation check → existing one-shot grant → canonical Worker envelope → atomic ActionGate consumption → provider ledger.
2. W03/W09: durable state commit → recoverable memory promotion → external key custody and crash/restore/rotation tests.
3. W04/W10/W11: identity + qualification + epoch revalidation at dispatch/result admission; signed reviewer authority; federation partition/reconfiguration/replication tests.
4. W05/W12: provider-signed effect receipt + independent verifier + separate settlement finality; indeterminate remains fenced otherwise.
5. W06/W07: independently governed semantic verifier and sealed, provenance-backed holdout validation.
6. W08: single controlled transport plus OS-level egress enforcement and platform/radio controls.

No new runtime code was changed by this audit. The existing source gates remain fail-closed; implementation changes must land with adversarial regression tests and be evaluated on their exact resulting HEAD. W01–W12 remain partial until their external authorities and platform acceptance gates are demonstrated.


### Concurrent integration cycle verification — 2026-12-25 (exact HEAD closure)

This follow-up closes the previously pending CI observation and rechecks the cross-workstream acceptance gates. It does not represent a runtime implementation commit.

#### Exact-head CI

- PR #213 HEAD: `0c091def6d3861eae5d211475da42b0d66588ef1`.
- All six workflows for this exact commit completed successfully: NORYX7 tests, NORYX7 Core Verification, NORYX7 Source Secrecy, NORYX7 Runner Smoke, NORYX7 JARVIS Polyglot Verification, and NORYX7 Foundation Verification.
- Foundation Verification's final job completed successfully, including the previously pending `Verify NORYX Browser` step. Its earlier `in_progress` state is superseded.
- This is a 6/6 CI result for the exact documented HEAD. It is not a claim that external KMS/HSM, OS egress, provider, settlement, independent-verifier, hardware-attestation or distributed-federation authorities are deployed.
- PR #213 remains open, draft and unmerged, based on `main` at `7d900bc75843ea968aa5886d251dbfac83a5d93c`. No write was made to `main` or to `architecture-freeze-2026-09-06`.

#### Consolidated concurrent status

| Segment | Source-level foundation | Remaining acceptance gate |
|---|---|---|
| W01 Identity | Distinct runtime and user principals; durable agent-grant nonce consumption and identity revocation tombstones in SQLite. | Separate user-approval trust authority, durable approval replay/revocation and external key governance. |
| W02 Worker | Canonical worker adapter and immutable envelope bind task, execution, runtime identity, worker, qualification, recovery epoch, action digest and user-session claims. | Add a first-class approval-evidence digest and verify the binding at dispatch and result admission. |
| W03 State/Memory | WAL/FULL journal, commit-before-memory ordering and recoverable committed-but-unpromoted memory state. | Cross-store crash protocol, restore/rotation tests and independently recoverable key custody. |
| W04 Recovery | Recovery epoch fencing, shared protected fabric and guarded sequential execution. | Distributed leases, cancellation and uniform identity/qualification/epoch revalidation before dispatch and result acceptance. |
| W05 Provider | Durable provider operation ledger, stable operation IDs, signed receipt support and strict indeterminate-state fencing. | Provider-specific proof-bundle reconciliation integrated with the canonical worker and external provider authority. |
| W06 Verification | Signed verifier attestations bind task, assessment, execution, recovery epoch and verdict. | Independent operator, trusted source provenance and semantic verifier qualification. |
| W07 FINCH | Holdout separation and local calibration acceptance checks. | Independent holdout custody, provenance, representativeness and drift governance. |
| W08 Egress | Application policy checks the actual connected peer against a frozen resolution snapshot; unsafe direct research/provider paths are constrained. | Single controlled transport, TLS/redirect/DNS binding, OS-level egress enforcement and platform/radio controls. |
| W09 Keys | Encrypted persistence and caller-supplied key-provider boundaries. | KMS/HSM, key rotation/revocation, backup and disaster recovery qualification. |
| W10 Qualification | Local qualification snapshots and fail-closed dispatch checks. | Signed external reviewer authority and independently governed qualification lifecycle. |
| W11 Federation | Membership epoch/digest, durable local vote journal and guarded verifier transaction boundaries. | Distributed consensus, partition/reconfiguration/equivocation testing and replicated state. |
| W12 Financial Integrity | Provider operation identity, append-only effect history and receipt/attestation binding. | Separate settlement authority, reconciliation finality and independently auditable financial records. |

#### Integration decisions retained for the next implementation wave

1. Do not equate `AuthenticatedUserPrincipal`, `AuthorizationGrant` and user consent. Add a distinct signed action-approval object whose statement binds the canonical full `ActionSpec` digest, execution ID, user principal/key version, runtime principal/key fingerprint, audience, validity interval and unique nonce.
2. Verify approval against a separately provisioned user-key trust store; persist nonce consumption/revocation before issuing the existing one-shot grant. A resolver callback alone is not proof unless its approval evidence and trust decision are explicit and verifiable.
3. Add the approval digest to the immutable worker envelope and audit record. Preserve the existing canonical ActionGate/ToolExecutor/provider-ledger chain; no alternate provider dispatch path.
4. Keep W03/W09 commit and key lifecycle gates, W04 recovery fencing, W05/W12 receipt and settlement separation, W06/W07 verifier independence, W08 pre-byte egress checks, and W10/W11 epoch/authority constraints active in the same integration tests.
5. Keep protected execution sequential until dispatch and result admission prove consistent identity, qualification revision, action digest and recovery epoch across the same canonical instances.
6. Treat the six passing workflows as CI evidence for this exact source revision only. Every subsequent commit must be evaluated on its own exact HEAD.

No runtime source or test file was modified in this follow-up. This entry records the exact 6/6 closure and consolidated implementation gates; W01–W12 remain partial and are not represented as production-complete.



### Concurrent continuation — exact source HEAD 2026-12-25

This entry continues the W01–W12 audit from the preceding cycle. The source branch advanced by one documentation-only commit after `0c091def6d3861eae5d211475da42b0d66588ef1`; the current PR head at inspection was `95e7619c4fe84f88e010c102b08876bc9d775e0b`. Comparing these two commits confirms that the intervening change modified only this operations inventory, with no runtime or test-source changes.

#### Exact-head CI observation

- Queried GitHub Actions for the exact source HEAD `95e7619c4fe84f88e010c102b08876bc9d775e0b`.
- All six associated workflows completed with conclusion `success`: NORYX7 tests, NORYX7 Core Verification, NORYX7 Source Secrecy, NORYX7 Runner Smoke, NORYX7 JARVIS Polyglot Verification and NORYX7 Foundation Verification.
- This is a 6/6 workflow result for that exact HEAD. No test-count total is asserted in this entry.
- PR #213 remained open, draft and unmerged, based on `7d900bc75843ea968aa5886d251dbfac83a5d93c`. The frozen architecture baseline remains outside the write target.

#### Updated W01/W02 authorization-to-worker source audit

- `HypersynthRuntime.run` now calls the injected `authorization_grant_resolver` with the exact `ActionSpec`, authenticated runtime principal and `AuthenticatedUserPrincipal`. Resolver exceptions fail closed as `authorization_approval_failed`; a missing or wrong-type result fails closed as `authorization_grant_missing_or_invalid`.
- The source comment explicitly states that a verified user session is identity context, not action consent, and that the resolver must independently validate approval for the exact action, execution and runtime principal before issuing the one-shot grant.
- This is a meaningful integration seam: the resolver is no longer called with only an action or an unbound session. However, the runtime contract still accepts an arbitrary injected callable and validates its returned value as `AuthorizationGrant`; it does not itself require a typed signed approval statement, a separately verifiable approval digest, or durable approval-nonce consumption.
- `WorkerExecutionEnvelope` binds `action_spec_digest` and the distinct user-session fields (principal, key ID/version, challenge, client ID, request-body digest, audience, method, target and validity interval). It has no first-class approval-statement digest, approval nonce or approval-key revocation epoch. Its own contract correctly says the envelope is not an authority token.
- **Decision:** preserve the resolver seam and one-shot grant/ActionGate flow. The next code gate is to make the approval evidence a typed, immutable contract, validate its signature and user-key status through an explicit trust authority, persist replay consumption before grant issuance, and bind its digest into the worker envelope and audit. Do not silently treat the resolver's callable return as proof of approval.

#### Concurrent W01–W12 status refresh

| Segment | Verified local foundation | Remaining gate |
|---|---|---|
| W01 Identity | Distinct runtime/user principals; durable grant replay and identity-revocation state. | Typed signed action approval, durable approval nonce/revocation, external key governance. |
| W02 Worker | Canonical envelope binds action digest, worker/runtime identities, qualification, recovery epoch and session claims. | Approval digest and proof validation at dispatch and result admission. |
| W03 State/Memory | WAL/FULL journal, commit-before-memory ordering, recovery of committed-but-unpromoted memory. | Cross-store crash protocol and key rotation/restore qualification. |
| W04 Recovery | Recovery epoch fencing, shared protected fabric and sequential protected plan path. | Distributed leases/cancellation and complete revalidation on every dispatch/result path. |
| W05 Provider | Stable operation IDs, persistent operation ledger, signed-receipt support and indeterminate-state fencing. | Provider-specific signed proof-bundle reconciliation integrated with canonical dispatch. |
| W06 Verification | Typed verifier attestations bind task/assessment/execution/recovery evidence. | Independent verifier operation, source provenance and semantic qualification. |
| W07 FINCH | Holdout separation and local calibration acceptance checks. | Independent holdout custody, representativeness and drift governance. |
| W08 Egress | Application-level connected-peer admission and constrained direct research/provider paths. | One controlled transport, TLS/redirect/DNS binding and OS/platform egress enforcement. |
| W09 Keys | Encrypted persistence with externally supplied key-provider boundary. | KMS/HSM, rotation, revocation, backup and disaster recovery. |
| W10 Qualification | Local qualification lifecycle and fail-closed dispatch checks. | Signed external reviewer authority and independently governed lifecycle. |
| W11 Federation | Membership epoch/digest and durable local vote journal. | Distributed consensus, partition/reconfiguration/equivocation and replicated state. |
| W12 Financial Integrity | Provider operation identity, append-only effect history and receipt/attestation hooks. | Separate settlement authority, finality and independently auditable financial records. |

#### Next integrated acceptance cycle

1. W01/W02/W05: typed signed approval → trusted user-key/revocation verification → durable nonce consumption → existing one-shot grant → envelope approval digest → ActionGate atomic consumption → provider ledger.
2. W03/W09: inject crash tests at every state-journal/memory-promotion boundary and key rotation/restore boundary; prove recovery from persisted evidence without assuming cross-database atomicity.
3. W04/W10/W11: bind identity, exact qualification revision, action digest and recovery epoch at both dispatch and result admission; keep the protected path sequential until cancellation and lease races are proven.
4. W05/W12/W06: reconcile indeterminate provider operations only from a signed provider proof bundle plus independent verifier evidence; keep settlement/finality separate from provider success.
5. W07: qualify calibration only with independently custodied holdout provenance and drift controls.
6. W08: make all network-capable adapters use a single controlled transport and separately enforce platform/OS egress policy.
7. Re-run all six workflows on the exact new HEAD created by this inventory update. The 6/6 result above applies only to `95e7619c4fe84f88e010c102b08876bc9d775e0b`.

No runtime source or test file was changed in this cycle. This is a source-backed continuation and updated acceptance map, not a declaration that W01–W12 are production-complete.



### Second concurrent source pass — W03/W05/W07/W08/W09/W10/W11/W12

This pass inspected the current implementations on the integration branch, not merely the previous inventory. The following are source-level findings, not claims of external deployment.

- **W03 — StateJournal:** SQLite-backed journal exposes recovery from persisted commits. Its existence does not establish atomicity with a separate memory store or a provider's external side effect. Acceptance remains crash injection across journal commit, memory promotion, acknowledgement and restore; recovery must be deterministic and idempotent.
- **W05/W06/W12 — Provider proof:** `ProviderEffectReceipt` and `ProviderReceiptTrustStore.verify` provide typed, key-versioned signed receipt verification. `ProviderEffectProofBundle` composes provider receipt evidence with verifier assessment. This is stronger than accepting caller-supplied result digests, but the proof still depends on trust-store provisioning, provider key lifecycle, independent verifier governance and exact binding to the ledger's operation/request digest. A signed receipt proves what its issuer asserted, not economic settlement finality.
- **W07 — FINCH:** `FINCHScoreCalibrator.evaluate` evaluates supplied holdout samples against calibration bands. The algorithm cannot independently prove custody or independence of the supplied dataset. Holdout provenance must be authenticated outside the fitting process; drift and dataset representativeness remain governance gates.
- **W08 — Egress:** `EgressPolicy.authorize_connected_peer` validates the connected peer against an admitted request snapshot. This does not control arbitrary sockets opened outside the adapter, nor does it by itself bind DNS resolution, TLS peer identity, redirect hops and application bytes in a single transport authority. OS/platform enforcement remains a separate gate.
- **W09 — Key lifecycle:** `KeyLifecycle` exposes versioned key records and rotate/revoke/revoke-version operations behind an `ExternalKeyBoundary`. This is a key lifecycle abstraction, not evidence that a production KMS/HSM, independent key ceremony, backup escrow or disaster-recovery path is deployed. Key material must not be assumed recoverable merely because metadata is journaled.
- **W10 — Qualification:** `SkillQualificationRegistry` provides local qualification records and revision/evidence binding. An approved local record is not an external accreditation; production qualification needs signed authority provenance, revocation distribution and policy for requalification.
- **W11 — Federation:** `FederationQuorum.evaluate` computes a quorum over the supplied membership/votes. The local calculation and durable vote journal are not, by themselves, a distributed consensus protocol. Network partitions, equivocation, membership transition, replicated log agreement and crash/rejoin behavior remain unproven.
- **W01/W02 — Approval path:** HYPERSYNTH's resolver now receives the exact action and both principal contexts, but approval evidence is still a resolver responsibility rather than a first-class typed proof validated by the runtime. Worker envelope binds the action digest and session claims, but not a dedicated approval digest/nonce/revocation epoch. Keep external effects fail-closed until this contract is integrated.

#### Exact-head CI snapshot before this inventory append

For `f6dbc014af15fb116d3cf301cf16ae57b7d92f7b`, GitHub Actions reported:
- NORYX7 Source Secrecy — success
- NORYX7 Runner Smoke — success
- NORYX7 JARVIS Polyglot Verification — success
- NORYX7 tests — success
- NORYX7 Core Verification — success
- NORYX7 Foundation Verification — pending (no job records returned at the time of inspection)

This is **5 successful workflows plus 1 pending**, not 6/6. A subsequent documentation commit necessarily receives a new HEAD and must be checked independently.

#### Cross-segment acceptance invariants

1. A session principal is identity context, never action consent.
2. An approval proof must bind canonical action digest, execution ID, authenticated user/key version, runtime principal/key fingerprint, audience, expiry and unique nonce.
3. Approval nonce consumption and revocation checks must be durable and linearized before a one-shot runtime grant can authorize an effect.
4. Worker dispatch and result admission must revalidate action, identity, qualification revision and recovery epoch; an envelope is evidence binding, not authority.
5. Provider success, independent verification, state commit and financial settlement are distinct states; no later state may be inferred from an earlier one.
6. Every external network operation must traverse the same controlled egress boundary; application policy alone is not an OS firewall.
7. Federation and key lifecycle must be qualified against independently operated authorities before claims of distributed trust or hardware-backed security.

No runtime source or test source was modified in this pass. The purpose of this append is to make the cross-workstream acceptance conditions source-grounded and prevent local implementation primitives from being mistaken for external trust or deployment guarantees.


### Third concurrent source pass — W01/W02/W03/W05/W08/W09/W10/W12 (2026-12-25)

This pass re-opened the live integration-branch source for the approval, worker, Recovery, provider-ledger, offline-reconciliation and memory boundaries. It corrects stale assumptions and separates implemented wiring from the remaining proof obligations.

- **W01/W02 — canonical grant transport is present.** HYPERSYNTH classifies capability metadata with effect class `idempotent` or `non_idempotent` as requiring authorization. Before worker dispatch it requires an approval resolver, a well-formed authenticated agent principal, an authenticated user principal and a session client ID; it passes the exact generated `ActionSpec` and both principal contexts to the resolver and rejects a missing or malformed `AuthorizationGrant`. `CanonicalWorkerAdapter` forwards that grant to `ToolExecutor.execute`; the provider path then uses `ActionGate.authorize_and_execute`. `AuthorizationAuthority.consume_and_execute` persists the grant nonce with trusted-identity admission through the identity registry transaction, then releases the registry/authority locks before invoking provider code. This is real grant transport and one-shot admission, not merely a missing worker parameter.
- **W01/W02 — typed approval evidence is still absent at the runtime boundary.** The resolver remains a caller-supplied authority. Runtime code does not independently validate a first-class signed approval object binding the exact canonical action digest, execution ID, authenticated user/key version, runtime principal/key fingerprint, audience, expiry, unique nonce and revocation/version context. A session principal is not consent. Keep effectful operations fail-closed when the resolver cannot establish this proof; do not synthesize grants from session authentication.
- **W02/W05/W12 — Recovery and provider I/O are still coupled.** The canonical worker wraps `ToolExecutor.execute` in `RecoveryController.run_if_normal`. For SQLite-backed Recovery, that method owns a `BEGIN IMMEDIATE` transaction until the guarded callback returns. Because the callback can perform provider I/O, a slow or stalled provider can hold the durable Recovery write lock. This prevents a Recovery transition from interleaving, but does not make the remote effect atomic with SQLite and can delay incident transitions. The safe replacement remains a durable bounded operation-admission lease with execution/action/provider-operation binding, Recovery epoch fencing, transition drain/expiry and no blind replay of indeterminate effects. Do not move provider I/O outside the guard without that protocol.
- **W05/W12 — strict receipt verification has a compare-and-commit shape.** `finish_with_provider_receipt` reads the operation snapshot, verifies provider and optional independent-verifier envelopes outside the ledger lock, rereads execution/Recovery context, then enters `BEGIN IMMEDIATE` and rejects if the operation snapshot changed before persisting receipt and terminal state. Remaining acceptance work: prove the Recovery context cannot advance between the final context confirmation and ledger commit, or explicitly define the permitted ordering; add cross-process receipt/revocation/epoch race tests. A signed provider assertion still does not establish settlement finality.
- **W03/W06 — offline reconciliation is now outside the broad runtime lock for state snapshots and queue decryption.** It fences lifecycle changes, reads the canonical StateStore and prepared queue outside the runtime lock, checks StateStore version and queue identity, then reacquires the runtime lock before applying reconciliation. This reduces callback/lock inversion risk. It remains a multi-store protocol: StateStore and queue do not share one atomic transaction. Add adversarial tests for an independently concurrent StateStore commit and queue mutation at the final validation/apply boundary, plus crash/restart idempotence.
- **W03/W09 — memory ordering remains commit-first.** Runtime commits authoritative state before publishing the memory batch; a memory failure is audited and cannot falsify the state commit. Recovery must rebuild only from committed journal evidence. Persistent encrypted storage remains configuration-dependent, with external key custody/recovery/rotation/revocation still outside the local SQLite guarantee.
- **W08/W09/W10/W11 — platform trust remains a separate deployment gate.** Connected-peer validation is not universal socket control; key lifecycle interfaces are not an attested KMS/HSM; qualification records are not an external accreditation authority; local quorum/vote journaling is not distributed consensus. These boundaries remain explicit in the security posture and must not be upgraded by naming alone.

#### Exact-head verification — `e0b91ec70f1fb8eaa73aef7593992ad2153fdb84`

The six GitHub Actions workflows associated with this exact PR HEAD completed with conclusion `success`:
- NORYX7 tests
- NORYX7 Core Verification
- NORYX7 Foundation Verification (Python compile, complete pytest step and NORYX Browser verification all succeeded)
- NORYX7 JARVIS Polyglot Verification (Python, Rust and Go jobs succeeded)
- NORYX7 Source Secrecy
- NORYX7 Runner Smoke

This establishes the repository's configured CI gate on this exact commit. It does not establish hardware-backed attestation, external KMS deployment, OS-level egress enforcement, distributed consensus, provider settlement finality or production readiness.

#### Required next acceptance wave

1. Introduce a typed approval-proof contract and durable nonce/revocation admission; bind the proof to the exact generated action and worker envelope, and prove that missing, altered, expired, replayed or revoked approvals produce zero provider calls.
2. Replace the durable Recovery transaction spanning provider I/O with bounded durable leases and epoch fencing; test crash-after-effect, stale lease holder, recovery transition races and cross-process reclamation.
3. Add deterministic concurrency/crash tests for offline StateStore/queue reconciliation and state-commit-to-memory publication.
4. Close the provider receipt final-context/ledger-commit race with a shared transactional fence or a precisely specified safe ordering.
5. Re-run all six workflows on the exact code HEAD after any implementation change; keep `main` and `architecture-freeze-2026-09-06` unchanged.

No runtime source or test source was modified in this source-review pass. This entry records verified wiring, residual concurrency boundaries and the next implementation gates; it does not mark W01–W12 complete.


### Fourth concurrent implementation pass — W01/W02/W03/W05/W08/W09/W10/W11/W12 (2026-12-25)

#### W03 — close the StateStore/offline-outbox reconciliation race

Source review found that the final StateStore.version comparison and the queue's SQLite reconciliation transaction were individually protected but not mutually exclusive. A new StateStore commit could land after the last version read and before the queue promoted/discarded the prepared rows, leaving the decision based on a stale commit snapshot.

The integration branch now adds:
- StateStore._run_if_version(expected_version, operation), a private bounded guard that holds the StateStore lock across the final version comparison and the supplied internal reconciliation operation.
- OfflineRuntime.reconcile_with_state() now performs the final prepared-queue snapshot check under its lifecycle fence, then invokes queue reconciliation through that StateStore version guard. A stale version is mapped to OfflineConflictError and fails closed.
- The lock order for this path is StateStore → queue. The callback is restricted to the internal bounded queue reconciliation; it must not re-enter StateStore or perform provider/network I/O.
- Two regression tests prove that a concurrent commit cannot pass the version guard while reconciliation is active, and that stale snapshots are rejected without invoking the operation.

Code commits:
- 99d79318397d15666516a145063f9c78a335ec1d — StateStore version guard.
- 0147ba2c0edd0dee577d325a52cbf3b82896da13 — offline reconciliation uses the guard.
- 76f3308b39dbce9c06f372bbc88a9473568e339c — concurrency and stale-version tests.

This narrows the concurrent StateStore-commit window. It does not create one distributed transaction spanning StateStore and the outbox, nor does it remove crash-recovery/idempotence requirements across the two SQLite stores.

#### W01/W02 — distinguish identity-bound grant admission from human approval evidence

- AuthorizationAuthority signs grants bound to the exact canonical ActionSpec fingerprint, execution ID, runtime principal ID/key fingerprint, nonce and expiry.
- When backed by SQLite IdentityRegistry, grant nonce consumption is persisted in the same BEGIN IMMEDIATE transaction as trusted-identity admission. A second registry instance/process cannot reuse a consumed nonce; in-memory registry mode remains process-local.
- Hypersynth.run() does not equate an authenticated user session with consent. It requires a separately injected authorization_grant_resolver for effectful provider capabilities and passes the exact generated ActionSpec, authenticated runtime principal and authenticated user principal to that resolver.
- The unresolved authority boundary is the resolver itself: runtime does not validate a first-class user-signed approval artifact with action digest, execution/audience, principal/key version, challenge/nonce, expiry and revocation semantics. Keep the resolver fail-closed; do not infer consent from session authentication or automatically issue grants.

#### W02/W05/W12 — Recovery transaction and provider receipt ordering

- Durable RecoveryController.run_if_normal() still holds SQLite BEGIN IMMEDIATE across the guarded operation. The canonical worker can invoke provider I/O inside this callback. This preserves serialization against Recovery transitions but can hold the durable write lock across a slow provider call; it does not make the remote side effect atomic with local SQLite.
- Strict provider receipt verification re-reads Recovery execution context before the ledger transaction and compare-checks the exact operation snapshot under the ledger write lock. Recovery and provider ledger are separate stores, so the final context check is not transactionally atomic with the ledger commit. Do not claim that epoch advancement and receipt commit are globally linearized.
- Durable bounded operation leases and fencing remain the correct replacement: short admission transaction, execution/action/provider-operation binding, epoch fencing, transition drain/expiry, and no replay of indeterminate effects without authoritative reconciliation.

#### W08/W09/W10/W11 — platform and federation boundaries retained

- Application egress policy is not a universal OS socket/firewall/radio boundary.
- Encrypted SQLite storage is only as recoverable as the externally supplied key authority; local storage does not create KMS/HSM custody.
- Qualification and identity registries are local/durable where configured, but federated authority and signed lifecycle publication remain separate requirements.
- Fixed-epoch signed vote journaling is not membership-reconfigurable distributed consensus or replicated state.

#### Exact code-head verification — 76f3308b39dbce9c06f372bbc88a9473568e339c

Observed on this exact code HEAD:
- NORYX7 Tests: 1,900 passed, 37 subtests passed.
- Core Verification: 1,900 passed, 37 subtests passed.
- JARVIS Polyglot: Python, Rust and Go jobs passed.
- Source Secrecy: passed.
- Runner Smoke: passed.
- Foundation Verification: Python compile and complete pytest steps passed; NORYX Browser verification was still running at the latest observation. No Foundation overall pass is claimed here.

The six-workflow gate must be checked again on the final PR HEAD after this inventory update. No production-readiness or cross-store atomicity claim is made.



### Fifth concurrent implementation pass — W02/W04/W05/W06/W07/W08/W09/W11/W12 (2026-12-25)

#### W02/W04 — connect bounded recovery admission to the canonical worker adapter

The worker adapter now selects the recovery boundary according to the guarantees actually available:

- An exact in-memory `RecoveryController` may use `run_concurrent_if_normal` for non-envelope worker execution. The controller counts active operations under its condition lock; transitions fence new admissions and wait for admitted operations to drain before changing state/epoch.
- Durable SQLite Recovery continues to use `run_if_normal`; this preserves the existing cross-controller/process SQLite write fence. No process-local counter is treated as a durable lease.
- Strict `WorkerExecutionEnvelope` execution remains on `run_if_normal`, including the ToolExecutor/capability path. This preserves the stricter serialized admission contract and its existing epoch-validation expectations.
- Foreign/test recovery adapters retain their established `run_if_normal` interface. The adapter does not assume that an arbitrary object implements the new concurrency API.
- The worker-level regression tests cover bounded in-memory admission and the durable serialized path. An initial CI run exposed three failures in compatibility, strict-envelope fencing and test-thread error capture; those failures were corrected rather than waived.

Code commits:
- `b5c5badb0480d3a9625d142ea7f22ebd30194fe6` — preserve strict serialized worker recovery boundary and adapter compatibility.
- `6e89ca790b85505c71a0659172e85aba36aec71b` — correct the concurrency regression test's thread error capture.
- `21bb6515d74257d91070a96c6145991c1830d70b` — keep strict envelope capability execution serialized as well as direct-agent execution.

This is a worker-boundary admission improvement, not yet parallel execution of HYPERSYNTH plan steps. The canonical HYPERSYNTH plan loop still dispatches its assignments sequentially; AgentCoordinator is not substituted into that loop. The strict protected envelope profile remains serialized until a durable lease/fencing protocol can replace the long-lived SQLite transaction without weakening incident ordering.

#### W05/W12 — provider and Recovery ordering remains an explicit open gate

Source review confirms that `ResilientProviderExecutor` snapshots and rechecks the Recovery epoch around provider dispatch. In the canonical strict worker path, the outer worker Recovery guard fences the full ToolExecutor/provider call. The durable guard still owns a SQLite `BEGIN IMMEDIATE` transaction while that callback runs, so a slow provider can delay Recovery transitions. The provider's remote effect and local ledger commit remain separate systems; no atomicity or settlement-finality claim is made.

The next safe replacement remains a durable bounded operation-admission lease with:
- execution ID, exact action digest, provider operation ID and Recovery epoch binding;
- short admission/closure transactions, with provider I/O outside the SQLite write transaction;
- transition semantics that stop new leases, drain or expire existing leases and advance the epoch before reopening;
- stale-worker fencing at result/receipt admission; and
- no replay of an indeterminate provider operation merely because a lease expired.

#### W01/W03/W06/W07/W08/W09/W10/W11 — parallel acceptance obligations retained

- W01: a first-class user-signed approval artifact and durable replay/revocation semantics remain missing at the runtime boundary; authenticated session identity is not consent.
- W03: StateStore/offline queue reconciliation now has a StateStore version fence, but the two stores still do not share one crash-atomic transaction.
- W06: result-shape and identity checks do not yet constitute independent semantic proof.
- W07: FINCH holdout separation/calibration logic does not establish a trusted external dataset or real-world calibration.
- W08: application egress policy is not OS firewall, universal socket, DNS pinning or physical radio enforcement.
- W09: external KMS/HSM custody, attested key lifecycle, rotation, revocation and recovery remain open.
- W10/W11: local qualification/identity registries and fixed-epoch vote journaling are not federated accreditation or membership-reconfigurable distributed consensus.
- W12: signed provider receipts and independent verifier attestations still require a cross-store Recovery/ledger ordering proof and provider-specific settlement semantics.

#### Exact-head verification — `21bb6515d74257d91070a96c6145991c1830d70b`

Observed on this exact PR HEAD:
- NORYX7 Tests: **1,902 passed, 37 subtests passed**.
- Core Verification: **1,902 passed, 37 subtests passed**.
- JARVIS Polyglot: Python, Rust and Go jobs passed.
- Source Secrecy: passed.
- Runner Smoke: passed.
- Foundation Verification: still pending with no jobs returned by the Actions API at the latest observation; no Foundation pass is claimed.

The preceding code HEAD `6e89ca790b85505c71a0659172e85aba36aec71b` also passed NORYX7 Tests and Core Verification with 1,902 passed and 37 subtests; its Foundation workflow was still in progress at the last observation. Results are not transferred between HEADs.

PR #213 remains open, draft and unmerged. `main` and `architecture-freeze-2026-09-06` remain untouched. This entry does not mark W01–W12 complete or claim production readiness.

### Sixth concurrent implementation pass — risk provenance continuity (2026-12-25)

- Cross-workstream audit of W02/W06 found that the canonical HYPERSYNTH → UIF assessment constructor replaced the incoming task risk classification with the literal `normal`.
- The action security boundary already rejects unsupported/high-risk actions before execution, but the UIF evidence record could still mislabel an allowed `sensitive` task as `normal`. That weakened risk provenance across planning, execution and verification, even though it did not bypass the earlier action gate.
- Corrected `core/hypersynth.py` so `DomainAssessment.risk_level` receives the exact validated `routed_task.risk_class`.
- Added an end-to-end regression in `tests/test_hypersynth_universal_intelligence_integration.py`: a sensitive task completes only as uncommitted without signed independent verification, and its UIF assessment retains `sensitive`.
- Code commit: `721cf0283b473e139d3b0203d2bab79807d89213`.
- Regression-test commit: `0028aca9a0f8f1a961a3a48bcdb167673f372736`.
- The preceding exact HEAD `195189ebef6242cfd3272e5ceb6970170af94dc6` passed all six workflows, including Foundation/NORYX Browser. Those results do not cover this new code/test change; fresh CI is required.
- Scope is intentionally narrow: this preserves risk provenance but does not alter the SecurityBoundary allow-list, make sensitive tasks independently verified, or grant commit eligibility. Signed independent verifier evidence remains mandatory for trusted commit.
- Remaining concurrent gates are unchanged: durable Recovery concurrency remains serialized until cross-process leases/fencing are safe; user approval remains distinct from authenticated session identity; provider receipt/ledger and StateJournal remain separate stores; offline reconciliation is version-fenced but not a distributed transaction; OS-level egress, external key custody and reconfigurable federation consensus remain unproven.
### Seventh concurrent implementation pass — monotonic risk provenance at UIF boundary (2026-12-25)

- Cross-workstream audit of W02/W06 found that `UniversalIntelligenceFabric.assess()` derived its `high_risk` decision only from `DomainAssessment.risk_level`, not from the originating `TaskSpec.risk_class`.
- A caller could therefore submit a `high` task with a `normal` assessment. With a valid signed independent-verifier attestation, the old calculation could mark that UIF result commit-eligible because the assessment had downgraded the task's risk.
- UIF now uses the same supported risk vocabulary as `VerificationEngine`: `normal`, `sensitive`, `high`. Unknown labels (including `critical`, which is not an admitted runtime risk class) fail closed.
- Every assessment must be at least as restrictive as the task risk. Lower assessment risk is rejected before the independent-verifier callback; a higher assessment risk escalates the effective risk and blocks trusted commit when it reaches `high`.
- `effective_risk` is now included in successful UIF metadata. Specialist routing rejects unsupported task risk labels and routes `high` tasks to the independent-verification budget.
- Added regressions for `sensitive` and `high` task downgrade attempts, risk escalation, and unsupported `critical` labels. The downgrade test also asserts the independent-verifier provider is not called.
- Code commit: `68ba7e54db837cddf2ff6221c243d1d9bae06c27`; risk ordering frozen with `MappingProxyType` in `a676005aa377f78f81b031464d1cb96dddacff07`, with immutability regression in `27e851a7d20f228a88e062a86270ca2e3b77e1cf`.
- Initial regression tests: `7859e0ea52f5dd6b5f5c41f5785e9e2fb0906a55`; an intermediate trust-store fixture was corrected in `15ddaf3d7a2a3777e73c9acf71e486bbde4edae6`, then replaced with a valid legacy-verifier fixture in `29c87f8b71fe658b96516c08dc3baa0e0c11fe22` so the regression asserts the provider is not invoked without requiring an empty trust store.
- This hardens UIF risk monotonicity; it does not make `high` task execution permissible, alter SecurityBoundary policy, or substitute an approval grant for independent verification.
- CI from the previous exact HEAD `a584ec2f35ec024a50a6dbd7c0d3fd151dcfb395` passed 6/6. That result does not cover this pass; fresh CI on the new HEAD is required.


### Eighth concurrent source and test pass — W01/W02/W04/W05/W08/W09/W11/W12 (2026-12-26)

#### W02/W04 — durable lease regression and bounded scope

- CI on the preceding code HEAD `a69ed9e0eea5c10388341200845278578560848c` exposed one test failure: `test_expired_lease_blocks_reacquisition_until_independent_reconciliation` expected reconciliation to reject a missing verifier, but its shared `setup_store()` helper had already configured a verifier.
- Corrected the test to create a second `DurableExecutionLeaseStore` instance with no verifier, assert that reconciliation fails closed, then use a separately configured test reviewer to prove the accepted transition. Test-only commit: `965c1fe0ccef91d6bfdd90f044a4ec0206ac6f36`.
- The new lease store remains an admission primitive, not a dispatch integration. It is not yet consumed by `CanonicalWorkerAdapter` or provider adapters, and the remote provider does not yet enforce its fencing token. No stale-worker prevention claim is made for external effects.
- Exact-HEAD CI for `965c1fe0ccef91d6bfdd90f044a4ec0206ac6f36` was still running at this review snapshot: Runner Smoke and Source Secrecy passed; NORYX7 tests, Core Verification, JARVIS Polyglot and Foundation Verification remained in progress. No full pass count is claimed.

#### W01 — gateway proof authority remains unbound in the application composition

- `gateway/principal_proof.py` provides durable challenge and Ed25519 verification primitives, but `web/app.py:get_gateway()` constructs `NoryxGateway` without injecting a `PrincipalProofAuthority`.
- The HTTP challenge endpoint therefore reports authority unavailable unless a different composition path supplies it; the session endpoint still accepts the configured bootstrap-token route when no proof headers are present.
- This is not a cryptographic primitive defect. It is an application composition and deployment-profile gap. Do not silently remove bootstrap compatibility or claim proof-bound authentication is active until an authority-controlled enrollment/key-store configuration and an explicit protected-profile policy exist.
- Android `NoryxGatewayClient` accepts a `PrincipalProofSigner` abstraction and fails closed when proof is required but absent. The application still has no concrete authority-enrolled signer wired into its activity composition. Hardware-backed Ed25519 support is not assumed.

#### W05/W12 — provider ledger and lease are distinct control planes

- `ProviderOperationLedger.finish_with_provider_receipt()` supports strict provider receipt verification and optional independent verifier attestations when its strict policy and trust stores are configured.
- The ledger is still optional and not universally wired across all provider entrypoints. Its SQLite transaction cannot atomically commit with Recovery's separate database/state transition. A signed receipt or verifier attestation does not prove external financial settlement finality.
- The durable execution lease and provider ledger are not yet one transaction or one provider-enforced fencing protocol. Keep indeterminate operations blocked pending authoritative reconciliation.

#### W08 — connected-peer proof is conditional on resolver provenance

- `EgressPolicy.authorize_connected_peer()` reads the actual socket peer with `getpeername()` and checks membership in a supplied resolver snapshot before applying the application allow-list.
- The method explicitly relies on the connector to supply a trusted resolver snapshot; the method itself does not authenticate that snapshot or prevent callers from bypassing the policy API. It is not universal socket interception, DNS pinning across all transports, an OS firewall or physical radio control.
- Next acceptance test should bind resolver output, connection attempt and peer identity to one typed resolver/connector result, then exercise redirect, reconnect and rebinding races. Do not add a caller-supplied hostname/IP comparison and label it trusted resolution.

#### W03/W09/W10/W11 — retained external trust boundaries

- Persistent encrypted memory and StateJournal remain dependent on externally supplied key custody; local SQLite persistence is not KMS/HSM attestation, key recovery or revocation propagation.
- Skill qualification remains a local registry and does not become an independently governed accreditation authority by passing dispatch tests.
- Federation vote journaling remains local durable evidence for fixed membership epochs, not reconfigurable distributed consensus or replicated state.

#### Next parallel acceptance gates

1. Define and inject the authority-controlled gateway enrollment/key-store profile; explicitly test that production protected mode rejects bootstrap fallback.
2. Implement and inject an Android signer only after the key enrollment and platform keystore contract is specified and tested.
3. Connect durable lease admission to worker/provider dispatch only with a provider-side monotonic fencing contract and crash-after-effect tests.
4. Bind resolver provenance and socket peer identity in the egress connector; test redirects, reconnects and DNS rebinding.
5. Close the Recovery/provider-ledger cross-store ordering race or specify a safe reconciliation protocol with adversarial crash/race tests.
6. Re-run all six workflows on the final PR HEAD; do not transfer results from an earlier code or documentation commit.

This pass records source-grounded gaps and a test correction. It does not mark W01–W12 complete and makes no production-readiness, universal enforcement, hardware-attestation, distributed-consensus or settlement-finality claim.
### Ninth concurrent implementation pass — authority lifecycle hardening and cross-workstream audit (2026-12-26)

#### W01 — pinned enrollment authority is now an enforced trust boundary

- Found that PrincipalKeyRegistry.register_from_authority() and revoke_from_authority() verified Ed25519 signatures, but public register() and revoke() remained callable even when an out-of-band enrollment authority key had been pinned. This allowed unsigned local code paths to bypass the configured authority policy.
- Changed the registry so direct registration and revocation are available only when no enrollment authority key is pinned (explicit bootstrap/development mode).
- When an authority key is pinned, direct calls fail closed with principal_enrollment_signature_required / principal_revocation_signature_required; authority-verified paths use internal registry transitions after verifying canonical signed statements.
- Added regressions proving unsigned enrollment does not create an active key, unsigned revocation leaves an enrolled key active, and correctly signed revocation still succeeds.
- Test commit: c468980b5539ddae76962b9a108dc8cd338cf282; implementation commit: 3021631914f723e7baedb9f825ad962cca516b50.
- Scope: this enforces the pinned-key policy inside the registry. It does not configure the production web application's authority, supply the out-of-band trust anchor, implement user/device enrollment UX, or wire a concrete Android signer.

#### W02/W04 — lease proof and expiry controls retained

- The preceding exact HEAD 8b3085e3f5b3a7f89f1dff0e2423d851b3d2e3eb passed all six CI workflows.
- Lease changes reject forged lease claims before verifier callbacks, revalidate the persisted lease and Recovery epoch at settlement commit, require expiry before reconciliation, and reject settlement if the lease expires while independent verification runs.
- The durable lease store remains a local SQLite admission/fencing primitive. It is not yet integrated into canonical worker dispatch, and provider-side fencing enforcement is absent. It must not be represented as preventing stale external effects yet.

#### W03/W05/W12 — commit and effect boundaries

- Re-audited StateStore/StateJournal and memory batch paths. StateJournal append precedes in-memory StateStore publication, and encrypted memory batch operations are atomic within their own store.
- StateJournal, memory, Recovery and ProviderOperationLedger remain separate persistence domains. Their independent SQLite transactions do not form one atomic cross-store commit. Recovery/outbox replay and indeterminate provider operations still require explicit reconciliation.
- Provider receipts and signed verifier attestations remain evidence, not proof of final external financial settlement. No cross-store atomicity or settlement-finality claim is added.

#### W08 — egress provenance

- Reconfirmed that connected-peer authorization derives the remote peer from the actual socket and compares it with a resolver-address snapshot supplied by the connector.
- The snapshot's provenance is not authenticated by EgressPolicy itself. Next gate remains a typed resolver/connector result binding the resolution, connection attempt and socket peer, with redirect, reconnect and DNS-rebinding race tests. No OS-level enforcement or universal transport interception is claimed.

#### W09/W10/W11 and Android

- Key custody remains dependent on external KMS/HSM or platform key-provider contracts; encrypted SQLite does not prove hardware-backed custody, recovery or revocation propagation.
- Qualification and federation remain local evidence/registry mechanisms, not independently governed accreditation or reconfigurable distributed consensus.
- Android Gateway client enforces proof pairing at the protocol boundary, but MainActivity still does not inject a concrete authority-enrolled signer. No hardware-backed Ed25519 claim is made.

#### Exact-HEAD verification for this pass

- On code HEAD 3021631914f723e7baedb9f825ad962cca516b50, NORYX7 Tests, Core Verification, JARVIS Polyglot, Source Secrecy and Runner Smoke completed successfully.
- Foundation Verification had completed Python compilation and the full pytest suite successfully; its NORYX Browser verification step was still running at the audit snapshot.
- Any later documentation commit requires a fresh exact-HEAD CI check. This appendix does not mark W01–W12 complete or declare the platform production-ready.
### Tenth concurrent implementation pass — persistent registry-mode integrity (2026-12-26)

#### W01 — prevent bootstrap/pinned mode drift across restarts

- A further review found that persisting only the enrollment-authority fingerprint did not persist the registry's bootstrap-versus-pinned mode. A database initialized in bootstrap mode could be implicitly promoted on restart, while deleting the fingerprint row from a populated pinned registry could silently resemble an unpinned database.
- Added a durable registry_mode record (bootstrap or pinned plus SHA-256 fingerprint) in the same SQLite registry database as principal keys.
- Bootstrap mode remains stable across restarts and cannot be silently promoted by supplying a new authority key. Pinned mode requires the same configured authority key on every restart. Legacy fingerprint-only pinned databases are migrated only when the matching key is supplied.
- If both mode and legacy pin metadata are absent while principal keys already exist, startup fails closed with principal_enrollment_authority_pin_missing; malformed mode metadata is rejected.
- Added regression coverage for bootstrap-mode persistence, implicit-promotion rejection, and missing-pin detection on a populated registry.
- Test commits: 0b83399fe354f30f38328e8b17a5af0344f4fdee, da062ab4ff764a285894ffeae9ad4728c7046bbf.
- Implementation commit: 37b86951255776d14307dbc361969526efe8151e.
- Scope: this protects configuration consistency against accidental downgrade and missing metadata. It does not protect the SQLite file from a privileged attacker who can rewrite the database, and it does not supply an external KMS/HSM or deployment trust anchor.

#### Cross-workstream revalidation

- W02/W04: the durable lease remains an admission primitive only; canonical worker dispatch and provider-side monotonic fencing are not integrated. Do not move provider I/O outside Recovery's durable guard until crash, stale-worker and transition-drain semantics are enforced end to end.
- W03/W05/W12: StateJournal, memory, Recovery and provider ledger remain separate commit domains. No atomic cross-store transaction or provider settlement finality is claimed.
- W06/W07: verifier independence and FINCH holdout provenance/drift still require external authority and evidence.
- W08: connected-peer checks bind the actual socket peer to a resolver-address list, but the list's provenance is supplied by the connector and is not authenticated by EgressPolicy. DNS rebinding/redirect/reconnect and OS-level enforcement remain open.
- W09/W10/W11: external key custody, independent skill accreditation and reconfigurable distributed membership consensus remain open.
- Android: MainActivity still constructs NoryxGatewayClient without a concrete enrolled PrincipalProofSigner; no hardware-backed signing claim is made.

#### Exact-HEAD verification

- The six workflows were all green on the preceding code HEAD 34c4c0f21153c9a57f4805d2ba3d72d492da90c2.
- The new registry-mode implementation HEAD and its subsequent test correction are undergoing a fresh six-workflow run. Results from 37b8695 or 34c4c0f must not be attributed to the latest HEAD da062ab4ff764a285894ffeae9ad4728c7046bbf.
- This pass does not mark W01–W12 complete and does not declare the deployed service or Android client production-ready.
### Eleventh concurrent implementation pass — cross-boundary wiring audit (2026-12-26)

#### W01 — HTTP composition remains intentionally unprotected until trust configuration exists

- `web/app.py:get_gateway()` still constructs `NoryxGateway` without `PrincipalProofAuthority`; `/v1/session/challenge` therefore fails closed with authority unavailable, while `/v1/session` retains the bootstrap-token path.
- `gateway/server.py` reports `identity_mode=untrusted_client_label` and `security_status=unprotected` when no durable proof authority and protected runtime are composed. Do not describe the hosted HTTP deployment as proof-bound.
- The constructor contract requires a durable registry/challenge authority and a protected runtime together. No deployment trust-anchor, durable registry path, challenge database, or principal provisioning workflow is currently wired into the web composition. Do not silently enable a partial profile.

#### W02/W04 — worker/lease boundary

- `DurableExecutionLeaseStore` provides durable local admission and monotonic fencing-token allocation, but `CanonicalWorkerAdapter.execute()` does not acquire or settle these leases and provider adapters do not enforce the token at the effect boundary.
- A preflight `assert_current()` cannot prevent a stale worker from issuing an effect after the check. Integration remains blocked until provider-side conditional fencing or an equivalent atomic recipient-side guard is available, plus crash and recovery-transition tests.

#### W03 — journal and memory publication

- `StateJournal` and encrypted memory are separate stores; the operational runtime exposes posture flags for each but no cross-store atomic transaction.
- Protected runtime tests deliberately preserve `completed_uncommitted` when independent verification is absent. This is the safe behavior; do not publish memory or report a committed result on that path.
- A future solution must define replayable commit intent/outbox semantics and idempotent memory publication, rather than assuming two SQLite databases commit atomically.

#### W05/W06/W12 — external effects and evidence

- `ProviderOperationLedger.finish()` can still record terminal status without a provider receipt when strict receipt policy is disabled. `finish_with_provider_receipt()` has a strict path, but its trust stores and context callbacks are composition dependencies and are not universally wired.
- Receipt verification plus a distinct verifier attestation binds evidence to an operation context; it does not independently establish external settlement finality or reconcile a bank/provider's authoritative ledger.
- Keep indeterminate operations blocked until reconciliation evidence is reviewed; no generic cross-store transaction with Recovery is claimed.

#### W08 — egress evidence boundary

- `EgressPolicy.authorize_connected_peer()` derives the actual socket peer and checks membership in a supplied resolver-address tuple/list, with tests for malformed, duplicate, mapped-IPv6, spoofed-socket and lease-expiry cases.
- The API accepts caller-supplied resolver evidence and does not authenticate the resolver, bind a redirect/reconnect lifecycle, or enforce all process traffic at the OS boundary. The current function is a peer/snapshot consistency check, not complete DNS pinning or universal egress control.

#### W09/W10/W11 and Android

- Runtime posture explicitly reports `external_kms_attested`, `os_egress_enforcement_attested`, and `federated_consensus_attested` as false. No evidence currently supports changing these flags.
- External key custody/recovery, independent qualification authority, membership reconfiguration and distributed consensus remain separate governance and protocol tasks.
- Android `NoryxGatewayClient` requires an injected `PrincipalProofSigner`, but `MainActivity` does not provide an enrolled signer. The client therefore fails closed for proof-bound pairing; Android enrollment is not complete.

#### CI exact HEAD

- PR #213 HEAD `c422d7559669a0b2263e90fcad1abcc7aab10899`: NORYX7 tests, Core Verification, JARVIS Polyglot, Source Secrecy and Runner Smoke succeeded. Foundation Verification remains pending with no job reported; this is not a six-of-six green result.
- `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`; frozen branch remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`. PR remains draft and unmerged.
- No hosted deployment, production protected profile, Android proof pairing, or end-to-end provider fencing is claimed.
#### W01 regression guard — bootstrap health disclosure

- Added `test_gateway_health_never_labels_bootstrap_identity_as_authenticated`: a gateway without a durable PrincipalProofAuthority must report `identity_mode=untrusted_client_label`, `protected_profile_enabled=false`, and `security_status=unprotected`, even though the legacy bootstrap session mechanism is enabled.
- This is a health-contract regression test only. It does not configure proof-bound authentication or change the hosted deployment posture.
- Test commit: `cd6c6fd11063c4cd9a9a28d5a47a8efae8951ecb7`.


### Twelfth concurrent implementation pass — CI failure isolation and boundary revalidation (2026-12-26)

#### W01 — health regression fixture correction

- Exact PR HEAD `79456cd324e854af0e1e55cdd6ffd9886309aa95` completed all six workflows: JARVIS Polyglot, Source Secrecy and Runner Smoke passed; NORYX7 Tests, Core Verification and Foundation Verification failed.
- The three failures had one common cause: `test_gateway_health_never_labels_bootstrap_identity_as_authenticated` invoked `NoryxGateway.health()` with the shared `FakeRuntime`, whose `heartbeat_agents()` returns a mapping of strings. The production health serializer consumes the runtime contract of iterable `AgentRuntimeStatus` records and attempted to read `agent_id` from each mapping key.
- This was a test-fixture mismatch, not evidence that the bootstrap identity was mislabeled. The test now overrides the fake heartbeat with an empty iterable, matching the runtime status-record contract used by the adjacent health tests. Production health/security logic was not weakened or changed.
- Fixture correction commit: `d8496a8da906f2ed096fa71efbfeb5e45b625328`. Fresh CI on this exact new HEAD is required; the earlier failures remain recorded and no pass is inferred.

#### W08 — connected-peer enforcement boundary rechecked

- `authorize_connected_peer()` reads the peer from the actual connected socket and rejects malformed, duplicate or non-matching resolver address sets before calling the allow-list/lease decision.
- The resolver address set is still supplied by the connector. This function does not authenticate resolver provenance, bind redirects/reconnects to one immutable resolution, or prevent a caller from bypassing the policy API. No universal socket/OS firewall guarantee is claimed.
- Next useful test boundary is a connector-level integration test that resolves, connects, validates the peer and handles redirect/reconnect using one authenticated resolution context. A unit-level caller-supplied list cannot prove that boundary.

#### W03/W05/W12 — commit and effect boundary retained

- StateJournal, encrypted memory, Recovery and ProviderOperationLedger remain separate persistence/transaction domains. Do not equate independent SQLite durability with atomic cross-domain commit.
- Provider receipts and independent verifier attestations remain optional composition policies; no universal provider settlement-finality or bank-ledger reconciliation claim is supported.
- W02/W04 remains blocked from dispatch integration until the provider/effect recipient can atomically enforce fencing against stale workers and the Recovery/provider cross-store transition has a crash-safe protocol.

#### Remaining parallel workstreams

- W01: proof authority is not composed by `web/app.py`; keep hosted HTTP in explicitly unprotected/bootstrap posture until durable trust-anchor configuration and enrollment are supplied.
- W06/W07: structural verification and heuristic/calibrated score paths still need independently governed verifier evidence and trusted holdout provenance/drift controls.
- W09: external KMS/HSM custody, key recovery and hardware attestation remain unimplemented; do not relabel software encryption as hardware trust.
- W10/W11: local qualification and fixed-epoch vote journaling do not establish an independent accreditation authority or reconfigurable distributed consensus.
- Android: `MainActivity` still does not inject an enrolled `PrincipalProofSigner`; proof-bound pairing remains fail-closed and incomplete.

#### Exact-HEAD status

- PR #213 now includes fixture correction commit `d8496a8da906f2ed096fa71efbfeb5e45b625328`; CI for this exact HEAD must be polled before any green status is claimed.
- `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`; frozen baseline remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`. PR remains draft and unmerged.


### Thirteenth concurrent implementation pass — hosted identity and live egress regression coverage (2026-12-26)

#### W01 — hosted gateway posture is now tested through HTTP

- Added `test_hosted_gateway_bootstrap_is_explicitly_untrusted_and_proof_challenge_fails_closed` using the real `NoryxGateway` composition and FastAPI routes.
- It asserts that a gateway without a durable `PrincipalProofAuthority` reports `untrusted_client_label`, `protected_profile_enabled=false`, and `security_status=unprotected`; bootstrap sessions remain explicitly untrusted and do not claim `authenticated=true`; proof challenge issuance returns `principal_proof_authority_unavailable`.
- This closes a gap between gateway-unit health tests and HTTP route behavior. It does not configure the hosted deployment with a proof authority or change bootstrap behavior.
- Test commit: `ef3fbbd9ccb27bfd6fb65f414502b482098520b4`.

#### W08 — real connected TCP peer regression test

- Added `tests/test_egress_connected_peer.py`, which opens a loopback TCP listener/client pair and passes the accepted socket to `authorize_connected_peer()`.
- The test verifies that the actual peer plus a matching single-address resolver snapshot is authorized, while a mismatched address and duplicate resolver entries are denied.
- This validates the socket-peer comparison against a live TCP connection rather than a mocked socket. It does not authenticate DNS provenance, exercise redirect/reconnect lifecycle, or prove OS-wide egress enforcement.
- Test commit: `02ae2f127a4f847220f9dd14c3cfb4927ffc2151`.

#### W02/W03/W04/W05/W06/W07/W09/W10/W11/W12 — parallel boundary disposition

- W02/W04: lease admission is not wired into canonical dispatch; no provider-side fencing recipient exists in the current adapter contract. Preserve the current fail-closed boundary.
- W03/W05/W12: StateJournal, Recovery, memory and provider ledger have independent durable transactions. A replayable outbox/commit-intent protocol plus idempotent consumers is required before cross-store publication can be claimed.
- W06/W07: local verification structure and holdout split do not supply external verifier governance or dataset provenance/drift evidence.
- W09/W10/W11: no external KMS/HSM, independent qualification authority, or membership-reconfigurable distributed consensus is attested.
- Android: the gateway client requires an injected signer, but MainActivity still creates it without one; pairing therefore remains fail-closed. No signer implementation or enrollment flow was fabricated.

#### Exact-HEAD CI and repository protection

- The six workflows all passed on exact HEAD `645df41683239885e9e7c78b746f09f7b4751213`: NORYX7 Tests, Core Verification, Foundation Verification, JARVIS Polyglot, Source Secrecy and Runner Smoke.
- That green result predates the new HTTP and live-socket regression tests. Their commits require a fresh exact-HEAD CI run before they can be considered validated.
- `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`; frozen baseline remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`. PR #213 remains draft and unmerged.


### Fourteenth concurrent implementation pass — exact-head verification and cross-boundary re-audit (2026-12-26)

#### Exact PR HEAD and CI closure
- PR #213 remains open, draft and unmerged. Exact head observed: `ced713501360bfd2e6be91ae2f75dae7e6de756e`.
- The previously pending Foundation Verification run `51956399752` has now completed successfully. Its only job, `Foundation — compile, tests, verification`, reports conclusion `success`.
- Combined with the five workflows already completed successfully on this exact head (NORYX7 Tests, Core Verification, JARVIS Polyglot, Source Secrecy and Runner Smoke), the six-workflow gate is now green for `ced7135`.
- This verifies the CI workflows on this branch head only. It does not merge the PR, deploy a release, or establish production readiness.

#### W01 — hosted composition remains intentionally unprotected
- Re-read `web/app.py`: `get_gateway()` constructs `NoryxGateway(runtime_adapter=...)` without injecting a `PrincipalProofAuthority`. The hosted HTTP proof-challenge route therefore fails closed when the authority is unavailable, while the bootstrap profile remains explicitly `untrusted_client_label`.
- Re-read `gateway/server.py`: protected mode requires both a durable `PrincipalProofAuthority` and a runtime whose `protected_profile_enabled` is exactly true. The constructor rejects either half-configured state.
- Decision: do not activate proof-bound hosted identity by inventing environment variables, deriving a trust root from request data, or silently generating a key at startup. The missing production inputs are a provisioned authority public key, durable registry path, governed enrollment/revocation process, and a protected runtime composition. Existing HTTP regression coverage remains the correct fail-closed guard until those inputs exist.

#### W02/W04 — recovery lease is not yet a dispatch fence
- Re-read `core/recovery_leases.py`: lease acquisition, currentness checks and settlement are transactionally guarded; settlement rechecks expiry after the independent verifier returns and checks the recovery epoch again before commit.
- The API still has no provider-side fencing-token acceptance contract and is not wired into the canonical HYPERSYNTH dispatch path. A preflight `assert_current()` cannot stop a stale worker from producing an external effect after the check.
- Decision: preserve the integration blocker. Next acceptance gate is an adapter/provider contract that atomically rejects stale fencing tokens at the effect recipient, plus crash/restart and stale-worker tests across dispatch and recovery transitions.

#### W03 — journal append consistency is local, not cross-store atomicity
- Re-read `core/state_journal.py`: append uses `BEGIN IMMEDIATE`, validates the existing chain and contiguous sequence in the same transaction, rejects duplicate execution IDs, and commits the record atomically within the journal database.
- Encryption remains configurable; callers must explicitly require it and provide the cipher/key ID. Journal, provider ledger, Recovery and encrypted memory remain separate transactional domains.
- Decision: do not describe the overall state/effect/memory path as atomic. A durable outbox or equivalent recovery protocol must define replay, compensation and publication ordering across stores before claiming that property.

#### W05/W12 — provider effect proof is opt-in and not settlement finality
- Re-read `core/provider_operation_ledger.py`: strict mode prevents terminal success/no-effect transitions through the plain `finish()` method; proof-aware completion binds provider receipt fields to the operation, request digest, execution and recovery epoch, with optional independent verifier attestation. Strict reconciliation rejects the digest-only human reconciliation path.
- The ledger remains an optional component, and provider-specific status queries, signed settlement finality and double-entry accounting are not established across all adapters.
- Decision: retain indeterminate outcomes as blocked from blind replay. Do not equate receipt verification with external financial settlement.

#### W08 — live socket evidence is useful but connector trust is still external
- Re-read `core/egress.py` and `tests/test_egress_connected_peer.py`: the authorization method obtains the actual connected peer through `getpeername()`, canonicalizes it, rejects IPv4-mapped IPv6 aliases and duplicate/mismatching resolver snapshots, then applies the application allow-list and network lease.
- The resolver snapshot is still supplied by the connector. The function does not authenticate resolver provenance, bind redirects/reconnects to one immutable resolution, enforce every transport, or install an OS firewall. Explicitly permitted private addresses may also be necessary for the local/federated mesh, so blanket rejection of private ranges would be architecturally incorrect without a destination-class policy.
- OWASP's SSRF guidance independently supports the next boundary: validate all A/AAAA answers and special-purpose ranges, pin the actual connection to the validated address, preserve hostname/TLS identity, and reapply policy to redirects and retries. This is a design/acceptance criterion, not evidence that the current connector already implements it.

#### W06/W07/W09/W10/W11 — gates retained
- W06: structural output checks and proof bundles do not yet constitute a separately operated semantic verifier.
- W07: holdout separation/calibration code does not establish trusted real-world data provenance or drift monitoring.
- W09: external KMS/HSM custody, key recovery/rotation/revocation propagation and independent audit anchoring remain open.
- W10: qualification state and reviewer separation do not yet provide a federated signed accreditation authority.
- W11: fixed-epoch vote journaling is not membership-reconfigurable distributed consensus or replicated payload durability.
- No cosmetic integration was made where the required authority, transaction, or recipient-side enforcement contract is absent. The next code wave should prioritize end-to-end acceptance tests at those boundaries rather than widening interfaces without an enforcing recipient.


### Fifteenth concurrent implementation pass — March/April 2027 minimum-operational target (2026-12-26)

#### Delivery objective
The target is not completion of every NORYX7 subsystem. The target is a small, continuously operable and recoverable vertical slice by March–April 2027, with non-essential capabilities explicitly disabled until their acceptance gates pass. Reliability is measured by bounded, observable behavior and safe failure, not by a claim of zero errors.

#### Essential capability boundary
1. Accept one well-formed task through one supported entrypoint and bind it to a verified principal or explicitly classify it as untrusted/read-only.
2. Produce a bounded plan with explicit step IDs, dependencies, deadlines, resource limits and a canonical digest.
3. Authorize every action through the same ActionGate/ToolExecutor path; require explicit user approval for externally meaningful actions in the protected profile.
4. Execute one canonical worker path with stable execution and provider-operation IDs. Do not retry an uncertain external effect. Retry only after a provider proves the previous attempt was not applied or after independently verified reconciliation.
5. Verify the result against a task-specific acceptance predicate that is independent of the worker output. Until a verifier is configured, the runtime must report structural-only verification and must not label the result semantically verified.
6. Commit the state journal durably before publishing memory or a success response. If publication fails after commit, report committed state plus pending publication/recovery; never report a false rollback or silently claim full completion.
7. Recover after process restart from durable execution, journal and provider-operation records. Unknown outcomes remain indeterminate and block duplicate side effects.
8. Expose a truthful health/readiness contract that distinguishes untrusted bootstrap, protected identity, persistent encrypted memory, durable journal, provider reconciliation, verifier availability and network enforcement.
9. Operate in a safe degraded mode when optional network, model, memory or specialist services are unavailable; never bypass identity, authorization, idempotency or recovery gates to preserve apparent uptime.

#### Quantifiable acceptance gates
- Zero false-success responses in injected crash, timeout, malformed-proof, stale-epoch, replay, revocation and partial-commit scenarios.
- Every externally meaningful action has one stable logical operation ID; duplicate submissions resolve to the same operation record and cannot create a second effect unless a verified no-effect outcome permits a new attempt.
- Every accepted task has bounded steps, bounded wall-clock time, bounded worker concurrency and bounded resource consumption.
- Every task ends in one explicit state: committed, rejected, not applied, indeterminate/reconciliation required, or failed before effect. No ambiguous success state.
- Restart tests prove that committed state is recoverable, uncommitted state is not exposed as committed, and indeterminate external effects are not blindly replayed.
- The protected profile cannot start with missing identity authority, encryption/key configuration, required durable stores, approval authority or verifier dependencies. Bootstrap/read-only mode remains visibly untrusted.
- CI gates run on the exact candidate commit; the Android/browser build, Python tests, polyglot checks, secret scan and runtime smoke test must all pass before a release candidate is called operational.
- Reliability reporting includes successful operations, safe rejections, indeterminate outcomes, recovery time, duplicate-effect prevention and unresolved incidents. A green test suite is necessary, not sufficient, for a continuous-operation claim.

#### Critical-path sequencing, all workstreams retained
- W01/W09/W10/W11: establish one provisioned identity/enrollment and key lifecycle for a single-node protected deployment first; keep federation and delegated accreditation disabled until separately proven.
- W02/W04: keep canonical execution sequential and bounded for the first release. Enable concurrency only after worker admission, cancellation, recovery epoch and recipient-side fencing are tested together.
- W03/W05/W06/W12: close the single-operation lifecycle first: durable intent → provider idempotency → verified effect evidence → state commit → memory publication. Use a recoverable outbox/reconciliation protocol where databases cannot share one transaction.
- W07: keep FINCH advisory/non-authoritative until independent real-world validation and drift monitoring exist.
- W08: make the supported connector pin its actual TCP destination to a validated resolver snapshot, preserve hostname/TLS verification, and revalidate every redirect/retry. Apply explicit destination classes so authorized mesh/private ranges are possible without allowing arbitrary private-network reachability.
- Android/browser: do not mark principal-bound gateway actions available until a concrete signer/enrollment provider is injected and the hosted gateway has a durable authority. Until then, browser navigation can work, but protected agent actions remain unavailable or explicitly untrusted.
- Operations: add crash/restart drills, backup/restore verification, clock-skew handling, disk-full handling, key-loss recovery, bounded queue behavior and a human-operated incident/reconciliation runbook.

#### Release posture
- Candidate A: single-device/local protected execution, one configured principal authority, one durable encrypted state path, one verified provider adapter and explicit approval.
- Candidate B: multi-device/federated execution only after signed enrollment, key revocation propagation, membership change, transport pinning, durable replication and distributed recovery are proven.
- Global/national critical-infrastructure deployment, autonomous financial settlement, broad public-device participation and high-scale claims are outside the first operational target.

#### Evidence snapshot for this pass
- Current PR head before this documentation-only addition: `95987003b119e41eeab2097d63b828939d7a37ad`.
- On that exact head, NORYX7 Tests and Core Verification have completed successfully; JARVIS Polyglot, Source Secrecy and Runner Smoke have completed successfully. Foundation Verification passed compile and the complete pytest suite and was still executing the Android/NORYX Browser verification step at the latest poll. No six-of-six result is claimed for this head until that final job completes.
- This section defines the acceptance target and does not claim that the listed end-to-end gates are already implemented.


### Sixteenth concurrent implementation pass — truthful readiness and restart memory repair (2026-12-27)

#### W01/W06 — release readiness is now a separate, fail-closed contract

- Added `core/readiness.py` with a pure evaluator for the first `single_device_protected_local_execution` candidate.
- Added `GET /ready` in `web/app.py`. It evaluates the actual gateway health/security posture and returns HTTP 503 with explicit missing requirements unless all protected local gates are true. Process liveness remains available through `/v1/health`; a live process is no longer conflated with an operationally ready protected runtime.
- The local gate requires proof-bound principal identity and durable proof authority, protected worker envelope, bound authorization authority, explicit user-action approval, durable Recovery, canonical protected dispatch, qualification, encrypted durable journal and memory with key-lifecycle configuration, and both independent semantic verifier configuration and signed verifier trust.
- External side-effect readiness is reported separately. It requires the configured provider executor, durable operation ledger, provider receipts and independent verifier attestations. Local readiness does not silently imply provider-effect readiness.
- Federation, OS-wide egress enforcement and financial settlement finality are explicitly outside this first readiness gate.
- The hosted `get_gateway()` composition still does not inject a provisioned PrincipalProofAuthority or protected runtime. Therefore the hosted bootstrap configuration is expected to remain `not_ready` (503) even while `/v1/health` reports the HTTP service live. This is an intentional truthful disclosure, not a deployment activation.
- Implementation commits: readiness evaluator `60ee09e4bba5e378652f94bdb71dd1f5caa100af`, hosted route `145c37d81635894ed85db36211744c00e677a7ab`, verifier-gate correction `8755c5a8239093a365b0bf107527f9845b5ed546`.
- Tests: `tests/test_readiness.py` covers complete gates, untrusted bootstrap, absent independent verification and the distinction between local readiness and external-effect readiness; `tests/web/test_hosted_readiness.py` verifies that the real FastAPI route returns 503 for the live but unprotected hosted composition. Test commits: `5a5201930a6c2a3f44fc6ae8f1c07c07451ec3a6`, `3cd98485bb4f7de25caff5432015bd93cf060180`, `b13d1cd9a559037e01bff38f1c2917f9323c53df`, `e75ca2f7968484760e2985885497873f1e2a8927`.

#### W03 — committed memory is reconstructed during runtime startup

- `NORYXRuntime` now calls the existing journal-authoritative `reconcile_committed_memory()` after state, memory and audit components are composed whenever a durable StateJournal is configured.
- The recovery path uses `put_many_if_absent`: exact replays are idempotent, missing memory records are restored from committed journal entries, and conflicting records fail startup instead of being overwritten.
- Added `tests/test_runtime_memory_recovery.py`: it preloads a durable StateJournal commit, creates a fresh runtime, verifies both deterministic memory records are reconstructed, then replays reconciliation and verifies no duplicate insertion.
- Implementation commit: `965c8dc6c5c0d2d38995274952c481a0eb239599`. Test commit: `3c9de1c0a3b0983dbbd6ba12ca910562e9868d20`.
- This closes the startup invocation gap for the journal-to-memory repair path. It does **not** make StateJournal and memory one atomic database, nor does it solve provider-ledger/Recovery cross-store atomicity.

#### W02/W04/W05/W08/W09/W10/W11/W12 — integration blockers preserved

- W02/W04: the durable execution lease still is not enforced by the canonical worker/provider recipient; no stale-worker effect fence is claimed.
- W05/W12: provider receipts and strict reconciliation remain composition-dependent; external settlement finality and double-entry accounting are not supplied by the readiness endpoint.
- W08: connected-peer checks still depend on resolver provenance and do not provide OS-wide egress enforcement.
- W09: external KMS/HSM custody, hardware attestation, key recovery and independent audit anchoring remain open.
- W10/W11: local qualification and fixed-epoch vote journaling do not create an independent federated accreditation authority or membership-reconfigurable consensus.
- Android proof pairing remains fail-closed until a concrete enrolled signer is injected into the application.

#### Exact-HEAD verification and repository protection

- Exact code head containing the readiness and startup-recovery changes: `b13d1cd9a559037e01bff38f1c2917f9323c53df`.
- At the latest poll on 2026-12-27, Source Secrecy had passed; NORYX7 Tests, Core Verification and Runner Smoke were still running; JARVIS Polyglot was queued; Foundation Verification was pending. No six-of-six result is claimed for this code head until every workflow completes successfully.
- The preceding documentation/operations head `e44f212a7000c6ab642d2a28a7efea18dbd19683` completed all six workflows successfully. That result does not transfer to the new code commits.
- `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`; frozen baseline remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`. PR #213 remains draft and unmerged. No deployment or production-readiness claim is made.


### Seventeenth concurrent implementation pass — cross-boundary posture and egress input hardening (2026-12-27)

#### W02/W03/W04/W05/W08/W07/W09/W10/W11/W12 — explicit negative evidence in runtime posture

- Extended `OperationalNORYXRuntime.security_posture()` to report unresolved integration boundaries explicitly rather than infer them from adjacent primitives:
  - `durable_execution_lease_dispatch_bound=false`
  - `provider_fencing_enforced_at_effect_recipient=false`
  - `state_memory_atomic_commit=false`
  - `provider_recovery_atomic_commit=false`
  - `egress_resolver_provenance_authenticated=false`
  - `finch_dataset_provenance_attested=false`
  - `financial_settlement_finality_attested=false`
  - `federated_accreditation_authority_configured=false`
  - `membership_reconfiguration_consensus_attested=false`
- These are intentionally conservative disclosures. They do not claim that a lease primitive fences a provider, that separate SQLite stores form one transaction, that a caller-provided DNS snapshot is authenticated, that FINCH evidence is representative, or that local reviewer signatures establish an independent federation authority.
- Implementation commit: `7e2d9d72fcdfe32ac1909017faab1105fa1b0158`.
- Regression coverage asserts every unresolved flag remains false in the configured-but-not-production runtime posture. Test commit: `f897cedb744979c3ab4f861bea7383b2bb5948b5`.

#### W08 — connected-peer input hardening

- Extended the live loopback TCP test to reject IPv4-mapped IPv6 resolver answers, scoped IPv6 addresses and hostnames supplied where canonical numeric resolver answers are required.
- Existing checks continue to require the actual socket peer to match one unique canonical resolver address and the active egress policy.
- Test commit: `dc0e3ccd217c58b85eb8cb200a40b5f692d2d17d`.
- This remains a connector-level check. It does not authenticate DNS provenance, pin every redirect/reconnect, intercept arbitrary sockets, or install an OS firewall.

#### W07/W10/W11 — calibration and qualification boundaries retained

- FINCH continues to require unique evidence IDs, disjoint training/holdout evidence, both outcome classes, one sealed holdout evaluation and Brier improvement before a score is labelled validated.
- The evidence digest is a content-integrity check, not source provenance or an independent dataset attestation. Dataset representativeness and drift remain unproven.
- Signed skill reviewer attestations are locally checked against the configured identity registry; they do not establish an independent accreditation authority or federated membership consensus.

#### Exact-HEAD CI and repository protection

- Code head: `dc0e3ccd217c58b85eb8cb200a40b5f692d2d17d`.
- At the latest poll on 2026-12-27, Source Secrecy and Runner Smoke had passed; Python, Go and Rust jobs had passed; Foundation, NORYX7 Tests and Core Verification were still running. No six-of-six conclusion is claimed for this head until every workflow has completed successfully.
- Prior exact head `ea01dbe64ac31194a7da7e946d565b0cbf7d035b` had all six workflows green, including Android/NORYX Browser.
- `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`; frozen baseline remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`. PR #213 remains draft and unmerged. No deployment or production-readiness claim is made.



### Diciottesimo ciclo integrato — hardening del boundary e chiusura CI exact-head (2026-12-27)

#### W01 — rifiuto di oggetti di sicurezza contraffatti
- `SecurityBoundary.inspect()` richiede ora l'oggetto canonico `ActionSpec` (`type(action) is ActionSpec`) prima di invocare la policy. Una sottoclasse non può rendere valido un oggetto contraffatto sovrascrivendo `is_well_formed()`.
- `SecurityBoundary.verify()` richiede l'oggetto canonico `VerificationResult` prima di accettare l'esito del verifier. Il controllo impedisce che una sottoclasse falsifichi la validità ridefinendo il metodo di forma.
- Anche il controller Recovery iniettato nel boundary è vincolato al tipo concreto `RecoveryController`.
- Test avversariali: `test_security_boundary_rejects_forged_action_and_verification_subclasses` e `test_security_boundary_rejects_recovery_controller_subclasses`.
- Commit codice: `e07ba91`; commit test: `f271399ee076401669b4e38b37547681e13781f5`.
- Portata: hardening dei contratti Python in-process. Non sostituisce firme crittografiche, isolamento del processo, attestazione hardware o un verifier indipendente.

#### W03 — riconciliazione concorrente della proiezione memoria
- Il test cross-runtime è stato corretto per simulare la perdita dei record derivati dopo l'avvio di due runtime che condividono il journal; i due reconciler tentano quindi il ripristino concorrente.
- Il test verifica la riparazione della proiezione memoria e la visibilità tra istanze. Non rende atomici journal e memoria, che restano database distinti; non risolve la transazione comune con Recovery o ProviderOperationLedger.
- Commit del test di riconciliazione: `666f13e4b45d047860f0049bd552acf52346e403`.

#### W08 — verifica del peer TCP collegato
- Il test live loopback controlla che il peer effettivo della socket corrisponda allo snapshot numerico canonico e rifiuta input IPv4-mapped IPv6, IPv6 scoped e hostname dove è richiesto un indirizzo numerico.
- Rimangono non dimostrati provenienza autenticata del resolver, redirect/reconnect completi, intercettazione universale delle socket, enforcement OS e controllo radio.

#### Collegamenti e blocchi ancora aperti tra i segmenti
- W01 ↔ Android ↔ hosted gateway: il client Android non inietta ancora un `PrincipalProofSigner` concreto; `web/app.py:get_gateway()` non compone una `PrincipalProofAuthority` durevole né un runtime protetto. Il percorso protetto è dimostrato nei test d'integrazione con dipendenze esplicite, non nella composizione hosted corrente. Il bootstrap non va descritto come identità autenticata.
- W02 ↔ W04 ↔ W05: lease e recovery non sono ancora applicati atomicamente al destinatario dell'effetto. Nessun dispatch concorrente o worker obsoleto viene ammesso sulla base del solo lease locale.
- W03 ↔ W05 ↔ W12: StateJournal, memoria, Recovery e ledger provider non condividono una transazione. Serve protocollo durevole di intent/outbox, riconciliazione e pubblicazione idempotente prima di dichiarare chiuso il ciclo effetto→commit.
- W06 ↔ W07 ↔ W10/W11: la verifica semantica indipendente, provenienza/representatività dei dataset FINCH e autorità indipendente di qualificazione/federazione restano requisiti distinti; un digest o un voto locale non li sostituisce.
- W08 ↔ W09: l'allow-list connector-level non equivale a enforcement OS; il lifecycle locale delle chiavi non equivale a KMS/HSM, recovery esterno o attestazione hardware.
- W12: ricevute e riconciliazione non provano finalità del settlement esterno né contabilità double-entry.

#### Verifica esatta del candidato e integrità del repository
- HEAD verificato: `f271399ee076401669b4e38b37547681e13781f5`.
- NORYX7 Tests: **1984 passed, 37 subtests passed**.
- NORYX7 Core Verification: **1984 passed, 37 subtests passed**.
- Foundation Verification: successo, inclusi compilazione Python, suite completa e verifica NORYX Browser/Android.
- JARVIS Polyglot Verification: Python, Rust e Go completati con successo.
- Source Secrecy e Runner Smoke: successo.
- Tutti i sei workflow associati a questo HEAD risultano `completed/success`.
- PR #213 resta aperta, draft e non merged. `main` resta `7d900bc75843ea968aa5886d251dbfac83a5d93c`; baseline congelata resta `0eb4994d951327625e1fe0590f44b54d90f7dd22`.
- Questo risultato certifica il candidato testato su GitHub Actions, non un deployment, non il completamento dei gap elencati e non la readiness di produzione. Il successivo aggiornamento documentale richiederà una nuova verifica sul suo nuovo HEAD.


### Diciannovesimo ciclo integrato — correzione fixture e verifica exact-head (2026-12-28)

#### W08 — fixture TCP coerenti con il peer effettivo
- I test loopback in `core/test_egress.py` costruivano socket su porte effimere, ma configuravano la policy per la porta 443. Il controllo confronta correttamente la porta autorizzata con quella effettiva restituita da `getpeername()`; i test fallivano per incoerenza del fixture, non per una regressione della policy.
- I fixture ora autorizzano la porta effettivamente assegnata al listener e includono un controllo negativo esplicito per una porta differente.
- Il test dell'adapter di piattaforma costruisce il peer loopback sulla porta richiesta dall'azione, così il controllo connector-level verifica il contratto reale.
- Nessuna modifica alla policy di produzione in `core/egress.py`; nessun allentamento del controllo host/porta/peer.
- Commit: `9b27a0c`, `17d2acb`, `11325c6`.

#### Verifica CI esatta
- HEAD: `11325c6ceba1b4cb44c679de1727fde18a6629e8`.
- NORYX7 Tests: completed/success.
- NORYX7 Core Verification: completed/success.
- Foundation Verification: completed/success.
- JARVIS Polyglot Verification: Python, Rust e Go completed/success.
- Source Secrecy: completed/success.
- Runner Smoke: completed/success.
- Tutti i sei workflow associati a questo esatto HEAD risultano completati con successo. Questo conferma il candidato CI, non un deployment o una readiness di produzione.

#### Stato cross-fabric e blocchi mantenuti
- W01: hosted gateway ancora senza composizione effettiva di PrincipalProofAuthority e enrollment durevole; il challenge continua a fallire chiuso quando l'autorità manca.
- W02/W04: lease/recovery non sono ancora enforcement atomico presso il destinatario degli effetti; non si abilita parallelismo canonico sulla sola base di primitive locali.
- W03/W05/W12: journal, memoria, Recovery e provider ledger restano archivi distinti; nessuna atomicità distribuita o settlement finale viene dichiarata.
- W06/W07/W10/W11: verifier semantico indipendente, provenienza FINCH e autorità indipendente di qualificazione/federazione restano aperti.
- W08/W09: il controllo peer rimane connector-level; resolver autenticato, enforcement OS/radio e KMS/HSM esterno non sono dimostrati.
- Android: `MainActivity.createGatewayClient()` non fornisce ancora un `PrincipalProofSigner` concreto/enrolled; pairing resta fail-closed.

#### Protezione repository
- PR #213 resta aperta, draft e non merged.
- `main` resta `7d900bc75843ea968aa5886d251dbfac83a5d93c`; baseline congelata resta `0eb4994d951327625e1fe0590f44b54d90f7dd22`.
- Nessun deployment o claim di produzione.


### Ciclo trasversale completo — audit W01–W12 e stato esatto (2026-12-28)

#### Head e CI osservati
- PR #213 HEAD al momento dell'audit: `1291121db727bbc4a5ceb44982cd8f837553e8e9`; PR aperta, draft, non merged.
- Sul medesimo HEAD: NORYX7 tests completed/success; Core Verification completed/success; JARVIS Python/Rust/Go completed/success; Source Secrecy completed/success; Runner Smoke completed/success.
- Foundation Verification: compile e suite pytest completate; job ancora in corso sulla fase `Verify NORYX Browser` all'ultima osservazione. Il gate a sei workflow non viene dichiarato interamente verde fino alla conclusione di tale job.
- Il precedente HEAD `11325c6ceba1b4cb44c679de1727fde18a6629e8` ha invece tutti e sei i workflow conclusi con successo; non trasferire quel risultato al nuovo HEAD.
- `main` resta `7d900bc75843ea968aa5886d251dbfac83a5d93c`; baseline congelata resta `0eb4994d951327625e1fe0590f44b54d90f7dd22`.

#### Verifica dei collegamenti e limiti residui
- **W01 Identity / gateway / Android:** `web/app.py:get_gateway()` costruisce `NoryxGateway` senza `PrincipalProofAuthority`; l'endpoint challenge rifiuta correttamente se l'autorità non è disponibile. `gateway/server.py` accetta solo autorità esatta e durevole e la richiede per il protected profile. Android `MainActivity.createGatewayClient()` non fornisce un `PrincipalProofSigner` concreto/enrolled. Stato: primitive e fail-closed presenti; composizione hosted e pairing reale non attivi.
- **W02 Execution / W04 Recovery:** il runtime espone worker envelope, canonical adapter e recovery; la posture dichiara però `durable_execution_lease_dispatch_bound=false` e `provider_fencing_enforced_at_effect_recipient=false`. L'ammissione concorrente locale non equivale a fencing distribuito. Stato: esecuzione sequenziale canonica protetta da gate esistenti; non abilitare parallelismo cross-process.
- **W03 State / memory:** journal SQLite WAL/FULL, cifratura configurabile e memoria persistente cifrata disponibili; il profilo protetto richiede esplicitamente journal cifrato e memoria persistente. La postura mantiene `state_memory_atomic_commit=false`. Stato: commit durevole per singolo archivio, non transazione atomica tra journal, recovery e memoria.
- **W05 Provider / W12 Financial integrity:** ledger SQLite e operation IDs disponibili; il reconciliation path strict rifiuta un semplice digest fornito dal chiamante e resta indeterminato senza prova verificata. La postura mantiene `provider_recovery_atomic_commit=false` e `financial_settlement_finality_attested=false`. Stato: replay fencing e prove strutturate parziali; non settlement finale né copertura universale degli adapter.
- **W06 Verification:** il runtime distingue verifier, attestazioni firmate e trust store; la postura separa `independent_verifier_configured` da `signed_independent_verifier_configured`. La sola presenza del verifier non è prova indipendente semantica. Stato: richiedere trust store e attestazione verificabile nel profilo protetto.
- **W07 FINCH:** calibratore/holdout implementati, ma `finch_dataset_provenance_attested=false`. Stato: non dichiarare probabilità calibrate su dati reali senza provenienza, rappresentatività e monitoraggio drift.
- **W08 Egress:** policy e lease applicativi, incluso controllo peer da socket reale nei connector che lo invocano; `egress_resolver_provenance_authenticated=false` e `os_egress_enforcement_attested=false`. Stato: non equivale a firewall OS, enforcement radio, DNS pinning o controllo universale dei trasporti.
- **W09 Keys:** journal/memoria possono usare cifratura autenticata e lifecycle locale; `external_kms_attested=false`. Stato: nessuna attestazione KMS/HSM, recovery esterno o rotazione federata dimostrata.
- **W10 Qualification:** registry e gate skill/versione disponibili; `federated_accreditation_authority_configured=false`. Stato: qualifica locale non equivale a credenziale firmata da autorità indipendente.
- **W11 Federation:** voto e quorum per epoch/membership fissata disponibili; `membership_reconfiguration_consensus_attested=false` e `federated_consensus_attested=false`. Stato: journal di voti non equivale a consenso distribuito né replica consistente.
- **W12 Accounting:** ledger e ricevute/reconciliation parziali; `financial_settlement_finality_attested=false`. Stato: manca conferma settlement da fonte esterna e riconciliazione contabile completa.

#### Catena end-to-end e criterio di completamento
- La catena canonica non può essere dichiarata chiusa finché non sono dimostrati nello stesso percorso: principal proof effettivamente composto; grant/approvazione utente; worker envelope e fencing verificato dal destinatario dell'effetto; provider idempotente con status reconciliation indipendente; commit durevole; pubblicazione memoria post-commit; audit e recovery su crash/replay/revoca.
- Non è sicuro colmare i gap con wiring nominale, callback fidate per convenzione, chiavi ephemeral o booleani di readiness. I flag espliciti `false` nella security posture restano fail-closed fino a prove e test d'integrazione.
- Nessuna modifica a `main` o alla baseline congelata; nessun deployment o claim di produzione.


### Ciclo trasversale — serializzazione Recovery, fencing destinatario e replay idempotente (2026-12-29)

#### W02 / W04 — Durable execution lease store
- `DurableExecutionLeaseStore` ora serializza con un `threading.RLock` le operazioni sulla singola connessione SQLite condivisa tra thread: acquire, assert_current, settle, reconcile, mark_indeterminate e close.
- Aggiunto test concorrente con due thread sulla stessa istanza: per la stessa risorsa un solo lease può essere acquisito; il secondo riceve `recovery_resource_lease_held`.
- Commit sorgente `5bc9d8ba484d0fd8406e580032add6e1fad3f523`; test `f11d25174689a7bcd8ab990459426e28f412338d`.
- Il lock protegge una singola connessione/istanza; non costituisce un protocollo di lease federato o un coordinatore multi-node.

#### W02 / W05 / W12 — Recipient-side fencing e replay
- `SQLiteFencedTestRecipient` ora ricontrolla lo stato attivo e la scadenza dopo aver acquisito la transazione SQLite e prima di un nuovo effetto; il tempo di attesa sul lock non estende la validità della lease.
- Una ricevuta già committed può essere recuperata idempotentemente dopo scadenza/settlement, ma soltanto se operation ID, risorsa, digest, fencing token ed epoch coincidono. Una nuova operazione con lease scaduta o non attiva viene rifiutata.
- La connessione SQLite del destinatario è usabile tra thread e le operazioni sulla stessa istanza sono serializzate con lock rientrante. La transazione atomica continua a valere solo per questo destinatario SQLite di riferimento.
- Test aggiunti: scadenza mentre si attende `BEGIN IMMEDIATE` e recupero ricevuta dopo scadenza/settlement.
- Commits sorgente/test iniziali `3c5c86c138577fb98aa9c181c2c7990a05c97ee3` / `e796d6ac77c204f3fe3e578d6e771070dbab62c4`; serializzazione destinatario `7a23936bd93f227c5554f639fbd63c74572f4fc8`.
- La prima esecuzione CI sul precedente HEAD ha rilevato tre regressioni nei test del destinatario (contratto errore per lease già scaduta, connessione SQLite usata dal thread di test, caso di nuova operazione dopo settlement). Queste sono state corrette; la nuova CI sul HEAD `7a23936bd93f227c5554f639fbd63c74572f4fc8` è in corso e non viene anticipato alcun esito.

#### Gate di verifica e limiti
- Sul nuovo HEAD, Source Secrecy è completato con successo; NORYX7 tests, Core Verification, Runner Smoke e JARVIS Polyglot sono in esecuzione; Foundation Verification è pending all'ultimo controllo.
- Il conteggio precedente di `2131 passed, 3 failed, 37 subtests passed` appartiene al HEAD intermedio che ha rivelato le regressioni e non è un risultato positivo.
- Queste modifiche chiudono casi locali di concorrenza, scadenza e retry; non chiudono l'integrazione con provider reali, il fencing remoto, l'atomicità cross-database, la finalità finanziaria o il consenso federato.
- PR #213 resta aperta e draft. `main` e la baseline congelata non sono stati modificati; nessun merge o deployment.

### Follow-up cycle — receipt replay ordering, state concurrency and CI correction (2026-12-29)

#### W02 / W05 / W12 — Receipt replay versus lease expiry
- The recipient preflight now validates proof shape and immutable request binding without rejecting solely because an otherwise valid lease has expired. Under `BEGIN IMMEDIATE`, the recipient first looks up an existing operation receipt and returns it only when resource, action digest, fencing token, recovery epoch and committed outcome match exactly.
- If no committed receipt exists, the recipient then checks that the lease is still active and unexpired before applying any new effect. This preserves idempotent recovery while refusing stale new effects; it does not permit replay with altered operation identity or payload.
- CI exposed test expectation drift after moving the expiry gate: the wrong-resource/digest test must continue to expect `lease_request_binding_invalid`, while the expired-new-operation test expects `lease_expired_or_inactive_before_effect_commit`. Both assertions were corrected on HEAD `af4fb4f91c5bdc3475e84637acdbdc628408aca6`.

#### W03 / State and memory — same-instance concurrent commit
- Added a two-thread test against one `StateStore` instance and its `StateJournal`: both verified commits must succeed, receive unique monotonic sequences 1 and 2, and both be recoverable from the journal.
- This complements the existing test for two independent journal instances contending on one SQLite file. It establishes local in-process serialization only; it does not make StateJournal, ProviderOperationLedger, Recovery or memory one cross-database atomic transaction.

#### CI evidence and limits
- HEAD `e725fa2bbaf7b559757e85f945f3d1020217b43e` failed two recipient assertions because the previous test edit swapped the expected error strings. The source behavior was consistent with the intended contract; the test expectations were corrected in `af4fb4f91c5bdc3475e84637acdbdc628408aca6`.
- On `af4fb4f91c5bdc3475e84637acdbdc628408aca6`, a fresh CI matrix was queued/in progress at the time of this document update. No passing count is inferred from the previous HEAD.
- Recipient remains a SQLite reference implementation; external provider fencing, signed recipient receipts, KMS/HSM-backed identity, system-wide OS egress enforcement, federated lease consensus and cross-database atomic commit remain unimplemented/unattested.
- PR #213 remains open/draft. Main and frozen baseline are not changed; no merge or deployment.

### Defense gate hardening — risk label enforcement (2026-12-29)
- `SecurityEnvelope.risk` was validated as non-empty but then discarded when constructing `AccessRequest`; a `sensitive` envelope could therefore be authorized through the ordinary capability path.
- `DefenseGate` now accepts only the defined `normal` class at this bridge. `sensitive` fails closed with `risk_requires_explicit_review`; unknown classes fail with `invalid_security_risk`. This is intentionally conservative because this bridge currently has no signed, independently verifiable elevated-risk approval token.
- Added regression tests for both sensitive and unknown risk. Source/test commits: `6d4b8de` / `041154f`.
- CI for exact HEAD `041154f4f661e2331612741f465184a182ed06b2` was queued at the time of this update; no result is anticipated.

#### DefenseGate — adapter failure and malformed-decision containment
- The bridge now converts exceptions from the defense authorization call into a deny result and validates the returned decision object, enum values, mode and reason before exposing an allow decision.
- Added regression tests for a controller adapter that raises and one that returns a malformed allow-shaped mapping. Both fail closed.
- Source/test commits: `ce9cc41` / `3b5303e`. These checks harden the in-process bridge only; they do not attest a remote controller, OS policy enforcement or external trust root.

### Cross-boundary validation and resolver freshness recheck (2026-12-29)

#### W01 / DefenseGate — malformed context containment
- `DefenseGate.evaluate` now validates security envelope identifiers as exact UTF-8 strings with bounded encoded length. Mapping access, mapping iteration and `AccessRequest` construction are contained at the input boundary; malformed/custom mappings or invalid session identifiers return a deny result rather than escaping as exceptions.
- Added regression coverage for oversized identifiers, lone-surrogate/non-UTF-8 identifiers, a context Mapping that raises during iteration, and oversized session identifiers.
- Source/test commits: `485904b` / `e975bb6`.

#### W08 / Egress — resolver evidence expiry during signature verification
- Resolver evidence was checked for freshness before invoking the authenticator verifier, but not again after verification. A slow or blocking trust adapter could therefore complete after the evidence expiry and still pass the stale DNS snapshot to peer authorization.
- The egress path now rereads the trusted clock after successful authentication and immediately before peer authorization; invalid clock values or evidence expired during verification are denied.
- Added a connected-loopback regression test whose verifier advances the clock exactly to the evidence expiry. Source/test commits: `5168208` / `47e521e`.

#### CI evidence
- Exact current HEAD: `47e521eabfcb21c4d2e99d68ee188ae44517969b`. Its fresh six-workflow CI matrix was queued/pending at the time of this note. The preceding HEAD `e975bb6` had a Foundation run cancelled when the newer commit superseded it; no result from that superseded matrix is carried forward.
- These are local fail-closed and freshness controls. They do not establish OS-wide egress enforcement, trusted production resolver roots, hardware key custody, or complete runtime composition.

### NSCL — freshness after authenticator verification (2026-12-29)

#### W08 / NSCL — network evidence validity window
- `AuthenticatedNetworkEvidenceVerifier` previously checked the evidence lifetime before invoking the authenticator verifier, then consumed the replay identifier. A slow trust adapter could finish after `expires_at` while the proof was still consumed as valid.
- The verifier now reads the trusted clock again after successful signature verification and immediately before the atomic replay-guard call. Invalid or expired post-verification time fails closed without consuming the evidence identifier.
- Regression test advances the clock from 150 to the exact expiry boundary 200 during verification and asserts the replay guard is never called.
- Source/test commits: `0fc5139` / `7031501`.
- This closes a local freshness race; it does not create the missing production trust root, federated replay authority, or runtime evidence provider.


### Recipient boundary hardening — identifiers and trusted clock (2026-12-29)

#### W02 / W05 / W12 — SQLite recipient input containment
- The SQLite reference recipient now bounds operation and resource identifiers to non-empty strict UTF-8 strings of at most 256 bytes. Invalid Unicode and oversized identifiers are rejected before the lease verifier or SQL statement is invoked. Opaque lease proofs are bounded to 4096 bytes; recipient identity is validated at construction.
- The recipient clock is now an explicit callable dependency when supplied. For new effects, clock exceptions, booleans, negative values and non-integer timestamps fail closed; numeric coercion is not used. Existing committed receipt lookup remains before the expiry gate, preserving exact idempotent recovery.
- Added regression tests for malformed/oversized identifiers, lone-surrogate values, non-callable clock configuration and invalid/unavailable clock outputs. Source/test commits: `32504f6`, `02d6873`, `2276f0c`.
- This remains a SQLite reference recipient with a callback-based lease verifier. These checks do not make the lease authority and recipient transaction atomic across databases, and do not establish remote provider fencing, signed receipts or settlement finality.
- The preceding exact HEAD `787d9b667b20443b16c749276ea2a5b0e57c6e07` has now completed all six workflows successfully. The new recipient-boundary commits are newer and require their own exact-HEAD CI; no test pass is transferred to them.


#### W08 / NSCL — deterministic replay-expiry race evidence
- Strengthened the SQLite replay-guard expiry test so its synchronization event is emitted by the connection wrapper at the actual `BEGIN IMMEDIATE` call. The test now advances trusted time only after the worker has entered the database write-lock wait, then releases the blocker and asserts that no expired evidence ID is consumed.
- This replaces the weaker signal at the worker's first clock read, which did not prove that the worker had reached the lock acquisition boundary.
- Test commit: `ff97d04`. The new exact HEAD still requires fresh CI; no test result is claimed from the earlier green HEAD.


### Verifica trasversale e sincronizzazione exact-head — 2026-12-29 (HEAD `5b67e68413d768dd9793cc0a4b50a7a399ffd4b7`)

#### W02 / W05 / W08 — regressioni temporali e concorrenza locale
- Il destinatario SQLite di riferimento verifica il binding immutabile della lease prima della transazione e ricontrolla lo stato/scadenza dopo `BEGIN IMMEDIATE`, prima di un nuovo effetto. Il recupero di una ricevuta già committed resta idempotente solo per operation ID, risorsa, digest, fencing token ed epoch identici.
- La serializzazione del destinatario sulla singola istanza e la concorrenza tra istanze SQLite distinte sono coperte da test separati. Queste prove non equivalgono a fencing presso un provider remoto né rendono atomico il database delle lease con quello del destinatario.
- Il replay guard NSCL rilegge l'orologio fidato dopo l'acquisizione della transazione. Il test di scadenza durante l'attesa è stato rafforzato: il wrapper di test osserva la chiamata effettiva a `BEGIN IMMEDIATE` prima di avanzare il clock e rilasciare il writer concorrente.

#### Evidenza CI associata all'esatto HEAD
- NORYX7 Tests: **2.156 passed, 37 subtests passed**.
- NORYX7 Core Verification: **2.156 passed, 37 subtests passed**.
- JARVIS Polyglot Verification: Python, Rust e Go **success**.
- Source Secrecy: **success**.
- Runner Smoke: **success**.
- Foundation Verification: **pending**, senza job avviati al momento della lettura. Il gate a sei workflow non è quindi dichiarato interamente verde.

#### Limiti e prossimi gate non eludibili
- Il verifier della lease del destinatario resta un callback che restituisce una lease durevole; il test SQLite non dimostra un commit atomico tra autorità Recovery e risorsa destinataria. La protezione definitiva richiede un protocollo/provider che verifichi il fencing sul confine dell'effetto.
- Restano separati StateJournal, ProviderOperationLedger, Recovery e memoria: nessuna atomicità cross-database è dichiarata.
- Restano aperti i trust root di produzione, KMS/HSM e ciclo chiavi, principal proof/enrollment hosted e Android, verifier semantico indipendente, provenienza FINCH, resolver autenticato, enforcement egress OS/radio, consenso e reconfiguration federati, riconciliazione e settlement finanziario esterni.
- I risultati CI sopra si riferiscono esclusivamente all'HEAD indicato. Non sono prova di deployment, operatività multi-node, scalabilità o readiness di produzione.
- PR #213 resta aperta e draft; `main` e la baseline congelata restano invariati. Nessun merge o deployment.


### Recipient receipt replay — stored integrity verification (2026-12-29)
- W02 / W05 / W12: idempotent replay previously checked operation/resource/digest/fencing token/epoch/outcome binding, then returned the stored receipt digest without recomputing it. A corrupted persisted digest could therefore be surfaced as if it were the original receipt.
- Replay now recomputes the canonical receipt checksum from the verified request binding and stored sequence, validates a positive integer commit sequence and rejects mismatch with `stored_receipt_integrity_failed` before returning a receipt.
- Regression test commits a recipient effect, corrupts the persisted receipt checksum through a separate SQLite connection, reopens the recipient and confirms replay is rejected while the already committed resource state remains unchanged.
- Source/test commits: `93373fa` / `94cf97b`.
- Scope: this is a deterministic corruption/tamper-evidence checksum, **not** a cryptographic signature, authenticated receipt, defense against an attacker able to rewrite both row and digest, remote provider proof, settlement finality or cross-database atomicity. Production use still requires independently authenticated receipt keys and recipient-side fencing at the actual provider boundary.


### Recovery lease admission — independent SQLite instances (2026-12-29)
- W02 / W05: extended the concurrency proof beyond two threads sharing one Python store object. Two independently opened `DurableExecutionLeaseStore` instances now race to acquire the same resource from the same SQLite file.
- The regression asserts exactly one acquisition, one `recovery_resource_lease_held` denial, and exactly one durable active/indeterminate lease row. This exercises the database transaction and unique partial index across independent connections, not merely the in-process RLock.
- Test commit: `4ac9baf`. It remains a single SQLite authority/database, not a distributed lease consensus protocol or remote recipient fence.
- New exact HEAD `4ac9baf1f5ff7377f736cc42cf437bb6a521f4da` has a fresh six-workflow CI matrix queued/in progress; no result is carried forward from earlier commits.


### StateJournal / StateStore — stale independent snapshot containment (2026-12-29)
- W03 / W05: two independently initialized `StateStore` instances can observe the same starting journal sequence. The journal's `BEGIN IMMEDIATE` plus monotonic sequence check rejects a stale append from the second instance.
- Added regression test: first store commits sequence 1; stale second store attempts sequence 1 and receives `state_journal_sequence_conflict`. Crucially, its in-memory map/version remain unchanged (no memory publication before durable append). Reconstructing a fresh StateStore from the journal recovers sequence 1 and can append sequence 2.
- Test commit: `ac6ea71`.
- This is fail-closed conflict detection and restart/reload recovery, not transparent multi-writer consensus. A stale live StateStore must be reconstructed/refreshed; this test does not provide automatic cross-instance merge or atomic commit with ProviderOperationLedger/Recovery.

#### Exact-head CI evidence and outstanding gate
- On the immediately preceding exact HEAD `b6202ddb2344868b174d48e25d2d5afcbd519ae4`, Core Verification and NORYX7 Tests both completed successfully: **2,158 passed + 37 subtests passed** each. JARVIS Python/Rust/Go, Source Secrecy and Runner Smoke also succeeded.
- Foundation Verification for that HEAD was cancelled before a job started. It is not counted as passed.
- The new test commit `ac6ea7175c32e1f276cb5ff3a2783a4ae14e074c` is the current code/test HEAD. At the time of this note, no Actions run was returned for that exact SHA; therefore the new regression has not yet been CI-verified. Prior results are not transferred to it.
- The provider ledger already has an independent-reconciler concurrency test across two SQLite instances; it remains a separate database from StateJournal and Recovery. No cross-database atomicity is claimed.


### Post-commit memory repair — conflict containment and batch atomicity (2026-12-29)
- W03 / memory: runtime commits authoritative state to StateJournal first, then publishes the two deterministic memory records as one batch. Startup reconciliation reconstructs those records from committed state; it uses `put_many_if_absent`, which accepts exact replay and rejects an existing record with different content.
- Added regression test `tests/test_runtime_memory_recovery.py`: deliberately corrupt one existing memory record and remove its batch companion. Reconciliation must raise `committed_memory_record_conflict` and must not partially insert the missing companion. The conflicting record is not silently overwritten.
- Test commits: `9031c9e` and import correction `bbbcee4`.
- This confirms post-commit memory repair behavior for the in-process MemoryStore contract. It does not create one transaction spanning StateJournal and the separate memory database; a failed publication remains a recoverable post-commit gap, and a conflicting record requires investigation rather than automatic overwrite.
- The immediately preceding code/test HEAD `ac6ea7175c32e1f276cb5ff3a2783a4ae14e074c` passed Core and NORYX7 Tests with **2,159 passed + 37 subtests** each; JARVIS, Runner Smoke and Source Secrecy succeeded. Foundation's Python compile and complete pytest stage succeeded; Android Browser verification was still running at the last observation.
- Current code/test HEAD `bbbcee47116e98a7162dda493871463e9429a4f9` adds the memory conflict regression and needs its own fresh CI result. No result from `ac6ea71` is transferred to this newer test.


### Identity authorization replay — cross-instance nonce consumption (2026-12-29)
- W01 / identity: added `tests/test_identity_registry.py` to exercise the SQLite-backed `IdentityRegistry.consume_authorization_nonce` path through two independently opened registry instances sharing one durable database.
- Concurrent attempt with the same trusted Ed25519 identity and authorization nonce must yield exactly one consumption and one `authorization_grant_replayed` rejection. Both instances must observe the durable replay tombstone.
- A second test closes and reopens the registry, then confirms the nonce remains consumed and cannot be reused.
- Code/test commit: `ac5f3c8`. This validates single-authority SQLite replay protection across local connections and restart; it does not establish a federated replay authority across independent nodes or devices.
- Previous exact code/test HEAD `bbbcee47116e98a7162dda493871463e9429a4f9` passed Core and NORYX7 Tests with **2,160 passed + 37 subtests** each; JARVIS Python/Rust/Go, Source Secrecy and Runner Smoke succeeded. Foundation was cancelled for that intermediate SHA.
- Current code/test HEAD `ac5f3c80fa01493c8221a02ac7d2269f6275b8c0` adds two new identity-registry tests and requires fresh exact-head CI. Do not transfer the preceding counts to this new SHA.


### Identity revocation race + egress live-policy recheck (2026-12-29)
- W01 / identity: added `test_authorization_consumption_and_identity_revocation_serialize_across_registries` (`eae09e4`). Two independent SQLite-backed registries race consumption of an authorization nonce against revocation of the same identity. Valid outcomes are: consumption commits before revocation, or revocation commits first and consumption is denied as `agent_identity_not_trusted`. After the race, both registries must observe the identity as untrusted; no later nonce can be consumed. A replay tombstone exists iff consumption won the serialized order.
- W08 / egress: added `test_resolver_verification_cannot_outlive_live_egress_rule_revocation` (`25b4472`). The resolver authenticator callback revokes the live host/port allow-list entry while proof verification is running. The subsequent connected-peer authorization must read current policy and deny, even though the resolver proof itself is valid.
- These tests exercise SQLite-backed identity transaction serialization and post-verification egress policy re-check. They do not prove OS-wide egress enforcement, socket teardown, federated identity authority, or distributed consensus.
- Exact prior code/test HEAD `87cc9f5b2576346ed4c312186b58c17ab8082f6a`: Core and NORYX7 Tests each **2,162 passed + 37 subtests**; JARVIS, Source Secrecy and Runner Smoke succeeded. Foundation Verification remained pending without a final job result.
- Current code/test HEAD after these additions: `25b447206634d0bcec3a0f48d913f1bfcb9e63f0`. Both new tests require fresh CI on this exact SHA; no prior result is carried forward.


### Agent Fabric revocation recheck at dispatch boundary (2026-12-29)
- W01 / Agent Fabric: `a153d80` rechecks the agent identity trust anchor after the principal-authorization callback and immediately before invoking `AgentCore.run`.
- `2aca48c` adds `test_identity_revoked_during_principal_authorization_is_not_dispatched`: the authorization callback revokes the selected agent identity and returns approval; dispatch must then fail closed and the agent's run method must remain uncalled.
- This closes the deterministic callback-induced stale-trust path. It is not a distributed revocation lease or an atomic transaction spanning identity registry and agent execution; a narrow race can still exist between the final trust read and invocation. A stronger cross-process guarantee needs an explicit bounded dispatch lease/epoch protocol, not a long-lived SQLite transaction around agent code.
- Latest code/test HEAD `2aca48c80cf68faa5aba59425c59dccd60a88829`; its CI was queued when inspected, with no completed result yet. The earlier success on Core, NORYX7 Tests, JARVIS, Source Secrecy and Runner Smoke belongs to HEAD `05450c8635bdb61ae764f08dd34553018b3644f0`, not to this code/test HEAD. Foundation was pending on `05450`. Current documentation HEAD is `900b8b45bd35dbd86a66b5596fd9f4a7757aa799` and needs its own fresh CI.


### Agent Fabric skill-qualification revocation recheck (2026-12-29)
- W01 / Agent Fabric: `f30b435` rechecks the selected agent's required skill qualification after the principal-authorization callback and immediately before dispatch.
- `9e65f61` adds `test_skill_revoked_during_principal_authorization_is_not_dispatched`: the callback transitions the skill from approved to revoked and returns approval; the agent must not execute.
- Together with the identity recheck, this closes two deterministic callback-induced stale-eligibility paths. Neither is a distributed dispatch lease: the narrow interval between the final state reads and method invocation remains, and cross-node guarantees require a separate bounded dispatch epoch/lease protocol.
- Fresh CI is required for the resulting code/test and documentation HEADs; no earlier workflow result is carried forward.

## NSCL — DTNMA alignment and cross-segment acceptance gates (2026-12-29)

RFC 9675 (IETF, November 2024) is a useful architectural reference for challenged networks: asynchronous operation, intermittent or unidirectional links, local autonomy, and operation without assuming DNS, a certificate authority, or continuous end-to-end connectivity. It is an **Informational logical architecture**, not a functional implementation specification and not proof that NORYX7 already provides these capabilities. Reference: https://www.rfc-editor.org/rfc/rfc9675.html

NORYX7 adopts the relevant operating constraints without treating RFC 9675 as a dependency or as a replacement for its own trust, identity, recovery, and authorization model.

### Cross-segment invariants

1. **Local autonomy is not federated authority.** A disconnected node may perform only locally authorized read/compute/commit operations against verified local state and a valid offline snapshot. It cannot infer quorum, membership-change, key/policy-change, or external-effect authority from loss of connectivity.
2. **Evidence is bound to a live context.** Network evidence binds node, principal, runtime, Recovery epoch, state version, and membership epoch. The verifier rechecks the context after authenticator verification and after replay-guard consumption. A context change during either callback makes the evidence unusable for admission.
3. **Reconnection is reconciliation, not merge.** Offline queue entries remain pending until matched against authoritative committed state. Conflicts are rejected; state changes during reconciliation are fenced.
4. **Federation is epoch-scoped.** Durable vote evidence is pinned to one membership digest per epoch. This is not yet a membership transition protocol, quorum handoff, or split-brain resolution service.
5. **Agent dispatch is revalidated.** Identity trust and skill qualification are checked again after principal authorization callbacks. A distributed dispatch lease/epoch is still required to close the final check-to-invocation race.
6. **Egress is not globally enforced.** Local allowlists, leases, connected-peer checks, and resolver evidence do not replace OS firewall/cgroup enforcement or prevent bypass by code that does not use the policy API.
7. **External effects require independent finality.** Recipient fencing, authenticated receipts, and settlement-finality evidence must all be established before an external effect is admitted. A local journal entry alone is not settlement proof.

### Required adversarial acceptance matrix

| Scenario | Required safe outcome | Current evidence / remaining gap |
|---|---|---|
| Loss of all uplinks | Permitted local work only; no inferred federation authority | Local NSCL admission policy exists; no multi-device transport test |
| Node identity or Recovery epoch revoked during evidence authentication | Reject evidence; do not admit action | Regression test covers authenticator callback and replay-guard callback; distributed atomic lease remains open |
| Offline state changes before commit | Reject or queue for reconciliation; never silently overwrite | Offline runtime has local version fencing; production NSCL evidence composition is not enabled by default |
| Reconnect with divergent state | Preserve conflict and require verified reconciliation | Local durable queue/state reconciliation exists; no cross-node conflict protocol |
| Membership differs within the same epoch | Reject the conflicting membership | Durable journal pins membership digest; authorized epoch transition/handoff remains open |
| Agent identity/skill revoked during principal authorization | Do not dispatch | Deterministic callback-race regression tests exist; final check-to-invocation race remains |
| Egress lease/rule revoked | Deny new authorization | Local policy rechecks durable lease/rule; OS-wide enforcement and active socket teardown remain open |
| External recipient cannot prove fencing/finality | Deny external effect | NSCL policy requires fencing, receipt and finality flags; independent production trust adapters remain absent |

### Completion rule

Do not label NSCL or the federated security architecture production-ready until tests run across at least two independently persisted node instances and exercise partition, delayed/reordered delivery, replay, revocation, restart, membership transition, reconciliation conflict, and recovery. Each test must identify the trust authority and prove that a stale or untrusted node cannot promote local state into a federated or external commitment.

This section records design alignment and testable gates. It does not claim that DTN transport, peer discovery, a production trust root, OS-level egress enforcement, federated consensus, or hardware-backed key custody has been implemented.


## Exact-head verification closure and next cross-fabric gates (2026-12-29)

### Exact PR head: `a5e0181f5b629f68f1dd3b837c641a841d85d65a`

The six GitHub Actions workflows associated with this exact PR head completed successfully:

- NORYX7 Tests: **2,168 passed + 37 subtests passed**.
- Core Verification: **2,168 passed + 37 subtests passed**.
- Foundation Verification: **success** (the complete Foundation job, including its Android/browser verification stage, completed successfully).
- JARVIS Polyglot Verification: **success**.
- Source Secrecy: **success**.
- Runner Smoke: **success**.

This is exact-head CI evidence for the branch head above. It is not evidence of merge, deployment, production trust-root availability, multi-device federation, or production readiness. PR #213 remains draft/open; main and the frozen architecture baseline remain unchanged.

### Cross-fabric composition gap confirmed by source inspection

- `OfflineRuntime` can enforce NSCL admission at both `LOCAL_COMPUTE` and `LOCAL_COMMIT` when an exact `NetworkContinuityController` is supplied. The regression suite covers denied compute, denied commit, and Recovery-epoch drift between compute and commit.
- `NORYXRuntime.configure_offline()` accepts that controller, but the canonical `OperationalNORYXRuntime` constructor does not yet accept or compose a production network-evidence context provider, authenticator, replay authority, or trusted clock. Its `security_posture()` therefore correctly reports `network_continuity_admission_enforced: false` rather than inferring enforcement from the existence of NSCL classes.
- Do not flip that readiness flag by configuration presence alone. The next implementation gate is a typed composition root that binds the controller to the same runtime principal, Recovery epoch, state version, membership epoch, and trusted clock used by the operational runtime, and exposes the gate only after all required trust dependencies are validated.
- The current offline controller remains opt-in; absence of a controller preserves compatibility behavior. Protected operational profile must not silently treat that compatibility path as NSCL-protected.

### Parallel workstream closure conditions

1. **W01/W04/W10 — agent dispatch:** callback-induced identity and skill revocation are rejected. The remaining check-to-invocation interval requires a bounded dispatch lease/epoch; do not hold SQLite transactions across agent execution.
2. **W03/W05/W12 — commit and effects:** StateJournal, memory, Recovery and provider ledger remain separate durability domains. Continue crash-point tests and reconciliation; do not claim cross-database atomicity or settlement finality.
3. **W08/NSCL — network boundary:** authenticated evidence, freshness, replay and context rechecks exist as local primitives. Production resolver provenance, OS-wide egress enforcement and multi-node replay authority remain separate gates.
4. **W11 — federation:** durable votes are pinned to a fixed membership digest per epoch. Authorized membership transition, quorum handoff, split-brain handling and distributed consensus are not implemented by the local journal.
5. **W06/W07 — verification and intelligence:** structural output verification and heuristic/calibrated score components must remain distinct from independent semantic verification and trusted dataset provenance.
6. **W09 — key custody:** encrypted persistence still depends on externally supplied stable key material. KMS/HSM or hardware-backed key provisioning, rotation, revocation and recovery require real adapters and attestation.

The next cross-segment milestone is not another isolated readiness boolean: it is one end-to-end operational path whose identity, Recovery epoch, network evidence, agent qualification, ActionGate decision, provider operation ID, independent verification, durable state commit, memory publication, and external receipt all refer to the same execution context. Every transition must have a crash/restart and revocation test. Until that composition exists, report each primitive separately and keep the overall production gate closed.
