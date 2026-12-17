# External Research and Muse Acceleration Map

Date: 2026-12-17  
Scope: evidence-based candidates for accelerating NORYX7 implementation, integration, verification, operation and resilience.  
Status: research and experiment proposals only. No candidate below is considered implemented or approved for production until its acceptance tests pass.

## 1. Muse Code as a parallel engineering instrument

Official documentation:
- https://dev.meta.ai/docs/muse-code
- https://dev.meta.ai/docs/muse-code/extending
- https://dev.meta.ai/docs/muse-code/workflows
- https://dev.meta.ai/docs/cookbook/subagent-fanout
- https://dev.meta.ai/docs/pricing-rate-limits

Capabilities relevant to this repository:
- Muse Code runs as a terminal/CI coding agent, can inspect and edit a repository, execute commands, and operate with an OS sandbox and approval gates.
- Multi-agent workflows can split independent audits, implementation tasks and verification stages.
- Write-capable child agents can be assigned isolated Git worktrees. Isolation must be explicitly requested; the runtime documents that it does not silently fall back to a shared checkout when isolation is rejected.
- Background observers can track project memory, skill recall, declared goals and whether claimed work was actually run.
- Project skills, lifecycle hooks and MCP servers can make recurring repository procedures reusable.
- Headless `muse exec` supports CI/script execution. Its process exit code indicates whether the agent run ended, not whether the code is correct; repository tests and independent CI remain authoritative.
- Workflow/agent capacity is configurable and subject to runtime rollout, host scheduling, usage and token cost. Parallel fan-out is not unlimited compute.

Recommended NORYX7 operating pattern:
1. One lead agent is the integration owner and does not delegate final acceptance.
2. Start with read-only agents for architecture map, security review, tests/coverage, runtime integration and external research.
3. Give every write-capable worker a separate worktree and a bounded file/workstream scope.
4. Require each worker to return: exact changed files, design rationale, invariants preserved, tests added, exact commands run, raw results, remaining risks and commit SHA.
5. A separate reviewer tries to falsify the result. The lead then cherry-picks/rebases only accepted changes onto the integration branch.
6. Run the full repository CI on the exact resulting HEAD. A model's assertion or exit code is not verification.

Do not give an agent credentials, production secrets, unrestricted network access or permission to merge/force-push. Do not expose the frozen architecture baseline to write agents. Keep `main` unchanged. In Muse Code subscriptions, Contributor mode may permit submitted code/context to be used for training; disable it in `/settings` before using private repository content. Meta documents Standard API mode as not used for model training. Never send secrets in prompts or repository files.

## 2. New external technical findings and candidate mappings

### 2.1 SCITT — signed statements plus independently verifiable transparency receipts

Primary standard: IETF RFC 9943 (June 2026), https://www.ietf.org/rfc/rfc9943.html

SCITT defines interoperable signed statements and transparency receipts backed by verifiable data structures. Its security properties include append-only history, non-equivocation and replayability. Receipts can be verified without being online to the transparency service. Multiple independent transparency services can register the same statement.

Potential NORYX7 application:
- W05/W12: publish a digest/statement for provider effect receipts, operation reconciliation and settlement evidence.
- W01/W09/W10: publish key lifecycle, reviewer qualification and authority-policy changes.
- W06: publish verifier identity, verifier policy/version and evidence digest.
- Release/build pipeline: publish signed claims about source commit, build, test suite and artifact digest.

Critical limitation: SCITT proves that an identified issuer signed a statement and that a transparency service registered it. It does NOT prove that the issuer's statement is true, that an external effect actually happened, or that funds settled. Keep provider signature, independent status query, settlement evidence and ledger transaction as separate evidence classes. Avoid a single mandatory transparency server; support multiple trust domains/services and local evidence verification.

### 2.2 SPIFFE/SPIRE — workload identity and short-lived credentials

Primary documentation:
- https://spiffe.io/docs/latest/spire-about/spire-concepts/
- https://spiffe.io/docs/latest/deploying/svids/

