# NORYX7 — Authenticated Principal and Canonical Worker Binding

- Status: **design contract; not an implementation or production-readiness claim**
- Target branch: integration/postit-inventory-2026-12-02
- Related work: W01–W12

## 1. Security decision

Keep three identities separate:

1. **Session client label** — session_client_id; caller-supplied metadata copied into a server-signed session. It is not proof of device identity.
2. **Authenticated principal** — a stable subject established by a trusted principal authority after proof of possession of an enrolled key, or by an explicitly trusted external identity provider.
3. **Agent identity** — the Ed25519 identity used by the existing agent trust registry and ActionGate path. It identifies an executing agent, not the requesting human, account, or device.

A bootstrap token proves possession of a shared bootstrap secret only. It MUST NOT be converted into a principal, device identity, or per-client credential. A session HMAC proves that the server issued an unmodified session; it does not upgrade the caller-supplied client label into an authenticated identity.

## 2. Required principal proof protocol

### 2.1 Enrollment

- An authority-controlled enrollment process binds a stable principal_id and key_id to an Ed25519 public key.
- Enrollment must be authenticated independently of the bootstrap token (for example, administrator-approved device enrollment or a trusted identity provider).
- The registry stores key status, principal binding, key version, creation/revocation metadata, and authority provenance.
- Public-key registration is explicit; an arbitrary key supplied in an ordinary login request is never trusted.
- Key rotation creates a new version and an auditable overlap/revocation policy. Revocation must be visible to every verifier before further authorization.

### 2.2 Challenge and proof of possession

The gateway issues a cryptographically random, single-use challenge with a short expiry. The signed statement uses canonical serialization and a domain separator, and binds at least:

- protocol/version and purpose (noryx7/browser-session-proof/v1);
- challenge ID and nonce;
- enrolled principal_id, key_id, and key version;
- session client label (as metadata only);
- HTTP method and canonical request target;
- hash of the exact request body;
- issue/expiry times and server audience.

The client signs the exact statement with the enrolled private key. The authority verifies the signature against the currently active enrolled public key, checks audience and expiry, and atomically consumes the challenge. A challenge is consumed once, including on an authorization attempt that must not be replayed. Malformed, expired, unknown, revoked, mismatched, or replayed proofs fail closed.

### 2.3 Session issuance

Only after successful proof verification may the gateway issue a session containing server-authenticated claims:

- principal_id;
- principal_key_id and key version;
- proof_jti / consumed challenge reference;
- session_client_id as a separate non-authoritative label;
- iat, exp, audience and session identifier.

The session signature protects the claims from modification. Each request must also be protected against token theft/replay according to the chosen session model; if proof-of-possession is required per request, bind a fresh request nonce and request digest rather than treating a bearer session as device-bound.

The existing shared-bootstrap flow may remain as a narrowly scoped provisioning/bootstrap mechanism, but it MUST NOT issue a principal-authenticated session. Until the proof authority, enrolled-key registry, one-time challenge store, and request verification are wired into the live gateway, browser execution must not claim an authenticated principal.

## 3. Canonical worker envelope

WorkerExecutionEnvelope remains an immutable data contract, not an authority token. The live HYPERSYNTH path must construct it from verified runtime evidence, not from caller-provided strings or defaults.

For every dispatched step, bind and revalidate:

- authenticated principal claims and their authority/registry revision;
- exact task, execution, step and agent identities;
- trusted AgentIdentity and current identity-registry membership;
- qualification snapshot plus current qualification-registry record;
- canonical interaction-context digest;
- UIF SpecialistRoute.route_id;
- capability registry metadata (version, risk and effect class);
- current Recovery epoch/fencing state;
- canonical ActionSpec digest;
- provider operation ID, when an external effect is possible, linked to the durable Provider Ledger.

No field may be populated from session_client_id, agent_id, a display label, a mutable repr(), or an unverified caller assertion. Missing or stale evidence blocks dispatch. A valid envelope does not bypass ActionGate, ToolExecutor, qualification admission, Recovery fencing, provider reconciliation, independent verification, or State Commit.

## 4. Dispatch and commit invariants

