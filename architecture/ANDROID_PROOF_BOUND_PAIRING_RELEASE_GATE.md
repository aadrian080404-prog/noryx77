# Android Proof-Bound Pairing Release Gate

## Current source state

The release source set no longer embeds a gateway bootstrap token. Its resource value is empty, and `NoryxGatewayClient.authenticate()` fails locally with `gateway_proof_pairing_required` before making a network request when no proof credential is supplied.

The debug source set still supplies a debug-only bootstrap value for local development. It is not a production credential and must never be accepted by production deployment.

This is an intentional fail-closed release gate. It prevents an extractable APK resource from being treated as a secret, but it does not yet provide proof-bound Android authentication.

## Not yet implemented

- Per-install Ed25519 key generation and durable private-key custody.
- Explicit public-key enrollment and revocation.
- Server challenge retrieval, canonical request-body binding, signing and one-time challenge submission.
- Android handling for challenge expiry, replay, key revocation, audience mismatch and changed request body.
- Paired/unpaired/revoked UI states and recovery/re-enrollment flow.
- End-to-end Android tests against the protected Gateway profile.

The server-side Ed25519 challenge and principal-proof primitives exist and are covered by Gateway integration tests. Their existence does not mean the Android client uses them.

## Release policy

1. Do not distribute a production APK that silently falls back to bootstrap authentication.
2. Do not place production bootstrap tokens, signing secrets or private keys in Android resources, BuildConfig constants, assets, or other APK-packaged material.
3. Keep debug bootstrap configuration isolated to the debug source set and ensure production Gateway configuration rejects it.
4. Production authentication remains unavailable in this Android release until proof-bound pairing is implemented and adversarially tested.
5. The client must fail closed on unsupported platform keystore capabilities; never silently store an unprotected private key as a fallback.

## Verification required before release

- Release resource inspection confirms no bootstrap credential is packaged.
- Unit test confirms missing proof-pairing material is rejected before network I/O.
- Android keystore tests cover key generation, signing, persistence across process restart, key invalidation and re-enrollment.
- Server integration tests cover valid proof, invalid signature, replay, expiry, revoked key, changed body, wrong audience and client binding.
- Release APK inspection confirms no production secrets and no debug-only endpoints or credentials.