SPIRE performs node and workload attestation and issues SPIFFE Verifiable Identity Documents (SVIDs). Workloads can use short-lived X.509-SVIDs for mutual TLS and message provenance; the Workload API can obtain identities, keys and trust bundles. SPIRE workload attestation can inspect OS/kernel process metadata and compare it with registered selectors.

Potential NORYX7 application:
- W01/W09: prototype an adapter from node/workload attestation to NORYX7's existing identity/key lifecycle, rather than inventing another credential format.
- Distinguish device identity, process/workload identity, agent identity and user principal.
- Use short-lived credentials and explicit trust-bundle rotation for node-to-node service channels.

Limitations: SPIRE is not automatically suitable for every Android, embedded, LoRa or fully disconnected node. Its server/agent and trust bootstrap must be evaluated per platform. Offline revocation cannot be instantaneous; define bounded credential lifetimes, monotonic epochs and revalidation rules. Do not replace NORYX7 authorization or ActionGate with possession of an SVID.

### 2.3 WASI Component Model — capability-secured extension boundary

Primary sources:
- https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md
- https://github.com/WebAssembly/component-model
- https://github.com/WebAssembly/WASI/blob/main/docs/ComponentModelFeatures.md

WASI's design uses capability-based access: resource handles are unforgeable, explicitly passed and avoid ambient authority. The Component Model defines typed component interfaces (WIT), linking and resource handles. WASI 0.3 adds async functions, futures and streams; 0.3.3 adopted cooperative-threading built-ins on 2026-12-03.

Potential NORYX7 application:
- W02/W08: evaluate a WASM/WASI component sandbox for third-party skills, agent tools and provider adapters.
- Compile the authorized capability set into explicit host-provided handles. A component receives only the files, network endpoints, clock, storage and compute budgets explicitly granted to it.
- Run the same component contract across desktop/server/edge runtimes where compatible.

Limitations: WASM sandboxing does not itself solve host-kernel compromise, malicious host capabilities, side channels, resource exhaustion or correctness. Keep ActionGate, Recovery, identity and provider ledger outside the untrusted component. Test runtime support and Android/embedded footprint before adoption; do not rewrite the core to WASI prematurely.

### 2.4 Delay-Tolerant Networking — store/carry/forward during partitions

Primary standards:
- RFC 9171 BPv7: https://www.ietf.org/rfc/rfc9171.html
- RFC 9172 BPSec: https://www.rfc-editor.org/rfc/rfc9172.html
- Active IETF draft (10 December 2026): https://datatracker.ietf.org/doc/draft-ietf-dtn-bpsec-cose/22/

BPv7 is designed for stressed networks with intermittent connectivity, long/variable delay and high bit-error rates. It provides a store-carry-forward overlay, bundle expiry, fragmentation/reassembly and transport-independent forwarding. BPSec provides block integrity and confidentiality. The December 2026 BPSec-COSE draft proposes COSE contexts for BPSec interoperability; it is an Internet-Draft, not a final RFC.

Potential NORYX7 application:
- Device Fabric / resilience: queue signed, encrypted bundles while disconnected and forward them opportunistically when a permitted link appears.
- LoRa or narrow links should carry compact control messages, receipts, hashes and content references; move large payloads over higher-capacity links.
- Define per-bundle expiry, priority, hop/replication budget, custody/acknowledgment semantics and duplicate suppression.
- Preserve authorization and revocation semantics when a node reconnects.

Limitations: DTN is not a radio, mesh-routing algorithm or guarantee of delivery. BP/BPSec framing may be too heavy for tiny LoRa payloads without a compact convergence layer. Do not let store-and-forward bypass egress policy, node trust, operation idempotency or Recovery fencing.

### 2.5 libp2p — peer discovery, relay and NAT traversal

Primary documentation:
- https://libp2p.io/docs/hole-punching/
- https://libp2p.io/docs/circuit-relay/

libp2p documents AutoNAT, AutoRelay, Circuit Relay v2 and DCUtR hole punching. A relay can help two nodes establish a direct connection; resource limits can bound relay reservations, connections, bytes and time.

