# Android proof-bound pairing integration gate — 2026-12-13

## Scope and exact source snapshot

This audit was performed against PR #213 branch `integration/postit-inventory-2026-12-02`, observed PR head `07d3b6b1a7ad03a6d46cc9c912457457f87ef9a2`.

Inspected:
- `gateway/server.py`
- `gateway/auth.py`
- `gateway/principal_proof.py`
- `noryx-browser/app/src/main/java/com/noryx/browser/NoryxGatewayClient.kt`
- `noryx-browser/app/src/main/java/com/noryx/browser/MainActivity.kt`
- Android Gradle configuration, manifest and gateway resource overlays.

## Positive correction: no Release bootstrap credential

The production resource `noryx-browser/app/src/main/res/values/gateway.xml` now has an empty `noryx_gateway_bootstrap_token`. Its comment explicitly states that Release builds must not embed an authentication secret and that proof-bound pairing is required.

The Debug overlay retains `noryx7-debug-bootstrap` and uses loopback HTTP. This is a debug-only development configuration; it is not an authenticated principal and must never be accepted as a production identity.

This supersedes the earlier source observation that the Release resource contained a fixed bootstrap value. It does not establish whether any previously distributed APK, deployed bootstrap credential, or existing session has been revoked. Deployment configuration and historical artifacts require separate verification.

## Backend proof flow already available

The current gateway exposes:
1. `POST /v1/session/challenge` with `key_id`, `key_version`, and Base64 `session_body_b64`.
2. The gateway decodes the exact intended session JSON body, binds its `client_id`, and issues a challenge for `POST /v1/session`.
3. The response includes `challenge_id`, Base64 `statement_b64`, expiry and body digest.
4. The client must sign the exact decoded statement using the enrolled Ed25519 private key.
5. `POST /v1/session` carries the exact same session body and headers `X-NORYX7-Challenge-ID` and `X-NORYX7-Signature`.
6. The gateway consumes the challenge once, checks the signature and active registered public key, and binds the issued session to the principal, key version, audience, HTTP method, request target and exact request-body digest.
7. Authenticated execution revalidates the principal key and holds the active-principal lease across protected dispatch.

The challenge is single-use, expires, and its SQLite-backed replay state is transactional when the durable proof authority profile is configured. The gateway refuses to enable this profile without a durable proof authority and protected worker-envelope runtime.

## Android client state after the 2026-12-20 update

At the original 2026-12-13 audit snapshot, the Android client still attempted bootstrap authentication. That old client path has since been replaced by the proof-bound challenge client documented below.

The current client:
- does not send a bootstrap token and does not downgrade to bootstrap;
- requires an injected `PrincipalProofSigner` for authentication;
- sends the exact session body through the challenge and proof-bearing session requests;
- remains unable to authenticate in the shipped app because no production signer implementation is wired into `MainActivity`.

This is deliberately fail-closed. It is not yet a paired Android device, and the UI does not yet expose the full unpaired / pending / paired / expired / revoked lifecycle.

## Enrollment is a separate prerequisite

The backend proof authority accepts only pre-enrolled public keys. The audited HTTP surface exposes challenge issuance and proof verification, not an authenticated enrollment ceremony. Therefore Android must not self-assign a principal ID or treat a locally generated key as trusted merely because it exists.

Before production pairing can work, define and implement an explicit authority-controlled enrollment process that binds:
- user/principal identity;
- per-install key ID and monotonic key version;
- public key and authority reference;
- user consent and device possession;
- revocation and replacement semantics.

The client may generate a key pair locally, but the server must not trust it until an authorized enrollment authority approves and registers the public key. Private-key storage must use Android Keystore where available, with capability claims limited to what the platform actually attests. The app has minSdk 24; implementation must test the actual supported signing algorithms and avoid claiming hardware-backed storage unless it is positively established.

## Additional challenge endpoint abuse boundary

The challenge authority now adds a bounded per-enrolled-key issuance window (default: 8 challenges per 60 seconds), stored transactionally in SQLite for cross-instance consistency; in-memory mode uses a process-local bound. Clock rollback fails closed. This limits exhaustion by repeated requests against one enrolled key, but it does not replace source/IP rate limiting at the reverse proxy or edge, which must be configured and verified separately.

## Required Android implementation and acceptance gates

1. **Enrollment contract:** authority-approved principal/key registration; no client-selected trust.
2. **Key lifecycle:** per-install key creation, non-exportable storage where supported, key versioning, backup/restore policy, rotation and revocation behavior.
3. **Exact request signing:** canonical session JSON bytes are constructed once; the same bytes are Base64-encoded into the challenge request and sent unchanged to session issuance. The exact server-returned statement bytes are signed; no client-side reconstruction of JSON.
4. **Challenge handling:** validate response shape and expiry, decode strictly, never retry a consumed challenge, and obtain a fresh challenge after any failed attempt.
5. **Session handling:** persist no private material outside the platform key store; clear bearer sessions on logout, revocation and invalidation; never downgrade to bootstrap.
6. **UI state:** explicitly distinguish unpaired, pairing pending, paired, expired, revoked and proof-required states. Failure must be visible and fail closed.
7. **Tests:** valid pairing; unknown key; wrong key version; invalid signature; challenge replay; expired challenge; body mutation; client-ID mismatch; wrong audience/target; key revocation; rotation; malformed Base64/JSON; network retry after challenge consumption; session expiry; no bootstrap fallback.
8. **Operational checks:** confirm deployed proof-authority configuration and protected runtime profile; verify enrollment authority, durable database backup/restore, revocation propagation, TLS and request throttling. Do not infer deployment state from source code or `/v1/health` alone.