1. Build the step envelope only after task decomposition, route selection, agent selection, qualification snapshot, context snapshot, capability resolution, and Recovery epoch capture.
2. Validate the complete envelope immediately before canonical worker dispatch.
3. Revalidate mutable authorities at the boundary; a previously captured snapshot is not a permanent grant.
4. Preserve both existing execution paths: capability calls through ToolExecutor (and its ActionGate) and agent calls through ActionGate.
5. Fence recovery before and after execution. Do not enable parallel side effects until dependency independence, cancellation, idempotency and fencing semantics are proven.
6. Admit results only after identity, task, execution, qualification and independent verification checks.
7. Reconcile external effects through the Provider Ledger. An unknown provider outcome remains indeterminate; never infer success from a timeout.
8. Commit state only after the required verification gate. Persist memory only after durable commit.
9. If any authority, evidence, registry, route, digest, provider receipt or commit condition is unavailable, stop without claiming completion.

## 5. Workstream execution lanes

| Workstream | Parallel task | Exit evidence required |
|---|---|---|
| W01 Identity | Enrolled principal-key registry, proof-of-possession authority, challenge replay protection, revocation | Cryptographic positive/negative tests; no bootstrap-to-principal fallback |
| W02 Canonical worker | Construct and validate the full envelope for each HYPERSYNTH step | End-to-end tests showing every required binding reaches the adapter and mismatches block before dispatch |
| W03 State and memory | Durable StateJournal, encrypted memory integration, commit/outbox ordering | Restart/crash/restore tests; memory absent before commit and durable after commit |
| W04 Recovery and scheduling | DAG dependency readiness, lease/fencing semantics, safe cancellation | Adversarial stale-epoch and crash tests; no concurrency until side-effect independence is established |
| W05 Provider | Durable operation ledger and provider-specific reconciliation | Dispatch/timeout/replay/reconciliation tests with stable operation IDs |
| W06 Verification | Independent semantic verifier interface and provenance | Demonstrably independent evidence; no commit on missing or correlated verifier |
| W07 FINCH | Trusted holdout provenance, calibration and drift controls | Reproducible holdout separation, baseline comparison and calibration metrics |
| W08 Egress/device | Bind allow-list to OS/network enforcement and browser isolation | DNS/IP/redirect/socket bypass tests at the enforcement layer |
| W09 Keys | External key authority, rotation, revocation, backup and recovery | KMS/HSM-backed lifecycle tests; in-memory history is not sufficient |
| W10 Qualification | Durable signed reviewer attestations and authority lifecycle | Signature, reviewer trust, expiry, revocation and requalification tests |
| W11 Federation | Membership epochs, durable votes and distributed quorum/reconfiguration | Partition, replay, stale membership and recovery tests |
| W12 Financial finality | Signed provider receipts, reconciliation and settlement accounting | Double-entry invariants and independently verifiable settlement evidence |

## 6. Current verified boundary (2026-12-05)

- PR #213 head 6244a787f2df6794f46b06e4d535675176836cf1 has all six Actions workflows successful, including Foundation Android Browser verification.
- Existing code propagates session_client_id through gateway/runtime/HYPERSYNTH/worker and checks request-label consistency. This is a label-binding control, not principal authentication.
- AgentIdentity remains a separate cryptographic agent identity and is not a substitute for the requesting principal.
- WorkerExecutionEnvelope.validate_complete_runtime_bindings() exists as a strict validation contract, but the live HYPERSYNTH dispatch shown in the current branch does not yet construct and pass a complete envelope to CanonicalWorkerAdapter.execute().
- SessionAuthority currently validates a shared bootstrap token and signs a session containing caller-supplied client_id; it does not verify per-client proof of possession.
- Therefore authenticated-principal propagation and complete envelope enforcement remain OPEN. No production guarantee is claimed for them.

## 7. Acceptance rule

This design is complete only when implementation, negative tests, positive tests, exact-HEAD CI, and an end-to-end trace all agree. A document, class, signature, green unrelated workflow, or successful unit test alone does not close an integration gap.


## 8. Browser gateway boundary correction (2026-12-06)