Potential NORYX7 application:
- Device Fabric connectivity experiments across NATs and heterogeneous networks.
- Prefer direct peer connections when possible; use quota-limited relays when necessary.
- Keep discovery, reachability, authentication and authorization separate.
- Use the existing W08 connected-socket peer evidence as a mandatory enforcement boundary before application bytes are sent.

Limitations: hole punching and relay discovery need some reachable peers and do not create connectivity from nothing. Relays add trust, privacy, bandwidth and availability risks. This is not a replacement for DTN in fully disconnected environments.

### 2.6 Merkle-CRDTs — eventual convergence over unreliable messaging

Research: https://arxiv.org/abs/2004.00107  
Implementation example: https://github.com/ipfs/go-ds-crdt

Merkle-CRDTs combine content-addressed Merkle DAGs with CRDT state. Causal history can be encoded in immutable DAG links; hashes support integrity checks and deduplication. The cited work discusses large replica populations and weak messaging guarantees.

Potential NORYX7 application:
- W03/W11/Device Fabric: replicate low-risk metadata, indexes, membership observations and non-authoritative caches across intermittently connected nodes.
- Use content-addressed immutable updates, causal ancestry and anti-entropy synchronization.
- Keep sensitive payloads encrypted and replicate references/metadata separately from bulk data.

Limitations: convergence is not consensus, authorization, deletion enforcement, confidentiality or financial finality. CRDT merge semantics must be defined per data type. Never use an eventually consistent CRDT to decide whether a non-idempotent external effect is authorized or whether a provider operation settled.

### 2.7 OpenTelemetry GenAI conventions — observable agent execution

Primary source: https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/execute-tool.md

The GenAI semantic conventions define spans for tool execution, agent-as-tool transfers, skill loading and command execution. The conventions are still marked Development.

Potential NORYX7 application:
- W02/W04/W05/W06: trace one task across intent, plan, worker selection, ActionGate decision, tool/provider call, Recovery epoch, verification, state commit and memory publication.
- Use trace IDs and operation IDs to correlate components without using them as authorization credentials.
- Capture latency, retries, indeterminate outcomes, policy denials, queue delay, token/compute cost and verification failures.
- Build a bottleneck dashboard from measured spans instead of guessing where execution is slow.

Limitations: traces are observability evidence, not cryptographic proof. Avoid recording prompts, secrets, raw payloads or personal data by default. Redact and sample safely; protect telemetry against tampering.

### 2.8 Durable Execution — crash recovery from event history

Primary documentation: https://docs.temporal.io/durable-execution

Durable Execution records workflow progress and activity results in an event history, allowing a different worker to replay state after a crash. It distinguishes transient failures, permanent failures and valid negative outcomes. This is a useful reference model for NORYX7's recovery and reconciliation semantics.

Potential NORYX7 application:
- W03/W04/W05/W12: model operations as durable state machines with explicit checkpoints, deadlines, retry classes, idempotency keys, cancellation and reconciliation.
- Keep side effects in activities/adapters that require operation IDs and independently verifiable outcomes.
- Build crash-point tests around every boundary: before dispatch, after dispatch/before response, after response/before ledger commit, after ledger commit/before memory publication.

Limitation: do not automatically introduce a centralized Temporal service as NORYX7's system of record. First reproduce the event-history and deterministic replay properties within the existing local/federated architecture; evaluate external workflow engines only as optional deployments.

## 3. Cross-cutting candidate: Operation Evidence Capsule (OEC)

This is a proposed synthesis, not an implemented subsystem. It may close several current integration gaps without adding another authorization path.

Define one canonical, versioned, content-addressed evidence object for each logical operation. It should link (not collapse) the following typed records:
1. authenticated user principal and session proof reference;
2. task and action digests, plan step and execution identity;
3. selected agent identity, exact skill version and qualification revision;
4. capability ID/version, effect class and Recovery epoch;
5. stable provider operation ID and canonical request digest;
6. dispatch attempt records and provider-signed receipt envelope, when available;
7. independent verifier statement and evidence digest;
8. durable StateJournal commit reference and post-commit memory publication status;
9. optional SCITT transparency receipt for the signed statement.

