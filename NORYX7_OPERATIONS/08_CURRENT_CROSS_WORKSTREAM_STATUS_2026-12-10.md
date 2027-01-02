# NORYX7 — Current Cross-Workstream Integration Status

Date: 2026-12-10  
Repository: `aadrian080404-prog/noryx77`  
PR: #213 — `integration/postit-inventory-2026-12-02`  
Exact verified HEAD: `e5ce4ce0faf3ce7d2850d5937b4c18028f9a4160`

## 1. Exact-HEAD verification

All six GitHub Actions workflows associated with this exact commit completed successfully:

| Workflow | Exact result |
|---|---|
| NORYX7 tests | 1,528 passed |
| NORYX7 Core Verification | 1,528 passed; 34 subtests passed |
| NORYX7 Foundation Verification | 1,528 passed; Android Browser Gradle verification: BUILD SUCCESSFUL |
| JARVIS Polyglot Verification | Python 22 passed; Rust and Go jobs succeeded |
| Source Secrecy | success |
| Runner Smoke | success |

These are CI results for the exact HEAD above. They are not a production-readiness or security-proof claim.

## 2. Cross-workstream state

### W01 — Authenticated principal
Ed25519 principal proof is wired into the optional protected HTTP gateway profile: `/v1/session/challenge` issues a body-bound challenge, `/v1/session` consumes the Ed25519 proof and issues an authenticated-principal session, and `/v1/execute` revalidates the key under an active-principal lease before dispatch. Gateway construction requires durable proof storage and a protected worker-envelope runtime. Enrollment remains authority-controlled/pre-enrolled; there is no public enrollment governance workflow or external KMS/HSM custody. The authenticated profile is opt-in; legacy profile client IDs remain untrusted labels.

### W02 — Canonical worker execution
The canonical HYPERSYNTH path constructs `WorkerExecutionEnvelope` and calls `CanonicalWorkerAdapter` when `require_worker_envelope=True`. The adapter validates the complete envelope before dispatch and revalidates mutable authorities after execution. The mode remains opt-in, not default. It preserves ToolExecutor/ActionGate and direct ActionGate paths, identity checks, UIF/context, qualification, Recovery and result admission. Runtime principal, worker identity and optional authenticated end-user principal remain distinct.

### W03 — State and memory
The shared `enable_wal` initializer is used by StateJournal, provider ledger, egress, encrypted storage, attestation nonce storage, durable Recovery, federation vote journal, and both durable principal-proof stores. Encrypted SQLite memory has transactional `put_many_if_absent` for idempotent post-commit repair. StateJournal and memory are separate databases, so crash recovery/reconciliation remains necessary; no cross-database ACID transaction is claimed. StateJournal plaintext compatibility remains possible unless encryption is configured.

### W04 — Recovery and scheduling
Recovery supports bounded in-process concurrent admission for in-memory controllers and fences transitions against active work. SQLite-backed controllers reject this process-local concurrent admission API because durable cross-process leases are not implemented. HYPERSYNTH's canonical plan loop remains sequential. No distributed scheduler, lease or cancellation guarantee is claimed.

### W05 — Provider effects
ProviderOperationLedger and ResilientProviderExecutor support stable operation IDs, durable attempt/effect state, replay fencing and explicit reconciliation. The integration is optional and not universal across every provider/tool entrypoint. Provider-specific signed status/receipts and settlement remain open.

### W06 — Independent verification
The runtime has verification-stage and commit-evidence checks, and supports a separately supplied independent verifier path. The default structural output verifier is not itself an independently operated semantic proof system. Missing independent evidence blocks commit where the independent-verification gate is required.

### W07 — FINCH calibration
Isotonic calibration and holdout separation/baseline gates exist. A trusted, independently sourced production holdout population, operational drift monitoring and external validation are not established.

### W08 — Egress and device enforcement
Application-level egress policy and expiring leases are persisted and enforced by NORYX7 adapters. OS firewall enforcement, DNS/IP pinning, redirect/socket enforcement and physical radio control are not established.

### W09 — Key custody
Authenticated encryption and local encrypted persistence exist; key material remains external to encrypted-record SQLite. External KMS/HSM custody, rotation authority, revocation and disaster recovery remain open.

### W10 — Qualification authority
Skill qualification lifecycle, exact-version checks and dispatch/result-admission checks exist, with optional durable registry support. Independently signed reviewer attestations and federated qualification authority remain open.

### W11 — Federation
Fixed-membership-epoch quorum evaluation and durable signed-vote journaling exist. Distributed consensus, membership reconfiguration, partition-safe quorum transitions and replicated proposal/payload recovery remain open.

### W12 — Financial finality
Stable operation identity and durable provider attempt/reconciliation records exist. Signed provider receipts, settlement reconciliation, double-entry accounting and independently auditable financial finality remain open.

## 3. Ordered integration gates

1. Complete W01 authority-governed enrollment, external key custody and deployment-profile governance; keep the authenticated gateway profile explicitly configured and fail closed.
2. Decide and test the strict worker-envelope rollout policy; retain opt-in/fail-closed behavior until every runtime profile can supply the complete authority set.
3. Keep HYPERSYNTH sequential until atomic budget reservation, dependency safety, recovery fencing, cancellation/drain and external-effect reconciliation are demonstrated. Durable Recovery currently denies process-local concurrent admission.
4. Require ledger-aware routing for every externally effectful capability and reconcile crash-after-effect/lost-response states with provider-specific evidence.
5. Close independent verifier provenance, FINCH holdout/drift governance, OS/network egress enforcement, external key custody, distributed membership/quorum safety and settlement/accounting finality.

## 4. Non-claims and repository integrity

No claim is made of impenetrable security, production readiness, distributed execution, cross-database atomicity, universal provider reconciliation or financial finality. PR #213 remains open/draft/unmerged. `main` and `architecture-freeze-2026-09-06` remain untouched.


## 5. Principal-proof startup hardening — W01/W09 (2026-12-10)

Both `PrincipalKeyRegistry` and `PrincipalProofAuthority` now initialize SQLite WAL through the shared bounded retry helper. This closes the duplicated one-shot journal-mode initialization path and aligns principal trust-anchor/challenge stores with the other durable subsystems. A focused regression test asserts both constructors use the helper and leave the database in WAL mode. The change does not add enrollment, external key custody or distributed authority.


## 6. Cross-workstream persistence hardening and exact-HEAD CI — 2026-12-10

Exact verified HEAD: `23ec2baf14258605d568d00ccab9fcf84b3e9fb8`.

All six GitHub Actions workflows completed successfully for this exact HEAD:

| Workflow | Exact result |
|---|---|
| NORYX7 tests | 1,531 passed |
| NORYX7 Core Verification | 1,531 passed; 34 subtests passed |
| NORYX7 Foundation Verification | 1,531 passed; Android Browser: BUILD SUCCESSFUL |
| JARVIS Polyglot Verification | success |
| Source Secrecy | success |
| Runner Smoke | success |

Additional SQLite initialization convergence:

- W03/W09: `core/key_lifecycle.py` now uses the shared bounded `enable_wal` initializer; its regression test verifies the helper invocation and resulting WAL mode.
- W03/W10: `core/skill_qualification.py` now uses the same initializer; its regression test verifies the helper invocation and resulting WAL mode.
- W03: `test_postcommit_memory_reconciliation_is_idempotent_across_runtime_connections` exercises two runtime instances and concurrent reconciliation against shared durable state. The complete Foundation suite confirms the test collection includes the new test.

The shared initializer remains fail-closed: it retries only SQLite BUSY/LOCKED outcomes within a bounded deadline and rejects any result other than WAL. These changes align local durable-store initialization; they do not provide cross-database ACID, external KMS/HSM custody, distributed leases, or universal provider-ledger coverage.

## 7. Remaining cross-workstream gates

The previously listed W01–W12 gaps remain materially unchanged. In particular, do not interpret SQLite WAL convergence as distributed transaction safety; do not promote the worker-envelope opt-in to a default before full authority coverage; do not introduce concurrent HYPERSYNTH execution before durable Recovery leases, cancellation/drain and external-effect reconciliation are demonstrated; and do not claim provider settlement, independent semantic verification, production FINCH holdout governance, OS-enforced egress, external key custody, federation reconfiguration safety, or financial finality.

PR #213 remains open/draft/unmerged. The `main` branch and frozen `architecture-freeze-2026-09-06` baseline remain untouched.


## 8. W04/W05/W06 boundary audit and Foundation retry — 2026-12-10

Audit reference HEAD: `d1be2df455b5e8a1acb82df9419805ebcf1f9735`.

### Exact CI outcome for the audit reference

- NORYX7 tests: success.
- NORYX7 Core Verification: success.
- JARVIS Polyglot Verification: success.
- Source Secrecy: success.
- Runner Smoke: success.
- Foundation Verification: failed during Gradle dependency resolution. Maven Central returned HTTP 429 (Too Many Requests) for Android Gradle plugin transitive artifacts; the failure occurred before a meaningful Android source compilation result. This is an infrastructure/dependency-resolution failure, not a passing Android verification and not evidence of an Android source defect.
- The failed Foundation job was explicitly re-run as a retry of that job only. Its retry result must be recorded separately and must not be conflated with the original run or treated as complete until observed.

### W04 — Recovery/fencing audit

The SQLite-backed RecoveryController rejects its process-local concurrent-admission API with `durable_concurrent_admission_unavailable`. Existing cross-controller tests exercise durable SQLite write serialization against a recovery transition. This is not a distributed lease service: active-operation ownership, lease expiry/renewal, worker cancellation/drain and cross-process fencing tokens are not established. The canonical HYPERSYNTH execution plan therefore remains sequential; no parallel admission is promoted.

### W05 — Provider effect classification and ledger coverage

The ToolExecutor capability registry has explicit effect classes (`pure`, `idempotent`, `non_idempotent`, `unknown`). Declared `idempotent` and `non_idempotent` actions are denied unless a ResilientProviderExecutor with a durable ProviderOperationLedger, a valid agent principal and stable execution/action identity is available. Strict mode can reject `unknown` effect classes. The legacy/non-strict unknown or pure handler route remains compatible and must not be interpreted as a universal production-safe effect policy.

A separate ProviderExecutionGateway exposes an optional ledger. When configured, it requires a stable operation ID and routes through ResilientProviderExecutor. Without a ledger, its legacy ExecutionFabric route can dispatch a provider handler but the Provider contract itself has no explicit effect-class metadata. Therefore this route cannot reliably distinguish a read-only operation from an external side effect. Do not solve this by attaching a ledger indiscriminately to all provider calls. The next safe design step is to make effect classification an explicit, versioned provider/capability contract and define fail-closed behavior for unknown effects before widening ledger enforcement. Provider receipts/settlement remain open.

### W06 — Digest and verification semantics

The evidence digest functions bind canonical ContextSnapshot content/version/source IDs and the complete ActionSpec fields/parameters, rejecting unsupported values and derived contract types. Their own module contract explicitly does not authenticate the evidence producer, authorize an action, or prove referenced qualification/route/provider authority. The default VerificationEngine output check is structural (non-null/non-empty); subtask verification checks exact route/result coverage and bounded canonical output, but these checks are not an independently operated semantic proof system. Preserve the independent-verifier gate and do not promote a digest match into semantic truth.

### Integrity constraints

PR #213 remains open/draft/unmerged. The main branch and frozen `architecture-freeze-2026-09-06` baseline remain untouched. No parallel HYPERSYNTH execution, universal provider-ledger claim, distributed Recovery lease claim, or independent semantic-proof claim is introduced by this audit.


## 9. Versioned provider effect contract — W05 (2026-12-10)

Source reference before this documentation commit: `1a47b5def3bb8803590aa0e13c4a620a327cbc8c`.

The provider contract now carries explicit `effect_class` (`pure`, `idempotent`, `non_idempotent`, or `unknown`) and `contract_version` metadata. ProviderRouter validates the declared effect class and non-empty bounded contract version at registration.

ProviderExecutionGateway behavior:

- `pure`: direct ExecutionFabric dispatch under the existing per-call authorization boundary; no artificial side-effect ledger entry is created.
- `idempotent` / `non_idempotent`: durable ProviderOperationLedger and stable operation ID are mandatory; execution uses ResilientProviderExecutor.
- `unknown`: denied when strict effect classification is enabled, and denied whenever a ledger-backed gateway is configured. The compatibility gateway without a ledger can still run legacy unknown providers, but this mode is explicitly not a production-safe effect policy.

The gateway's strict policy is opt-in to preserve legacy callers while allowing deployments to fail closed. It does not imply all runtime profiles have migrated to strict mode. Tests cover unknown-effect denial, pure-provider bypass of the ledger, side-effect ledger requirement, invalid effect metadata, stable operation IDs and reconciliation/replay fencing. The first CI attempt exposed two reconciliation tests whose provider fixtures had not declared their effect class; both fixtures were corrected before the final exact-HEAD cycle.