- The HTTP session handler passes JSON values to SessionAuthority without string coercion. Numeric, list, object, or boolean values cannot be silently converted into client labels or bootstrap secrets.
- The session response uses `session_issued`, not `authenticated`, and explicitly labels the identity kind as `untrusted_client_label`.
- RuntimeAdapter documentation describes the browser session client ID as a label, not an authenticated principal.
- These changes improve input canonicality and prevent the API response/documentation from overstating identity assurance. They do **not** implement principal enrollment, Ed25519 proof-of-possession, a durable one-time challenge store, per-request proof, or authenticated-principal propagation.
- The gateway still accepts the existing shared bootstrap flow for session issuance. Until W01's enrolled-key authority is implemented and wired into the live request path, browser sessions remain bootstrap-authenticated sessions with an untrusted client label, not principal-authenticated sessions.
- Regression evidence required on the exact resulting branch head: gateway E2E tests, SessionAuthority tests, full Python suite, Foundation Android workflow, and all repository security/runner workflows.


## 9. Isolated Ed25519 principal-proof primitives — 2026-12-06

- Added gateway/principal_proof.py with an authority-managed PrincipalKeyRegistry, immutable principal key records, key-version monotonicity and revocation, and PrincipalProofAuthority.
- Challenges are signed over a domain-separated canonical JSON statement binding principal/key/version, audience, HTTP method, request target, SHA-256 of exact request-body bytes, issue/expiry time, nonce, challenge ID and the session client label as non-authoritative metadata.
- Verification consumes the challenge before signature verification, rejects replay/expiry/revocation, and holds the key-registry lock during bounded Ed25519 verification so revocation cannot race the proof check.
- Challenge times use the server clock; callers cannot supply or override issue/verification timestamps. Pending challenge state is bounded.
- Added focused tests for positive Ed25519 proof, request binding, replay, invalid-signature consumption, expiry, revocation, capacity, exact body types and key ownership/version rules.
- The initial implementation was in-memory; subsequent work added optional SQLite-backed key and challenge stores with transactional registration/revocation, durable challenge retention, capacity enforcement and cross-instance single-use consumption. Durable challenge storage requires a durable key registry. These are local SQLite persistence primitives, not distributed consensus or external key custody.
- Enrollment remains an authority-controlled server-side operation, not a public self-enrollment endpoint. The proof primitive is not connected to /v1/session, /v1/execute, SessionAuthority or WorkerExecutionEnvelope and does not issue gateway sessions or production principal claims.
- W01 remains OPEN pending authenticated enrollment governance, HTTP challenge/proof route integration, principal-backed session issuance, per-request proof and exact-head end-to-end CI. W02 remains OPEN; no principal ID is yet propagated into the live worker envelope.


## Durable local storage update — 2026-12-06

The isolated proof primitive now has optional SQLite-backed stores:

- `PrincipalKeyRegistry(sqlite_path=...)` persists public-key records and revocation state.
- `PrincipalProofAuthority(..., sqlite_path=...)` persists pending challenges, enforces capacity transactionally, and consumes each challenge atomically before proof validation.
- Durable challenge storage requires a durable key registry. Configure both stores with persistent paths; using one SQLite database file for both is supported.
- Tests cover restart, cross-instance revocation, cross-instance capacity and concurrent one-shot challenge consumption.

This closes the earlier process-memory-only limitation for local persistence, but does **not** close W01. Enrollment is still a trusted server-side operation; no authenticated enrollment workflow, HTTP challenge/proof routes, principal-backed gateway session issuance or per-request proof middleware is wired. The primitive remains disabled from the live session/execute path and is not a distributed authority or KMS/HSM.


## 10. Durable challenge-record integrity — 2026-12-06

The proof verifier now reconstructs the domain-separated signed statement from every consumed challenge record and compares it byte-for-byte with the persisted statement before validating the signature. A modified SQLite field cannot silently alter the audience or principal/key/request bindings while retaining an old signature. Integrity failure consumes the challenge, preserving one-shot semantics. A SQLite tampering regression test covers the audience field.

This protects consistency between stored columns and the signed statement; it does not make the local SQLite database a trusted remote authority, provide authenticated enrollment, or integrate proof into gateway session issuance.