Use canonical CBOR plus COSE only if the existing contracts and test vectors justify it. Each record must identify its issuer, key/version, time validity, schema version and exact subject digest. Preserve the difference between:
- authorization (may this operation be attempted?);
- execution evidence (what was dispatched?);
- provider assertion (what does the provider claim happened?);
- independent verification (what was checked?);
- commit/finality (what was durably recorded?);
- transparency (can an auditor detect later alteration/equivocation?).

Acceptance tests:
- field substitution, wrong issuer, wrong key version, stale Recovery epoch, wrong operation ID, request-digest mismatch and replay all fail closed;
- duplicate delivery is idempotent and conflicting delivery is rejected;
- crash injection at every lifecycle boundary recovers without blind replay;
- a valid signature never upgrades an unverified assertion into truth;
- local verification works without contacting a transparency service;
- privacy tests confirm no plaintext payload, credential or personal data leaks into public transparency metadata.

## 4. Prioritized experiments

| Priority | Workstream | Experiment | Exit evidence |
|---|---|---|---|
| P0 | Muse engineering throughput | Parallel read-only audit of W01-W12; separate isolated worktree per bounded code task | Reproducible findings, no shared-tree collisions, exact test output |
| P0 | W05/W12/W09 | Enforce strict provider-receipt and independent-verifier profiles on the canonical effectful runtime; connect pinned receipt/verifier trust to governed key lifecycle and crash reconciliation | Strict policy is actually configured at the runtime boundary; provider/verifier keys rotate and revoke through a trusted authority; crash/replay tests preserve indeterminate fencing |
| P0 | W02/W04 | End-to-end canonical HYPERSYNTH worker path with Recovery fencing | Concurrent independent compute tests plus transition/drain/cancel tests; no bypass of ActionGate/ToolExecutor |
| P1 | W01/W09 | SPIFFE/SPIRE adapter prototype for Linux nodes | Short-lived workload identity, mTLS, revocation/epoch tests; platform scope documented |
| P1 | W02/W08 | WASI capability sandbox proof of concept for one non-critical skill | Denied ambient filesystem/network access; CPU/memory/fuel limits; host capability tests |
| P1 | Device Fabric | BPv7/BPSec store-and-forward prototype with compact LoRa control profile | Partition/reconnect, expiry, duplication, fragmentation, signature and confidentiality tests |
| P1 | W03/W11 | Merkle-CRDT metadata replication prototype | Convergence under drop/reorder/duplication; conflict semantics; no authority decisions based on convergence |
| P1 | W02/W04/W06 | OpenTelemetry trace across one canonical operation | End-to-end trace completeness, redaction, measurable latency and retry breakdown |
| P2 | W01/W06/W10/W12 | SCITT transparency prototype for one signed release/effect statement | Offline receipt verification, append-only/non-equivocation audit, issuer accuracy limitations documented |

## 5. Muse Code workflow prompt for NORYX7

Use this in Muse Code after opening a clean clone of the integration branch. Start read-only; do not let the first workflow modify code.

"Use a multi-agent workflow. Treat the current checked-out branch and its exact HEAD as the only source of truth. Do not merge, force-push, modify main, modify architecture-freeze-2026-09-06, or touch deployment secrets.

Phase A — parallel read-only audits:
- Agent 1: W01 identity, authenticated principal, key lifecycle and qualification.
- Agent 2: W02/W04 HYPERSYNTH, canonical worker adapter, Recovery, sequencing and concurrency.
- Agent 3: W03 state journal, encrypted memory, crash recovery and commit ordering.
- Agent 4: W05/W12 provider execution, operation ledger, signed receipts and reconciliation.
- Agent 5: W06/W07 verifier, attestations, FINCH calibration and holdout provenance.
- Agent 6: W08/W11 egress, transport, federation, membership and partition behavior.
- Agent 7: Android/browser and cross-platform integration.
- Agent 8: independent adversarial reviewer; attempt to falsify all findings and inspect whether tests are actually collected.

