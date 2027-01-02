import secrets
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from gateway.principal_proof import PrincipalKeyRecord, PrincipalKeyRegistry
from .contracts import ActionSpec
from .user_approval import UserActionApproval, UserActionApprovalVerifier


class UserActionApprovalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.now = 1_800_000_000
        self.private = Ed25519PrivateKey.generate()
        public = self.private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw,
        )
        self.registry_path = str(root / "keys.sqlite")
        self.registry = PrincipalKeyRegistry(sqlite_path=self.registry_path)
        self.registry.register(PrincipalKeyRecord(
            "user:alice", "device-key-a", 1, public, "test-authority",
        ))
        self.verifier_path = str(root / "approvals.sqlite")
        self.verifier = UserActionApprovalVerifier(
            self.registry, self.verifier_path, clock=lambda: self.now,
        )
        self.action = ActionSpec(
            "transfer-1", "payment", "merchant:42",
            {"amount_minor": 1250, "currency": "EUR"},
            "high", True, "execution-1",
        )

    def tearDown(self):
        self.verifier.close()
        self.registry.close()
        self.temp.cleanup()

    def _approval(self, action=None, **changes):
        selected = self.action if action is None else action
        values = {
            "principal_id": "user:alice",
            "key_id": "device-key-a",
            "key_version": 1,
            "action_digest": UserActionApprovalVerifier.action_digest(selected),
            "execution_id": selected.execution_id,
            "policy_revision": "policy-17",
            "recovery_epoch": 9,
            "nonce": secrets.token_urlsafe(32),
            "issued_at": self.now - 1,
            "expires_at": self.now + 60,
            "signature": b"",
        }
        values.update(changes)
        unsigned = UserActionApproval(**values)
        values["signature"] = self.private.sign(UserActionApprovalVerifier.statement(unsigned))
        return UserActionApproval(**values)

    def _verify(self, approval, action=None, **changes):
        bindings = {
            "principal_id": "user:alice",
            "key_id": "device-key-a",
            "key_version": 1,
            "policy_revision": "policy-17",
            "recovery_epoch": 9,
        }
        bindings.update(changes)
        return self.verifier.verify_and_consume(
            self.action if action is None else action,
            approval=approval,
            **bindings,
        )

    def test_exact_signed_action_is_accepted_once(self):
        approval = self._approval()
        self.assertTrue(self._verify(approval))
        self.assertFalse(self._verify(approval))

    def test_modified_action_is_rejected(self):
        approval = self._approval()
        altered = ActionSpec(
            "transfer-1", "payment", "merchant:42",
            {"amount_minor": 125000, "currency": "EUR"},
            "high", True, "execution-1",
        )
        self.assertFalse(self._verify(approval, action=altered))

    def test_policy_revision_and_recovery_epoch_are_bound(self):
        approval = self._approval()
        self.assertFalse(self._verify(approval, policy_revision="policy-18"))
        self.assertFalse(self._verify(approval, recovery_epoch=10))

    def test_principal_and_key_version_are_bound(self):
        approval = self._approval()
        self.assertFalse(self._verify(approval, principal_id="user:mallory"))
        self.assertFalse(self._verify(approval, key_version=2))

    def test_expired_or_future_approval_is_rejected(self):
        expired = self._approval(expires_at=self.now)
        future = self._approval(issued_at=self.now + 1, expires_at=self.now + 60)
        self.assertFalse(self._verify(expired))
        self.assertFalse(self._verify(future))

    def test_revoked_key_is_rejected(self):
        approval = self._approval()
        self.registry.revoke("device-key-a", 1)
        self.assertFalse(self._verify(approval))

    def test_durable_nonce_replay_is_rejected_after_verifier_restart(self):
        approval = self._approval()
        self.assertTrue(self._verify(approval))
        self.verifier.close()
        self.verifier = UserActionApprovalVerifier(
            self.registry, self.verifier_path, clock=lambda: self.now,
        )
        self.assertFalse(self._verify(approval))

    def test_concurrent_verifier_instances_consume_nonce_at_most_once(self):
        import threading

        second_registry = PrincipalKeyRegistry(sqlite_path=self.registry_path)
        second = UserActionApprovalVerifier(second_registry, self.verifier_path, clock=lambda: self.now)
        approval = self._approval()
        barrier = threading.Barrier(2)
        results = []
        errors = []

        def consume(verifier):
            try:
                barrier.wait(timeout=3)
                results.append(verifier.verify_and_consume(
                    self.action, principal_id="user:alice", key_id="device-key-a",
                    key_version=1, policy_revision="policy-17", recovery_epoch=9,
                    approval=approval,
                ))
            except Exception as exc:
                errors.append(exc)

        threads = [
            threading.Thread(target=consume, args=(self.verifier,)),
            threading.Thread(target=consume, args=(second,)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
        second.close()
        second_registry.close()
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertEqual(sorted(results), [False, True])

    def test_bool_integer_substitution_in_approval_is_rejected(self):
        approval = self._approval(key_version=True)
        self.assertFalse(self._verify(approval))

    def test_hypersynth_grant_resolver_requires_signed_user_approval(self):
        from .actions import AuthorizationAuthority
        from .contracts import AuthenticatedUserPrincipal
        from .identity import AgentIdentityAuthority, IdentityRegistry
        from .user_approval import UserApprovalGrantResolver

        worker, _ = AgentIdentityAuthority.generate("worker:one")
        worker_registry = IdentityRegistry()
        worker_registry.register(worker)
        user = AuthenticatedUserPrincipal._from_verified_gateway_session(
            principal_id="user:alice", key_id="device-key-a", key_version=1,
            challenge_id="challenge-1", audience="noryx7-gateway",
            session_client_id="browser-1", method="POST", target="/v1/session",
            body_sha256="a" * 64, issued_at=self.now - 10, expires_at=self.now + 100,
        )
        authority = AuthorizationAuthority(
            b"g" * 32, clock=lambda: float(self.now),
            identity_registry=worker_registry,
        )
        approval = self._approval()
        resolver = UserApprovalGrantResolver(
            self.verifier, authority, lambda action, principal: approval,
            policy_revision="policy-17",
            recovery_epoch_resolver=lambda: 9,
        )
        grant = resolver(self.action, worker, user)
        self.assertTrue(authority.verify(
            self.action, self.action.execution_id, grant, principal=worker,
        ))

    def test_hypersynth_grant_resolver_rejects_unsealed_user_identity(self):
        from .actions import AuthorizationAuthority
        from .contracts import AuthenticatedUserPrincipal
        from .identity import AgentIdentityAuthority, IdentityRegistry
        from .user_approval import UserApprovalGrantResolver

        worker, _ = AgentIdentityAuthority.generate("worker:two")
        worker_registry = IdentityRegistry()
        worker_registry.register(worker)
        user = AuthenticatedUserPrincipal(
            "user:alice", "device-key-a", 1, "challenge-2",
            "noryx7-gateway", "browser-2", "POST", "/v1/session",
            "a" * 64, self.now - 10, self.now + 100,
        )
        resolver = UserApprovalGrantResolver(
            self.verifier, AuthorizationAuthority(
                b"h" * 32, identity_registry=worker_registry,
            ),
            lambda action, principal: self._approval(),
            policy_revision="policy-17",
            recovery_epoch_resolver=lambda: 9,
        )
        with self.assertRaisesRegex(PermissionError, "user_approval_identity_binding_required"):
            resolver(self.action, worker, user)

    def test_invalid_signature_is_rejected(self):
        approval = self._approval()
        forged = UserActionApproval(
            approval.principal_id, approval.key_id, approval.key_version,
            approval.action_digest, approval.execution_id,
            approval.policy_revision, approval.recovery_epoch,
            approval.nonce, approval.issued_at, approval.expires_at,
            b"x" * 64,
        )
        self.assertFalse(self._verify(forged))


if __name__ == "__main__":
    unittest.main()
