# 27 — Parallel fencing regression wave
Date: 2027-01-01

## Exact scope
- PR #213 integration branch: `integration/postit-inventory-2026-12-02`.
- Code/test commit: `46e9502c2cc1eaf77d80d66393755a7fe06d7f81`.
- Base remains: `7d900bc75843ea968aa5886d251dbfac83a5d93c`.
- PR remains open, draft and unmerged.
- `main` and frozen baseline `architecture-freeze-2026-09-06` were not targeted.

## New W06 recipient-boundary regressions
Added `core/test_recipient_fencing.py` with three focused tests against the SQLite reference recipient:
1. `test_recipient_commits_effect_fence_and_receipt_as_one_idempotent_operation`
   - verifies that effect state, monotonic fence and receipt are committed together;
   - verifies exact idempotent replay returns the same receipt without incrementing resource sequence.
2. `test_recipient_rejects_old_fencing_token_after_newer_effect_commit`
   - commits a newer fencing token;
   - then attempts a different operation under an older token;
   - expects `stale_fencing_token` and confirms the newer resource value/sequence remain intact.
3. `test_recipient_revalidates_lease_after_transaction_wait_before_effect`
   - makes the lease verifier fail on the recipient's in-transaction revalidation;
   - expects rejection and verifies no resource mutation or fence advancement occurred.

These tests exercise the reference SQLite recipient only. They do not establish that arbitrary external providers implement atomic recipient-side fencing, nor do they bind ProviderExecutionGateway to DurableExecutionLeaseStore.

## CI evidence
- Immediately before this change, commit `ffda69149ec687e4993a7c3b12f1f3269d9d869c` had Runner Smoke and Source Secrecy completed successfully; tests, Foundation Verification, Core Verification and JARVIS Polyglot Verification were in progress.
- On the new exact head `46e9502c2cc1eaf77d80d66393755a7fe06d7f81`, the workflow query returned no runs at verification time.
- Therefore the new tests are committed and file content is verified, but their CI execution result is not yet available. No claim of passing tests is made here.

## Parallel workstream ledger
| Workstream | Current continuation |
|---|---|
| W01 Identity | Preserve proof-bound principal/session authority; next gate is production enrollment and key lifecycle evidence. |
| W02 Intent/policy | Bind runtime-owned intent and transition evidence to authenticated principal and ActionGate decision. |
| W03 Worker/agent | Carry the exact worker and qualification snapshot through canonical dispatch; reject alternate paths. |
| W04 Defense | Inject a trusted component-zone authority and compose DefenseGate into the canonical protected path; no caller-supplied zone mapping. |
| W05 Recovery | Bind a typed lease to execution/resource/action digest and current Recovery epoch; revalidate before provider dispatch. |
| W06 Recipient fencing | New atomic effect/fence/receipt and stale-token/revalidation regressions added; generic production adapter remains a release gate. |
| W07 Evidence | Bind provider receipt to independent verifier attestation and exact runtime transition identity. |
| W08 Journal/memory | Ensure memory publication follows authoritative durable commit; atomic cross-store guarantee remains unclaimed. |
| W09 Qualification | Carry exact qualification revision to dispatch and revalidate at the final effect boundary. |
| W10 Network/offline | Continue fail-closed admission and replay evidence; actual OS enforcement and mesh/radio transports remain external. |
| W11 Federation/finance | Preserve fixed-epoch signed vote/journal foundations; consensus transport, membership authority and settlement finality remain unproven. |
| W12 Deployment | Require external KMS/HSM, OS egress, multi-node and hosted operational evidence before production claims. |

## Next execution order
- W04/W05: trusted zone resolver and lease-aware canonical dispatch contract.
- W06/W07: production recipient adapter contract, signed receipt and independent verifier binding.
- W08/W09: commit-before-memory publication and qualification-revision binding.
- W01–W03 and W10–W12 continue as parallel evidence tracks; do not promote primitives or test adapters into production claims.
- Keep pilot scope bounded and conditional on exact-head CI plus deployment trust-root evidence.