Every finding must cite exact file, symbol and line; distinguish code present, runtime-wired, tested, CI-verified and production-external. Do not infer behavior from comments or docs. Identify duplicate implementations, bypass paths, missing authorities, race windows and untested crash boundaries.

Phase B — synthesis:
Create one dependency graph and rank the smallest changes that close the largest verified end-to-end gaps. Separate sequential prerequisites from genuinely independent work. Do not recommend parallel execution where a shared lock or side-effect ambiguity makes it unsafe.

Phase C — implementation:
Only after the audit, propose bounded changes. For each accepted change, use an isolated Git worktree, add adversarial tests first, implement one workstream, run targeted tests, then full tests. The lead agent reviews and integrates. No agent may merge or push to main. Stop if a change requires an untrusted external authority, secret, production system or a contract decision not already settled.

Final output: exact HEAD, files changed, tests run and raw results, CI links, remaining risks, and a list of claims that could not be verified. Never report success based only on model reasoning or process exit code."

## 6. Decision rule

Adopt only experiments that improve a measurable property (correctness, recovery, latency, throughput, resource use, privacy, security or interoperability) without weakening the canonical intent → authorization → execution → independent evidence → durable commit → memory publication sequence. Keep speculative research outside the trusted runtime until independently verified.


## 7. Repository source-audit delta — current integration branch

This section supersedes any experiment row above that is already present in the current source tree. Source inspection is against the integration branch after the RecoveryController provider-gateway wiring.

### Already implemented and wired in source (not necessarily enabled by every deployment)

- **W05/W12 provider receipts:** `ProviderExecutionGateway` sends effect-classified providers through `ResilientProviderExecutor` and requires a durable operation ledger. When that ledger is configured with `require_provider_receipts=True`, the provider must return a typed receipt-bearing result. The executor calls `ProviderOperationLedger.finish_with_provider_receipt()`; the ledger verifies the receipt against provider identity, operation ID, request digest, result digest, authoritative execution ID and Recovery epoch, then stores the signed envelope and terminal event in one SQLite transaction.
- **Independent verifier binding:** strict receipt mode can additionally require a separately trusted verifier attestation. `ProviderEffectProofBundle` binds the verifier's assessment digest to the exact provider statement and signature. The verifier identity must differ from the provider identity.
- **Current limitation:** both strict receipt enforcement and independent verifier attestation are opt-in ledger policies. Trust stores are immutable pinned-key snapshots. The runtime still needs deployment-level enforcement, governed key rotation/revocation, provider-specific independent status reconciliation, and settlement evidence. A valid provider signature authenticates a statement; it does not prove the statement is true.
- **W02/W04 Recovery:** `RecoveryController.run_concurrent_if_normal()` supports bounded in-process admission but explicitly rejects SQLite-backed controllers because the admission counter is not durable across processes. The canonical worker adapter still uses `run_if_normal()` for both ToolExecutor and ActionGate execution. HYPERSYNTH's canonical plan loop remains sequential. Do not enable parallel dispatch by simply replacing the loop or swapping the guard.
- **W08 egress:** `PlatformExecutionAdapter` requires a connected-socket transport seam to supply the actual peer address and the DNS snapshot before application bytes are sent. Current tests validate the adapter seam with fake transports. They do not prove every Android, desktop, embedded or radio transport enforces it at the real socket/OS layer.

### Next code gates

1. **W02/W04:** design durable admission/fencing for the actual deployment topology. Admission must be atomic with Recovery epoch/state; transitions must fence new work and drain or invalidate active work; expired leases must not allow still-running workers to continue external effects. If an effect cannot be fenced at the provider, classify it indeterminate and reconcile rather than replay.
2. **W05/W09/W12:** make strict receipt and independent-verifier policies explicit for protected effectful capabilities; bind key rotation/revocation to an external authority; test crash after external effect and before ledger commit, lost response, duplicate receipt, stale key and revoked verifier.
3. **W08:** implement and test the connected-socket seam in each real supported platform transport, including DNS rebinding, redirects, peer mismatch, IPv4/IPv6 normalization and radio/network disable semantics.
4. **W06/W07/W10:** establish independent semantic-verifier governance and trusted FINCH holdout provenance; signatures and structural checks alone do not prove correctness or calibration.