## 11. Challenge lifetime under authority contention (2026-12-06)

Challenge expiry is evaluated only after the key registry's active-key authority has been acquired. The timestamp is sampled inside the bounded verification callback, so waiting for a SQLite write lock or revocation serialization cannot extend the challenge's valid lifetime. The challenge remains consumed if it expires during that wait. This hardens the proof primitive only; gateway session issuance and live worker principal propagation remain unimplemented.


## 12. Canonical worker-envelope implementation status — exact PR HEAD 2026-12-10

The earlier section 6 described an implementation gap that has since changed. On PR #213 HEAD `e5ce4ce0faf3ce7d2850d5937b4c18028f9a4160`:

- `Hypersynth.run()` constructs a `WorkerExecutionEnvelope` for each admitted step when `require_worker_envelope=True`, creates runtime bindings from the current task, context snapshot, UIF route, capability metadata, identity/qualification registries and Recovery epoch, then passes both envelope and bindings to `CanonicalWorkerAdapter.execute()`.
- The adapter validates the complete binding set before dispatch and revalidates mutable authorities after execution. Tool-backed capabilities continue through ToolExecutor/ActionGate; direct agent execution continues through ActionGate. Recovery fencing and supervisor/fabric result admission remain in place.
- `HypersynthRuntime` can construct and wire `OperationalAgentFabric` when a qualification registry is supplied. Strict mode is deliberately opt-in and fails closed unless the required principal, agent identity and qualification authorities are configured.
- The envelope distinguishes the runtime execution principal, worker AgentIdentity and optional authenticated end-user principal. `session_client_id` remains a non-authoritative label and is never substituted for either principal.
- Strict browser profile tests require a separate authenticated-user-principal binding. This does not mean the gateway's isolated Ed25519 proof primitive has been integrated into live HTTP session issuance; W01 remains open.
- Side-effecting capability dispatch in strict mode requires an explicit effect class and a durable provider operation ledger. The provider ledger is still optional in non-strict/legacy profiles and not universally wired across all entrypoints.
- The canonical HYPERSYNTH plan loop remains sequential. The separate bounded AgentCoordinator is not substituted into it; SQLite-backed Recovery explicitly rejects its process-local concurrent-admission API until durable cross-process leases exist.

Exact-HEAD CI: all six workflows succeeded; NORYX7 tests and Core Verification each report **1,528 passed**, Core Verification includes **34 subtests**, Foundation reports **1,528 passed** and Android Browser verification **BUILD SUCCESSFUL**. This supersedes the older "not yet constructed/passed" statement, but does not close W01, independent W06 verification, W08/W09 external enforcement/custody, W11 distributed consensus or W12 financial finality.


## 13. Live gateway proof integration and durable-store startup convergence — 2026-12-10

The previous W01 wording that the proof primitive was not connected to the HTTP gateway is superseded by the current source:

- `POST /v1/session/challenge` decodes the exact base64 session-body bytes, validates the client label and requests a challenge bound to POST `/v1/session`, audience, key ID/version, client label and SHA-256 of those exact bytes.
- `POST /v1/session` consumes the challenge and Ed25519 signature before issuing an `authenticated_user_principal` session. When a durable proof authority is configured, legacy bootstrap-only session issuance is rejected.
- `POST /v1/execute` verifies the session, obtains an active-principal lease against key revocation and passes a validated `AuthenticatedUserPrincipal` to the protected runtime. Gateway construction requires a durable proof authority and protected worker-envelope runtime.
- End-to-end tests cover successful challenge/session issuance, invalid proof, duplicate JSON keys, exact-body binding, revoked-session denial and revocation serialization against an in-flight dispatch.
- Enrollment governance remains authority-controlled and pre-enrolled; no public self-enrollment workflow or external KMS/HSM custody is implied. The authenticated profile is opt-in at gateway construction; legacy deployments without a proof authority retain the explicitly untrusted client-label bootstrap profile.
- Both durable proof stores now use the shared bounded SQLite WAL initializer. This prevents a one-shot journal-mode race at concurrent startup; it does not create distributed consensus or external trust custody.