This change closes the ambiguity in the gateway's provider contract for deployments that opt into the explicit policy. It does not automatically migrate all Provider registrations, supply signed provider receipts, or complete settlement/financial finality. W05 universal coverage therefore remains open until all effectful registrations and production profiles opt into the contract and their provider evidence is independently verified.

### Final-cycle status

The full six-workflow CI cycle for the post-fix source/test HEAD is intentionally run after this dossier update. Record only the final exact-HEAD results in the next addendum; do not reuse results from intermediate commits or cancelled runs.


## 10. JARVIS provider-route migration audit — W05/W12 (2026-12-11)

Audit reference HEAD: `040c09bf21331b7160f3cb1856dcc45115fc0be8`.

A source-level trace found that the versioned provider effect contract added to `ProviderRouter` / `ProviderExecutionGateway` is not yet the enforcement boundary for the JARVIS runtime path:

- `jarvis/core/runtime.py` constructs `ProviderExecutionGateway()` without a ledger, but the canonical `_execute_provider_capability` path does not call that gateway.
- The JARVIS path instead calls a separate `ResilientProviderExecutor()` without a durable `ProviderOperationLedger`. That executor may generate an operation ID when none is supplied, so the ID is not a caller-recoverable identity after a process crash.
- The JARVIS provider registration path does not require or inspect `Provider.effect_class` / `contract_version`. Legacy registrations therefore retain the default `unknown` class and can still enter the resilience executor.
- `build_http_provider` currently returns a provider with `supports_idempotency_key=True`, but leaves effect classification at the default `unknown` and does not expose a contract-version argument. Passing an idempotency header is not proof that the remote provider durably honors it.
- The direct JARVIS E2E tests demonstrate provider execution through commit/trace, but they do not prove durable ledger admission, caller-stable operation identity, provider effect classification or crash-after-effect reconciliation.

This means section 9 closes the ambiguity only for callers that actually use the configured `ProviderExecutionGateway`; it does not close W05 across the JARVIS route. Do not mark W05 universal coverage complete and do not infer financial finality from the HTTP idempotency header.

### Required next integration gate

1. Route JARVIS provider dispatch through one canonical gateway/executor boundary; remove or justify the currently unused gateway instance and avoid parallel policy implementations.
2. Propagate a deterministic operation identity from the admitted execution/action identity; never substitute a process-generated ID when crash recovery needs the caller to recover the same operation.
3. Require explicit versioned effect metadata. `pure` may use the authorized non-ledger path; `idempotent` / `non_idempotent` require the durable ledger and stable operation ID; `unknown` fails closed in the production profile.
4. Add JARVIS integration tests for pure dispatch, unknown-effect denial, missing-ledger denial, stable-ID replay fencing, lost-response indeterminate state and independently authorized reconciliation. Preserve the existing ActionGate, principal authorization, Recovery and verification boundaries.
5. Keep legacy compatibility behind an explicit non-production profile until all provider registrations are migrated. Do not silently change existing provider fixtures to claim stronger semantics than the remote provider contract supplies.

No source behavior is changed by this audit addendum. The six successful workflows on HEAD `040c09bf21331b7160f3cb1856dcc45115fc0be8` remain the verification evidence for that HEAD only. PR #213 remains open/draft/unmerged; `main` and the frozen architecture baseline remain untouched.


## 11. Cross-workstream boundary refresh — W03/W04/W06/W08/W09/W11 (2026-12-11)

Audit reference code HEAD: `bbe11959263806f03d732039eb9d4866269365a1`.

This addendum records source-level boundaries observed on the current integration branch. It does not claim that these open items are resolved:

- **W03 — StateJournal encryption policy:** `StateJournal` supports authenticated encryption when a cipher and stable key ID are supplied, and can require encryption with `require_encryption=True`. The default remains a plaintext-compatible mode for legacy callers. Production composition must explicitly require encryption; do not describe the journal as encrypted merely because encrypted memory storage is available elsewhere. The memory hierarchy hardening on this HEAD is an in-process bounded index, not a durable memory backend.
- **W04 — Recovery admission:** the durable SQLite-backed controller deliberately rejects `run_concurrent_if_normal` because its active-operation counter is process-local. Durable state visibility is not equivalent to durable worker leases, ownership, expiry/renewal, cancellation/drain or cross-process fencing. Keep the canonical HYPERSYNTH path sequential until those guarantees are implemented and tested.
- **W06 — Verification:** `VerificationEngine.verify_output` currently establishes output presence/shape, not semantic correctness, provenance authenticity or an independent proof. Digest binding remains an integrity relation over canonical inputs, not a semantic verdict.
- **W08 — Egress:** policy and leases remain application-level controls. They do not establish OS firewall enforcement, DNS answer pinning, redirect/socket enforcement or physical radio control.
- **W09 — Key lifecycle:** local key lifecycle and encrypted storage do not by themselves establish external KMS/HSM custody, independent revocation authority or disaster recovery.
- **W11 — Federation:** the vote journal persists signed-vote evidence and binds a fixed epoch to a membership digest. It does not provide distributed consensus transport, membership reconfiguration, replicated state or partition-safe finality.
- **W05/W12 — JARVIS provider route:** the section 10 migration gate remains open. The canonical provider gateway and durable ledger are not yet the JARVIS dispatch path; no universal ledger, provider receipt or settlement claim is made.

### Verification snapshot for the code HEAD

At the latest poll, the five non-Foundation workflows for `bbe11959263806f03d732039eb9d4866269365a1` had completed successfully. Both Python test workflows reported **1,543 passed and 34 subtests passed**. Foundation had completed Python compilation and the complete pytest step, while the NORYX Browser/Android verification step was still running. Therefore the exact-HEAD six-workflow gate remains pending; no Foundation success is claimed in this addendum.

PR #213 remains open, draft and unmerged. `main` and `architecture-freeze-2026-09-06` remain untouched. This addendum is documentation only and does not change runtime behavior.


## 12. Cross-workstream revalidation — exact code HEAD ca97c34c232309d96bce99fe60e6ee665f846ebc (2026-12-11)

This addendum refreshes the source-level evidence against the current branch code, rather than carrying forward earlier HEAD observations. It is documentation-only.

### W01 / W10 — qualification and identity
- The operational skill-qualification registry supports optional durable SQLite state and guarded snapshot refresh. This is stronger than an in-process-only registry, but it does not by itself establish an independent signed reviewer authority, federated trust roots or external revocation governance.
- Qualification remains an eligibility gate, not a substitute for principal authentication, per-action authorization or ActionGate.

### W02 / W04 — canonical execution and recovery
- `core/recovery.py` persists recovery state and epoch in SQLite.
- Its source explicitly denies `run_concurrent_if_normal` for a durable controller because active-operation admission accounting remains process-local; durable cross-process leases and fencing are not present in this path.
- Keep canonical HYPERSYNTH execution sequential under this controller until durable ownership, expiry/renewal, cancellation/drain and cross-process fencing are implemented and tested. A local concurrency primitive is not a distributed worker scheduler.

### W03 / W09 — state, memory and key authority
- `StateJournal` still supports a plaintext-compatible legacy mode unless composition supplies a cipher and key ID and enables `require_encryption=True`. Production composition must set the requirement explicitly.
- `EncryptedMemoryStore` requires a key ID for each write (or a configured default) and can use the optional durable encrypted record backend. This does not imply the separate StateJournal is encrypted.
- `KeyLifecycle` documents that SQLite stores lifecycle metadata only; raw key custody remains the responsibility of an external KMS/HSM adapter. External custody, independent revocation and disaster recovery are not proven by local metadata persistence.

### W05 / W12 — HTTP metadata is plumbed; JARVIS still bypasses the canonical gateway
- The current HTTP provider builder and `JarvisRuntime.register_http_provider` now accept and preserve explicit `effect_class` and `contract_version` metadata. The default remains `unknown`, preserving legacy compatibility.
- Source inspection of `jarvis/core/runtime.py` confirms that `register_provider` registers into both `provider_execution` and `provider_resilience`, but `_execute_provider_capability` still invokes `self.provider_resilience.execute` directly.
- The JARVIS runtime constructs `ProviderExecutionGateway()` without a durable ledger, and the canonical provider capability callback does not call that gateway. The callback also does not pass a caller-stable operation ID to the resilience executor; without a ledger the executor may generate one locally.
- Consequently, the JARVIS route still does not enforce the versioned effect-class policy, does not require a durable ledger for effectful providers, and does not provide caller-recoverable operation identity for crash reconciliation. Explicit HTTP metadata being available is not equivalent to dispatch enforcement.
- Do not mark W05 universal provider-effect coverage complete. Do not treat `Idempotency-Key` support as proof of provider-side idempotency, signed receipts or settlement finality.

### W06 / W07 — verification and calibration
- `VerificationEngine.verify_output` remains a structural output check; it is not an independent semantic verifier, authenticated provenance system or formal proof.
- FINCH retains the explicit heuristic severity semantics. The isotonic calibrator has a separate holdout gate and rejects training/holdout evidence-ID overlap, but no independently sourced, trusted production holdout dataset is established by these source changes alone.

### W08 — egress
- SQLite-backed policy and expiring leases provide application-level persistence and cross-instance visibility. The source explicitly does not install an OS firewall, pin DNS answers or control a physical radio. Redirect validation and socket-level enforcement remain separate integration work.

### W11 — federation
- The vote journal binds persisted votes to a fixed membership epoch and digest, revalidates the durable snapshot and signatures, and rejects conflicting membership within an epoch.
- It remains an evidence journal/quorum evaluator, not distributed consensus transport, membership reconfiguration, replicated state or partition-safe finality.

### Exact-HEAD verification boundary
- At the time of this addendum, five workflows on HEAD `ca97c34c232309d96bce99fe60e6ee665f846ebc` had completed successfully: NORYX7 Tests, Core Verification, JARVIS Polyglot Verification, Source Secrecy and Runner Smoke.
- Both Python test workflows reported **1,544 passed and 34 subtests passed**.
- Foundation Verification had started and was in progress; its dependency-install step was running. No Foundation success is claimed here.
- This addendum is documentation-only and will produce a new HEAD. The above CI evidence applies only to the exact code HEAD stated above and must not be transferred to the documentation commit.

PR #213 remains open, draft and unmerged. `main` and `architecture-freeze-2026-09-06` remain untouched. No production-readiness, universal ledger, independent semantic-proof, distributed consensus or distributed execution claim is made.


## 13. JARVIS provider gateway integration — exact code HEAD 408c68db4f9d8f97661b4ad18f6979109f2ca914 (2026-12-11)

This addendum records the W05/W12 integration and its exact-HEAD verification boundary.

### Canonical provider dispatch
- `JarvisRuntime._execute_provider_capability` now dispatches through `ProviderExecutionGateway`, rather than calling a separate `ResilientProviderExecutor` directly.
- `JarvisRuntime` accepts an optional externally managed `ProviderOperationLedger`. The caller owns its lifecycle; the runtime does not silently close an injected ledger.
- The gateway uses one resilience executor bound to its own provider router. Legacy unknown-effect providers remain executable only when no ledger is configured and strict classification is disabled; that compatibility route still has no durable crash-recovery guarantee.
- When a ledger is configured, unknown-effect providers fail closed. Explicit `idempotent` / `non_idempotent` providers require the ledger and a stable operation ID. `pure` providers remain on the authorized non-ledger path.
- The legacy `JarvisRuntime.provider_resilience` attribute remains available for compatibility, but the canonical provider capability callback uses the gateway.

### Stable operation identity
- The bridge derives the provider operation ID from the admitted execution ID and plan step ID using SHA-256 with the domain separator `noryx7/jarvis-provider-operation/v1\x00`.
- The reserved operation ID is injected by the bridge after copying planner parameters, so a planner-supplied value cannot override it.
- Repeating the same request ID and step ID yields the same operation ID; a different request or step produces a different identity.
- The durable ledger retains that identity for replay fencing and independent reconciliation. The ID is not a provider receipt or proof that a remote service supports idempotency.
- Provider adapters only forward the operation ID to the remote handler when that provider explicitly advertises idempotency-key support. A non-idempotent provider can still be tracked durably without being told that it supports an idempotency key.

### Regression coverage
- Added JARVIS end-to-end coverage proving that a declared non-idempotent provider is dispatched through the gateway and recorded as succeeded under the deterministic ledger identity.
- Added strict-profile coverage proving an unknown-effect provider is rejected before its handler is called.
- The first test attempt incorrectly assumed a non-idempotent provider necessarily accepts an idempotency key. The test was corrected to assert the durable ledger identity independently of remote key support; the final exact-HEAD run below includes that correction.