The latest exact-head CI evidence must always be read from GitHub Actions for the current PR head. A successful test workflow does not imply Foundation/Android or all other workflows have passed.


## 8. Verified repository state refresh — 2026-12-17

PR #213 exact head at this refresh: `12d29a505dade0230de18e4c75f5dab09d94fad8`. PR remains open, draft and unmerged. The integration branch remains separate from main and the frozen architecture baseline.

Exact-head GitHub Actions results:
- NORYX7 Tests: 1,705 passed; 34 subtests passed.
- NORYX7 Core Verification: 1,705 passed; 34 subtests passed.
- Foundation Verification: succeeded, including NORYX Browser verification.
- JARVIS Polyglot Verification: Python, Rust and Go jobs succeeded.
- Source Secrecy: succeeded.
- Runner Smoke: succeeded.
All six workflows on this exact head concluded success. This is CI evidence, not production-readiness evidence.

### 8.1 Protected provider-evidence gate — implemented in the current source snapshot

The earlier audit identified that protected HYPERSYNTH dispatch could accept a durable provider ledger without requiring strict evidence policies. The current branch has closed that specific configuration gap at the canonical worker boundary.

Current implementation:
- `core/hypersynth.py` invokes `_require_strict_worker_provider_evidence()` before admitting a protected non-pure capability.
- The gate requires an exact `ProviderOperationLedger` instance, `requires_provider_receipts is True`, and `requires_independent_verifier_attestations is True`.
- Pure capabilities are explicitly exempt from provider-effect receipts.
- `ProviderOperationLedger` constructor requires the provider receipt trust store and execution-context callback when receipt enforcement is enabled; independent verifier enforcement additionally requires a verifier trust store and task-digest callback.
- `core/operational_runtime.py` reports ledger presence, provider receipt enforcement, independent provider-verifier attestation enforcement and combined strict-evidence configuration separately in `security_posture()`.
- `core/test_hypersynth.py` contains focused tests for plain-ledger rejection, receipt-only rejection, strict configuration acceptance, pure-capability exemption and noncanonical ledger rejection.

This closes the earlier W02/W05/W06/W12 *configuration-presence* gap in source. It does not establish that production deployments actually supply independently governed provider/verifier trust roots, that provider statements are truthful, or that external settlement has occurred. Trust-store rotation/revocation governance, provider-specific independent status queries, crash-after-effect reconciliation and financial settlement remain separate gates.

Do not describe a provider signature or verifier attestation as proof of settlement or semantic truth. Keep pure/read-only capabilities outside the side-effect ledger.

### 8.2 W03/W09 key custody boundary

The current runtime enforces file-backed encrypted memory when `require_persistent_memory=True`, and protected worker profile also requires an encrypted durable StateJournal. But the runtime accepts a supplied `AuthenticatedCipher` plus key ID; it does not prove that the cipher's key material is durably held, externally governed, recoverable, revocable or hardware-backed.

The `KeyLifecycle.resolve_active_key()` primitive already supports a bounded external key boundary and re-checks active key state after key retrieval. The next integration experiment should be a concrete adapter from the runtime cipher/key provider to this lifecycle, with:
- active key version pinned into each envelope/AAD;
- no key bytes persisted in SQLite;
- rotation with explicit migration/re-encryption policy;
- revoked/retired keys denied before and after retrieval;
- restart tests with a real external test key boundary;
- no claim of KMS/HSM attestation unless the external provider supplies independently verifiable evidence.

Do not create a home-grown local master-key file and label it KMS. A file-backed key can improve restart continuity but is not a secure custody authority.

### 8.3 New Muse Code constraints useful to NORYX7