## Cross-workstream impact

- **W01:** principal/key enrollment, proof-bound browser sessions, revocation.
- **W02/W04:** authenticated principal must remain bound to canonical worker admission and recovery fencing.
- **W03/W09:** private-key lifecycle and durable trust-anchor storage; external KMS/HSM and disaster recovery remain separate gaps.
- **W05/W12:** authenticated principal does not prove provider-side effect finality or settlement.
- **W06:** signature verification proves possession of an enrolled key for the bound request, not semantic correctness of task output.
- **W08:** HTTPS transport is required; application egress policy does not prove OS-level network enforcement.
- **W10/W11:** authority governance and federation of enrollment/revocation remain open.

## Subsequent implementation note — challenge issuance controls

After the audit snapshot, `PrincipalProofAuthority` gained a per-key issuance window. The durable SQLite path shares the quota across authority instances, and the in-memory path is process-local. This defense-in-depth bound does not replace reverse-proxy/source-based throttling. Its CI status must be read from the exact latest PR head.

## Verification snapshot at audit time

For the exact observed PR head `07d3b6b1a7ad03a6d46cc9c912457457f87ef9a2`:
- NORYX7 Tests: success.
- NORYX7 Core Verification: success.
- JARVIS Polyglot Verification (Python, Rust, Go): success.
- Source Secrecy: success.
- Runner Smoke: success.
- Foundation Verification: still running its Android browser verification step; no overall Foundation success is claimed in this snapshot.

A successful static secret scan is not proof that a client-side value is secret or that a device has been enrolled. These workflows verify repository-defined checks, not production deployment posture.

## Decision

Do not reintroduce a Release bootstrap token, do not treat `client_id` as a principal, and do not implement a client-side trust bypass. The next safe code wave is the explicit enrollment contract followed by Android Keystore-backed proof signing and end-to-end gateway tests. Until those prerequisites exist, the browser gateway must report itself as unpaired and unavailable rather than silently authenticating under a weaker identity mode.


## 2026-12-20 implementation update — Android challenge client

The Android gateway client now has a proof-bound protocol path instead of a bootstrap-token authentication path:

- The client constructs the exact UTF-8 session body once and Base64-encodes those same bytes into `POST /v1/session/challenge`.
- It submits the enrolled `key_id` and monotonic `key_version`, validates the challenge response, checks the body SHA-256 against the exact session bytes, checks expiry, and decodes the signed statement using canonical Base64.
- A `PrincipalProofSigner` interface signs the exact server-provided statement. The resulting 64-byte Ed25519 signature is sent as URL-safe unpadded Base64 in `X-NORYX7-Signature`, alongside `X-NORYX7-Challenge-ID`.
- The same original session bytes are sent unchanged to `POST /v1/session`; the client accepts a session only when the response explicitly reports `authenticated: true` and the expected client ID.
- The HTTP transport applies proof headers only to the session request and continues to disable redirects. A failed challenge, digest, signature or session exchange clears the cached session and does not fall back to bootstrap.
- The Android app no longer reads or passes the bootstrap token into the client. A client without a configured proof signer fails before making a network request.
- JVM tests now cover exact challenge-body binding, exact statement signing, proof-header construction, and rejection of a mismatched body digest before signing or session issuance.

**Important boundary:** this is the Android proof-protocol client, not a completed Android enrollment or device-pairing implementation. No production `PrincipalProofSigner` backed by Android Keystore is wired into `MainActivity`; the app therefore remains safely unpaired and cannot yet authenticate. The authority-controlled enrollment ceremony, per-install key lifecycle, Android-version/algorithm support testing, pairing-state UI, and end-to-end deployment verification remain required. CI for the exact latest branch head must pass before these new tests are treated as verified.


## Exact-head CI evidence and verification boundary — 2026-12-19

At PR head `04bfe5c17da3819cf3f591aa240957633a7c40a8`, all six Actions workflows completed successfully:

- NORYX7 tests: **1,792 passed, 34 subtests passed**.
- NORYX7 Core Verification: **1,792 passed, 34 subtests passed**.
- NORYX7 Foundation Verification: **1,792 passed** and Android Gradle verification **BUILD SUCCESSFUL**.
- JARVIS Polyglot: Python **36 passed**; Rust and Go jobs succeeded.
- Runner Smoke: succeeded.
- Source Secrecy: succeeded.

This evidence belongs only to `04bfe5c17da3819cf3f591aa240957633a7c40a8`. The Android proof-client commits and documentation updates made afterwards culminate in current PR head `b8b70fe604fa5bdfcc145dbbf61b8aa99d6e4b89`; no workflow runs or commit statuses were returned for that newer exact head at the latest check. Therefore the new Kotlin implementation and its tests are **not yet CI-verified**. The earlier green run is a baseline, not evidence for the newer code.