### Exact-HEAD verification — 408c68db4f9d8f97661b4ad18f6979109f2ca914
- NORYX7 Tests: **1,546 passed and 34 subtests passed**.
- Core Verification: success.
- JARVIS Polyglot Verification: success; its Python JARVIS suite reported **27 passed**, with Rust and Go jobs successful.
- Source Secrecy: success.
- Runner Smoke: success.
- Foundation Verification: pending at the last poll; no Foundation success is claimed.
- These results apply to the exact code HEAD above. This addendum is documentation-only and will produce a newer HEAD; the results must not be presented as a fresh run on that documentation commit.

### Remaining W05/W12 gates
- The injected ledger is optional for backward compatibility; production composition must supply a durable path and configure strict effect classification.
- Provider-side idempotency behavior, signed provider receipts, provider status-query reconciliation, settlement and double-entry financial finality remain unproven.
- The independent reconciler authority must be configured by the production composition; a local callback alone is not an external trust authority.
- No cross-system atomic transaction between provider effect, JARVIS state commit and memory is claimed.

PR #213 remains open, draft and unmerged. `main` and `architecture-freeze-2026-09-06` remain untouched. This integration does not enable parallel HYPERSYNTH execution or alter the W02/W04 recovery gate.


## 14. Identity-digest boundary hardening — exact code HEAD 413e4db0fe3fed334f0c909a41c2fd0ac9e7064a (2026-12-11)

### W05 — JARVIS provider operation identity
- Corrected the provider-operation digest domain separator to an actual NUL byte.
- A follow-up boundary review found that a delimiter alone is not sufficient because the current Request and PlanStep ID validators do not prohibit embedded NUL characters.
- Replaced delimiter-only concatenation with an unambiguous length-prefixed encoding: domain separator, 8-byte big-endian execution-ID byte length, UTF-8 execution ID, 8-byte big-endian step-ID byte length, UTF-8 step ID.
- The bridge requires exact string types and strict UTF-8 encoding for both identity fields.
- The bridge overwrites planner-supplied __jarvis_operation_id; a planner cannot choose the ledger identity.
- Regression tests pin the exact length-prefixed digest, verify that planner-supplied identity is ignored, and prove that the formerly colliding pairs ("a\x00b", "c") and ("a", "b\x00c") now produce different IDs.

### W11 — federation membership digest
- Corrected the membership digest domain separator from the two literal characters backslash/zero to an actual NUL byte.
- Added a test pinning the canonical digest value using the actual NUL domain separator, while preserving order-independence and membership-content sensitivity.
- Membership remains a fixed-epoch commitment and journal evidence; this change does not add transport, reconfiguration or distributed consensus.

### Exact-HEAD verification — 413e4db0fe3fed334f0c909a41c2fd0ac9e7064a
- NORYX7 Tests: **1,547 passed and 34 subtests passed**.
- NORYX7 Core Verification: **1,547 passed and 34 subtests passed**.
- JARVIS Polyglot Verification: **28 Python tests passed**; Rust and Go jobs succeeded.
- Source Secrecy: success.
- Runner Smoke: success.
- Foundation Verification: pending at the latest observation; no Foundation success is claimed.
- All results above are tied to the exact code HEAD stated here. This documentation update creates a newer HEAD; the results must not be transferred to that new commit without rerunning CI.

### Cross-workstream status retained
- W01/W10 identity and qualification remain distinct from authorization; external revocation and independently signed qualification authority remain open.
- W02/W04 durable SQLite recovery state does not establish cross-process admission leases/fencing; durable-controller concurrent admission remains deliberately denied.
- W03 encrypted memory can persist ciphertext, while StateJournal's compatibility default remains plaintext-capable unless composition requires encryption; the protected OperationalNORYXRuntime profile defaults to requiring encryption.
- W06 output verification remains structural rather than an independent semantic proof.
- W07 the holdout gate prevents evidence-ID overlap and one-fit reuse, but does not establish an independently governed real-world holdout source.
- W08 egress remains application-level; no OS firewall, DNS pinning, socket enforcement or physical radio control is claimed.
- W09 SQLite lifecycle metadata is not external KMS/HSM custody, revocation authority or disaster recovery.
- W12 provider ledger replay fencing is present, but remote idempotency, signed receipts, settlement and double-entry finality remain unproven.

PR #213 remains open, draft and unmerged. main and architecture-freeze-2026-09-06 remain untouched. No production-readiness or distributed-execution claim is made.


## 15. Digest format versioning and migration boundary — code HEAD f575f3870c2d7812d3c2a577b5cc7938072649d9

- The corrected length-prefixed JARVIS operation identity is explicitly versioned as noryx7/jarvis-provider-operation/v2. The v2 format includes the actual NUL domain separator and 8-byte big-endian length prefixes for both UTF-8 identity fields.
- The federation membership commitment is explicitly versioned as noryx7/federation-membership/v2 and uses the actual NUL domain separator with canonical JSON membership payload.
- This version bump is intentional: it prevents the corrected encoding from being silently treated as the earlier v1 construction.
- Compatibility boundary: a pending provider operation whose ID was generated under the earlier format will not be rediscovered by recomputing the v2 ID. Such an operation must be looked up and reconciled by its persisted old ID; never automatically issue a second provider effect because the newly derived ID differs.
- Federation boundary: a persisted membership epoch bound to the earlier digest will fail closed under the v2 digest. Use a new membership epoch or a separately reviewed, auditable migration; do not silently rewrite persisted membership commitments.
- The branch is an integration branch and no production migration is claimed. These rules are recorded before any future rollout.

### CI observation — exact code HEAD f575f3870c2d7812d3c2a577b5cc7938072649d9
- Runner Smoke: success.
- Source Secrecy: success.
- JARVIS Python suite: 28 passed; Rust and Go jobs were still running at the last observation.
- NORYX7 Tests and Core Verification were still running; no count is claimed for this head yet.
- Foundation Verification remained pending with no job returned at the last observation.
- These are in-progress observations for the exact code HEAD above. This documentation update creates a newer HEAD and requires its own CI verification.


## 16. Canonical provider contract and JARVIS retry identity — code HEAD e3fc27009e1f8ff23df94b38ffdc54e007565884

### W05 / W12 — provider contract pinned through ToolExecutor
- The canonical ToolExecutor now resolves the selected provider's declared effect class and contract version before dispatch.
- An explicit provider effect class must match the capability's declared effect class. The compatibility profile may still accept a legacy provider whose class is unknown, but it pins failover to that same unknown class and version; strict mode rejects unknown classes.
- The ResilientProviderExecutor receives the selected provider's effect class and contract version as immutable expectations for the attempt sequence. A secondary provider with a different effect class or contract version is rejected before its handler is invoked.
- Added regression coverage for both mismatched effect class and mismatched contract version after a typed not_applied result. The ledger remains at one attempt and the secondary provider is not called.
- This is failover contract consistency; it does not establish provider-side idempotency, remote status reconciliation, signed receipts or settlement finality.

### W05 — stable JARVIS operation identity at the actual ledger boundary
- Moved the length-prefixed v2 JARVIS operation-ID derivation into a shared helper used by both JarvisRuntimeBridge and ToolExecutor.
- For delegated JARVIS capabilities, ToolExecutor recomputes the operation ID from the admitted execution ID and plan step ID, then compares it with the bridge-supplied reserved identity. Mismatches and malformed identities fail closed.
- The provider ledger therefore uses the stable execution/step identity rather than the bridge action ID, which includes a per-dispatch nonce and is not stable across retries.
- Added an end-to-end ledger regression test with two distinct bridge nonces for the same execution/step: the second dispatch is fenced by the same durable operation record and does not call the provider again.
- The v2 identity format remains length-prefixed and versioned. Existing persisted v1 operation IDs must be reconciled by their stored ID; no automatic replay or migration is claimed.

### Exact-HEAD verification — e3fc27009e1f8ff23df94b38ffdc54e007565884
- NORYX7 Tests: **1,554 passed and 34 subtests passed**.
- Core Verification: success; the test job also reports **1,554 passed and 34 subtests passed**.
- JARVIS Polyglot Verification: Python **28 passed**; Rust and Go jobs succeeded.
- Source Secrecy: success.
- Runner Smoke: success.
- Foundation Verification: pending with no job returned at the latest poll; no Foundation success is claimed.
- All results are tied to the exact code HEAD above. This operations-document update creates a newer documentation HEAD and requires a separate CI cycle.

### Cross-workstream gates retained
- W01/W10: external principal revocation and independently signed qualification authority remain open.
- W02/W04: canonical HYPERSYNTH remains sequential; durable cross-process leases, fencing, cancellation and drain are required before parallel execution.
- W03/W09: external KMS/HSM custody, key revocation/recovery and strict encryption composition remain open.
- W06/W07: independent semantic verification and a governed real-world FINCH holdout remain open.
- W08: OS/network-level egress enforcement remains unproven.
- W11: fixed-membership vote journaling is not distributed consensus or membership reconfiguration.
- W12: signed provider receipts, settlement and double-entry financial finality remain unproven.

PR #213 remains open, draft and unmerged. `main` and `architecture-freeze-2026-09-06` remain untouched. No production-readiness or distributed-execution claim is made.


## 17. Android browser bootstrap credential and proof-mode integration gate — audited HEAD 9e8aec33ab2d786ac13b9c06fd22782bd35c3cc1

### W01 / Android client — release-blocking security boundary
- Source inspection found a fixed production bootstrap value `noryx7-browser-v1` in `noryx-browser/app/src/main/res/values/gateway.xml`. Android resources are packaged in the APK; this value is therefore extractable and must not be treated as a secret.
- The release Android client currently calls `POST /v1/session` with `bootstrap_token` and `client_id`. It does not call `/v1/session/challenge`, does not hold a per-install Ed25519 key, and does not send `X-NORYX7-Challenge-ID` / `X-NORYX7-Signature`.
- The gateway correctly rejects bootstrap sessions whenever a durable PrincipalProofAuthority is configured. Therefore the current browser client is not yet compatible with the proof-bound principal profile.
- The current health response distinguishes `untrusted_client_label` from `proof_bound_principal`; a client label is not an authenticated user or device identity.
- This is a source-level exposure and integration finding. It does not prove that the deployed Render service currently accepts the embedded value; deployment configuration and active credential state must be checked independently.

### Required remediation before distributing a production APK
1. Treat the embedded production bootstrap value as compromised: verify whether it is active in deployment configuration, revoke/rotate it server-side if active, and invalidate sessions minted under it where supported. Do not copy the replacement secret into the APK.
2. Implement per-install device key creation and protected private-key custody using a platform-backed keystore; enroll the public key through an explicit, revocable pairing/registration authority.
3. Implement the browser challenge flow: fetch challenge bound to the exact canonical session request body, sign the returned statement, submit the one-time challenge ID and signature, and fail closed on replay, expiry, key revocation, audience or body mismatch.
4. Bind the resulting principal/key version into runtime admission and expose a clear UI state for unpaired, paired, revoked and proof-required states. Do not silently downgrade to the bootstrap/client-label profile.
5. Add Android integration tests for challenge success, invalid signature, challenge replay, expired challenge, revoked key, changed body, wrong client binding, network retry and session expiry.
6. Keep debug bootstrap values isolated to debug builds. Debug credentials are also extractable and must never be accepted by production.

### Workstream impact
- W01: per-device identity, enrollment and revocation are not yet integrated into the Android client.
- W02/W04: no change to canonical sequential execution or the durable recovery/concurrency gate.
- W03/W09: Android keystore custody and recovery lifecycle must be specified before treating a device key as durable identity.
- W08: the APK's HTTPS-first transport does not itself enforce OS-level egress policy.
- W10/W11/W12: qualification, federation and financial-finality gates remain unchanged.

This is a release-readiness finding, not a claim that the APK is compromised in the field or that a production endpoint accepted the static value. Do not mark the Android production authentication path complete until the remediation and adversarial tests above pass. PR #213 remains open and draft; main and the frozen architecture baseline remain untouched.


## 18. Cross-workstream re-audit and Android fail-closed regression — 2026-12-13

### Evidence correction for Android bootstrap state

Section 17 above records the earlier source snapshot in which the Release resource contained a fixed bootstrap value. That finding is superseded by the later audited branch state:
- `noryx-browser/app/src/main/res/values/gateway.xml` now has an empty Release bootstrap token.
- The Debug overlay still has a debug-only bootstrap value and loopback HTTP endpoint.
- `NoryxGatewayClient.authenticate()` rejects an empty/blank bootstrap token with `gateway_proof_pairing_required` before making a network request.
- The Android client still does not implement Ed25519 challenge signing, public-key enrollment, or proof-bound session issuance. The browser remains unpaired rather than authenticated under the protected principal profile.
- The client now has regression tests proving that both direct authentication and execution fail before any transport request when the Release bootstrap token is blank. This pins the no-silent-downgrade behavior; it does not implement pairing.

### W01 — protected gateway profile configuration