Current Meta documentation states:
- a default agent tree supports eight agents at once including the root, subject to build/rollout;
- child agents share the lead checkout unless worktree isolation is explicitly requested;
- if isolation cannot be provided, Muse Code does not silently fall back to a shared checkout;
- hooks can run at tool, permission, subagent, session and completion lifecycle events;
- skills can be committed project-locally under `.agents/skills/<skill-id>/SKILL.md`;
- workflows support parallel groups and dependent stages when the workflow engine is available.

NORYX7 should therefore use a two-wave workflow: first parallel read-only audits; then one write agent per isolated worktree and bounded file ownership. A repository hook should block writes to protected paths and block commits unless targeted tests are recorded. The lead must independently inspect and integrate every diff. The number of agents is not the number of available CPU cores and does not guarantee faster execution.

### 8.4 Updated standards interpretation

- **SCITT RFC 9943** is an IETF Standards Track architecture for signed statement transparency. A receipt proves registration/inclusion of an issuer's signed statement in a transparency service's verifiable data structure; it does not prove the issuer's statement is accurate. Multiple transparency services can be used, avoiding dependence on one log.
- **WASI 0.3.3** is scheduled/released on 2026-12-08 according to the WASI release train; cooperative-threading built-ins were adopted for the 0.3.3 feature set on 2026-12-03. Async functions, futures and streams arrived with WASI 0.3.0 in June 2026. Runtime and language-toolchain support still needs a compatibility matrix before NORYX7 adopts it.
- **Muse Code** supports multi-agent orchestration, but actual availability depends on installed build and rollout. Isolated worktrees are per-child requests, not a blanket guarantee.

## 9. Current cross-segment execution queue

| Segment | Current verified state | Next concrete closure |
|---|---|---|
| W01 Identity | Persistent identity registry and revocation/rotation primitives | Governed trust distribution, workload identity adapter, offline revocation policy |
| W02 Kernel / Worker | Canonical worker envelope and ActionGate path | Durable admission/fencing; strict effect evidence at protected dispatch |
| W03 State / Memory | SQLite durability, encrypted memory, post-commit repair | External key custody and complete crash/replay tests across journal + memory |
| W04 Recovery / Coordination | Durable SQLite Recovery fencing; local bounded concurrency primitive | Cross-process leases, cancellation/drain and expired-worker fencing |
| W05 Provider Effects | Durable ledger, idempotency IDs, optional signed receipts | Make strict evidence policy effective at protected runtime boundary; status-query reconciliation |
| W06 Verification | Digest-bound envelopes and signed verifier attestations | Independent semantic verifier with trusted datasets and explicit commit policy |
| W07 FINCH | Calibrator and holdout-separation logic | Independently sourced real holdout data and drift monitoring |
| W08 Egress | Application adapter peer-evidence contract and leases | Real socket/OS enforcement on each platform; DNS rebinding/redirect/radio tests |
| W09 Key Lifecycle | Durable metadata and bounded external key retrieval primitive | Runtime cipher integration with external authority, rotation, revocation and recovery |
| W10 Qualification | Durable qualification registry and signed reviewer support | Governed reviewer authority lifecycle and evidence publication |
| W11 Federation | Durable vote journal and fixed-membership digest-bound quorum | Membership reconfiguration, Byzantine fault model and replicated transport |
| W12 Evidence / Audit | Provider proof bundle and operation event history | Canonical operation evidence capsule and independent reconciliation/settlement evidence |

No row should be considered closed by the presence of a class or a green CI badge alone. Each needs a demonstrated end-to-end path under crash, replay, revocation, partition and adversarial input tests.


### 8.5 Android proof-bound session pairing — verified backend contract, client still pending

A direct source review of `gateway/server.py`, `gateway/principal_proof.py` and `noryx-browser/app/src/main/java/com/noryx/browser/NoryxGatewayClient.kt` confirms the following exact boundary:

1. The backend's `POST /v1/session/challenge` accepts `key_id`, `key_version` and `session_body_b64`. The decoded session body is bounded, parsed for `client_id`, and used to issue a challenge bound to `POST /v1/session` and the SHA-256 digest of those exact body bytes.
2. The response includes `challenge_id`, `statement_b64`, expiry and body digest. The client must sign the decoded statement with the private key corresponding to the pre-enrolled public key.
3. The subsequent `POST /v1/session` must send the exact same session-body bytes, plus `X-NORYX7-Challenge-ID` and `X-NORYX7-Signature`. Re-serializing the JSON between the two requests can change the body digest and invalidate the proof.
4. The authority consumes each known challenge before signature verification, so malformed attempts also burn the challenge. A fresh challenge is required after any failed attempt.
5. The gateway requires a durable `PrincipalProofAuthority`, a durable key registry and a protected runtime profile. Authenticated dispatch rechecks the principal/key binding and holds the active-principal lease across dispatch.

The Android client currently still has a `bootstrapToken` constructor parameter and calls only the legacy `/v1/session` path. Its Release configuration omits a usable bootstrap token, so the current client fails closed rather than completing proof pairing. Do not restore a static APK bootstrap secret.

Implementation gates before changing the client:
- provision the public key through the existing authority-controlled enrollment path; the challenge endpoint is not an enrollment endpoint;
- generate a per-installation key pair and keep private material behind an Android Keystore/provider abstraction;
- verify Ed25519 availability and key-protection guarantees across the app's supported Android API range (the project currently declares minSdk 24); never silently downgrade to an unprotected or weaker key;
- serialize the session body once, retain its exact bytes for both requests, and test the base64 and signature headers against the server's actual decoder;
- test replay, expiry, malformed signatures, app restart, key rotation/revocation, server clock boundaries and concurrent revocation;
- do not label a software-backed fallback hardware-backed.

This is a backend/client integration gap, not evidence that the server-side proof protocol is absent.

### 8.6 Cross-segment key-version and recovery invariants

The current `KeyLifecycle` exposes historical metadata through `get_version()` and `history()`, and external key retrieval is version-specific through `ExternalKeyBoundary.get_key(key_id, version)`. The current `AuthenticatedCipher` contract remains key-ID based and the encrypted envelope does not yet bind a key version. Integration must not make historical ciphertext unreadable after rotation.

Before implementing the adapter, define separate policies for:
- encryption: only the current active key version;
- decryption: an explicitly permitted historical version, with retired/retiring semantics distinguished from revoked;
- revocation: deny use by default, with any exceptional recovery path requiring separately authorized and audited policy;
- migration: re-encrypt old records into a new envelope version without deleting the old record until the replacement is independently verified and durably committed.

Bind the version into the authenticated envelope and AAD. Resolve key material by the envelope's exact version, never by silently substituting the latest active key. Do not persist key bytes in SQLite. Preserve backward decryption for existing envelope formats until a migration is proven complete.

The StateJournal already wraps append in an active-key guard when a KeyLifecycle is supplied. Recovery remains a separate serialization boundary: SQLite-backed `run_if_normal()` is durable and serialized locally, while `run_concurrent_if_normal()` is intentionally unavailable for SQLite-backed controllers. Do not treat either local transaction as distributed worker fencing.

### 8.7 Integration boundaries reconfirmed in this audit

- **W08:** `PlatformExecutionAdapter` requires a connected-socket peer authorization callback before application bytes are sent. The contract and fake transport tests do not prove that every production Android, desktop, embedded or radio transport enforces it.
- **W11:** `FederationQuorum` validates signatures and a fixed membership digest locally. It is not a Byzantine fault-tolerant replicated consensus implementation or a membership reconfiguration service.
- **PCTF:** `architecture/PROOF_CARRYING_TRANSITION_FABRIC.md` remains an architecture proposal. It must map onto existing ActionGate, ProviderOperationLedger, Recovery, StateJournal and worker-envelope authority rather than introduce a parallel commit ledger.
- **W05/W06/W12:** provider receipts, verifier attestations and audit digests establish bounded claims under configured trust roots; they do not independently establish external settlement or semantic truth.