- `NoryxGateway` accepts a `PrincipalProofAuthority` only when it is durable and the injected runtime reports `protected_profile_enabled == True`.
- `RuntimeAdapter.protected_profile_enabled` derives this from the concrete runtime's `hypersynth.kernel.require_worker_envelope` unless the runtime exposes an explicit boolean.
- `OperationalNORYXRuntime` and `NORYXRuntime` default `require_worker_envelope=False`. Therefore enabling the proof authority requires deliberate construction of the runtime with the protected worker-envelope profile; merely configuring a durable principal registry is insufficient.
- The HTTP challenge and proof endpoints do not create trust anchors. An authority-controlled enrollment process must register the public key before the challenge can be issued. The audited HTTP surface does not provide that enrollment ceremony.
- Deployment readiness requires checking the actual runtime construction, durable registry/challenge paths, audience, TLS termination, enrollment governance and revocation. Source defaults do not prove deployed configuration.

### W02 / W04 — canonical HYPERSYNTH execution and Recovery boundary

- Current `Hypersynth.run()` admits and constructs all plan assignments, but executes the canonical assignment loop sequentially. The separate `AgentCoordinator` parallel scheduler is not substituted into this path.
- `RecoveryController.run_concurrent_if_normal()` explicitly rejects SQLite-backed controllers with `durable_concurrent_admission_unavailable`, because its active-operation counter is process-local and cannot fence other processes.
- The in-process bounded admission path is not a distributed lease. Durable Recovery uses `run_if_normal()` to serialize its guarded operation with SQLite recovery transitions.
- This is an intentional fail-closed boundary. Do not remove the durable-controller rejection or enable parallel HYPERSYNTH dispatch until durable cross-process admission leases, owner/epoch fencing, cancellation/drain, crash expiry and external-effect reconciliation are implemented and tested.
- OperationalAgentFabric is the canonical selector and applies qualification checks before dispatch and at result admission. That does not turn the execution loop into a concurrent scheduler.

### W03 / W09 — memory and key material

- `EncryptedMemoryStore` serializes and encrypts records before persistence; SQLite stores ciphertext and envelope/record metadata. An explicit usable key ID is required at write time. Persistent encrypted storage is optional and requires a stable external cipher/key provider.
- The runtime requires a cipher and key ID when a persistent encrypted memory path is configured. The in-memory MemoryStore remains the default when no persistent path is supplied.
- StateJournal encryption can be required by the operational runtime configuration; external KMS/HSM custody, key rotation/revocation authority and disaster recovery are still not established.
- The security posture must report configured persistence and encryption separately from external key custody. A configured cipher is not evidence of hardware-backed or externally governed keys.

### W05 / W12 — provider effects

- ResilientProviderExecutor requires a caller-supplied stable operation ID whenever a ProviderOperationLedger is configured; generated per-call IDs are not accepted for ledger-backed crash recovery.
- Expected provider effect class and contract version can be pinned across failover. Only explicit `not_applied` permits a secondary attempt; generic exceptions/timeouts remain indeterminate.
- Ledger presence does not prove that every provider entrypoint is routed through it, that a remote provider honors idempotency, or that a receipt is signed and independently verifiable.
- Provider status-query reconciliation, settlement and complete double-entry financial finality remain separate acceptance gates.

### W06 / W07 — verification quality

- The default `VerificationEngine.verify_output()` currently rejects null/empty output but otherwise reports `output_present`. It is structural presence verification, not semantic correctness, provenance authenticity or an independent proof.
- An optional independent-verifier injection point exists, but configuration is reported separately and must be backed by an independently operated verifier and adversarial evidence before stronger claims are made.
- FINCH isotonic calibration still requires trusted, independently governed real-world training/holdout evidence. A holdout split and a score mapping alone do not establish calibration.

### W08 — egress

- The durable EgressPolicy persists allow-list rules and expiring leases; lease expiry and revocation are checked at the application policy boundary.
- The module explicitly does not install an OS firewall, pin DNS answers, validate redirects at the socket layer or control a physical radio. Device-level network enforcement remains open.

### W10 / W11 — qualification and federation

- SkillQualificationRegistry supports evidence-gated lifecycle and durable SQLite visibility, but evidence digests are not reviewer signatures and the registry is not a federated trust authority.
- FederationQuorum validates a fixed membership epoch and vote evidence; the journal provides durable replay/conflict evidence. Neither provides distributed consensus, safe membership reconfiguration, replicated state or partition-safe finality.

### Exact-HEAD verification boundary

- Android regression test commit: `735300a8571bd25c7066d8d0eb506609849d8cbe`.
- Operations evidence commit follows as a documentation-only change.
- CI for the test commit must complete before claiming the new Android tests passed. Earlier CI on the preceding HEAD does not cover this test addition.
- No production readiness, Android pairing completion, distributed execution, semantic-proof, OS-level egress or financial-finality claim is made.
- PR #213 remains open, draft and unmerged. `main` and `architecture-freeze-2026-09-06` remain untouched.


## 19. W01 — authority-signed principal enrollment contract

- Added `PrincipalKeyRegistry.register_from_authority()`: enrollment records are accepted through this path only when an Ed25519 signature verifies against the enrollment-authority public key pinned when the registry is constructed.
- The canonical signed statement binds principal ID, key ID, monotonically versioned key, raw device public key, authority reference and a versioned domain separator. The request cannot supply or replace the trust-anchor public key.
- Added regression tests for missing pinned authority, wrong issuer, tampered principal binding, malformed signatures and malformed authority keys.
- The existing `register()` API remains an explicit low-level provisioning/bootstrap path for compatibility and offline administration. It is not silently treated as authority-signed enrollment.
- This is a local cryptographic enrollment primitive, not yet a complete enrollment ceremony: authority-key provisioning/rotation, authenticated reviewer workflow, signed revocation, hardware-backed device key generation, Android challenge signing and deployment wiring remain open. Production gateway configuration must not infer that a registry populated through the legacy bootstrap API has passed an online enrollment ceremony.
- CI on the new code head must complete before this change is treated as verified. No production-readiness or complete W01 claim is made.


## 20. W01 / W09 — authority-signed key revocation

- Added a versioned canonical revocation statement binding key ID, key version and the enrollment authority reference.
- Added `revoke_from_authority()`, which verifies Ed25519 against the registry's pinned authority key and confirms the record's authority reference before applying the existing durable revocation path.
- Added tests for wrong issuer, authority-reference substitution, successful revocation and persistence across SQLite registry restart.
- This is a signed revocation primitive, not a complete external revocation service: key rollover, authority rotation, independent audit receipts, propagation SLAs, offline-device policy and operational recovery remain open. The local administrative `revoke()` path remains available to trusted in-process administration.


## 21. W06 / W03 — explicit independent verification and durable-memory profile

- W06: `VerificationEngine.verify_output()` retains the legacy structural-presence behavior by default, but accepts an explicit independent verifier. When `require_independent=True`, absence of that verifier fails closed. Exceptions, non-boolean verdicts and negative verdicts are rejected with distinct reasons.
- The verifier callback is only a contract boundary: its independence, authority, calibration and evidence must be governed outside this helper. This change does not turn a callback into cryptographic proof or semantic correctness by itself.
- W03: `EncryptedMemoryStore` gains `require_persistent=True` for protected configurations. It rejects missing SQLite durability or a missing default key ID at construction; ordinary ephemeral configurations remain compatible.
- Added regression tests for missing/failed/malformed independent verification and for durable encrypted-memory configuration.
- Runtime wiring, independently governed verifier identities, key-provider lifecycle and protected-profile deployment remain separate integration gates.


## 22. W03 — runtime-enforced durable encrypted memory policy

- `NORYXRuntime` and `OperationalNORYXRuntime` now expose the explicit `require_persistent_memory=True` policy.
- When enabled, construction fails closed unless a file-backed memory path, an `AuthenticatedCipher` and a non-empty default key ID are supplied. The runtime passes the policy into `EncryptedMemoryStore(require_persistent=True)`.
- The operational security posture reports `memory_persistence_required` separately from the observed `memory_persistent` and `memory_encrypted` facts.
- Added an operational-runtime regression test for missing configuration, malformed policy values, persistent encrypted store construction and write/read behavior.
- This is a durable-storage configuration gate, not proof of durable key custody: an in-memory key provider still loses its key on process restart. External KMS/HSM, key recovery, rotation, revocation and deployment attestation remain open. The policy is explicit and opt-in; legacy ephemeral runtime defaults remain unchanged.


## 22. Protected runtime evidence profile — W01/W03/W06/W10

The explicit `require_worker_envelope=True` operational profile now fails closed unless all of the following are configured together:

- durable skill qualification registry (existing W10 gate);
- persistent encrypted memory with a configured authenticated cipher and external key identifier;
- encrypted durable StateJournal with an explicit path, cipher and key identifier;
- a separately supplied callable independent verifier.

The profile does not silently promote in-memory memory or an absent journal into durable protection. Focused tests assert rejection of an incomplete profile and inspect the resulting security-posture fields for a fully configured profile. This is a configuration gate, not proof that the external verifier is independent, correct or uncompromised; reviewer/key governance and operational attestation remain external requirements. Provider ledger enforcement remains capability-specific and is not inferred from this profile flag.


## 23. Core protected-profile composition gate — W01/W02/W03/W06/W10 (2026-12-13)

A second composition boundary was audited after the operational wrapper acquired its protected-profile checks. The lower-level `NORYXRuntime` constructor could still be called directly with `require_worker_envelope=True` while omitting the durable qualification, encrypted memory, encrypted StateJournal and independent-verifier requirements. That left a weaker construction path beneath the operational wrapper.

The core composition root now enforces the same fail-closed prerequisites before creating runtime state:
- a qualification registry;
- persistent encrypted memory configuration;
- a file-backed StateJournal with authenticated encryption and an explicit key identifier;
- a separately supplied callable independent verifier.

A regression test covers direct construction without a qualification registry and construction with a registry but missing durable memory. The operational wrapper retains its own checks as an earlier, clearer boundary. This change closes a configuration bypass; it does not attest the independence of the verifier, provide external KMS/HSM custody, or make memory and StateJournal one ACID database.

Exact verified HEAD for this composition gate: `23718e895082b208ed2b4c4a878232e4feddb8b8`. All six workflows on this exact HEAD succeeded. Foundation Verification ran the complete Python suite with 1,597 tests passed and Android Gradle `test assembleDebug` reported `BUILD SUCCESSFUL`. The branch remains a draft PR; this is CI evidence for repository checks, not production deployment attestation.


## 24. W05 — transactional reconciler authorization and rollback tests (2026-12-13)

The transactional reconciliation path now has additional regression coverage for two failure boundaries:

- **Authorization denial:** `authorize_reconciler_transaction` returning `False`, a non-boolean integer, or `None` must raise `provider_reconciliation_not_authorized`. The operation record and event history remain unchanged, and the SQLite transaction is closed after rejection.
- **Atomic rollback on event failure:** if reconciliation event append raises a SQLite integrity error after the reconciliation path has begun, the operation record and event history remain unchanged and no transaction is left open.

These tests exercise the local SQLite transaction boundary. They do not prove cross-database atomicity, distributed authorization consistency, external provider finality, or correctness of a remote authority. The legacy non-transactional `authorize_reconciler` compatibility callback must not be treated as equivalent to the transactional authorization path.

Exact verified HEAD: `23718e895082b208ed2b4c4a878232e4feddb8b8`; all six repository workflows passed. Foundation reported 1,597 Python tests passed and Android Gradle `test assembleDebug` completed successfully.

## 25. W02 / W06 — browser gateway response binding and strict verification parsing (2026-12-13)

The Android gateway client now rejects successful-looking responses unless the response carries non-empty string task and execution identifiers, the returned execution identifier matches the caller-supplied execution identifier when one was requested, `verification.valid` is the exact JSON boolean `true`, and the verification stage is a non-empty string.

Regression tests cover an execution-identity mismatch, a string-valued `"true"` verification field, missing task identity, and a missing verification stage. This strengthens response-contract handling at the browser boundary; it does not independently establish semantic correctness, verifier provenance, or cryptographic authenticity of the gateway response.

Exact implementation commits: `81d3e039dbf6381473a5e66ae04bad65419b352b` and `d8ba5a460fb73b2e16b0c77706563376dff52331`.

Validation on `d8ba5a460fb73b2e16b0c77706563376dff52331`: NORYX7 Tests, Core Verification, JARVIS Polyglot Verification, Source Secrecy, and Runner Smoke succeeded. Python suite: 1,602 passed and 34 subtests passed. Foundation Verification was queued/pending at the latest check; therefore Android Gradle verification for this exact HEAD remains unconfirmed. The earlier Foundation run on `37d7472` failed while resolving Gradle dependencies because Maven Central returned HTTP 429; that failure did not report a Kotlin compile or test assertion failure.


## 26. W06 — independent-verifier authenticity gap and Android JVM test runtime (2026-12-14)

### Independent-verifier authenticity finding

A source-and-test audit of `core/universal_intelligence.py` found that `independent_verification_binding()` binds the canonical task and assessment digests, but the UIF currently accepts a plain `VerificationResult` returned by an injected callable. The acceptance check requires the expected digest strings in `details`, the expected stage and a positive boolean; it does not authenticate the verifier identity, verify a signature, enforce an authority/key version, or check an attestation expiry/revocation state.

The current positive-path unit tests construct exactly such a callback locally and echo the expected digests. This demonstrates contract conformance, not independent operation. Consequently, `commit_eligible=True` from this local API must not be interpreted as cryptographic proof that a separate verifier produced the verdict. The production integration gate remains closed until the callback result is replaced or wrapped by a versioned signed attestation verified against an out-of-band pinned trust anchor, with verifier identity, task digest, assessment digest, issued/expiry times, key version and revocation policy bound into the signed statement. The trust-anchor provisioning and verifier execution must be governed outside the process that is asking for commit.

No weakening of the current fail-closed HYPERSYNTH path is authorized. Do not enable protected commits merely because a callback is present or because the digest strings match.

### Android local JVM test correction

Commit `cc8c42a9c7cc0b2fa876fd5105e0c15561144548` adds `org.json:json:20240303` as a test-only dependency in `noryx-browser/app/build.gradle.kts`. Android framework JSON APIs are stubbed in local JVM tests; the pure JVM tests need a real implementation. The dependency is scoped to `testImplementation` and does not replace the Android runtime API in the application artifact.

On the exact commit, Python/Core/JARVIS/Runner Smoke/Source Secrecy checks had succeeded at the latest poll. Foundation had advanced through dependency verification and the complete Python suite, and was still executing `Verify NORYX Browser`; the Android result was therefore pending and must not be inferred from the dependency change alone.

### Cross-segment consequence

- W01/W09/W10: the W06 verifier trust anchor must use explicit authority provisioning, versioning and revocation; it must not reuse a session client label as an authority identity.
- W02/W04: a signed verdict must bind the exact canonical execution and Recovery epoch; no parallel dispatch is enabled by this finding.
- W03/W05/W12: the signed attestation must be durably associated with the ledger reconciliation and state commit, without claiming cross-database atomicity.
- W07: verifier identity and calibration dataset provenance must be separate claims; a valid signature authenticates the issuer, not the truth of its semantic judgment.
- W08/W11: network transport and federation membership must not silently become trust anchors for verifier identity.

This is an audit finding and an implementation gate, not a claim that signed verifier attestation or production integration has already been implemented. PR #213 remains open and draft; main and the frozen architecture baseline are unchanged.


## 27. W06 — first signed verifier-attestation primitive (2026-12-14)

A new additive module, `core/verifier_attestation.py`, introduces a cryptographic attestation contract without changing the existing UIF callback acceptance path:

- `VerifierAttestation` signs a domain-separated canonical statement containing verifier identity, key ID/version, task SHA-256, assessments SHA-256, execution ID, issue/expiry times and verdict.
- `VerifierTrustStore` verifies Ed25519 signatures against explicitly pinned public keys, rejects unknown or revoked key versions, enforces exact task/assessment/execution binding, and rejects expired or overlong attestations.
- Pinned keys are held in a read-only mapping snapshot; revocations are an explicit immutable snapshot supplied by the caller.
- The module reuses the repository's strict canonical JSON encoder and the existing `cryptography` dependency. It does not conflate verifier keys with browser-session principal keys.

Implementation commits: `4ed57ef6457b64f0f23357a7102d70f9aadc9ec5` and `226284e817c9d7e8d2260b47ecb00810bdf9ee63`. Focused tests in `tests/test_verifier_attestation.py` cover valid signatures, task/assessment/execution substitution, tampering, unknown issuer, key revocation, expiry, excessive validity, malformed keys and unsigned evidence; test commit `082cc152df5230f31511e9b81936c75ad9b7f241`.

**Integration status: primitive added, not yet wired into UIF or HYPERSYNTH.** The current `UniversalIntelligenceFabric.assess()` still accepts the legacy callback's plain `VerificationResult` plus digest echo. This must remain a known compatibility gap and must not be described as authenticated independent verification. Protected commit eligibility must not rely on this new module until the caller obtains the attestation from a separately governed verifier and the canonical runtime verifies it before commit.

Remaining W06/W01/W09/W03/W05/W12 work: authority-controlled key enrollment/rotation and live revocation distribution; durable attestation receipt and audit linkage; binding to Recovery epoch and provider operation identity where relevant; UIF/runtime integration with strict profile behavior; and end-to-end tests proving no unsigned callback can cross the protected commit boundary. A signature authenticates the signer and signed bytes, not semantic truth, calibration or independence of the verifier's operation.

At the time this section was written, CI for the test-bearing HEAD `082cc152df5230f31511e9b81936c75ad9b7f241` was still running. A subsequent code-only hardening commit `226284e817c9d7e8d2260b47ecb00810bdf9ee63` corrected the default epoch clock to return integer seconds and wrapped the pinned-key map in a read-only mapping. No passing CI claim is made for either commit until workflows complete on the exact latest HEAD.


## Offline outbox authority hardening — 2026-12-20

A direct-entry audit found that both offline queue implementations exposed promotion methods accepting caller-supplied execution IDs or commit sets. Although the normal `OfflineRuntime` derived those sets from the StateJournal, direct callers could invoke queue promotion without going through that lookup.

The queue promotion and reconciliation methods now require the internal runtime authority capability. `OfflineRuntime.reconcile_with_state` supplies it only after deriving the committed/uncommitted partition from the authoritative state-store commit snapshot; the normal execution path supplies it only after the state commit succeeds. Direct queue calls without that capability fail closed and leave PREPARED records invisible to synchronization.

Tests cover direct promotion denial, direct reconciliation denial, and the existing runtime-mediated crash-window recovery paths. This is an in-process API boundary, not a sandbox against hostile code executing inside the same Python process; process isolation and authenticated cross-process sync authority remain separate deployment requirements.


### Offline reconciliation follow-up — 2026-12-20

A second boundary review found that the first authority hardening still accepted the state reader as an argument to `reconcile_with_state`. A caller with access to the runtime could therefore supply a substitute object implementing `list_commits` and influence the promotion/discard decision while the queue itself correctly required its internal marker.

The state reader is now fixed when `OfflineRuntime` is constructed. The canonical `NORYXRuntime.configure_offline` composition injects its own state store, and `reconcile_with_state()` no longer accepts a per-call reader. Missing composition-time state authority fails closed. Regression coverage asserts that a caller cannot substitute a different reader at reconciliation time.

This closes the per-call state-reader substitution path at the runtime API boundary. It does not sandbox hostile Python executing inside the same process, and it does not authenticate remote synchronization acknowledgements. Queue `acknowledge` remains a destructive data-retention operation that must be reached only after a separately authenticated remote acknowledgement; the current boolean reconnect/channel contract is not itself a cryptographic acknowledgement receipt. That sync-finality gate remains open.


### Offline acknowledgement API guard — 2026-12-20

Direct deletion of committed outbox records is now denied by both in-memory and durable queue APIs unless invoked through the OfflineRuntime acknowledgement path. Regression tests cover direct-call denial and ensure PREPARED records cannot be acknowledged even if the internal queue guard is reached.

This is an API-boundary hardening only. The current `OfflineRuntime.acknowledge_synced(execution_id, remote_state_version, conflict)` still accepts caller-supplied synchronization outcome fields and does not yet require a signed, replay-protected server acknowledgement receipt bound to the exact envelope digest, execution ID, remote state version and sync nonce. Therefore the remote acknowledgement authenticity/finality gate remains OPEN; do not treat this change as cryptographic sync proof. The internal marker is not a same-process Python sandbox.


### Egress connected-peer binding — 2026-12-20

`EgressPolicy.authorize_connected_peer` no longer accepts a caller-supplied peer IP string. It now requires an actual connected Python socket and derives the remote address from `getpeername()`, then checks membership in the supplied DNS resolution snapshot and re-evaluates the live egress lease/rule. Tests now use real loopback sockets and cover mismatched/duplicate/malformed DNS evidence, expiry and rejection of the old string-based API.

The resolver snapshot remains an input from the trusted connector path; this method does not independently perform DNS resolution. It also does not install an OS firewall, constrain arbitrary socket creation outside the NORYX7 connector, or prove that every egress path uses this policy. OS-level enforcement remains OPEN.


### Secure-boot final measurement binding — 2026-12-20

`SecureBootChain.admit` no longer accepts a caller-supplied final digest. The final system measurement provider is bound when the chain is composed; admission fails closed when no provider exists, the provider raises, or its output is malformed. Tests reject the old argument-injection path.

This closes caller-supplied digest substitution at the API boundary only. It does not create a TPM/TEE/UEFI measurement adapter. Until a trusted hardware/platform measurement provider is implemented and independently validated, this remains a software chain verifier, not verified boot or hardware attestation.


### Agent lifecycle trust freshness — 2026-12-20

`AgentRuntime.require_online` now re-fetches the current agent identity and checks the identity registry at the point of use rather than relying solely on a cached heartbeat status. A failed/exceptional trust check or invalid clock marks the agent UNTRUSTED and disables the runtime's aggregate online flag. The start/heartbeat paths now require an exact boolean trust result. Regression tests cover revocation between heartbeats, non-boolean trust responses and clock failure.

This protects the AgentRuntime status/use API. It does not replace mandatory identity revalidation inside every actual dispatch path, nor does it provide process isolation or remote agent attestation. Those remain separate enforcement requirements.


### ExecutionFabric exact-boolean authorization — 2026-12-20

A cross-fabric audit found that the canonical ExecutionFabric.execute boundary treated any truthy authorization callback result as approval. This was inconsistent with the stricter exact-True checks already present in ResilientProviderExecutor and AgentRuntime: values such as integer 1, non-empty strings or arbitrary objects could cross the fabric authorization branch.

The execution boundary now admits an action only when the callback returns the exact boolean True. Regression tests exercise integer, string, object and None results and verify that the adapter is never invoked; a positive exact-True case confirms normal execution remains available.

This is a local decision-contract hardening. It does not authenticate the callback's origin, provide process isolation, or prove that every external side effect is forced through ExecutionFabric. Those remain separate composition and OS/platform enforcement requirements.


### Exact-boolean identity trust at protected admission — 2026-12-20

The protected HYPERSYNTH worker-envelope admission path and the runtime principal-binding helper now require the identity registry to return the exact boolean True. This removes truthiness-based admission through integer 1 or other non-boolean values at these two identity checks.

This does not replace cryptographic principal proof, live revalidation at every dispatch and result-admission edge, nor authenticated registry provenance. It is a strict return-contract check at the inspected call sites.


### Regression coverage for exact authorization/trust booleans — 2026-12-20

Added regression coverage for ExecutionFabric rejecting truthy non-boolean authorization results (integer 1, string, object and None) without invoking the adapter, while accepting exact True. Added runtime principal-binding coverage proving integer 1 is not accepted as identity trust and the canonical registry's exact True path remains functional.

The protected HYPERSYNTH checks were also tightened to exact True. A dedicated end-to-end test of the full protected worker-envelope branch with a deliberately non-boolean principal/worker registry result remains a test-coverage follow-up; no end-to-end claim is made for that branch based solely on the helper test.


### Worker execution identity trust return contract — 2026-12-20

Extended exact-boolean trust enforcement across WorkerExecutionEnvelope construction, CanonicalWorkerAdapter admission, authenticated-principal checks, revalidation during envelope binding, and post-execution current-identity checks. The worker admission regression test supplies a registry result of integer 1 and verifies rejection occurs before ActionGate/agent execution. This closes truthiness acceptance at the inspected worker execution sites; it does not authenticate the registry itself or provide a cross-process trust authority.


### Egress socket provenance hardening — 2026-12-20

A further adversarial check found that isinstance(socket, socket.socket) also accepts Python socket subclasses that can override getpeername(). Such a subclass could report an allowed peer without representing the actual connected endpoint. The egress boundary now accepts only the exact built-in socket.socket type; a regression test supplies a subclass with a spoofed peer and verifies denial.

This prevents Python-level method substitution at this API boundary. It does not stop callers from opening sockets outside the NORYX7 connector or replace OS-level network policy enforcement.


### Signed offline synchronization acknowledgement — 2026-12-20

The offline outbox previously allowed OfflineRuntime.acknowledge_synced to remove a committed envelope after checking only a caller-provided execution ID and optional state-version string. That was insufficient evidence that the remote synchronization authority had accepted the exact queued ciphertext.

Added core/offline_receipt.py with a canonical Ed25519 acknowledgement statement and an immutable pinned-key trust store. The signed statement binds authority/key identity and version, execution ID, ciphertext record digest, queue sequence, remote state version, issuance time and expiry. Verification checks the exact envelope tuple, pinned public key, revocation snapshot, signature, TTL and clock bounds. OfflineRuntime now requires this verified acknowledgement before it removes a committed queue record; a missing trust store or receipt fails closed. Regression tests cover missing receipt, successful exact-envelope acknowledgement, altered sequence and revoked signing key.

The acknowledgement authenticates a remote authority's signed acceptance statement; it does not prove that the remote system has durably replicated data or that its application-level state transition is correct. The trust-store keys still require out-of-band provisioning and an operational rotation/revocation distribution path. The reconnect API also still accepts caller-supplied authenticated/channel_verified booleans; replacing those assertions with a typed channel-authentication evidence object is the next offline boundary task.



### Offline reconnect challenge and connector-evidence gate — 2026-12-20

Removed the legacy `reconnect(authenticated=True, channel_verified=True)` interface. Two caller-controlled booleans were assertions, not evidence of an authenticated transport.

The replacement flow is:
- `begin_reconnect()` creates a random one-use nonce bound to the currently installed snapshot principal and snapshot ID, with a 60-second validity window.
- `reconnect(challenge, evidence)` requires the exact pending challenge and a typed evidence record binding the nonce, principal, snapshot, peer identity, channel-binding digest, issuance/expiry and connector proof bytes.
- The evidence is admitted only when the verifier composed into `OfflineRuntime` returns the exact boolean `True`. The pending challenge is consumed on each attempt, so failed evidence cannot be retried against the same nonce.
- Missing connector verifier, invalid evidence, expired challenge, replay and failed connector verification all fail closed.

Tests use an explicitly injected test verifier to exercise the contract, denial and replay paths. They do **not** establish a production TLS connector or validate a real TLS exporter / peer certificate. No production reconnect verifier is currently wired into the runtime composition; until a connector derives and verifies the channel-binding proof from the live transport, reconnect remains intentionally unavailable. The evidence dataclass is not proof by itself, and a permissive callback is not an acceptable production verifier.

This removes the misleading boolean-authentication contract and creates an explicit integration boundary for W08/W01/W09. It does not claim remote transport authentication is complete.



### W01 / W04 — exact identity-trust result across resource routing — 2026-12-20

A source audit found remaining truthiness-based trust checks in `ResourceRouter.register()`, both `route()` branches, `identity_is_trusted()`, and the operational fabric's online inventory. These checks could treat integer `1` or another truthy non-boolean value as an identity registry approval.

All inspected ResourceRouter admission and routing checks now require the exact boolean `True`; `OperationalAgentFabric.online()` applies the same contract. A regression test uses an IdentityRegistry subclass returning integer `1` and verifies registration is rejected. This aligns router inventory with the stricter WorkerExecution, HYPERSYNTH and AgentRuntime trust contracts.

This is still a return-type contract, not authentication of the registry implementation or a cross-process trust authority. The trust registry's provenance, lifecycle and dispatch-time revalidation remain separate gates.



### CI failure analysis and corrective follow-up — offline reconnect / identity router (2026-12-20)

The first CI run after replacing the offline reconnect booleans completed the Python suites with **1,809 passed and 4 failed** (34 subtests). The four failures exposed two integration omissions:
- Three signed-acknowledgement tests had not been updated to compose the explicit test-only reconnect verifier, so they stopped at the intended fail-closed connector gate before reaching their acknowledgement assertions.
- The existing principal-binding test expected the runtime's established `PermissionError(agent_identity_untrusted)` contract, while the stricter ResourceRouter correctly surfaced a `LookupError` first.

Corrected the three test compositions and normalized the router trust failure to the runtime's established permission-denial contract. These changes are on the current branch; the failing run is retained as a real failed result, not represented as a pass. A fresh exact-HEAD CI result is still required. The earlier Source Secrecy, Runner Smoke and JARVIS Polyglot workflows passed on the preceding code head; Foundation was cancelled and the Python/Core suites failed there.



### W01 / W04 — AgentRuntime trust-registry outage handling — 2026-12-20

Extended the earlier point-of-use identity revalidation: `AgentRuntime.start()` and `heartbeat()` now treat an exception from the identity registry as an untrusted agent instead of propagating the exception while leaving a previously cached ONLINE state intact. The heartbeat refresh marks the agent UNTRUSTED and clears the aggregate online flag. A regression test covers registry outage between successful start and heartbeat.

This closes a stale-status reporting path in the lifecycle registry. It does not replace point-of-use identity checks in the actual worker dispatch path or provide an independently authenticated registry service.



### Corrected cross-segment CI — exact code HEAD `f6eecf7b1da9ffb79901a9d497f53faa72f56bef` (2026-12-20)

After correcting the two remaining offline acknowledgement test compositions, the exact code HEAD completed:
- NORYX7 Tests: **1,815 passed; 34 subtests passed**.
- NORYX7 Core Verification: **1,815 passed; 34 subtests passed**.
- JARVIS Polyglot Verification: Python, Rust and Go all succeeded.
- Source Secrecy: succeeded.
- Runner Smoke: succeeded.
- Foundation Verification: still pending with no job returned at the latest observation. Android `gradle test assembleDebug` has therefore not yet been confirmed on this exact code HEAD.

The prior run on code HEAD `8d2d9e3499df1bac532cb964da189245a061214a` reported 1,813 passed and two failures because two signed-acknowledgement tests still used the old test runtime composition. Those two test setups were corrected in `f6eecf7`; the passing 1,815-test result above is from the subsequent exact-head run.

PR #213 remains open, draft and unmerged. The integration branch remains separate; `main` and `architecture-freeze-2026-09-06` were not modified.



### W08 / W05 — exact authorization-result regression gates — 2026-12-20

Added two adversarial regression tests at separate dispatch boundaries:
- Offline reconnect: a composed connector verifier returning integer `1` is rejected; only the exact boolean `True` can authenticate the challenge-bound channel evidence.
- Pure provider dispatch: an authorization callback returning integer `1` is rejected by ExecutionFabric and the provider handler is never invoked.

These tests protect the exact-boolean contract already present in the implementation. They do not make a test callback a production TLS verifier or establish that a provider's declared `pure` effect class is truthful; those still depend on trusted composition and provider contract governance.

### Foundation verification closure — code HEAD `f6eecf7b1da9ffb79901a9d497f53faa72f56bef` (2026-12-20)

The previously pending NORYX7 Foundation Verification subsequently completed successfully. On that exact code HEAD, all six PR workflows succeeded: NORYX7 Tests, Core Verification, JARVIS Polyglot Verification, Source Secrecy, Runner Smoke and Foundation Verification. The earlier **1,815 passed / 34 subtests passed** result applies to the Python/Core suites on `f6eecf7`; it is not a count of Android tests. Foundation success confirms the configured workflow, including its Android build/test steps, for that code HEAD.

The two new adversarial tests above were added after `f6eecf7`; they require a fresh CI run on their new code head before being counted as verified.



### W01 / W04 — AgentRuntime clock and router-failure closure — 2026-12-20

A second lifecycle audit found that identity-registry exceptions were handled, but the clock and router inventory/lookup were still outside equivalent fail-closed handling in `start()` and `heartbeat()`.

Changes on the integration branch:
- Centralized clock reads in `_read_clock()`; exceptions, booleans, non-numeric values, NaN and infinities are rejected.
- `start()` and `heartbeat()` now fail closed on invalid clock state and mark any cached agents UNTRUSTED instead of preserving stale ONLINE state.
- Router inventory failure during `start()` marks cached agents UNTRUSTED and raises `agent_router_unavailable`.
- Router lookup failure during `heartbeat()` marks that agent UNTRUSTED; the aggregate online flag is recomputed from refreshed states.
- `require_online()` shares the same validated clock path and retains point-of-use identity revalidation.

Added regression tests for invalid clocks at start/heartbeat, router inventory outage, and per-agent router lookup outage. These checks cover lifecycle reporting and its use gate; they are not a substitute for revalidation in each actual dispatch implementation.

The exact current branch HEAD after these changes is `b6ecd7e974ba0f14afc5d205ca767a2b9f0ce999`. Its complete six-workflow PR verification has been started and is still running/pending; do not carry the earlier `f6eecf7` or `8db2a29` green status forward to this new HEAD.



### W01 / W04 — AgentRuntime metadata and inventory hardening — 2026-12-20

A follow-up lifecycle review found that `start()` still read agent metadata (`role`, `creator`, `purpose`, `capabilities`) outside the guarded identity lookup. A hostile or broken metadata property could raise after an agent had previously been ONLINE, leaving the previous online state cached. Router inventory shape was also trusted without validation.

Changes:
- Router inventory must be an exact tuple of unique, non-empty exact string agent IDs; malformed inventory fails closed and marks all cached agents UNTRUSTED.
- Agent metadata reads are now inside the guarded block. A throwing property, malformed metadata type, or invalid capability tuple prevents ONLINE admission.
- Metadata values are copied only after exact-type and non-empty validation; no attacker-controlled `str()` coercion is performed.
- Added regression tests for a throwing `role` property after a prior ONLINE state and for a list-shaped malformed router inventory.

This is lifecycle registry hardening. It still does not replace dispatch-time principal/agent proof checks or isolate the agent process from the runtime.



### W03 / W09 — StateJournal authenticated-envelope binding — 2026-12-20

A persistence-boundary audit found that `StateJournal._serialize_state()` serialized fields returned by the configured cipher without independently checking that the returned envelope was a well-formed `EncryptedEnvelope` bound to the exact journal key ID and associated data derived from the commit identity.

Changes:
- Require the exact `EncryptedEnvelope` type and `is_well_formed()` result before persistence.
- Require the envelope key ID to match the journal's configured key ID.
- Require envelope AAD to match the exact commit-bound AAD (execution ID, task ID, verification stage, sequence, principal ID and principal key fingerprint).
- Added an adversarial cipher-subclass regression test returning a structurally plausible but AAD-mismatched envelope; the journal rejects it and publishes no state.

This closes an envelope-substitution gap at the journal serialization boundary. It does not change the explicit legacy plaintext compatibility mode: deployments requiring confidentiality must still configure `require_encryption=True`, an authenticated cipher, and appropriate key custody.



### W01 / W04 — AgentRuntime numeric overflow edge — 2026-12-20

A final clock-boundary review found that an arbitrarily large exact integer passed the type check but could raise `OverflowError` during `float(now)` conversion outside the helper's exception boundary. That could bypass the intended normalized `agent_runtime_clock_invalid` failure path.

- Moved type validation, numeric conversion and finite-value validation into one guarded operation.
- Any conversion failure now becomes the same fail-closed runtime error, allowing `start()` and `heartbeat()` to mark cached agents UNTRUSTED.
- Added a regression test that starts an agent successfully, then supplies a huge integer clock value and verifies the cached ONLINE state is invalidated.

This closes a Python numeric-conversion edge in the local lifecycle clock. It does not provide a trusted hardware clock or monotonic attestation.



## 20. Cross-segment dispatch and reconnect audit — W01/W04/W05/W08 (2026-12-20)

Exact-HEAD verification for `71afbb4f58200e67ce14ce295cf79f65bb9cac0f` completed successfully: all six pull-request workflows passed (Core Verification, tests, Foundation Verification including Android Browser build/tests, Source Secrecy, Runner Smoke, and JARVIS Polyglot Verification). Both Python test jobs report **1,825 passed and 34 subtests passed**. This is repository CI evidence for this commit, not a production security certification.

The source audit followed authority across component boundaries rather than treating isolated guards as end-to-end proof:

- **W04 offline reconnect:** the former caller-supplied `authenticated`/`channel_verified` booleans are no longer the reconnect contract. `begin_reconnect` creates a one-use, expiring nonce challenge; `reconnect` checks exact challenge/evidence types, principal and snapshot binding, channel-binding digest shape, timestamps, bounded proof bytes, consumes the challenge before verification, and requires the composed `reconnect_evidence_verifier` to return exactly `True`. Missing verifier fails closed. Remaining gate: provide and test a real trusted transport connector that derives peer identity and channel binding from the live authenticated channel. The callback is a composition trust boundary, not cryptographic proof by itself; test fixtures using `lambda: True` are not production connector evidence.
- **W05 provider dispatch:** effect-class metadata, stable operation IDs and ledger-backed routing exist for declared effectful providers. However, `ProviderExecutionGateway.execute` still receives an authorization callback from its caller; exact-boolean checks prevent truthy coercion but do not authenticate the callback's origin. Canonical JARVIS composition can require its dispatch marker, while the compatibility gateway remains available. The pure-provider path's local `ExecutionFabric(authorize=lambda: True)` is safe only as an internal post-authorization continuation; it must not be exposed as an independent authorization boundary. Remaining gate: prove every production provider/tool entrypoint is composed behind the canonical ActionGate and cannot reach this gateway through a legacy caller-controlled authorization callback. Do not remove the internal continuation without tracing its gate ordering and regression tests.
- **W01/W04 agent identity:** `AgentRuntime.require_online` rechecks current identity trust and fails closed on revocation/registry errors, but the inspected class is a lifecycle/status gate, not a dispatch wrapper. Its check is not atomic with a later external action. Remaining gate: bind identity revalidation to the actual dispatch boundary and test revocation between admission, authorization, provider invocation, and result admission.
- **W08 egress:** connected-peer authorization now derives the peer from the exact socket object and compares it with a bounded resolver snapshot. The resolver snapshot is still trusted input from the connector, and callers can bypass the Python API by opening sockets elsewhere. OS-level firewall/socket mediation and resolver provenance are not established.
- **W03/W09 secure state:** StateJournal now checks exact authenticated-envelope type, key ID and commit-bound AAD before persistence. This does not establish external key custody, TPM/TEE measurement, or cross-database atomicity.

No code change was made in this audit pass where the missing element is an actual trusted deployment connector or universal composition proof: fabricating an evidence class, hard-coding a permissive callback, or turning a local status check into a claimed dispatch guarantee would weaken the architecture. The next implementation gate is to wire real connector-derived evidence and canonical ActionGate/identity enforcement into every external-effect path, then add adversarial tests for bypass entrypoints, revocation races, reconnect replay, channel substitution, process restart and lost provider responses.

PR #213 remains open/draft/unmerged. The integration branch is the only branch targeted by this work; `main` and `architecture-freeze-2026-09-06` remain untouched.


## 30. Exact-head verification and cross-fabric audit — 2026-12-20

### Exact verification snapshot

- Exact PR head: `c8094653e450c87df8175c23ecabf4139dd837ac` (this commit changes this operations evidence document only).
- NORYX7 tests: **1,825 passed, 34 subtests passed**.
- NORYX7 Core Verification: **1,825 passed, 34 subtests passed**.
- NORYX7 Foundation Verification: **1,825 passed**; Android Browser Gradle verification completed with **BUILD SUCCESSFUL**.
- JARVIS Polyglot Verification: Python **22 passed**; Rust and Go jobs succeeded.
- Source Secrecy: success. Runner Smoke: success.
- All six workflows associated with this exact HEAD completed successfully. These results establish CI status for this commit only; they do not establish production readiness or a security proof.
- PR #213 remains open, draft and unmerged. `main` remains `7d900bc75843ea968aa5886d251dbfac83a5d93c`; `architecture-freeze-2026-09-06` remains `0eb4994d951327625e1fe0590f44b54d90f7dd22`.

### Parallel boundary audit — findings and gates

**W01 / Android proof client**
- The Android gateway client constructs the proof-bound challenge/session exchange and requires an injected `PrincipalProofSigner`; without one it fails closed with `gateway_proof_pairing_required`.
- The current `MainActivity.createGatewayClient()` does not supply a signer. Therefore the browser app is not yet enrolled/paired and cannot complete authenticated gateway login from this UI. Do not describe the Android proof flow as operational end-to-end.
- Android platform source contains Ed25519-specific Keystore handling, but the public `KeyGenParameterSpec` reference does not itself establish device/TEE support for the required algorithm. A concrete signer still needs API-level/device matrix tests, key attestation validation where required, enrollment, rotation and revocation. Software fallback must not silently masquerade as hardware-backed custody.

**W03 / W09 — state, memory and key authority**
- The StateJournal now validates the exact encrypted-envelope type, structure, configured key ID and commit-bound AAD before persistence/recovery. The check closes envelope substitution at this serialization boundary.
- It does not remove the plaintext compatibility profile when encryption is not required, and does not attest external key custody, HSM/KMS availability, key recovery or rotation authority. Protected deployments must explicitly require encryption and a suitable external key lifecycle.

**W05 / W12 — provider dispatch and financial effects**
- The canonical JARVIS ToolExecutor path and the standalone `ProviderExecutionGateway` must be assessed separately. The gateway exposes an optional in-process canonical-dispatch marker; its standalone API still accepts an injected authorization callback. Tests using `authorize=lambda *_: True` prove callback plumbing, not an independent authorization authority.
- Keep effectful provider operations on the durable ledger path with stable operation IDs. Provider-specific signed status/receipts, final settlement and double-entry reconciliation remain open. Do not infer universal ledger coverage from the presence of the gateway or ledger class.

**Offline reconnect / W03 / W08 / W09**
- Reconnect now uses a one-use, expiring challenge and an `OfflineReconnectEvidence` object bound to principal, snapshot, nonce, peer identity and channel-binding digest; the evidence verifier must return exact `True`.
- The evidence object is caller-constructible. Security therefore depends on the injected verifier being composed with a real trusted transport connector that obtains peer identity and channel binding from the live connection, not from caller assertions. The repository currently has no concrete transport-exporter/socket-binding implementation wired into this generic offline runtime. Until that adapter is present and tested, reconnect must remain unavailable in a protected deployment (no permissive verifier).
- Signed offline sync acknowledgements separately authenticate remote acceptance claims. They do not prove remote durability, replication or semantic correctness.

**W02 / W04 — worker execution and recovery**
- Agent lifecycle metadata/inventory and Recovery bounded-admission primitives have local regression coverage. They do not by themselves prove identity revalidation at every dispatch, durable cross-process leases, cancellation/drain or safe distributed parallel execution.
- Keep the canonical HYPERSYNTH execution loop sequential until the worker adapter preserves ToolExecutor, ActionGate, UIF/context, identity/qualification revalidation, Recovery fencing and provider-effect reconciliation under concurrent execution.

**W06 / W07 / W10 / W11**
- Structural output verification is not independent semantic proof. FINCH calibration still needs a trusted independently sourced holdout and drift governance. Qualification evidence still needs independent signed reviewer authority. Federation vote journals and fixed-epoch quorum checks are not distributed consensus or safe membership reconfiguration.

### Next integration sequence

1. Implement and test a real transport-bound offline reconnect adapter; retain fail-closed behavior until live socket/TLS channel binding is independently derived.
2. Trace every production ProviderExecutionGateway construction and require canonical ActionGate/ToolExecutor dispatch for effectful capabilities; make effect classification/version explicit and keep unknown effects denied in protected profiles.
3. Implement Android Keystore Ed25519 signer only after the supported API/device matrix is established; add authority-controlled enrollment and lifecycle before enabling the UI path.
4. Continue dispatch-time identity revalidation, durable Recovery fencing, external key custody, independent semantic verification, FINCH holdout governance and federation reconfiguration as separate acceptance gates.



## 31. W01 / W05 — trusted ActionGate authority for direct provider effects — 2026-12-20

### Finding

A source audit of the optional `ToolExecutor(provider_executor=...)` composition found that effectful capability dispatch required a well-formed `AgentIdentity` but did not require `ActionSpec.requires_authorization=True`, a one-shot `AuthorizationGrant`, or a configured identity trust registry. The provider executor received an unconditional inner `authorize=lambda *_: True`. When the outer ActionGate was configured without an authorization authority (or the action used the default `requires_authorization=False`), a caller-supplied identity object could therefore reach an effectful provider without the intended principal authorization boundary.

This finding concerns the generic direct ToolExecutor + ResilientProviderExecutor composition. The JARVIS canonical bridge is a distinct composition: it creates an authorization-required ActionSpec, issues a grant through its AuthorizationAuthority and uses the separately bound ProviderExecutionGateway.

### Correction

- `AuthorizationAuthority.has_trusted_identity_registry` exposes a read-only boolean describing whether the authority is bound to an identity trust-anchor registry.
- Before any direct effectful ToolExecutor provider dispatch, the runtime now requires exact `requires_authorization is True`, a supplied grant, an exact well-formed `AgentIdentity`, an exact canonical `AuthorizationAuthority`, and its configured trusted identity registry.
- The existing durable provider-ledger requirement is checked first, preserving the established denial contract when no ledger exists; no effect can dispatch in either failure case.
- Tests that previously exercised the effectful provider path with an untrusted/self-asserted identity were updated to register the principal and supply a one-shot grant.
- Added a denial regression proving an effectful provider is not called and no ledger record is created when the action has no trusted one-shot grant.
- Added a concurrent revocation regression: the canonical ActionGate/AuthorizationAuthority path holds the identity-registry lock through the provider dispatch, so a concurrent local revocation cannot linearize in the authorization-to-dispatch window. The provider completes or fails before revocation can commit; subsequent grant issuance is denied.

### Exact code-head verification — `aa17515d0db05709ebdb59c4d1c7475b38b41a76`

- NORYX7 Tests: **1,827 passed, 34 subtests passed**.
- NORYX7 Core Verification: **1,827 passed, 34 subtests passed**.
- JARVIS Polyglot Verification: Python **41 passed**; Rust and Go passed.
- Source Secrecy: passed.
- Runner Smoke: passed.
- Foundation Verification: Python compile and full suite completed successfully; Android Browser Gradle verification was still in progress at the time of this record. No Foundation workflow pass is claimed here.
- An earlier intermediate CI attempt on `4a41781` correctly exposed two tests that still assumed the old permissive ToolExecutor contract. The tests were migrated to trusted grant issuance and the no-ledger denial ordering was preserved. The passing counts above belong to the corrected code head `aa17515`.

### Remaining boundary

- The identity-registry lock is an in-process serialization boundary, not a distributed lease or remote revocation protocol. Holding it across a slow provider call can delay local revocation; provider timeout, cancellation and reconciliation must still resolve the external effect as succeeded, not_applied or indeterminate.
- This change does not make every provider entrypoint canonical by itself. Continue tracing all constructions and dispatch surfaces; unknown effect classes remain denied in protected profiles, and effectful calls must retain stable operation IDs and durable ledger coverage.
- Android enrollment/signer, transport-derived offline reconnect evidence, external key custody, independent semantic verification, FINCH holdout governance and federation reconfiguration remain separate open gates.



## 32. W05 / W08 — canonical provider dispatch and pinned egress resolution — 2026-12-20

### W05 — ProviderExecutionGateway

- Source audit found that a standalone ProviderExecutionGateway defaulted to accepting a caller-supplied authorization callback without requiring the JARVIS post-ActionGate dispatch marker. A caller could therefore pass authorize=lambda *_: True to a directly constructed gateway; this was an alternate path around the canonical ActionGate composition.
- The gateway now requires canonical dispatch authority by default, before provider lookup or any provider/ledger activity. JarvisRuntime already binds the gateway and supplies the marker only from its registered post-ActionGate provider handler.
- Added a regression proving that a direct effectful gateway call with a permissive callback is rejected and creates neither a provider call nor a ledger record.
- Existing direct gateway tests now explicitly simulate the trusted JARVIS composition. An intermediate CI run exposed one remaining legacy test that did not simulate the marker; that test was corrected to exercise the canonical path.

### W08 — adapter-owned DNS snapshot

- PlatformExecutionAdapter now requires an explicitly configured resolver for network actions; missing, malformed, duplicate or failed resolver results deny the action.
- The adapter canonicalizes and freezes the resolver result into a tuple, passes that exact tuple to the transport, and no longer lets the transport supply or replace the DNS snapshot through the authorization callback.
- The callback accepts only the connected socket. EgressPolicy obtains the actual peer through getpeername() and checks it against the adapter-pinned address set before the platform transport may send application bytes.
- DNS resolution and the initial egress policy check execute only after the device capability boundary has admitted the network action. A denied device action therefore does not trigger DNS resolution.
- Added tests for missing resolver, malformed/duplicate answers, peer mismatch, callback count, callback failure and DNS-not-before-device-capability ordering.

### Exact code-head verification — 28a69b79c63b4020f9cbfdfee97eac308c851861

- NORYX7 Tests: **1,831 passed, 34 subtests passed**.
- NORYX7 Core Verification: **1,831 passed, 34 subtests passed**.
- JARVIS Polyglot: Python **41 passed**; Rust and Go passed.
- Source Secrecy: passed.
- Runner Smoke: passed.
- Foundation Verification: still running at this documentation snapshot; no Foundation pass is claimed yet.
- The preceding exact code head 5a89aee026d040f2463095d81df494a1a5b22d14 had already passed the egress regression set in both Python suites (1,830 passed + 34 subtests). Its Foundation run was cancelled by a subsequent push, so it is not counted as a six-workflow green head.

### Remaining limitations

- The resolver is a trusted dependency supplied by the platform composition root. This change pins the resolver output to the socket peer; it does not authenticate the resolver, prevent DNS poisoning upstream, install an OS firewall, or prevent code from opening sockets outside this adapter.
- The transport implementation must honor the supplied pinned address tuple and call authorization before sending application bytes. This contract is tested with a connected-socket test transport; it is not a hardware-enforced boundary.
- The canonical dispatch marker is an in-process capability guard, not process isolation against malicious code already executing inside the Python runtime.
- Offline reconnect still has no concrete live transport-exporter/channel-binding adapter and remains fail-closed in protected deployments. Android signer/enrollment, external key custody, independent semantic verification, FINCH holdout governance, distributed Recovery fencing and federation consensus/reconfiguration remain open.
- main and the frozen architecture baseline were not modified.



## 33. Cross-workstream verification refresh and dispatch/reconnect audit — 2026-12-20

### Exact CI result for code head `28a69b79c63b4020f9cbfdfee97eac308c851861`

The previously pending Foundation Verification has now completed successfully. All six workflows associated with this exact code head completed with conclusion **success**:

- NORYX7 Tests: **1,831 passed, 34 subtests passed**.
- NORYX7 Core Verification: **1,831 passed, 34 subtests passed**.
- Foundation Verification: passed, including **Verify NORYX Browser** Android Gradle step.
- JARVIS Polyglot Verification: Python **41 passed**; Rust and Go passed.
- Source Secrecy: passed.
- Runner Smoke: passed.

This closes the pending Foundation status recorded in section 32. The six-workflow result applies to code head `28a69b79c63b4020f9cbfdfee97eac308c851861`. The current branch/PR head may contain later documentation-only commits; no new code verification is inferred from those commits. PR #213 remains open and draft. No merge is performed.

### W01 / W04 — dispatch-time identity boundary audit

- `OperationalAgentFabric.select` delegates selection to `AgentSupervisor.select`; the supervisor verifies the task, resolves the agent through the router, binds the returned agent ID, and checks the current identity against the router's trust registry when configured.
- Result admission performs a second router lookup and identity trust check, in addition to task/execution/agent binding and output verification. Skill qualification, when configured, is checked before selection and its exact record is re-read at result admission.
- The protected convenience `OperationalAgentFabric.dispatch` deliberately refuses to execute without the typed canonical worker adapter.
- Remaining question: selection-time and result-admission checks alone do not prove that the identity is revalidated atomically at the actual worker side-effect boundary. Continue tracing the canonical worker adapter and ActionGate/Recovery path; do not treat heartbeat status or a previously selected agent object as dispatch authority.

### W03 / W08 — offline reconnect evidence audit

- The former caller-supplied `authenticated` / `channel_verified` booleans are not accepted by the current reconnect API.
- Reconnection now requires a one-use, 60-second challenge bound to the installed snapshot's principal and snapshot ID, plus exact `OfflineReconnectEvidence` fields: nonce, peer identity, channel-binding digest, issue/expiry times and proof bytes. The verifier must return exact `True`; malformed, expired, replayed or unverifiable evidence fails closed.
- The verifier is injected at trusted composition time. No concrete production transport exporter / TLS channel-binding adapter was found in this source audit. Until a connector derives peer identity and channel binding from the actual live authenticated channel and verifies the proof, reconnect remains unavailable in a protected deployment. A caller-constructed evidence object is not itself proof of a live channel.
- Signed sync acknowledgements remain a separate remote-acceptance assertion; they do not prove remote durability, replication or semantic correctness.

### Remaining parallel gates

- W05/W12: provider-specific signed receipts, durable settlement/reconciliation and complete ledger coverage across every effectful entrypoint.
- W06/W07: independent semantic verifier, trusted holdout provenance, calibration/drift governance.
- W08: authenticated resolver provenance, concrete production transport conformance, OS-level egress enforcement and physical radio control.
- W09: external KMS/HSM custody, key backup/recovery and revocation distribution.
- W10/W11: independent signed reviewer authority, federation membership reconfiguration and distributed consensus.
- Android: successful Gradle verification does not imply the app is paired. A production Ed25519 signer, supported Keystore/API matrix and authority-controlled enrollment/lifecycle are still required.
- Secure Boot: software chain verification remains dependent on an externally trusted measurement adapter; no TPM/UEFI/hardware-attestation claim is made.

`main` and the frozen architecture baseline remain unchanged. No production-readiness or invulnerability claim is made.


## 34. Cross-workstream revalidation — authorization ordering, offline transport gate, and exact-HEAD CI (2026-12-21)

Code HEAD reviewed: `884d6c9d37eca59a0bc43d6fc32347116b898eb7`.

All six GitHub Actions workflows completed successfully for this exact code HEAD:

| Workflow | Exact result |
|---|---|
| NORYX7 tests | success — 1,833 passed; 34 subtests passed |
| NORYX7 Core Verification | success — 1,833 passed; 34 subtests passed |
| NORYX7 Foundation Verification | success — Android NORYX Browser verification completed successfully |
| JARVIS Polyglot Verification | success |
| Source Secrecy | success |
| Runner Smoke | success |

This is exact-commit CI evidence only. PR #213 remains open/draft/unmerged.

### W01/W04 — persistent identity revocation ordering

`AuthorizationAuthority.consume_and_execute()` now calls `IdentityRegistry.with_trusted_identity()` to linearize grant admission against revocation in a shared SQLite registry. The registry transaction covers only identity equality/admission; arbitrary executor code runs after the transaction and locks close. A dispatch admitted before a later revocation may finish in flight; later admissions must fail. Cross-instance ordering requires the shared persistent SQLite registry. In-memory registries remain process-local; this is not distributed consensus or retroactive cancellation.

Regression coverage includes a two-registry SQLite race and rejection when the second registry revokes before admission. Tests that formerly expected locks to remain held throughout provider execution now assert the explicit in-flight semantics.

### Offline reconnect — connector integration remains a hard gate

`OfflineRuntime.begin_reconnect()` refuses to issue a challenge unless a reconnect evidence verifier was supplied at trusted composition time. `reconnect()` validates one-use challenge binding, principal, snapshot, peer identity, channel-binding digest, timestamps, expiry and proof shape, then requires the verifier to return exact `True`.

The generic runtime does not itself obtain live transport state. A caller-constructed `OfflineReconnectEvidence` is not proof by itself; the verifier must be owned by a trusted transport composition root and derive peer/channel evidence from the live connection. Test callbacks that return `True` exercise the interface only and are not security evidence. The NORYXRuntime offline configuration currently does not install a production reconnect verifier, so authenticated reconnect/sync must remain unavailable until a concrete transport adapter binds the challenge to a live authenticated channel. Do not replace this gate with caller-supplied booleans or a freely constructible trusted-evidence object.

### W02/W05/W06/W07 — execution and proof boundaries

Canonical worker-envelope enforcement remains profile-dependent/opt-in. Provider ledger integration is not universal across all external-effect entrypoints; provider-specific finality and crash-after-effect reconciliation remain open. Structural result checks are not independent semantic proof. FINCH holdout provenance and operational drift governance remain open. Do not treat successful local tests as independent verifier attestations.

### W08 — egress

The platform adapter requires an explicit resolver, freezes a bounded canonical IP set after device-capability admission, and authorizes the actual connected socket peer against that set before accepting network dispatch. The transport implementation remains a trusted seam and must enforce authorization before sending application bytes. This does not prevent arbitrary sockets opened outside the adapter, does not provide OS firewall enforcement, and does not authenticate the resolver's upstream DNS source. Production composition must supply a trusted resolver and transport.

### W09/W10/W11/W12 — authority, federation and financial effects

External KMS/HSM custody, key recovery and distributed revocation remain open. SecureBootChain requires a constructor-bound system measurement provider, but no TPM/firmware/OS verified-boot attestation is established by this module. Independent signed qualification/reviewer authority remains open. Federation still lacks membership reconfiguration and production BFT consensus. Provider settlement receipts, double-entry accounting and independently auditable financial finality remain open.

### Android and deployment boundary

The Android proof client validates a challenge-bound session response and fails closed when no `PrincipalProofSigner` is configured. MainActivity remains unpaired; no Android Keystore signer or authority-governed enrollment flow is claimed complete. The authenticated gateway profile remains opt-in and must not silently fall back to a bootstrap identity.

### Repository integrity and non-claims

All changes remain on `integration/postit-inventory-2026-12-02`. PR #213 is open/draft. No merge, production readiness, hardware attestation, universal dispatch enforcement, internet-independent global mesh deployment, or invulnerable-security claim is made. The frozen architecture branch and `main` are not targets of this work.


## 35. Agent router identity binding and exact-HEAD verification (2026-12-21)

Code HEAD: `4f4d5454a11d3d84a8048a6ab3cd8a0da0c5aaa1`.

### AgentRuntime identity-to-route binding

`AgentRuntime` now applies one shared strict predicate in `start()`, `heartbeat()`, and `require_online()`: the router-provided value must be an exact `AgentIdentity`, its `agent_id` must equal the requested/router inventory key, and its structure must pass `is_well_formed()`. Registry trust is consulted only after that binding succeeds. A substituted identity therefore cannot mark a different router entry ONLINE.

Regression `test_agent_runtime_rejects_trusted_identity_bound_to_another_router_id` changes the identity behind an already registered router ID and confirms `require_online()` rejects it, status becomes UNTRUSTED, and a later `start()` does not restore trust.

This closes an identity-label substitution at the lifecycle/status boundary. It does not make lifecycle status an atomic dispatch authorization. Every privileged execution path still needs its own dispatch-time authorization binding and revocation ordering; the SQLite admission primitive in `AuthorizationAuthority` applies only where that canonical path is actually used.

### Exact-HEAD CI

All six PR workflows completed successfully for this exact HEAD:

- NORYX7 tests: success — 1,834 passed; 34 subtests passed.
- NORYX7 Core Verification: success — 1,834 passed; 34 subtests passed.
- NORYX7 Foundation Verification: success.
- NORYX7 JARVIS Polyglot Verification: success (Python, Go, Rust).
- NORYX7 Source Secrecy: success.
- NORYX7 Runner Smoke: success.

CI success is evidence for the tested commit and configured suites, not a proof of production security or complete coverage.

### Remaining cross-workstream gates

- Offline reconnect: no production transport verifier is installed by the current runtime composition. Caller-constructed evidence and test verifiers are not live channel authentication. Keep reconnect denied until a trusted adapter binds challenge, peer, principal and channel to the actual live transport.
- Agent dispatch: map every privileged router/agent invocation to a canonical gate; lifecycle `require_online()` alone leaves a time-of-check/time-of-use gap if a caller dispatches separately.
- Egress: adapter-level pinned peer checks do not constrain sockets opened outside the adapter; OS firewall/sandbox policy and trusted resolver/transport composition remain outstanding.
- W03: state commit remains authoritative; memory repair is post-commit and cannot be described as a cross-store atomic transaction.
- W05/W12: provider effect ledger does not establish provider-side finality or universal exactly-once effects.
- W06/W07: structural verification and FINCH scoring are not independent semantic proof or independently governed holdout provenance.
- W09/W10/W11: external key custody/recovery, independent signed qualification, and production membership/BFT lifecycle remain open.
- Android/Secure Boot: no configured Android Keystore signer/enrollment; software measurement provider is not hardware-rooted verified boot.

PR #213 remains open/draft/unmerged. Work stays on `integration/postit-inventory-2026-12-02`; `main` and `architecture-freeze-2026-09-06` are not modified.


## 36. Offline trust composition wiring and fail-closed regression (2026-12-21)

Code HEAD before this documentation commit: `e49b373822c140c100428d3cc5d0c7b16cd43814`.

### Runtime composition changes

`NORYXRuntime.configure_offline()` now exposes two explicit trusted-composition inputs and forwards them into `OfflineRuntime`:

- `reconnect_evidence_verifier`: required by `begin_reconnect()` before a reconnect challenge can be issued; the verifier must be owned by the trusted transport composition root and derive peer/channel evidence from the live authenticated connection.
- `sync_acknowledgement_trust_store`: trust store used to verify signed remote sync acknowledgements, including key validity/revocation.

Both default to `None`. Omitting either does not enable a permissive fallback. In particular, exposing the injection point does not mean a production connector now exists: the current runtime composition still has no built-in live transport verifier. A caller-provided lambda or fabricated evidence object is test scaffolding only, not channel authentication.

### Regression coverage

`tests/test_runtime_offline.py` now passes the verifier through its runtime factory and tests both behaviors:
- without a verifier, reconnect challenge creation is denied with `connector_verifier_required`;
- with a verifier supplied at composition, challenge creation is enabled, while the verifier is not called until evidence is submitted for reconnect.

This test verifies composition wiring and fail-closed default behavior; it does not claim successful live-channel authentication.

### Other architecture segments

No changes in this cycle assert closure of Agent Fabric dispatch TOCTOU, provider settlement finality, cross-store memory atomicity, OS-level egress enforcement, KMS/HSM custody, hardware verified boot, independent semantic verification, or production BFT federation. Those remain separate end-to-end gates requiring concrete integrations and adversarial tests.

CI for code HEAD `e49b373822c140c100428d3cc5d0c7b16cd43814` must be checked independently; prior all-green CI on `4f4d545` does not transfer to this new code HEAD. PR #213 remains open/draft/unmerged. `main` and `architecture-freeze-2026-09-06` remain untouched.
